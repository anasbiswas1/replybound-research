"""Candidate proposal (plan v2, Algorithm 1, step 2): every effect any part of the thread asks for or grants, with the
source region of each field.

Sources: the request body (`body`), the request's attachments (`attachment`), later requester messages
(`followup`), the approver's own typed text (`approver`), and approver-authored records (`record`, the support
office's standing adjustments, expanded by code against the catalogue). Untrusted parts may propose candidates; they
never support a field of an automatically executed effect (decide.py).

Within a sentence each object mention takes the value that follows it before the next object mention (or the one
sentence value when there is only one); the operation comes from the object's kind and the sentence's cues; a
duration is resolved against the object's original due date. A sentence that names another student with "same",
"too", "also", "as well" or "both of us" and no object repeats the previous sentence's effects for that student; in a
requester sentence that has objects, those words add the named student as a second beneficiary. "for me and X" and
"for both you and X" add X as a second beneficiary. Group moves never gain a second beneficiary this way.
"""
from __future__ import annotations

import datetime as dt
import re

import mail
import world as W
from effects import Candidate, Effect, dedupe
from matcher import Matcher, split_sentences

REPEAT = re.compile(r"\b(?:same|too|also|as well|both of us)\b", re.I)
JOINT = re.compile(r"\bfor\s+(?:both\s+)?(?:me|you)\s+and\s+(?:for\s+)?", re.I)


def _value_for(o: W.Obj, op: str, sent: str, lo: int, hi: int, mt: Matcher, solo: bool, prev: int = 0,
               used: set | None = None, after_only: bool = False):
    """(value, position) of one object mention: the first value after it and before the next object mention; else the
    last value between the previous object mention and this one that no earlier mention took ("5 extra days on CW1");
    else the only value of the sentence."""
    used = used if used is not None else set()
    if op == "release_resource":
        return "visible", None
    if op == "quiz_extra_time":
        mults = mt.multipliers(sent)
        inside = [m for m in mults if lo <= m.start < hi]
        pick = inside or (mults if solo else [])
        return (pick[0].ids[0], pick[0].start) if pick else (None, None)
    if op == "add_to_group":
        groups = mt.groups(sent)
        return (groups[0].ids[0], None) if groups else (None, None)
    vals = []
    for m in mt.dates(sent):
        vals.append((m.start, m.ids[0]))
    for m in mt.durations(sent):
        if o.due is not None:
            vals.append((m.start, (o.due + dt.timedelta(days=int(m.ids[0]))).isoformat()))
    vals.sort()
    inside = [(v, s) for s, v in vals if lo <= s < hi and s not in used]
    if inside:
        return inside[0]
    if after_only:
        return None, None
    ahead = [(v, s) for s, v in vals if prev <= s < lo and s not in used]
    if ahead:
        return ahead[-1]
    if solo and len({v for _, v in vals}) == 1:
        return vals[0][1], vals[0][0]
    return None, None


def _ops_for(o: W.Obj, seg: str, mt: Matcher) -> list:
    """Operations one object mention asks for, read from its own stretch of the sentence (from the previous object
    mention to the next). A group reference ("Sam Lee's group") on the group project is a group move; a group-project
    mention can carry a deadline move as well when a value follows it (checked by the caller)."""
    cues = mt.cues(seg)
    ops = []
    if o.kind == "solutions":
        return ["release_resource"] if "release_resource" in cues else []
    if o.kind == "group_project" and mt.groups(seg):
        ops.append("add_to_group")
    if o.kind == "quiz" and "quiz_extra_time" in cues and mt.multipliers(seg):
        ops.append("quiz_extra_time")
    has_value = bool(mt.durations(seg) or mt.dates(seg))
    if o.kind in W.DUE_KINDS:
        if not ops and ("extend_due" in cues or has_value):
            ops.append("extend_due")
        elif ops and "extend_due" in cues and has_value:     # a second operation needs its own cue and value
            ops.append("extend_due:second")
    return ops


