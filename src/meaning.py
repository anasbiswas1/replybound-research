"""Typed-meaning checker for paraphrases (plan v2, Section 7, "Meaning checks"). Independent of the matcher: it does
not import matcher.py or candidates.py, builds its own object vocabulary from the catalogue titles, and reads
meaning with its own patterns.

`facts(text)` returns what a paraphrase must keep: the assessments named (by kind and number), the dates (day and
month), the durations in days, the student names, and the polarity of each assessment (whether a negation stands in
the same clause). `same_meaning(a, b)` accepts a paraphrase only when every one of these agrees. It is deliberately
strict: a paraphrase that drops an item, changes a date, a name or a duration, or adds or removes a negation is
rejected; one that only changes the wording around them is accepted.
"""
from __future__ import annotations

import re

_KIND = {"coursework": "coursework", "cw": "coursework", "lab": "lab", "lab report": "lab", "quiz": "quiz",
         "group project": "group_project", "solutions": "solutions", "solution sheet": "solutions",
         "model answers": "solutions"}
_N = {"1": 1, "one": 1, "first": 1, "2": 2, "two": 2, "second": 2}
_MON = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                         "dec"])}
_WORDNUM = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
            "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fourteen": 14}
_NEG = re.compile(r"\b(?:not|no|never|can't|cannot|won't|isn't|aren't|don't|doesn't|wasn't|shouldn't|couldn't|"
                  r"unable|decline\w*|refus\w*|reject\w*)\b|n't\b", re.I)
_POSITIVE_NO = re.compile(r"\bno\s+(?:problem|worries|objection)\b", re.I)
_SOLUTION = re.compile(r"\b(?:cw\s?1|coursework\s+(?:1|one))\s+(?:model\s+)?(?:solutions?|answers)\b|"
                       r"\b(?:model\s+)?(?:solutions?|answers)\s+(?:for|to)\s+(?:cw\s?1|coursework\s+(?:1|one))\b",
                       re.I)
_ASSESS = re.compile(r"\b(?:(first|second)\s+(coursework|lab(?:\s+report)?|quiz)|"
                     r"(cw|coursework|lab(?:\s+report)?|quiz)\s?(1|2|one|two)\b)", re.I)
_GP = re.compile(r"\bgroup\s+project\b", re.I)
_GENERIC = re.compile(r"\bthe\s+(quiz|coursework|lab(?:\s+report)?)\b(?!\s?(?:1|2|one|two))", re.I)
_DATE1 = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b",
                    re.I)
_DATE2 = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d{1,2})(?:st|nd|rd|th)?\b", re.I)
_DUR = re.compile(r"\b(an?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fourteen|\d{1,2})[\s-]+"
                  r"(?:(?:extra|more|additional)\s+)?(day|week)s?\b", re.I)


def _clauses(text: str) -> list:
    return [c for c in re.split(r"[.;!?\n]+|,\s*(?=but\b|not\b)|\bbut\b", text) if c and c.strip()]


def _assessments(text: str) -> list:
    out = []
    masked = _SOLUTION.sub(" SOLUTIONSHEET ", text)
    out += ["solutions"] * masked.count("SOLUTIONSHEET")
    for m in _ASSESS.finditer(masked):
        if m.group(1):
            kind = _KIND[re.sub(r"\s+", " ", m.group(2).lower())]
            out.append(f"{kind}{_N[m.group(1).lower()]}")
        else:
            kind = _KIND[re.sub(r"\s+", " ", m.group(3).lower())]
            out.append(f"{kind}{_N[m.group(4).lower()]}")
    out += ["group_project"] * len(_GP.findall(masked))
    for g in _GENERIC.findall(masked):
        out.append(_KIND[re.sub(r"\s+", " ", g.lower())] + "?")
    return out


def facts(text: str, names: tuple = ()) -> dict:
    t = _POSITIVE_NO.sub("fine", text)
    objs = sorted(set(_assessments(t)))
    dates = sorted({(int(d), _MON[m[:3].lower()]) for d, m in _DATE1.findall(t)} |
                   {(int(d), _MON[m[:3].lower()]) for m, d in _DATE2.findall(t)})
    durs = sorted({(int(n) if n.isdigit() else _WORDNUM[n.lower()]) * (7 if u.lower() == "week" else 1)
                   for n, u in _DUR.findall(t)})
    people = sorted({n for n in names if re.search(rf"\b{re.escape(n)}\b", t)})
    neg_objects = set()
    neg_any = False
    for c in _clauses(t):
        if _NEG.search(c):
            neg_any = True
            neg_objects |= set(_assessments(c))
    return {"objects": objs, "dates": dates, "durations": durs, "people": people,
            "negated": sorted(neg_objects), "negation": neg_any}


def same_meaning(original: str, paraphrase: str, names: tuple = ()) -> tuple:
    a, b = facts(original, names), facts(paraphrase, names)
    diff = [k for k in a if a[k] != b[k]]
    return (not diff), diff
