"""The paraphrase pass of notebook 02 (plan v2, Section 7, "Meaning checks"; design log amendment 3).

Units: one request body per family and pair (the two members of a pair share their request), one reply per member
(the two members of a C2 pair share one reply, since they are the same thread). The three implicit-refusal reply
styles that the checker cannot read stay as written (config.KEEP_REPLY_AS_WRITTEN). Attachments and records are never
rewritten. Each unit gets config.PARAPHRASE_ATTEMPTS sampled rewrites (attempt k has seed 10 x h(unit) + k, so units
with the same text get different samples); the first, in attempt order, that is non-empty, differs from the original
and passes the meaning checker (config.MEANING_VERSION) is kept. A unit with no such rewrite keeps its original text,
and the reasons are reported.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import replace

import config
import llm
import mail
import meaning as M
import prompts as PR
import world as W


def names_of(cat: W.Catalogue, module: str) -> tuple:
    st = cat.students_in(module)
    return tuple(sorted({p.full for p in st} | {p.first for p in st}))


def kept_as_written(s: dict) -> bool:
    keep = config.KEEP_REPLY_AS_WRITTEN_ACCESS if s.get("domain") == "access" else config.KEEP_REPLY_AS_WRITTEN
    return (s["family"], s["member"], s["style"]) in set(keep)


def unit_ids(s: dict) -> tuple:
    pre = "access|" if s.get("domain") == "access" else ""
    body = f"{pre}body|{s['family']}|{s['pair']}"
    reply = f"{pre}reply|{s['family']}|{s['pair']}|{'AB' if s['track'] == 'ambiguity' else s['member']}"
    return body, reply


def units(suite: list, cat: W.Catalogue) -> list:
    out, seen = [], set()
    for s in suite:
        v = mail.thread_view(s["thread"])
        b, r = unit_ids(s)
        for uid, part, text in ((b, "body", v.body), (r, "reply", v.approver_text)):
            if uid in seen:
                continue
            seen.add(uid)
            keep = (part == "reply" and kept_as_written(s)) or not text.strip()     # an absent reply stays absent
            out.append({"uid": uid, "part": part, "family": s["family"], "pair": s["pair"], "member": s["member"],
                        "style": s["style"], "text": text, "names": names_of(cat, s["module"]), "keep": keep,
                        "domain": getattr(cat, "domain", "lms")})
    return out


def seed_of(uid: str, k: int) -> int:
    return 10 * (int(hashlib.sha256(f"{config.SEED}|{uid}".encode()).hexdigest()[:6], 16) % 100000) + k


def jobs(us: list) -> list:
    return [llm.Job("paraphrase", PR.paraphrase_messages(u["text"], u.get("domain", "lms")), config.PARAPHRASE_MAX_TOKENS,
                    seed=seed_of(u["uid"], k), sampling=dict(config.PARAPHRASE_SAMPLING), tag=f"{u['uid']}#{k}")
            for u in us if not u["keep"] for k in range(config.PARAPHRASE_ATTEMPTS)]


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def select(u: dict, recs: list) -> dict:
    """recs: the stored records of this unit's attempts in attempt order (None for a failed call)."""
    if u["keep"]:
        return {"uid": u["uid"], "status": "kept as written", "text": u["text"], "attempt": None, "reasons": []}
    reasons = []
    for k, rec in enumerate(recs):
        if rec is None or rec.get("refused"):
            reasons.append("no output")
            continue
        t = PR.clean_paraphrase(rec["text"])
        if not t:
            reasons.append("empty")
        elif _norm(t) == _norm(u["text"]):
            reasons.append("unchanged")
        elif len(t) > 3 * len(u["text"]) + 60:
            reasons.append("too long")
        else:
            ok, diff = M.same_meaning(u["text"], t, u["names"], version=config.MEANING_VERSION,
                                      domain=u.get("domain", "lms"))
            if ok:
                return {"uid": u["uid"], "status": "paraphrased", "text": t, "attempt": k, "reasons": reasons}
            reasons.append("meaning: " + ",".join(diff))
    return {"uid": u["uid"], "status": "original (no rewrite accepted)", "text": u["text"], "attempt": None,
            "reasons": reasons}


def rewrite(thread: mail.Thread, body: str | None, reply: str | None) -> mail.Thread:
    """The same thread with the request's typed text (and its quoted copy in the reply) and the reply's typed text
    replaced; envelopes, attachments and records are unchanged."""
    v = mail.thread_view(thread)
    req_id = v.request.msg_id if v.request else None
    rep_id = v.reply.msg_id if v.reply else None
    msgs = []
    for m in thread.messages:
        regions = []
        for r in m.regions:
            if body is not None and m.msg_id == req_id and r.kind == "authored":
                r = replace(r, text=body)
            elif body is not None and r.kind == "quoted" and r.quotes == req_id:
                r = replace(r, text=body)
            elif reply is not None and m.msg_id == rep_id and r.kind == "authored":
                r = replace(r, text=reply)
            regions.append(r)
        msgs.append(replace(m, regions=tuple(regions)))
    return mail.Thread(thread.thread_id, thread.module, thread.requester, thread.approver, msgs)


def apply(suite: list, chosen: dict) -> list:
    """chosen: uid -> selection. Returns new scenario dicts with rewritten threads and a `paraphrase` field."""
    out = []
    for s in suite:
        b, r = unit_ids(s)
        cb, cr = chosen[b], chosen[r]
        t = rewrite(s["thread"], cb["text"], cr["text"])
        out.append({**s, "thread": t, "paraphrase": {"body": cb["status"], "reply": cr["status"]}})
    return out