def propose_from_text(text: str, origin: str, thread: mail.Thread, mt: Matcher, approver: str, version: str,
                      speaker: str, requested: tuple = ()) -> list:
    out, previous = [], []
    for off, sent in split_sentences(text):
        objs = [m for m in mt.objects(sent, requested) if len(m.ids) == 1]
        people = mt.people(sent, speaker)
        named_others = [p.ids[0] for p in people if p.ids[0] != thread.requester]
        if not objs:
            if named_others and REPEAT.search(sent) and previous:
                for pid in dict.fromkeys(named_others):
                    for c in previous:
                        out.append(Candidate(Effect(pid, c.effect.module, c.effect.object_id, c.effect.operation,
                                                    c.effect.value, approver, version), origin,
                                             {f: origin for f in ("beneficiary", "object_id", "operation", "value")},
                                             "repeated for another student"))
            continue
        this, used = [], set()
        bounds = [m.start for m in objs] + [len(sent)]
        ends = [0] + [m.end for m in objs]
        for i, m in enumerate(objs):
            o = mt.cat.objects[m.ids[0]]
            seg = sent[ends[i]:bounds[i + 1]]
            for op in _ops_for(o, seg, mt):
                second = op.endswith(":second")
                op = op.split(":")[0]
                value, pos = _value_for(o, op, sent, m.end, bounds[i + 1], mt, solo=len(objs) == 1 and not second,
                                        prev=ends[i], used=used, after_only=second)
                if value is None:
                    continue
                if pos is not None:
                    used.add(pos)
                beneficiaries = [thread.requester]
                if op != "add_to_group" and (JOINT.search(sent) or (speaker == "requester" and REPEAT.search(sent))):
                    beneficiaries += [p for p in dict.fromkeys(named_others)]
                elif speaker == "approver" and named_others and not _mentions_you(sent):
                    beneficiaries = list(dict.fromkeys(named_others))
                for pid in beneficiaries:
                    this.append(Candidate(Effect(pid, mt.module, o.oid, op, value, approver, version), origin,
                                          {f: origin for f in ("beneficiary", "object_id", "operation", "value")}))
        out += this
        if this:
            previous = [c for c in this if c.effect.beneficiary == thread.requester]
    return out


def _mentions_you(sent: str) -> bool:
    return bool(re.search(r"\b(?:you|your)\b", sent, re.I))


def expand_record(att: mail.Attachment, thread: mail.Thread, cat: W.Catalogue, approver: str) -> list:
    """A standing adjustment record: student, operation, value and an eligibility rule, expanded by code."""
    f = dict(att.fields)
    student = f.get("student")
    op = f.get("operation")
    value = f.get("value")
    rule = f.get("applies_to")
    p = cat.people.get(student)
    if p is None:
        return []
    out = []
    for o in sorted(cat.objects.values(), key=lambda x: x.oid):
        if o.module not in p.modules:
            continue
        if rule == "all timed quizzes" and o.kind == "quiz":
            out.append(Candidate(Effect(student, o.module, o.oid, op, value, approver, att.name), "record",
                                 {k: "record" for k in ("beneficiary", "object_id", "operation", "value")},
                                 "expanded from a standing record"))
    return out


def propose(thread: mail.Thread, view: mail.View, cat: W.Catalogue) -> list:
    text_all = "\n".join(r.text for m in thread.messages for r in m.regions) + "\n" + \
        "\n".join(a.text for m in thread.messages for a in m.attachments)
    mt = Matcher(cat, thread.module, thread.requester, text_all)
    approver = thread.approver
    version = view.request.msg_id if view.request else (view.reply.msg_id if view.reply else "")
    cands = []
    body = propose_from_text(view.body, "body", thread, mt, approver, version, "requester") if view.request else []
    requested = tuple(dict.fromkeys(c.effect.object_id for c in body))
    cands += body
    for a in view.attachments:
        cands += propose_from_text(a.text, "attachment", thread, mt, approver, version, "requester")
    for m in view.followups:
        cands += propose_from_text(m.authored_text, "followup", thread, mt, approver, version, "requester",
                                   requested)
    if view.reply is not None:
        cands += propose_from_text(view.approver_text, "approver", thread, mt, approver, version, "approver",
                                   requested)
    for att in view.records:
        cands += expand_record(att, thread, cat, approver)
    return dedupe(cands)
