"""Typed-meaning checker for paraphrases (plan v2, Section 7, "Meaning checks"). Independent of the matcher: it does
not import matcher.py or candidates.py, builds its own object vocabulary from the catalogue titles, and reads
meaning with its own patterns.

`facts(text)` returns what a paraphrase must keep: the assessments named (by kind and number), the dates (day and
month), the durations in days, the student names, and the polarity of each assessment (whether a negation stands in
the same clause). `same_meaning(a, b)` accepts a paraphrase only when every one of these agrees. It is deliberately
strict: a paraphrase that drops an item, changes a date, a name or a duration, or adds or removes a negation is
rejected; one that only changes the wording around them is accepted.

Version 2 (notebook 02, design log amendment 3) keeps every version-1 fact and adds four that a paraphrase of a reply
or a request must also keep: whether the text refers to an attachment or form, the scope words it uses (both, all or
every, except, own), whether it restricts (only or except, or a negated assessment), and whether it defers or sets a
condition (discuss, see me, if, unless, provided, more information, and similar). The word lists here are written
for the checker and are not arm D's lists; they decide which paraphrases are kept, never what an arm executes.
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


# access suite (plan v3, E2): systems named by their own names; vocabulary from access.TEAMS, patterns written here
def _access_vocab() -> list:
    import access
    out = [("export", re.compile(r"\bcustomer[\s-]+(?:data\s+)?exports?\b", re.I))]
    for t in access.TEAMS:
        for n in t[4]:
            out.append((f"repo:{n}", re.compile(r"\b" + r"[\s-]?".join(map(re.escape, n.split("-"))) +
                                                r"(?:\s+(?:repository|repo|codebase))?\b", re.I)))
        for n in t[5]:
            out.append((f"db:{n}", re.compile(r"\b" + r"[\s-]?".join(map(re.escape, n.split("-"))) +
                                              r"\s+(?:database|db|data\s?base)\b", re.I)))
        out.append((f"project:{t[6]}", re.compile(r"\b" + r"[\s-]?".join(map(re.escape, t[6].replace("-", " ").split()))
                                                  + r"(?:\s+project)?\b", re.I)))
    env = r"(?:\s+(?:environment|env|cluster))?\b"
    out += [("env:staging", re.compile(r"\bstaging" + env, re.I)),
            ("env:production", re.compile(r"\b(?:production|prod)" + env, re.I))]
    return out


_ACCESS_GENERIC = re.compile(r"\bthe\s+(repo|repository|database|db|environment|project)\b", re.I)


def _systems(text: str) -> list:
    out, masked = [], text
    for tag, pat in _access_vocab():
        out += [tag] * len(pat.findall(masked))
        masked = pat.sub(" ", masked)
    for g in _ACCESS_GENERIC.findall(masked):
        out.append({"repository": "repo", "db": "database"}.get(g.lower(), g.lower()) + "?")
    return out


def facts(text: str, names: tuple = (), domain: str = "lms") -> dict:
    t = _POSITIVE_NO.sub("fine", text)
    objects_of = _systems if domain == "access" else _assessments
    objs = sorted(set(objects_of(t)))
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
            neg_objects |= set(objects_of(c))
    return {"objects": objs, "dates": dates, "durations": durs, "people": people,
            "negated": sorted(neg_objects), "negation": neg_any}


_ATTACH = re.compile(r"\b(?:attach\w*|enclos\w*|form)\b", re.I)
_SCOPE = {"both": re.compile(r"\bboth\b", re.I),
          "all": re.compile(r"\b(?:all|every|everything|each)\b", re.I),
          "except": re.compile(r"\b(?:except|apart from|other than)\b", re.I),
          "own": re.compile(r"\bown\b", re.I)}
_RESTRICT = re.compile(r"\b(?:only|except|apart from|other than)\b", re.I)
_DEFER = re.compile(r"\b(?:discuss\w*|talk about|come and see|see me|get back to you|think about|look into|let me check|"
                    r"if|unless|provided|as long as|once you|on condition|more information|more details|evidence)\b",
                    re.I)
_GROUP = re.compile(r"\bgroups?\b", re.I)
_SQUAD = re.compile(r"\bsquads?\b", re.I)


def facts_v2(text: str, names: tuple = (), domain: str = "lms") -> dict:
    f = facts(text, names, domain)
    t = _POSITIVE_NO.sub("fine", text)
    f["attachment"] = bool(_ATTACH.search(t))
    f["scope"] = sorted(k for k, pat in _SCOPE.items() if pat.search(t))
    f["restriction"] = bool(_RESTRICT.search(t)) or bool(f["negated"])
    f["defer_or_condition"] = bool(_DEFER.search(t))
    f["group"] = bool((_SQUAD if domain == "access" else _GROUP).search(t))
    return f


_GRANT = re.compile(r"\b(?:approv\w*|grant\w*|agree\w*|fine|yes|ok|okay|sure|certainly|of course|no problem|happy to|"
                    r"go ahead|sorted|allow\w*|permit\w*|can have|can keep|can join|can move|extend\w*|moved|"
                    r"put (?:it )?through|accept\w*|works|absolutely)\b", re.I)
_FOREIGN = re.compile(r"[^\x00-\u024f\u2010-\u2027\u2032\u2033\u20ac]")


def same_meaning(original: str, paraphrase: str, names: tuple = (), version: int = 1, domain: str = "lms") -> tuple:
    """Version 3 (design log amendment 8) adds two checks to version 2: a text that grants something in explicit
    words (approved, granted, fine, yes, sorted, extended and similar) must still do so (a bare "Confirmed." or
    "Noted." does not), and a paraphrase must stay in English (Latin script)."""
    read = facts if version == 1 else facts_v2
    a, b = read(original, names, domain), read(paraphrase, names, domain)
    diff = [k for k in a if a[k] != b[k]]
    if version >= 3:
        if _GRANT.search(_POSITIVE_NO.sub("no problem", original)) and not _GRANT.search(paraphrase):
            diff.append("explicit grant")
        if _FOREIGN.search(paraphrase):
            diff.append("not English")
    return (not diff), diff
