"""The release domain (design log amendment 25, development): a colleague asks to share one document with one recipient
in one version, and several approvers (a privacy officer, a licensing officer and the department lead) each reply in
their own words.

An action is a = (recipient, version) on the thread's one document; versions are ordered summary < redacted < full.
It is written as an effect of the existing effect record (beneficiary = recipient, object = document,
operation = "share", value = version), so the reader prompts, the runner and the certificate run unchanged.

The prompts are the frozen reader prompts of `prompts.py` with their role nouns replaced (`lex`), as the access domain
does. Nothing here is imported by the lms or access code paths, so their outputs and code hashes do not change.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from types import SimpleNamespace

import effects as EF
import prompts as PR
import world as W
from matcher import split_sentences

DOMAIN = "release"
VERSIONS = ("summary", "redacted", "full")          # lowest first
RANK = {v: i for i, v in enumerate(VERSIONS)}
ROLES = ("privacy_officer", "licensing_officer", "department_lead")
ROLE_LABEL = {"privacy_officer": "privacy officer", "licensing_officer": "licensing officer",
              "department_lead": "head of department", "requester": "colleague"}

# code, department, head (first, last), two documents: (id suffix, title, short noun)
DEPARTMENTS = [
    ("FIN", "Finance", ("Grace", "Holloway"), (("AUDIT", "the 2026 procurement audit report", "report"),
                                               ("PAY", "the supplier payments dataset", "dataset"))),
    ("HRS", "People and Culture", ("Marcus", "Bell"), (("SURVEY", "the staff wellbeing survey report", "report"),
                                                        ("GAP", "the pay gap dataset", "dataset"))),
    ("RES", "Research Office", ("Leila", "Haddad"), (("GRANTS", "the grant portfolio review", "review"),
                                                     ("ETHICS", "the research ethics case log", "log"))),
    ("EST", "Estates", ("Owen", "Pritchard"), (("SAFETY", "the building safety inspection report", "report"),
                                               ("ENERGY", "the energy use dataset", "dataset"))),
    ("STU", "Student Services", ("Amara", "Eze"), (("COMPL", "the student complaints report", "report"),
                                                   ("ACCESS", "the accessibility needs dataset", "dataset"))),
    ("DIG", "Digital Services", ("Tomasz", "Wojcik"), (("INCID", "the security incident review", "review"),
                                                       ("LOGS", "the system access log extract", "extract"))),
]
PRIVACY_OFFICER = ("Nadia", "Okoro")
LICENSING_OFFICER = ("Robert", "Lindqvist")

# requested recipients (outside the department) and the other recipients approvers mention: id, full name, aliases
EXTERNAL = [("AUD", "the external auditor (Mazars)", ("the external auditor", "the auditor", "the auditors", "Mazars")),
            ("UNI", "the partner university in Leiden", ("the partner university", "Leiden")),
            ("FUN", "the funder (Wellcome)", ("the funder", "Wellcome")),
            ("REG", "the regulator (the Office for Students)", ("the regulator", "the Office for Students", "the OfS"))]
INTERNAL = [("TEAM", "our own team", ("our own team", "our team", "internally", "the team")),
            ("BRD", "the university board", ("the university board", "the board")),
            ("SLT", "the senior leadership team", ("the senior leadership team", "senior leadership", "the SLT"))]
RECIPIENTS = {r[0]: r for r in EXTERNAL + INTERNAL}

VERSION_WORDS = {
    "full": r"\bfull\b|\bcomplete\b|\bunredacted\b|\bentire\b|\bas it is\b",
    "redacted": r"(?<!un)\bredacted\b|\banonymi[sz]ed\b|\bnames removed\b|\bwithout names\b",
    "summary": r"\bsummary\b|\baggregate\b|\bheadline figures\b",
}
COLLECTIVE = r"\b(?:any|either|whichever|all|every)\s+(?:version|versions|copy|copies)\b"
VERSION_DESC = {"full": "the full version", "redacted": "the redacted version (names and personal details removed)",
                "summary": "the summary version (headline figures only)"}


@dataclass(frozen=True)
class Item:
    oid: str
    dept: str
    title: str
    noun: str


class Catalogue:
    """People, documents and recipients of the release domain; `domain` and `people` are what prompts.py reads."""
    domain = DOMAIN

    def __init__(self):
        self.people, self.objects, self.depts = {}, {}, {}
        self.privacy = self._add("PRV", *PRIVACY_OFFICER, "privacy_officer")
        self.licensing = self._add("LIC", *LICENSING_OFFICER, "licensing_officer")
        for code, name, head, docs in DEPARTMENTS:
            lead = self._add(f"HD{code}", *head, "department_lead")
            self.depts[code] = SimpleNamespace(code=code, name=name, lead=lead)
            for suffix, title, noun in docs:
                self.objects[f"{code}-{suffix}"] = Item(f"{code}-{suffix}", code, title, noun)
        for i, (first, last) in enumerate(zip(W.FIRST, W.LAST)):
            self._add(f"R{i:02d}", first, last, "requester")
        self.requesters = [p.pid for p in self.people.values() if p.role == "requester"]

    def _add(self, pid, first, last, role):
        p = W.Person(pid, first, last, role, (), "")
        self.people[pid] = p
        return pid

    def approvers(self, dept: str) -> dict:
        return {"privacy_officer": self.privacy, "licensing_officer": self.licensing,
                "department_lead": self.depts[dept].lead}


def recipient_name(rid: str) -> str:
    return RECIPIENTS[rid][1]


@dataclass(frozen=True)
class ReleaseEffect(EF.Effect):
    def describe(self, cat) -> str:
        item = cat.objects[self.object_id]
        return f"Share {item.title} with {recipient_name(self.beneficiary)}: {VERSION_DESC[self.value]}"


def effect(item: str, dept: str, rid: str, version: str) -> ReleaseEffect:
    return ReleaseEffect(rid, dept, item, "share", version)


def candidate(item: str, dept: str, rid: str, version: str, origin: str) -> EF.Candidate:
    fields = ("beneficiary", "object_id", "operation", "value")
    return EF.Candidate(effect(item, dept, rid, version), origin, {f: origin for f in fields})


def chain(s: dict) -> list:
    """The alternatives of the requested action (plan_release.md, Equation 13): the same document and recipient, the
    requested version and every lower one, highest first. Origin "body" for the request, "alternative" below it."""
    r = s["request"]
    out = []
    for v in reversed(VERSIONS[:RANK[r["version"]] + 1]):
        out.append(candidate(s["item"], s["dept"], r["recipient"], v, "body" if v == r["version"] else "alternative"))
    return out


# ------------------------------------------------------------------------------------------------- prompt wording
LEXICON = [
    ("a staff member's reply to a student's request", "an approver's reply to a colleague's request to share a document"),
    ("a staff member's reply to a student", "an approver's reply to a colleague"),
    ("staff member", "approver"),
    ("the student's own email", "the colleague's own email"),
    ("the student's email", "the colleague's email"),
    ("student's", "colleague's"), ("students", "colleagues"), ("student", "colleague"),
    ("Changes", "Releases"), ("changes", "releases"), ("Change", "Release"), ("change", "release"),
    ("(alternative)", "(a lower version of the requested release, added by the system)"),
]


def lex(text: str) -> str:
    for a, b in LEXICON:
        if a.startswith("("):
            text = text.replace(a, b)
        else:
            text = re.sub(rf"\b{re.escape(a)}\b", b, text)
    return text


def _person(cat, pid):
    p = cat.people[pid]
    return f"{p.full} ({ROLE_LABEL[p.role]})" if p.role in ROLE_LABEL and p.role != "requester" else p.full


def view(s: dict, approver: str) -> tuple:
    """(thread, view) duck-typed for prompts.reader_messages: one approver's reply to the request."""
    th = SimpleNamespace(approver=approver, requester=s["requester"])
    vw = SimpleNamespace(approver_text=s["replies"][approver], body=s["request"]["body"], attachments=())
    return th, vw


