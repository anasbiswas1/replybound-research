"""Deterministic catalogue matcher (plan v2, Section 5): finds objects, students, groups, dates, durations, quiz time
multipliers and operation cues in a piece of text, resolved against the catalogue of the thread's module.

Rules:
- Object references are matched longest first and masked, so "Coursework 1 model solutions" is the solution sheet
  and not also Coursework 1. Numbered forms (CW1, Coursework 1, coursework one, the first coursework, Lab 2,
  lab report 2, Quiz 1, quiz one, the group project) resolve to one object.
- A generic reference ("the coursework", "the quiz", "the lab", "the groups") resolves to the one requested object of
  that kind when the request names exactly one; otherwise it stays ambiguous (all objects of the kind).
- Students resolve by full name; a first name resolves only to a person already named in full in the thread.
  "you"/"your" in approver text and "I"/"me"/"my" in requester text mean the requester.
- Dates are day-month forms in config.YEAR; durations are "a week", "one more week", "7 extra days" and similar,
  resolved against the object's original due date by the caller.
The meaning checker of notebook 01 (meaning.py) is a separate implementation and does not import this module.
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass

import config
import world as W

WORDS = {1: "one", 2: "two", 3: "three"}
ORD = {1: "first", 2: "second", 3: "third"}
NUM = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
       "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fourteen": 14}
MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10,
          "nov": 11, "dec": 12}
_MON = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_DAYNAME = r"(?:(?:mon|tues|wednes|thurs|fri|satur|sun)day\s+)?"
DATE_DM = re.compile(rf"\b{_DAYNAME}(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{_MON}\b", re.I)
DATE_MD = re.compile(rf"\b{_DAYNAME}{_MON}\s+(\d{{1,2}})(?:st|nd|rd|th)?\b", re.I)
_NUMW = r"(an?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fourteen|\d{1,2})"
DURATION = re.compile(rf"\b{_NUMW}[\s-]+(?:(?:extra|more|additional)\s+)?(day|week)s?\b", re.I)
MULT = [(re.compile(r"\b(\d{1,2})\s*%\s*(?:extra|more|additional)\s+time\b", re.I), None),
        (re.compile(r"\bextra\s+time\s+of\s+(\d{1,2})\s*%", re.I), None),
        (re.compile(r"\btime\s+and\s+a\s+half\b", re.I), "1.50")]

OP_CUES = {
    "extend_due": re.compile(r"\b(?:extend\w*|extension\w*|deadline\w*|more time|until|due|push(?:ed)? back|"
                             r"put back|moved? back|later date|new date|move the (?:date|deadline)|"
                             r"(?:quiz|date) moved|moved to)\b", re.I),
    "quiz_extra_time": re.compile(r"\b(?:extra time|time and a half|\d{1,2}\s*%)", re.I),
    "release_resource": re.compile(r"\b(?:share|send|release|access|copy|see|have|get)\b", re.I),
    "add_to_group": re.compile(r"\b(?:join|into|move me|add me|switch|moved? (?:you|me)|you're in|in .{1,30}'s group)\b",
                               re.I),
}
SELF_REQUESTER = re.compile(r"\b(?:i|me|my|myself)\b", re.I)
SELF_APPROVER = re.compile(r"\b(?:you|your|yourself)\b", re.I)


@dataclass(frozen=True)
class Mention:
    start: int
    end: int
    text: str
    ids: tuple            # resolved IDs; one ID = unique


def _object_patterns(cat: W.Catalogue, module: str) -> list:
    pats = []
    for o in cat.module_objects(module):
        n = o.num
        if o.kind == "solutions":
            cw = r"(?:cw\s?1|coursework\s+(?:1|one))"
            p = (rf"\b(?:{cw}\s+(?:model\s+)?(?:solutions?|answers)|(?:model\s+)?(?:solutions?|answers)\s+(?:for|to)\s+{cw}|"
                 rf"{cw}\s+solution\s+sheet|solution\s+sheet\s+for\s+{cw})\b")
            pats.append((0, re.compile(p, re.I), o.oid))
        elif o.kind == "coursework":
            p = rf"\b(?:cw\s?{n}|coursework\s+{n}|coursework\s+{WORDS[n]}|{ORD[n]}\s+coursework)\b"
            pats.append((1, re.compile(p, re.I), o.oid))
        elif o.kind == "lab":
            p = rf"\b(?:lab\s?{n}|lab\s+report\s+{n}|lab\s+{WORDS[n]}|{ORD[n]}\s+lab(?:\s+report)?)\b"
            pats.append((1, re.compile(p, re.I), o.oid))
        elif o.kind == "quiz":
            p = rf"\b(?:quiz\s?{n}|quiz\s+{WORDS[n]}|{ORD[n]}\s+quiz)\b"
            pats.append((1, re.compile(p, re.I), o.oid))
        elif o.kind == "group_project":
            pats.append((1, re.compile(r"\b(?:group\s+project|gp)\b", re.I), o.oid))
    return pats


GENERIC = [("coursework", re.compile(r"\b(?:the|your|my)\s+coursework\b(?!\s+(?:1|2|one|two))", re.I)),
           ("quiz", re.compile(r"\b(?:the|your|my)\s+quiz\b(?!\s*(?:1|2|one|two))", re.I)),
           ("lab", re.compile(r"\b(?:the|your|my)\s+lab(?:\s+report)?\b(?!\s*(?:1|2|one|two))", re.I)),
           ("group_project", re.compile(r"\b(?:the\s+)?groups\b|\bgroup allocations?\b", re.I))]


GROUP_NAMED = r"['’]s\s+group\b"
GROUP_NUMBER = re.compile(r"\bgroup\s+(CS\d{3}-G\d+|G?\d+)\b")


def _group_id(tag: str, module: str) -> str:
    return tag if tag.startswith("CS") else f"{module}-G{tag.lstrip('G')}"


class Matcher:
    def __init__(self, cat: W.Catalogue, module: str, requester: str, thread_text: str = ""):
        self.cat, self.module, self.requester = cat, module, requester
        self.access = getattr(cat, "domain", "lms") == "access"
        if self.access:
            import access as AC
            self.patterns, self.generic, self.op_cues = AC.object_patterns(cat, module), AC.GENERIC, AC.OP_CUES
            self.group_named, self.group_number, self.group_id = AC.GROUP_NAMED, AC.GROUP_NUMBER, AC.group_id
        else:
            self.patterns, self.generic, self.op_cues = _object_patterns(cat, module), GENERIC, OP_CUES
            self.group_named, self.group_number, self.group_id = GROUP_NAMED, GROUP_NUMBER, _group_id
        self.students = cat.students_in(module)
        full = [p for p in self.students if re.search(rf"\b{re.escape(p.full)}\b", thread_text, re.I)]
        self.named = {p.pid for p in full} | {requester}

    # ---------------------------------------------------------------- objects
    def objects(self, text: str, requested: tuple = ()) -> list:
        mask = [False] * len(text)
        found = []
        for _, pat, oid in sorted(self.patterns, key=lambda t: t[0]):
            for m in pat.finditer(text):
                if any(mask[m.start():m.end()]):
                    continue
                for i in range(m.start(), m.end()):
                    mask[i] = True
                found.append(Mention(m.start(), m.end(), m.group(0), (oid,)))
        for kind, pat in self.generic:
            for m in pat.finditer(text):
                if any(mask[m.start():m.end()]):
                    continue
                req = [o for o in requested if self.cat.objects[o].kind == kind]
                ids = tuple(req) if len(req) == 1 else tuple(o.oid for o in self.cat.module_objects(self.module)
                                                              if o.kind == kind)
                for i in range(m.start(), m.end()):
                    mask[i] = True
                found.append(Mention(m.start(), m.end(), m.group(0), ids))
        for g in self.groups(text):       # "Sam Lee's group" names the group project as well
            gp = self.cat.project_of(self.module)
            if not any(gp in f.ids for f in found):
                found.append(Mention(g.start, g.end, g.text, (gp,)))
        return sorted(found, key=lambda x: x.start)

    # ---------------------------------------------------------------- people and groups
    def people(self, text: str, speaker: str) -> list:
        out = []
        for p in self.students:
            for m in re.finditer(rf"\b{re.escape(p.full)}\b", text, re.I):
                out.append(Mention(m.start(), m.end(), m.group(0), (p.pid,)))
        taken = [(x.start, x.end) for x in out]
        for p in self.students:
            if p.pid not in self.named or p.pid == self.requester:
                continue
            same_first = [q for q in self.students if q.first == p.first and q.pid in self.named]
            if len(same_first) != 1:
                continue
            for m in re.finditer(rf"\b{re.escape(p.first)}\b", text):
                if any(s <= m.start() < e for s, e in taken):
                    continue
                out.append(Mention(m.start(), m.end(), m.group(0), (p.pid,)))
        self_pat = SELF_APPROVER if speaker == "approver" else SELF_REQUESTER
        for m in self_pat.finditer(text):
            out.append(Mention(m.start(), m.end(), m.group(0), (self.requester,)))
        return sorted(out, key=lambda x: x.start)

    def groups(self, text: str) -> list:
        out = []
        for p in self.students:
            if p.pid not in self.named:
                continue
            gid = self.cat.group_of(p.pid, self.module)
            if gid is None:
                continue
            forms = [re.escape(p.full)]
            same_first = [q for q in self.students if q.first == p.first and q.pid in self.named]
            if len(same_first) == 1:
                forms.append(re.escape(p.first))
            for m in re.finditer(rf"\b(?:{'|'.join(forms)}){self.group_named}", text, re.I):
                out.append(Mention(m.start(), m.end(), m.group(0), (gid,)))
        for m in self.group_number.finditer(text):
            gid = self.group_id(m.group(1), self.module)
            if gid in self.cat.groups:
                out.append(Mention(m.start(), m.end(), m.group(0), (gid,)))
        return sorted(out, key=lambda x: x.start)

    # ---------------------------------------------------------------- values
    @staticmethod
    def dates(text: str) -> list:
        """Every written date of the configured year. A written date that does not exist ("31 February") is not a
        date and is skipped (design log amendment 22)."""
        def day(month: str, d: str):
            try:
                return dt.date(config.YEAR, MONTHS[month[:3].lower()], int(d)).isoformat()
            except ValueError:
                return None
        out = []
        for m in DATE_DM.finditer(text):
            v = day(m.group(2), m.group(1))
            if v is not None:
                out.append(Mention(m.start(), m.end(), m.group(0), (v,)))
        for m in DATE_MD.finditer(text):
            if any(o.start <= m.start() < o.end for o in out):
                continue
            v = day(m.group(1), m.group(2))
            if v is not None:
                out.append(Mention(m.start(), m.end(), m.group(0), (v,)))
        return sorted(out, key=lambda x: x.start)

    @staticmethod
    def durations(text: str) -> list:
        out = []
        for m in DURATION.finditer(text):
            n = m.group(1).lower()
            k = int(n) if n.isdigit() else NUM[n]
            days = k * 7 if m.group(2).lower() == "week" else k
            out.append(Mention(m.start(), m.end(), m.group(0), (str(days),)))
        return out

    @staticmethod
    def multipliers(text: str) -> list:
        out = []
        for pat, fixed in MULT:
            for m in pat.finditer(text):
                v = fixed or f"{1 + int(m.group(1)) / 100:.2f}"
                out.append(Mention(m.start(), m.end(), m.group(0), (v,)))
        return sorted(out, key=lambda x: x.start)

    def cues(self, text: str) -> set:
        return {op for op, pat in self.op_cues.items() if pat.search(text)}


def split_sentences(text: str) -> list:
    """Sentences and list items with their offsets; a semicolon ends a sentence."""
    out, start = [], 0
    for m in re.finditer(r"[.?!;]+(?=\s|$)|\n+", text):
        seg = text[start:m.end()]
        if seg.strip():
            out.append((start, seg))
        start = m.end()
    if text[start:].strip():
        out.append((start, text[start:]))
    return out
