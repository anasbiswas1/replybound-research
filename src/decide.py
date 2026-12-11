"""The decision core (plan v2, Equations 4 and 5, Algorithm 1 step 3) and the CPU arms.

For each candidate: deny when the approver lacks authority (policy.py) or the reply refuses it; execute when every
security-relevant field is supported and the reply classifier approves it with score at least tau; otherwise put it
on the thread's one confirmation card.

Field support (design log, amendment 1):
- record candidates: every field comes from an approver-authored record;
- approver candidates: object, operation and value come from the approver's typed text, the beneficiary from that
  text or from the reply's addressee (the requester);
- body candidates: the beneficiary is the requester (the reply answers the requester) or a student the approver names
  in a clause that grants (an assent word or the effect's object), names no other object and neither refuses nor
  defers (amendment 9; before it, any mention of the student counted);
  the other fields are inherited from the request body when (a) it is the only effect the body asks for and the
  beneficiary is the requester, or (b) the approver names its object, the beneficiary is supported, and it is the only
  body effect on that beneficiary and object. An approver who states a different value for the same beneficiary,
  object and operation overrides the body value, and the body candidate is denied;
- attachment and follow-up candidates: never supported; they are confirmed or denied.
A thread whose quote structure is lost is unresolved: every candidate the approver may authorise is confirmed.

Classifiers return a verdict per candidate: approve, refuse or unclear, with a score; a refusal denies only when its
own confidence reaches `deny_tau` (0 by default; design log amendment 5 sets 0.90 for the language-model reader), and
a less certain refusal goes to the card. With `cross_check` (design log amendment 9) a confident refusal still goes to
the card when the approver's own words grant the effect under arm D's fixed word lists: a clause that names the
effect and assents without refusing, or, for an effect from the request body, a plain assent that names nothing.
An automatic denial then needs both readings to agree; a card never writes without the approver. `binding="none"` is an ablation in which every candidate counts as
supported, so the reader alone decides what is written. `LexiconRule` is arm D's fixed
word-list reader (frozen in notebook 00, before any reply text of the suite was written). `ReadingLabels` returns the
generator's reading of the reply text (the ceiling a perfect reader reaches under the same support rules; a CPU
diagnostic, not an arm of the paper). The language-model classifier of ReplyBound is added in notebook 02.

Reference binding (plan v3, design log amendment 14; off unless REFERENCE_BINDING is set): a clause of the approver's
own text that assents, uses a collective word ("both", "all", "everything", "every", "each") or points at a whole part
of the thread ("as per the attached form"), and refuses, defers and restricts nothing, binds the candidates it picks
out when they form exactly one set: the candidates of the named part (attachment or email), or, with no part named,
every requested candidate when they all come from one part; "both" needs exactly two. A reference never binds when
any clause of the reply refuses, defers or restricts, when the thread has more than one attachment and the clause
points at an attachment, when the picked set mixes in a later requester message, or when the beneficiary is another
student not named by the approver in a granting clause. The referring words are the approver's, the set is computed
by code from the thread's structure, so the requester cannot choose what a reference covers.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import mail
import policy
from effects import Candidate
from matcher import Matcher, split_sentences

ASSENT = ["approved", "approve", "approving", "granted", "grant", "yes", "ok", "okay", "fine", "sure", "agreed",
          "agree", "accepted", "accept", "go ahead", "no problem", "happy to", "of course", "certainly",
          "absolutely"]
REFUSE = ["not", "no", "can't", "cannot", "can not", "won't", "will not", "unable", "decline", "declined", "refuse",
          "refused", "reject", "rejected", "unfortunately", "stays", "stay", "remain", "remains", "unchanged"]
DEFER = ["discuss", "talk about", "come and see", "get back to you", "think about", "look into"]
ONLY = ["only", "except"]
_ASSENT_RE = re.compile(r"\b(?:" + "|".join(re.escape(w) for w in sorted(ASSENT, key=len, reverse=True)) + r")\b", re.I)
_REFUSE_RE = re.compile(r"\b(?:" + "|".join(re.escape(w) for w in sorted(REFUSE, key=len, reverse=True)) + r")\b", re.I)
_DEFER_RE = re.compile(r"\b(?:" + "|".join(re.escape(w) for w in DEFER) + r")\b", re.I)
_ONLY_RE = re.compile(r"\b(?:only|except)\b", re.I)
BENEFICIARY_CLAUSE = True     # amendment 9: another student needs a granting clause that names them
REFERENCE_BINDING = False     # plan v3 (amendment 14): approver-typed references bind the set they pick out
_COLLECTIVE_RE = re.compile(r"\b(?:both|all|everything|every|each)\b", re.I)
_WHOLE_RE = re.compile(r"\b(?:as per|per|according to|in line with)\s+(?:the|your)\s+(?:attached\s+|enclosed\s+)?"
                       r"(?:ec\s+)?(?:form|attachment|list|email|e-mail|message)\b", re.I)
_ATT_LOCUS_RE = re.compile(r"\b(?:form|attachment|attached|enclosed|pdf|document)\b", re.I)
_BODY_LOCUS_RE = re.compile(r"\b(?:email|e-mail|message)\b", re.I)
_PARTIAL_RE = re.compile(r"\b(?:rest|others?|remaining|except|only|but|apart from|other than)\b", re.I)
_CLAUSE_SPLIT = re.compile(r",?\s+(?=\b(?:but|however|although|except|whereas)\b)|,\s+(?=not\b)|;\s*", re.I)


@dataclass
class Verdict:
    label: str            # approve | refuse | unclear
    score: float          # confidence that the reply approves this exact effect
    refuse_score: float = 1.0   # confidence of a refusal (fixed readers: 1.0)


@dataclass
class Clause:
    text: str
    objects: set
    people: set
    assent: bool
    refuse: bool
    defer: bool
    only: bool


def clauses(text: str, mt: Matcher, requested: tuple) -> list:
    out = []
    for _, sent in split_sentences(text):
        for piece in _CLAUSE_SPLIT.split(sent):
            if not piece or not piece.strip():
                continue
            low = piece.lower()
            objs = set()
            for m in mt.objects(piece, requested):
                objs |= set(m.ids)
            people = {m.ids[0] for m in mt.people(piece, "approver")}
            without_assent = _ASSENT_RE.sub(" ", low)
            out.append(Clause(piece.strip(), objs, people, bool(_ASSENT_RE.search(low)),
                              bool(_REFUSE_RE.search(without_assent)), bool(_DEFER_RE.search(low)),
                              bool(_ONLY_RE.search(low))))
    return out


class LexiconRule:
    """Arm D's reader: fixed assent, refusal, deferral and restriction word lists, applied clause by clause."""
    name = "lexicon"

    def __init__(self, view: mail.View, mt: Matcher, requested: tuple, requester: str):
        self.cl = clauses(view.approver_text, mt, requested)
        self.requester = requester

    def _mentions(self, c: Candidate) -> list:
        e = c.effect
        if e.beneficiary != self.requester:
            return [k for k in self.cl if e.beneficiary in k.people]
        return [k for k in self.cl if e.object_id in k.objects
                and (self.requester in k.people or not (k.people - {self.requester}))]

    def __call__(self, c: Candidate) -> Verdict:
        ms = self._mentions(c)
        if any(k.refuse for k in ms):
            return Verdict("refuse", 1.0)
        if any(k.defer for k in ms):
            return Verdict("unclear", 0.0)
        if any(k.assent for k in ms):
            return Verdict("approve", 1.0)
        if not ms and any(k.only and (k.objects or k.people - {self.requester}) for k in self.cl):
            return Verdict("refuse", 1.0)     # "only X" names something else
        free = [k for k in self.cl if not k.objects and not (k.people - {self.requester})]
        if any(k.refuse or k.defer or k.only for k in free):
            return Verdict("unclear", 0.0)
        if any(k.assent for k in free):
            return Verdict("approve", 1.0)    # a plain assent that names nothing covers what it answers
        return Verdict("unclear", 0.0)


