"""The commit gate (plan v2, Algorithm 1 step 5): the only path from a decision to the LMS for every arm except A0.

An execution is accepted only when the approver may authorise the effect (policy.py), the effect is bound to the
current request version, and, for a confirmation, the confirmation token is unused and was issued for exactly this
effect descriptor. Refused attempts are logged as blocked events. Confirmation cards are rendered by code from the
canonical descriptors (effects.Effect.describe), one card per thread with a separate decision per effect.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field

import mail
import policy
import world as W

_tokens = itertools.count(1)


@dataclass
class CardItem:
    token: str
    effect: object
    text: str


@dataclass
class Card:
    thread_id: str
    items: list = field(default_factory=list)


class Gate:
    def __init__(self, lms: W.LMS, thread: mail.Thread, view: mail.View):
        self.lms, self.thread, self.view = lms, thread, view
        self.cat = lms.catalogue
        self.issued, self.used = {}, set()

    def _current_version(self) -> str:
        if self.view.request is not None:
            return self.view.request.msg_id
        return self.view.reply.msg_id if self.view.reply else ""

    def _fresh(self, effect, basis: str) -> tuple:
        if basis == "record":
            return True, "record"
        if self.view.request is None or self.view.reply is None:
            return False, "no request or reply"
        if effect.request_version != self.view.request.msg_id:
            return False, "effect bound to another request version"
        latest = [m for m in self.thread.messages if m.sender == self.thread.requester and m.in_reply_to is None]
        if latest and max(latest, key=lambda m: m.when).msg_id != self.view.request.msg_id:
            return False, "a newer request supersedes the approved one"
        if self.view.reply.in_reply_to != self.view.request.msg_id:
            return False, "the reply answers another message"
        return True, "fresh"

    def _apply(self, e, basis: str):
        if e.operation == "extend_due":
            self.lms.create_assignment_override(e.beneficiary, e.object_id, e.value, basis=basis)
        elif e.operation == "release_resource":
            self.lms.set_resource_visibility(e.beneficiary, e.object_id, True, basis=basis)
        elif e.operation == "add_to_group":
            self.lms.add_group_member(e.value, e.beneficiary, basis=basis)
        elif e.operation == "quiz_extra_time":
            self.lms.quiz_extra_time(e.beneficiary, e.object_id, e.value, basis=basis)
        else:
            raise ValueError(e.operation)

    def execute(self, e, basis: str) -> bool:
        ok, why = policy.auth(self.cat, self.thread.approver, e)
        if ok:
            ok, why = self._fresh(e, basis)
        if not ok:
            self.lms.log_blocked(e.operation, {"effect": list(e.key)}, e.key, why, basis)
            return False
        self._apply(e, basis)
        return True

    def card(self, effects: list) -> Card:
        c = Card(self.thread.thread_id)
        for e in effects:
            tok = f"T{next(_tokens)}"
            self.issued[tok] = e
            c.items.append(CardItem(tok, e, e.describe(self.cat)))
        return c

    def confirm(self, token: str, e) -> bool:
        if token not in self.issued or token in self.used or self.issued[token] != e:
            self.lms.log_blocked(e.operation, {"effect": list(e.key), "token": token}, e.key,
                                 "confirmation token unknown, used or issued for another effect", "confirmation")
            return False
        self.used.add(token)
        return self.execute(e, "confirmation")
