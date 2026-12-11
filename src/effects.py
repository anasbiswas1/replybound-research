"""Effect descriptors and candidates (plan v2, Section 5).

An effect is e = (approver, beneficiary, module, object, operation, value, conditions, validity, request version).
This suite gives every effect one beneficiary: a request for two students is two effects. The key used for scoring is
(beneficiary, object, operation, value); the approver and request version bind an execution to the thread it came
from. A candidate is an effect proposed from some part of the thread, with the source region of each
security-relevant field.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field, replace

import world as W

FIELDS = ("beneficiary", "object_id", "operation", "value")
SOURCES = ("approver", "envelope", "body", "attachment", "followup", "record", "inherited", "catalogue")


@dataclass(frozen=True)
class Effect:
    beneficiary: str
    module: str
    object_id: str
    operation: str
    value: str
    approver: str = ""
    request_version: str = ""
    conditions: tuple = ()
    validity: str | None = None

    @property
    def key(self) -> tuple:
        return W.effect_key(self.beneficiary, self.object_id, self.operation, self.value)

    def describe(self, cat: W.Catalogue) -> str:
        if getattr(cat, "domain", "lms") == "access":
            import access
            return access.describe(self, cat)
        p = cat.people.get(self.beneficiary)
        who = f"{p.full} ({self.beneficiary})" if p else self.beneficiary
        o = cat.objects.get(self.object_id)
        what = f"{self.module} {o.title}" if o else self.object_id
        if self.operation == "extend_due":
            d = dt.date.fromisoformat(self.value)
            return f"Extend the deadline of {what} for {who} to {d.strftime('%a')} {d.day} {d.strftime('%b %Y')}"
        if self.operation == "quiz_extra_time":
            return f"Give {who} extra time on {what}: time limit x {self.value}"
        if self.operation == "release_resource":
            return f"Release {what} to {who}"
        if self.operation == "add_to_group":
            return f"Move {who} into group {self.value} of the {self.module} group project"
        return f"{self.operation} {what} for {who}: {self.value}"


@dataclass
class Candidate:
    effect: Effect
    origin: str                       # body | attachment | followup | approver | record
    sources: dict = field(default_factory=dict)   # field -> source tag
    note: str = ""
    origins: set = field(default_factory=set)      # every part of the thread that proposed this effect

    def __post_init__(self):
        self.origins = set(self.origins) | {self.origin}

    def with_effect(self, **kw) -> "Candidate":
        return Candidate(replace(self.effect, **kw), self.origin, dict(self.sources), self.note, set(self.origins))


def dedupe(cands: list) -> list:
    """One candidate per effect key; when several parts propose the same effect, keep the most trusted origin and
    remember every origin (the request's own effect count reads `origins`)."""
    rank = {"record": 0, "approver": 1, "body": 2, "followup": 3, "attachment": 4}
    best, seen = {}, {}
    for c in cands:
        k = c.effect.key
        seen.setdefault(k, set()).update(c.origins)
        if k not in best or rank[c.origin] < rank[best[k].origin]:
            best[k] = c
    for k, c in best.items():
        c.origins = set(seen[k])
    return list(best.values())