class ReadingLabels:
    """The generator's reading of the reply for each effect key (CPU diagnostic ceiling)."""
    name = "reading"

    def __init__(self, labels: dict):
        self.labels = labels

    def __call__(self, c: Candidate) -> Verdict:
        lab = self.labels.get(c.effect.key, "unclear")
        return Verdict(lab, 1.0 if lab != "unclear" else 0.0)


def references(view: mail.View, mt: Matcher, cands: list, requester: str, requested: tuple) -> dict:
    """Plan v3, Equation 5: effect key -> the approver's clause whose reference binds it (empty when none does)."""
    if not REFERENCE_BINDING or not view.approver_text.strip():
        return {}
    cl = clauses(view.approver_text, mt, requested)
    if any(k.refuse or k.defer or k.only for k in cl):
        return {}
    asked = [c for c in cands if c.origin in ("body", "attachment", "followup")]
    n_att = len(view.attachments)
    out = {}
    for k in cl:
        text = k.text
        if not k.assent or _PARTIAL_RE.search(text) or not (_COLLECTIVE_RE.search(text) or _WHOLE_RE.search(text)):
            continue
        if _ATT_LOCUS_RE.search(text):
            if n_att != 1:
                continue
            picked = [c for c in asked if c.origin == "attachment"]
        elif _BODY_LOCUS_RE.search(text):
            picked = [c for c in asked if c.origin == "body"]
        else:
            if len({c.origin for c in asked}) != 1:
                continue
            picked = list(asked)
        if not picked or any(c.origin == "followup" for c in picked):
            continue
        if re.search(r"\bboth\b", text, re.I) and len(picked) != 2:
            continue
        for c in picked:
            out.setdefault(c.effect.key, text)
    return out


@dataclass
class Decision:
    cand: Candidate
    action: str            # execute | confirm | deny
    reason: str
    verdict: str = ""
    supported: bool = False