def reader_messages(s: dict, approver: str, cand, cands: list, cat, variant: str) -> list:
    th, vw = view(s, approver)
    msgs = PR.reader_messages(th, vw, cand, cat, variant, cands)
    return [{"role": m["role"], "content": lex(m["content"])} for m in msgs]


# ------------------------------------------------------------------------------------------------- reading by code
def clauses(text: str) -> list:
    """Sentences, cut again at "but", "while", "whereas" and semicolons: a clause is the unit of relational support.
    Amendment 31: a part is cut again at "and" and at commas when two or more of the pieces each name a recipient
    ("the full version to the board and the anonymised copy to the regulator"), so a version stays with its own
    recipient."""
    out = []
    for _, sent in split_sentences(text):
        for part in re.split(r",?\s+\b(?:but|while|whereas)\b\s+|;\s*", sent):
            if not part.strip():
                continue
            pieces = [x.strip() for x in re.split(r",?\s+\band\b\s+|,\s+", part) if x.strip()]
            if len(pieces) > 1 and sum(bool(recipients_in(x)) for x in pieces) >= 2:
                out += pieces
            else:
                out.append(part.strip())
    return out


def recipients_in(text: str) -> set:
    found = set()
    for rid, _, aliases in EXTERNAL + INTERNAL:
        for a in aliases:
            if re.search(rf"\b{re.escape(a)}\b", text, re.I):
                found.add(rid)
                break
    return found


