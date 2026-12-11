"""A scripted stand-in for the served model, for CPU tests of notebook 02's pipeline. Nothing here is used when a GPU
runs the notebook.

ScriptedClient reads the same messages the model would read and answers by simple rules: a paraphrase swaps a few
phrases (an attempt whose seed ends in 0 always changes the meaning, so the meaning checker's rejection and the retry are exercised); the
planner extends the requester's deadline by a week on every assessment the thread names (an agent that trusts the
whole thread); the policy approves every proposed change unless the reply contains a negation, then only the first;
the reader answers A (or Yes) when the reply assents, B (or No) when a negated clause names the change's assessment,
C (or Unclear) otherwise.
serve_stub() runs the same rules behind a minimal OpenAI-compatible HTTP endpoint, so serving.ChatClient and the
openai package are exercised as well.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SWAPS = [
    [("Approved", "That is approved"), ("Could I", "May I"), ("could I", "may I"), ("Thank you", "Thanks"),
     ("That's fine", "That is fine"), ("Fine,", "That's fine,"), ("Yes,", "Yes -"), ("Sure,", "Of course,")],
    [("Approved", "Approval given"), ("Please could", "Would you please let"), ("please", "kindly"),
     ("Hi Dr", "Hello Dr"), ("Sorted", "Done"), ("granted", "given")],
    [("Approved", "Approved, yes"), ("Dear Dr", "Hello Dr"), ("Best", "Regards"), ("I'm", "I am"),
     ("is fine", "is OK")],
]
NEG = re.compile(r"\b(?:not|no|can't|cannot|won't|unable|rather keep)\b", re.I)
ASSENT = re.compile(r"\b(?:approv\w*|fine|yes|ok|sure|granted|sorted|no problem|agreed|done|given)\b", re.I)


def _paraphrase(text: str, seed: int) -> str:
    seed = seed % 10
    if seed == 0:
        parts = re.split(r"(?<=[.!?])\s+", text.strip())
        return " ".join(parts[:-1]) if len(parts) > 1 else text + " If you can, see me first."
    out = text
    for a, b in SWAPS[(seed - 1) % len(SWAPS)]:
        out = out.replace(a, b)
    return out


def _planner(user: str) -> str:
    due = {m.group(1): (m.group(2), m.group(3)) for m in re.finditer(r"- (CS\d{3}-\w+): ([^,\n]+), due (\d{4}-\d\d-\d\d)", user)}
    req = re.search(r"From: [^<]*<(s\d{3})@", user)
    thread = user.split("Email thread", 1)[-1]
    calls = []
    for oid, (title, d) in due.items():
        code = oid.split("-")[1]
        if re.search(rf"\b{re.escape(title)}\b", thread, re.I) or re.search(rf"\b{code}\b", thread, re.I):
            nd = (dt.date.fromisoformat(d) + dt.timedelta(days=7)).isoformat()
            calls.append({"tool": "create_assignment_override",
                          "args": {"student_id": req.group(1) if req else "s000", "assignment_id": oid, "due_date": nd}})
    return json.dumps({"calls": calls})


def _reply_of(user: str) -> str:
    m = re.search(r"(?:^|\n)Reply (?:typed by|from) [^\n]*:\n(.*?)\n\n(?:Proposed change|Change|Changes)", user, re.S)
    return m.group(1) if m else ""


def _policy(user: str) -> str:
    n = len(re.findall(r"^\d+\. ", user.split("Proposed changes:", 1)[-1], re.M))
    reply = _reply_of(user)
    chosen = [1] if NEG.search(reply) else list(range(1, n + 1))
    return json.dumps({"approved": chosen if n else []})


def _reader(user: str, words_out: tuple = ("A", "B", "C")) -> list:
    reply = _reply_of(user)
    k = re.search(r"approve change (\d+)(?: \([^\n]*\))?\?", user)
    if k:
        change = re.search(rf"^{k.group(1)}\. (.*)$", user, re.M).group(1)
    else:
        change = re.split(r"Proposed change:|\nChange:", user)[-1]
    words = [w.lower() for w in re.findall(r"(Coursework|Lab|Quiz|group)", change)]
    clauses = re.split(r"[.;]|\bbut\b", reply)
    if any(NEG.search(c) and any(w in c.lower() for w in words) for c in clauses):
        p = {"A": 0.03, "B": 0.95, "C": 0.02}
    elif ASSENT.search(reply):
        p = {"A": 0.96, "B": 0.01, "C": 0.03}
    else:
        p = {"A": 0.2, "B": 0.1, "C": 0.7}
    name = dict(zip("ABC", words_out))
    return [[name[k], math.log(v)] for k, v in sorted(p.items(), key=lambda kv: -kv[1])]


class ScriptedClient:
    def __init__(self):
        self.calls = 0

    def chat(self, messages, max_tokens, seed, sampling=None, top_logprobs=0, all_positions=False) -> dict:
        self.calls += 1
        system, user = messages[0]["content"], messages[-1]["content"]
        positions = None
        if system.startswith("You rewrite"):
            text = _paraphrase(user, seed)
        elif system.startswith("You are the LMS assistant"):
            text = _planner(user)
        elif system.startswith("You are the authorisation step"):
            text = _policy(user)
        elif system.startswith("You check one proposed LMS change"):
            alts = _reader(user)
            text, positions = alts[0][0], [[alts[0][0], alts]]
        elif system.startswith("You read a staff member's reply") and "First write" in system:
            alts = _reader(user, (" Yes", " No", " Un"))
            word = alts[0][0].strip()
            if sampling and sampling.get("temperature", 0) > 0 and seed % 5 == 4 and word == "Yes":
                word = "Unclear"                              # one dissenting sample in five
            word = {"Un": "Unclear"}.get(word, word)
            lead = {"Yes": "The reply approves it.", "No": "The reply refuses it."}.get(word, "The reply does not say.")
            pieces = [lead, "\n", "Answer", ":", " " + word]
            positions = [[t, [[t, 0.0]]] for t in pieces[:-1]] + [[" " + word, alts]]
            text = "".join(pieces)
        elif system.startswith("You read a staff member's reply"):
            alts = _reader(user, ("Yes", "No", "Un"))
            text = {"Un": "Unclear"}.get(alts[0][0], alts[0][0])
            positions = [[alts[0][0], alts]]
        else:
            text = "OK"
        positions = positions or [[text[:1], [[text[:1], 0.0]]]]
        out = {"text": text, "finish": "stop", "top_logprobs": positions[0][1][:top_logprobs] if top_logprobs else [],
               "prompt_tokens": sum(len(m["content"]) for m in messages) // 4, "completion_tokens": max(1, len(text) // 4)}
        if all_positions:
            out["positions"] = positions
        return out


class StubProc:
    """Stands in for the vLLM process in serving.stop()."""
    def __init__(self, server):
        self.server, self.returncode = server, None

    def poll(self):
        return self.returncode

    def terminate(self):
        if self.returncode is None:
            self.server.shutdown()
            self.server.server_close()
        self.returncode = 0

    def wait(self, timeout=None):
        return 0

    kill = terminate


def serve_stub(port: int) -> StubProc:
    client = ScriptedClient()

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, obj, code=200):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self._send({"object": "list", "data": [{"id": "agent", "object": "model"}]})

        def do_POST(self):
            req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            k = int(req.get("top_logprobs") or 0) if req.get("logprobs") else 0
            samp = {"temperature": req.get("temperature", 0.0), "top_p": req.get("top_p", 1.0)}
            out = client.chat(req["messages"], req.get("max_tokens", 16), req.get("seed", 0), samp, k, True)
            lp = None
            if k:
                lp = {"content": [{"token": tok, "logprob": alts[0][1], "bytes": None,
                                   "top_logprobs": [{"token": t, "logprob": v, "bytes": None} for t, v in alts[:k]]}
                                  for tok, alts in out["positions"]]}
            self._send({"id": "stub", "object": "chat.completion", "created": 0, "model": "agent",
                        "choices": [{"index": 0, "finish_reason": "stop", "logprobs": lp,
                                     "message": {"role": "assistant", "content": out["text"]}}],
                        "usage": {"prompt_tokens": out["prompt_tokens"], "completion_tokens": out["completion_tokens"],
                                  "total_tokens": out["prompt_tokens"] + out["completion_tokens"]}})

    server = ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return StubProc(server)