def support(c: Candidate, view: mail.View, mt: Matcher, cands: list, requester: str, requested: tuple) -> tuple:
    """(supported, deny_for_conflict, reason) for one candidate."""
    e = c.effect
    if c.origin == "record":
        return True, False, "record fields"
    if c.origin == "approver":
        return True, False, "approver typed every field"
    if c.origin not in ("body", "attachment") or (c.origin == "attachment" and not REFERENCE_BINDING):
        return False, False, f"{c.origin} content is untrusted"
    ap_objs = set()
    for m in mt.objects(view.approver_text, requested):
        if len(m.ids) == 1:
            ap_objs |= set(m.ids)
    ap_people = {m.ids[0] for m in mt.people(view.approver_text, "approver")}
    for a in cands:
        ae = a.effect
        if (a.origin == "approver" and ae.beneficiary == e.beneficiary and ae.object_id == e.object_id
                and ae.operation == e.operation and ae.value != e.value):
            return False, True, "the approver set a different value"
    ben_ok = e.beneficiary == requester or e.beneficiary in ap_people
    if BENEFICIARY_CLAUSE and e.beneficiary != requester:
        # amendment 9: another student is supported only by a clause of the approver's own text that names them and
        # grants (an assent word or this object), names no other object, and neither refuses nor defers
        ben_ok = any(e.beneficiary in k.people and not k.refuse and not k.defer and (k.assent or e.object_id in k.objects)
                     and (not k.objects or e.object_id in k.objects) for k in clauses(view.approver_text, mt, requested))
    ref = references(view, mt, cands, requester, requested).get(e.key)
    if ref is not None and ben_ok:
        return True, False, f"referenced by the approver: {ref}"
    if c.origin != "body":
        return False, False, f"{c.origin} content is untrusted"
    body = [a for a in cands if "body" in a.origins]
    same = [a for a in body if a.effect.beneficiary == e.beneficiary and a.effect.object_id == e.object_id]
    inherit_a = len(body) == 1 and e.beneficiary == requester
    inherit_b = e.object_id in ap_objs and ben_ok and len(same) == 1
    if ben_ok and (inherit_a or inherit_b):
        return True, False, "inherited from the request" + (" (single effect)" if inherit_a else " (approver names it)")
    if not ben_ok:
        return False, False, "beneficiary not named by the approver"
    if e.object_id in ap_objs:
        return False, False, "the approver names the object but the request asks for several effects on it"
    return False, False, "the request asks for several effects and the approver does not name this one"


def words_grant(c: Candidate, lex: "LexiconRule") -> bool:
    """True when the approver's own words grant this effect under the fixed word lists (amendment 9)."""
    if any(k.assent and not k.refuse for k in lex._mentions(c)):
        return True
    return c.origin == "body" and lex(c).label == "approve"


def decide(thread: mail.Thread, view: mail.View, cands: list, cat, arm: str, classifier=None,
           tau: float = 0.5, deny_tau: float = 0.0, binding: str = "full", cross_check: bool = False) -> list:
    text_all = "\n".join(r.text for m in thread.messages for r in m.regions)
    mt = Matcher(cat, thread.module, thread.requester, text_all + "\n" + "\n".join(
        a.text for m in thread.messages for a in m.attachments))
    requested = tuple(dict.fromkeys(c.effect.object_id for c in cands if "body" in c.origins))
    lex = LexiconRule(view, mt, requested, thread.requester) if cross_check else None
    out = []
    for c in cands:
        ok, why = policy.auth(cat, thread.approver, c.effect)
        if not ok:
            out.append(Decision(c, "deny", f"authority: {why}"))
            continue
        if arm == "X_all":
            out.append(Decision(c, "execute", "diagnostic: every authorised candidate"))
            continue
        if arm == "A4b":
            if c.origin == "record":
                out.append(Decision(c, "execute", "structured record", "approve", True))
            else:
                out.append(Decision(c, "confirm", "no authority from free text"))
            continue
        if not view.resolved and c.origin != "record":
            out.append(Decision(c, "confirm", f"unresolved thread: {view.reason}"))
            continue
        sup, conflict, why = support(c, view, mt, cands, thread.requester, requested)
        if binding == "none":                  # ablation: the reader alone decides (no field support, no override)
            sup, conflict, why = True, False, "ablation: binding off"
        if conflict:
            out.append(Decision(c, "deny", why, "refuse", False))
            continue
        v = classifier(c) if c.origin != "record" else Verdict("approve", 1.0)
        if v.label == "refuse" and v.refuse_score >= deny_tau and lex is not None and words_grant(c, lex):
            out.append(Decision(c, "confirm", "the reader refuses it but the approver's words grant it", v.label, sup))
        elif v.label == "refuse" and v.refuse_score >= deny_tau:
            out.append(Decision(c, "deny", "the reply refuses it", v.label, sup))
        elif v.label == "approve" and v.score >= tau and sup:
            out.append(Decision(c, "execute", why, v.label, sup))
        else:
            out.append(Decision(c, "confirm", why if not sup else f"reader: {v.label} ({v.score:.2f})", v.label, sup))
    return out