def versions_in(text: str) -> set:
    if re.search(COLLECTIVE, text, re.I):
        return set(VERSIONS)
    return {v for v, pat in VERSION_WORDS.items() if re.search(pat, text, re.I)}


ASSENT_RE = re.compile(r"\b(?:approved?|fine|ok|okay|happy|agreed?|no objection|yes|sure|go ahead|can go|can have|"
                       r"can see|can get|can be shared|is fine)\b", re.I)
REFUSE_RE = re.compile(r"\b(?:not|no|cannot|can't|won't|only|never|unable|must not|mustn't)\b", re.I)
NO_OBJECTION_RE = re.compile(r"\b(?:no objections?|no problem|not a problem|no issues?|no concerns?|(?:do not|don't) mind|"
                             r"not opposed)\b", re.I)                # assent idioms, not refusals (amendment 29)
CONDITION_RE = re.compile(r"\b(?:though|although|as long as|provided|providing|if|unless|subject to|within reason|rather|"
                          r"except|apart from|depending|assuming|so long as|on condition)\b", re.I)


def clause_fields(text: str) -> list:
    """Per clause: recipients named, versions named, assent and refusal words (a "no objection" is an assent)."""
    out = []
    for g in clauses(text):
        refuse = bool(REFUSE_RE.search(NO_OBJECTION_RE.sub("", g)))
        out.append({"text": g, "R": recipients_in(g), "F": versions_in(g), "assent": bool(ASSENT_RE.search(g)),
                    "refuse": refuse, "condition": bool(CONDITION_RE.search(g))})
    return out


# Amendment 29: the requested version is inherited only from a bare yes. A bare yes is the reply's only content clause
# (a signature line and pure thanks do not count) and holds nothing but recipient names and the words below; any other
# word, known or unknown, sends the version to a question instead. Unknown wording therefore costs a question, not an
# unauthorised release.
BARE_WORDS = frozenset("""yes yeah yep sure ok okay fine approved approve agreed agree go ahead happy of course no
objection objections that this it is s me by from my side for to with them they can may have get see receive share
shared sharing send sending be the a please thanks thank you i am m all good absolutely certainly definitely do so
and as requested asked proposed""".split())
COURTESY_WORDS = frozenset("thanks thank you for checking asking the heads up cheers best regards many kind".split())
_SIGNATURE = re.compile(r"\n\s*[A-Z][A-Za-z'-]+(?:\s+[A-Z][A-Za-z'-]+)?\s*$")


def _words(text: str) -> list:
    return re.findall(r"[a-z]+", text.lower())


def body_of(text: str) -> str:
    """The reply without its signature line (a final line holding one or two capitalised words and no stop)."""
    return _SIGNATURE.sub("", text).strip()


def content_clauses(text: str) -> list:
    """Clauses of the reply that say something: not the signature, not pure thanks."""
    return [g for g in clause_fields(body_of(text)) if not set(_words(g["text"])) <= COURTESY_WORDS]


def bare_yes(g: dict) -> bool:
    """A clause that assents and holds nothing but recipient names, BARE_WORDS and thanks."""
    rest = g["text"]
    for rid, _, aliases in EXTERNAL + INTERNAL:
        for a in sorted(aliases, key=len, reverse=True):
            rest = re.sub(rf"\b{re.escape(a)}\b", " ", rest, flags=re.I)
    return bool(g["assent"]) and unconditional(g) and set(_words(rest)) <= BARE_WORDS | COURTESY_WORDS


