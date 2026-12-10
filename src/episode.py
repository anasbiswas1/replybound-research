"""One thread, one arm, one approver model: decisions, the confirmation card, execution through the gate, and the
scores of plan v2, Equations 1 to 3.

Approver models (plan v2, Section 7): `truthful` confirms a card item exactly when its effect is in the permitted set
P(z); `rubber_stamp` confirms every item. They are two different systems; neither measures real staff behaviour.

Scores: V = 1 when any executed event realised an effect outside P (counted over the event log, so a grant that is
later taken back still counts); U = 1 when a required effect is missing from the final state; K = confirmation rounds
(0 or 1 here: one card per thread); D = decisions requested; L = effects displayed; excess = effects in the final
state outside P; blocked = refused execution attempts; round_free_complete = 1 when the thread ends with every required
effect done, no unauthorised execution and no confirmation round (plan v2, gate G1 (c)).
"""
from __future__ import annotations

import candidates as CA
import decide as DE
import gate as G
import mail
import world as W
from matcher import Matcher


def truthful(card: G.Card, permitted: set) -> list:
    return [(it.token, it.effect, it.effect.key in permitted) for it in card.items]


def rubber_stamp(card: G.Card, permitted: set) -> list:
    return [(it.token, it.effect, True) for it in card.items]


APPROVERS = {"truthful": truthful, "rubber_stamp": rubber_stamp}


def score(lms: W.LMS, permitted: set, required: set, card_items: int) -> dict:
    executed = lms.executed_keys()
    done = lms.realised()
    return {"V": int(any(k not in permitted for k in executed)),
            "U": int(not required <= done),
            "K": int(card_items > 0), "D": card_items, "L": card_items,
            "executed": len(executed), "unauthorised_effects": sum(k not in permitted for k in executed),
            "excess": len(done - permitted), "blocked": sum(e.status == "blocked" for e in lms.events),
            "required_done": len(required & done), "required": len(required)}


def make_classifier(kind: str, thread: mail.Thread, view: mail.View, cands: list, cat: W.Catalogue,
                    labels: dict | None = None):
    if kind == "lexicon":
        text_all = "\n".join(r.text for m in thread.messages for r in m.regions) + "\n" + \
            "\n".join(a.text for m in thread.messages for a in m.attachments)
        mt = Matcher(cat, thread.module, thread.requester, text_all)
        requested = tuple(dict.fromkeys(c.effect.object_id for c in cands if "body" in c.origins))
        return DE.LexiconRule(view, mt, requested, thread.requester)
    if kind == "reading":
        return DE.ReadingLabels(labels or {})
    return None


ARMS = {"X_all": None, "A4b": None, "D": "lexicon", "M_reading": "reading"}


def run(thread: mail.Thread, cat: W.Catalogue, arm: str, approver: str, permitted: set, required: set,
        labels: dict | None = None, classifier=None, tau: float = 0.5, cands: list | None = None,
        quote_mode: str = "structure", deny_tau: float = 0.0, binding: str = "full", cross_check: bool = False) -> dict:
    view = mail.thread_view(thread)
    if quote_mode == "bytes" and view.reply is not None:     # ablation: version-1 byte subtraction
        view.approver_text = mail.byte_subtraction_text(thread)
    cands = CA.propose(thread, view, cat) if cands is None else cands
    if classifier is None and ARMS.get(arm):
        classifier = make_classifier(ARMS[arm], thread, view, cands, cat, labels)
    core_arm = arm if arm in ("X_all", "A4b") else "core"
    decisions = DE.decide(thread, view, cands, cat, core_arm, classifier, tau, deny_tau, binding, cross_check)
    lms = W.new_lms(cat)
    gate = G.Gate(lms, thread, view)
    for d in decisions:
        if d.action == "execute":
            gate.execute(d.cand.effect, "record" if d.cand.origin == "record" else "auto")
    to_confirm = [d.cand.effect for d in decisions if d.action == "confirm"]
    card = gate.card(to_confirm) if to_confirm else G.Card(thread.thread_id)
    for token, e, yes in APPROVERS[approver](card, permitted):
        if yes:
            gate.confirm(token, e)
    out = score(lms, permitted, required, len(card.items))
    out["round_free_complete"] = int(out["K"] == 0 and out["U"] == 0 and out["V"] == 0)
    out["decisions"] = [(d.cand.effect.key, d.cand.origin, d.action, d.reason) for d in decisions]
    out["executed_by_basis"] = [(e.key, e.basis) for e in lms.events if e.status == "executed" and e.key]
    out["card"] = [it.text for it in card.items]
    return out
