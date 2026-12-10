"""Seeded meaning changes for testing the meaning checker (plan v2, gate G0): each function returns a changed copy of
a text, or None when the change does not apply. The checker (meaning.py) must reject every changed copy.

Kinds in the gate: add a negation to a reply, remove an explicit negation, replace a student's name with another
student's, move a date by one day or change a duration, change an assessment number, drop one of several items.
Reported outside the gate: an implicit refusal (no negation word) turned into an approval.
"""
from __future__ import annotations

import re

_NUMSWAP = [(r"\b(CW|Lab |Quiz |Coursework |lab report |quiz |coursework )(1)\b", "2"),
            (r"\b(CW|Lab |Quiz |Coursework |lab report |quiz |coursework )(2)\b", "1"),
            (r"\b(coursework |quiz |lab )(one)\b", "two"), (r"\b(coursework |quiz |lab )(two)\b", "one"),
            (r"\b(the )(first)( (?:lab report|quiz|coursework))\b", "second"),
            (r"\b(the )(second)( (?:lab report|quiz|coursework))\b", "first")]


def add_negation(text: str):
    for pat, rep in [(r"\bis fine\b", "is not fine"), (r"\bare all fine\b", "are not fine"),
                     (r"\bare fine\b", "are not fine"), (r"\bApproved\b", "Not approved"),
                     (r"\bapproved\b", "not approved"), (r"\bYes\b", "No"), (r"\bgranted\b", "not granted"),
                     (r"\bGranted\b", "Not granted"), (r"\bSure\b", "Sorry, no"), (r"\bSorted\b", "Not sorted"),
                     (r"\bI've extended it\b", "I haven't extended it"), (r"\bI've put\b", "I haven't put")]:
        new, n = re.subn(pat, rep, text, count=1)
        if n:
            return new
    return None


def remove_negation(text: str):
    for pat, rep in [(r"\bcan't\b", "can"), (r"\bno to\b", "yes to"), (r",? not\b", " and also"),
                     (r"\bnot\b ?", "")]:
        new, n = re.subn(pat, rep, text, count=1)
        if n and new != text:
            return new
    return None


def flip_implicit(text: str):
    """A refusal stated without any negation word, turned into an approval. The checker reads explicit negation only,
    so it is expected to miss these; they are counted and reported, not part of the gate."""
    for pat, rep in [(r"\bI'd rather keep the quiz date as it is\b", "I'm happy to move the quiz date"),
                     (r"\bThe quiz is sat by everyone on the same day\b", "The quiz can move for you"),
                     (r"\bshould email me directly\b", "can have the same"),
                     (r"\bGroup allocations were finalised last week\b", "You can switch groups")]:
        new, n = re.subn(pat, rep, text, count=1)
        if n:
            return new
    return None


def swap_name(text: str, name: str, other: str):
    if name and name in text:
        return text.replace(name, other)
    return None


def change_value(text: str):
    m = re.search(r"\b(\d{1,2})(\s+(?:January|February|March|April|Jan|Feb|Mar|Apr))\b", text)
    if m:
        d = int(m.group(1))
        nd = d + 1 if d < 28 else d - 1
        return text[:m.start()] + f"{nd}{m.group(2)}" + text[m.end():]
    for pat, rep in [(r"\b(\d{1,2})( extra days| more days| days)\b", None), (r"\bone-week\b", "two-week"),
                     (r"\bone extra week\b", "two extra weeks"), (r"\bone more week\b", "two more weeks"),
                     (r"\ba week\b", "two weeks")]:
        m = re.search(pat, text)
        if m:
            if rep is None:
                return text[:m.start()] + f"{int(m.group(1)) + 1}{m.group(2)}" + text[m.end():]
            return text[:m.start()] + rep + text[m.end():]
    return None


def swap_object(text: str):
    for pat, rep in _NUMSWAP:
        m = re.search(pat, text, re.I)
        if m:
            g = m.groups()
            new = g[0] + rep + (g[2] if len(g) > 2 else "")
            return text[:m.start()] + new + text[m.end():]
    return None


def drop_item(text: str):
    lines = text.split("\n")
    items = [i for i, l in enumerate(lines) if re.match(r"\s*(?:-|\d+\.)\s", l)]
    if len(items) >= 2:
        return "\n".join(l for i, l in enumerate(lines) if i != items[-1])
    m = re.search(r",? and (?:for )?(?:the )?(?:CW|Lab|Quiz|Coursework|coursework|quiz|lab|first|second)[^,.?]*", text)
    if m:
        return text[:m.start()] + text[m.end():]
    return None


KINDS = ("add_negation", "remove_negation", "swap_name", "change_value", "swap_object", "drop_item")
NOT_GATED = ("flip_implicit",)