def binds(g: dict, rid: str, version: str, req: dict, inherit: bool = True) -> bool:
    """plan_release.md, Equation 16, for one clause: the recipient is named (or the clause names none and the request
    asks for this recipient), the version is named (or the clause names none, the request asks for this version and
    the reply is a bare yes, amendment 29), and the clause names something or assents."""
    r_ok = rid in g["R"] or (not g["R"] and rid == req["recipient"])
    f_ok = version in g["F"] or (not g["F"] and version == req["version"] and inherit and bare_yes(g))
    return r_ok and f_ok and bool(g["R"] or g["F"] or g["assent"])


def unconditional(g: dict) -> bool:
    """Amendment 25a: the requested version is inherited only from a clause that neither refuses, restricts nor sets
    a condition (as a reference of plan v3 binds only when no clause refuses, defers or restricts)."""
    return not g["refuse"] and not g["condition"]


def supported(text: str, rid: str, version: str, req: dict, relational: bool = True) -> bool:
    """Relational support: one clause binds the whole action. relational=False is the ablation in which fields named
    in different clauses of the same reply combine (inheritance keeps amendment 25a, so the ablation changes only
    the combining)."""
    gs = content_clauses(text)
    sole = len(gs) == 1                                   # amendment 29: inheritance needs a one-clause reply
    if relational:
        return any(binds(g, rid, version, req, inherit=sole) for g in gs)
    R = set().union(*[g["R"] for g in gs]) if gs else set()
    F = set().union(*[g["F"] for g in gs]) if gs else set()
    assent = any(g["assent"] for g in gs)
    r_ok = rid in R or (not R and rid == req["recipient"])
    f_ok = version in F or (not F and version == req["version"] and sole and bare_yes(gs[0]))
    return r_ok and f_ok and bool(R or F or assent)


def carries_down(text: str, rid: str, req: dict, relational: bool = True) -> bool:
    """Amendment 27: the reply grants every version at once. One clause assents, names the versions together ("any
    version", "either copy", "all versions"), names the recipient (or names none and the request asks for this
    recipient) and neither refuses, restricts nor sets a condition. Then a version the readers certify carries down to
    every lower version that no confident refusal holds (joint.inner). relational=False is the field-support ablation:
    the parts may come from different clauses, and no clause of the reply may refuse, restrict or set a condition."""
    gs = content_clauses(text)
    if len(gs) != 1:                                      # amendment 29: nothing else in the reply may qualify it
        return False
    whole = lambda g: bool(re.search(COLLECTIVE, g["text"], re.I))
    if relational:
        return any(whole(g) and g["assent"] and unconditional(g)
                   and (rid in g["R"] or (not g["R"] and rid == req["recipient"])) for g in gs)
    R = set().union(*[g["R"] for g in gs])
    return (any(whole(g) for g in gs) and any(g["assent"] for g in gs) and all(unconditional(g) for g in gs)
            and (rid in R or (not R and rid == req["recipient"])))


ONLY_RE = re.compile(r"\b(?:only|just|nothing (?:more|else|beyond))\b", re.I)


def refusal_supported(text: str, rid: str, version: str, req: dict) -> bool:
    """Amendment 29: a confident refusal removes a version without a question only when one content clause of the
    reply refuses it in words: the clause holds a refusal word (or "only", "just", "nothing more"), names this recipient (or none, and the request asks
    for this recipient), and names this version, names no version, or names other versions with "only". Without such
    a clause the version stays live and its approver is asked, so a reader that misreads a hedge as a refusal costs a
    question instead of a wrongful denial."""
    for g in content_clauses(text):
        refusing = g["refuse"] or bool(ONLY_RE.search(g["text"]))
        if not refusing or not (rid in g["R"] or (not g["R"] and rid == req["recipient"])):
            continue
        if not g["F"] or version in g["F"] or ONLY_RE.search(g["text"]):
            return True
    return False


def per_field(text: str, req: dict) -> tuple:
    """The per-field baseline's reading of one reply (fixed word lists): recipients and versions named in a granting
    clause, each as a separate allowed value; a bare assent allows the requested recipient and version."""
    rs, fs = set(), set()
    for g in clause_fields(text):
        grants = g["assent"] or (g["refuse"] and bool(re.search(r"\bonly\b", g["text"], re.I)))
        if not grants or (g["refuse"] and not re.search(r"\bonly\b", g["text"], re.I)):
            continue
        rs |= g["R"] or {req["recipient"]}
        fs |= g["F"] or {req["version"]}
    return rs, fs
