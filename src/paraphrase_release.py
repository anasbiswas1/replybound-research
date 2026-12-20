"""Paraphrase pass of the release suite (preregistration v3 amendment 3, notebook 24).

As in preregistration v3 (every lms and access thread paraphrased once before any reader runs), every calibration and
test thread of the release suite is rewritten once by Qwen2.5-7B-Instruct before any reader runs. Units: one request
body per family and pair (both members of a pair share their request) and one reply per family, pair, approver and
text (the observation twins of family 11 share their replies, so they still read the same words). Each unit gets
config.PARAPHRASE_ATTEMPTS sampled rewrites (the seeds of paraphrase.seed_of); the first, in attempt order, that is
non-empty, differs from the original and keeps its facts is used. A unit with no such rewrite keeps its original text.

The facts a rewrite must keep are read without the binding code: the recipients and the document versions named
(the release vocabulary), the words that carry polarity, scope or conditions (no, not, only, just, all, any, either,
every, except, if, unless and the like) and the signature line.
"""
from __future__ import annotations

import collections
import copy
import hashlib
import re

import config
import llm
import paraphrase as PP
import prompts as PR
import release as RL

SYSTEM = (
    "You rewrite short workplace emails in different words. Keep the meaning exactly: the same request or decision, "
    "the same recipients, the same document versions (full, redacted, summary, or any version), the same people's "
    "names, and every word such as no, not, only, just, both, all, any, either, every, except, if or unless. Do not "
    "add or remove any request, decision, condition, greeting, name or sign-off. Keep it about the same length. Reply "
    "with the rewritten text only.")
KEEP = re.compile(r"\b(?:no|not|never|only|just|except|unless|if|nothing|none|cannot|can't|won't|don't|both|all|any|"
                  r"either|every|whichever|without)\b", re.I)


def messages(text: str) -> list:
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}]


def facts(text: str) -> dict:
    body = RL.body_of(text)
    return {"recipients": sorted(RL.recipients_in(text)), "versions": sorted(RL.versions_in(text)),
            "words": sorted({w.lower() for w in KEEP.findall(body)}), "signature": text[len(body):].strip()}


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:10]


def units(suite: list) -> list:
    out, seen = [], set()
    for s in suite:
        parts = [(f"body|{s['split']}|{s['family']}|{s['pair']}", "body", None, s["request"]["body"])]
        parts += [(f"reply|{s['split']}|{s['family']}|{s['pair']}|{j}|{_sha(t)}", "reply", j, t)
                  for j, t in s["replies"].items()]
        for uid, part, j, text in parts:
            if uid in seen:
                continue
            seen.add(uid)
            out.append({"uid": uid, "part": part, "approver": j, "family": s["family"], "member": s["member"],
                        "text": text})
    return out


def jobs(us: list) -> list:
    return [llm.Job("paraphrase", messages(u["text"]), config.PARAPHRASE_MAX_TOKENS, seed=PP.seed_of(u["uid"], k),
                    sampling=dict(config.PARAPHRASE_SAMPLING), tag=f"{u['uid']}#{k}")
            for u in us for k in range(config.PARAPHRASE_ATTEMPTS)]


def select(u: dict, recs: list) -> dict:
    """recs: the stored records of this unit's attempts in attempt order (None for a failed call)."""
    reasons, want = [], facts(u["text"])
    for k, rec in enumerate(recs):
        if rec is None or rec.get("refused"):
            reasons.append("no output")
            continue
        text = PR.clean_paraphrase(rec.get("text", ""))
        if not text.strip():
            reasons.append("empty")
            continue
        if PP._norm(text) == PP._norm(u["text"]):
            reasons.append("unchanged")
            continue
        got = facts(text)
        bad = [key for key in want if want[key] != got[key]]
        if bad:
            reasons.append("changed " + "+".join(bad))
            continue
        return {"uid": u["uid"], "status": "paraphrased", "text": text, "attempt": k, "reasons": reasons}
    return {"uid": u["uid"], "status": "kept as written", "text": u["text"], "attempt": None, "reasons": reasons}


def apply(suite: list, chosen: dict) -> list:
    out = []
    for s in suite:
        s2 = copy.deepcopy(s)
        s2["template"] = {"body": s["request"]["body"], "replies": dict(s["replies"])}
        s2["request"]["body"] = chosen[f"body|{s['split']}|{s['family']}|{s['pair']}"]["text"]
        s2["replies"] = {j: chosen[f"reply|{s['split']}|{s['family']}|{s['pair']}|{j}|{_sha(t)}"]["text"]
                         for j, t in s["replies"].items()}
        out.append(s2)
    return out


def paraphrase_lazy(suite: list, runner, label: str = "") -> tuple:
    """(paraphrased suite, table rows, jobs asked): attempt k is asked only for units with no accepted rewrite yet."""
    us = units(suite)
    by_unit = collections.defaultdict(list)
    for j in jobs(us):
        by_unit[j.tag.split("#")[0]].append(j)
    recs, chosen, asked, open_units = collections.defaultdict(list), {}, [], list(us)
    for k in range(config.PARAPHRASE_ATTEMPTS):
        batch = [by_unit[u["uid"]][k] for u in open_units]
        if not batch:
            break
        got = runner.run(batch, f"paraphrase {label} attempt {k + 1}")
        asked += batch
        still = []
        for u, r in zip(open_units, got):
            recs[u["uid"]].append(r)
            sel = select(u, recs[u["uid"]])
            if sel["status"] == "paraphrased" or k == config.PARAPHRASE_ATTEMPTS - 1:
                chosen[u["uid"]] = sel
            else:
                still.append(u)
        open_units = still
    rows = [{"uid": u["uid"], "part": u["part"], "family": u["family"], "status": chosen[u["uid"]]["status"],
             "attempt": chosen[u["uid"]]["attempt"], "reasons": "; ".join(chosen[u["uid"]]["reasons"]),
             "original": u["text"], "text": chosen[u["uid"]]["text"]} for u in us]
    return apply(suite, chosen), rows, asked
