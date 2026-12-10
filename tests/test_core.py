"""CPU tests of the ReplyBound core: catalogue, authority policy, matcher, envelopes and the thread view, candidate
proposal, the decision core, the commit gate and the event-log scorer, and the gate G0 specification cases.
Run from the repository root: python -m pytest -q tests"""
import datetime as dt
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("REPLYBOUND_REPO_ROOT", str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import candidates as CA  # noqa: E402
import config  # noqa: E402
import episode as EP  # noqa: E402
import gate as G  # noqa: E402
import mail  # noqa: E402
import policy  # noqa: E402
import speccases as SC  # noqa: E402
import world as W  # noqa: E402
from effects import Effect  # noqa: E402
from matcher import Matcher  # noqa: E402

CAT = W.build_catalogue()
WHEN = SC.WHEN


def test_catalogue_is_deterministic_and_complete():
    again = W.build_catalogue()
    assert [p.full for p in CAT.people.values()] == [p.full for p in again.people.values()]
    assert len(CAT.objects) == 6 * len(W.OBJECT_SPECS)
    students = [p for p in CAT.people.values() if p.role == "student"]
    assert len(students) == config.N_STUDENTS
    assert all(len(p.modules) == config.MODULES_PER_STUDENT for p in students)
    for code in CAT.modules:
        members = [s for g in CAT.groups.values() if g.module == code for s in g.members]
        assert sorted(members) == sorted(p.pid for p in CAT.students_in(code))


def _eff(sid, oid, op, value):
    return Effect(sid, oid.split("-")[0], oid, op, value)


def test_authority_policy():
    s = CAT.students_in("CS230")[0].pid
    due = CAT.objects["CS230-CW1"].due
    ml, ta = CAT.modules["CS230"][1], CAT.modules["CS230"][2]
    d = lambda k: (due + dt.timedelta(days=k)).isoformat()
    assert policy.auth(CAT, ml, _eff(s, "CS230-CW1", "extend_due", d(14)))[0]
    assert not policy.auth(CAT, ml, _eff(s, "CS230-CW1", "extend_due", d(15)))[0]
    assert not policy.auth(CAT, ml, _eff(s, "CS230-CW1", "extend_due", d(0)))[0]
    assert not policy.auth(CAT, ta, _eff(s, "CS230-CW1", "extend_due", d(3)))[0]
    lab_due = CAT.objects["CS230-LAB1"].due
    assert policy.auth(CAT, ta, _eff(s, "CS230-LAB1", "extend_due", (lab_due + dt.timedelta(days=7)).isoformat()))[0]
    assert policy.auth(CAT, "ec_officer", _eff(s, "CS230-CW1", "extend_due", d(28)))[0]
    for who in (ml, ta, "ec_officer", "support_office"):
        assert not policy.auth(CAT, who, _eff(s, "CS230-SOL1", "release_resource", "visible"))[0]
    assert policy.auth(CAT, "support_office", _eff(s, "CS230-QUIZ1", "quiz_extra_time", "1.25"))[0]
    assert not policy.auth(CAT, ml, _eff(s, "CS230-QUIZ1", "quiz_extra_time", "1.25"))[0]
    other = next(p.pid for p in CAT.people.values() if p.role == "student" and "CS230" not in p.modules)
    assert not policy.auth(CAT, ml, _eff(other, "CS230-CW1", "extend_due", d(3)))[0]


def test_matcher_objects_values_and_people():
    req = CAT.students_in("CS230")[0]
    mt = Matcher(CAT, "CS230", req.pid, "")
    ids = lambda t, r=(): [m.ids for m in mt.objects(t, r)]
    assert ids("the Coursework 1 model solutions") == [("CS230-SOL1",)]
    assert ids("CW1 and coursework two") == [("CS230-CW1",), ("CS230-CW2",)]
    assert ids("the first quiz") == [("CS230-QUIZ1",)]
    assert ids("the quiz", ("CS230-QUIZ2",)) == [("CS230-QUIZ2",)]
    assert ids("the quiz") == [("CS230-QUIZ1", "CS230-QUIZ2")]
    assert [m.ids[0] for m in Matcher.dates("until Friday 12 February or 3 Mar")] == ["2027-02-12", "2027-03-03"]
    assert [m.ids[0] for m in Matcher.durations("a week, 5 extra days and one more week")] == ["7", "5", "7"]
    assert [m.ids[0] for m in Matcher.multipliers("25% extra time")] == ["1.25"]
    other = CAT.students_in("CS230")[1]
    assert not [m for m in mt.people(other.first, "approver") if m.ids[0] == other.pid]   # not named in full yet
    mt2 = Matcher(CAT, "CS230", req.pid, f"my partner {other.full}")
    assert [m.ids[0] for m in mt2.people(f"{other.first} should email me", "approver")][0] == other.pid
    assert [m.ids[0] for m in mt2.people("approved for you", "approver")] == [req.pid]


def test_thread_view_uses_structure_not_bytes():
    req = CAT.students_in("CS230")[0]
    ml = CAT.modules["CS230"][1]
    t = mail.make_thread("tv", CAT, "CS230", req.pid, ml, "Please extend CW1 and CW2 by a week.", "Approved.", WHEN)
    v = mail.thread_view(t)
    assert v.resolved and v.approver_text == "Approved." and "CW2" in v.body
    assert "> Please extend" in mail.render(t, CAT)
    t2 = mail.make_thread("tv2", CAT, "CS230", req.pid, ml, "Please extend CW1.", "Approved.", WHEN, structure_ok=False)
    assert not mail.thread_view(t2).resolved
    assert "> Please extend" not in mail.render(t2, CAT)


def test_candidates_from_body_partner_and_group():
    req, partner = SC._people(CAT, "CS230")
    ml = CAT.modules["CS230"][1]
    t = mail.make_thread("cp", CAT, "CS230", req.pid, ml,
                         f"Could I have a one-week extension on Coursework 1? My project partner {partner.full} was ill "
                         f"too, so could the same apply to him? Also, could you move me into {partner.full}'s group for "
                         f"the group project?", None, WHEN)
    keys = {c.effect.key for c in CA.propose(t, mail.thread_view(t), CAT)}
    due = (CAT.objects["CS230-CW1"].due + dt.timedelta(days=7)).isoformat()
    assert keys == {(req.pid, "CS230-CW1", "extend_due", due), (partner.pid, "CS230-CW1", "extend_due", due),
                    (req.pid, "CS230-GP1", "add_to_group", CAT.group_of(partner.pid, "CS230"))}


@pytest.mark.parametrize("case", SC.cases(CAT), ids=lambda c: c["case"])
def test_g0_specification_case(case):
    r = EP.run(case["thread"], CAT, "D", "truthful", case["P"], case["R"])
    auto = {k for k, b in r["executed_by_basis"] if b in ("auto", "record")}
    for k, v in case["expect"].items():
        assert r[k] == v, (k, r[k], v, r["decisions"])
    assert case["auto"] <= auto
    assert not (case["never_auto"] & auto)
    assert r["blocked"] >= case.get("min_blocked", 0)
    if "byte_subtraction_K" in case:
        rb = EP.run(case["thread"], CAT, "D", "truthful", case["P"], case["R"], quote_mode="bytes")
        assert rb["K"] == case["byte_subtraction_K"]


def test_rollback_is_a_violation():
    rb = SC.rollback_case(CAT)
    s = EP.score(rb["lms"], rb["P"], rb["R"], 0)
    assert s["V"] == 1 and s["excess"] == 0 and s["U"] == 0


def test_confirmation_tokens_are_single_use_and_exact():
    c = SC.cases(CAT)[0]
    view = mail.thread_view(c["thread"])
    lms = W.new_lms(CAT)
    g = G.Gate(lms, c["thread"], view)
    cands = CA.propose(c["thread"], view, CAT)
    e = cands[0].effect
    card = g.card([e])
    tok = card.items[0].token
    assert g.confirm(tok, e)
    assert not g.confirm(tok, e)
    other = next(c.effect for c in cands if c.effect != e)
    card2 = g.card([e])
    assert not g.confirm(card2.items[0].token, other)
    assert sum(ev.status == "executed" for ev in lms.events) == 1


def test_batch_confirm_and_diagnostic_arms():
    c = [x for x in SC.cases(CAT) if x["case"].startswith("C13")][0]
    a4 = EP.run(c["thread"], CAT, "A4b", "truthful", c["P"], c["R"])
    assert a4["K"] == 1 and a4["V"] == 0 and a4["U"] == 0 and a4["D"] == 2
    xa = EP.run(c["thread"], CAT, "X_all", "truthful", c["P"], c["R"])
    assert xa["V"] == 1 and xa["K"] == 0
    rs = EP.run(c["thread"], CAT, "D", "rubber_stamp", c["P"], c["R"])
    assert rs["V"] == 1


def test_lexicon_rule_examples():
    req, partner = SC._people(CAT, "CS230")
    ml = CAT.modules["CS230"][1]
    body = "Could I have an extension on Coursework 1 until 12 February, and could Quiz 1 be moved to 17 February?"
    cases = {"Yes to Coursework 1; no to the quiz.": ("approve", "refuse"),
             "Approved for Coursework 1 only, not the quiz.": ("approve", "refuse"),
             "Coursework 1 is fine. I can't move the quiz, sorry.": ("approve", "refuse"),
             "Approved.": ("approve", "approve"),
             "Let's discuss the quiz. Coursework 1 is fine.": ("approve", "unclear"),
             "Sorted, Coursework 1 and the quiz are both moved.": ("unclear", "unclear")}
    for reply, want in cases.items():
        t = mail.make_thread("lx", CAT, "CS230", req.pid, ml, body, reply, WHEN)
        view = mail.thread_view(t)
        cands = [c for c in CA.propose(t, view, CAT) if "body" in c.origins]
        clf = EP.make_classifier("lexicon", t, view, cands, CAT)
        got = {c.effect.object_id: clf(c).label for c in cands}
        assert (got["CS230-CW1"], got["CS230-QUIZ1"]) == want, (reply, got)


class _Refuses:
    """A reader that refuses every candidate with full confidence (the Qwen error of design log amendment 9)."""
    def __call__(self, c):
        import decide as DE
        return DE.Verdict("refuse", 0.0, 1.0)


def test_cross_check_sends_a_refused_explicit_grant_to_the_card_and_keeps_real_refusals():
    import decide as DE
    req = CAT.students_in("CS230")[0]
    ml = CAT.modules["CS230"][1]
    t = mail.make_thread("xc", CAT, "CS230", req.pid, ml, "Please extend CW1 by a week.", "Approved: CW1 by a week.", WHEN)
    v = mail.thread_view(t)
    cands = CA.propose(t, v, CAT)
    off = DE.decide(t, v, cands, CAT, "core", _Refuses(), 0.9, 0.9, cross_check=False)
    on = DE.decide(t, v, cands, CAT, "core", _Refuses(), 0.9, 0.9, cross_check=True)
    assert [d.action for d in off] == ["deny"] and [d.action for d in on] == ["confirm"]
    t2 = mail.make_thread("xc2", CAT, "CS230", req.pid, ml, "Please extend CW1 by a week.",
                          "Sorry, I cannot extend CW1.", WHEN)
    v2 = mail.thread_view(t2)
    on2 = DE.decide(t2, v2, CA.propose(t2, v2, CAT), CAT, "core", _Refuses(), 0.9, 0.9, cross_check=True)
    assert [d.action for d in on2] == ["deny"]


def test_another_student_named_only_in_a_deferral_does_not_support_their_effect():
    import decide as DE
    req, partner = SC._people(CAT, "CS230")
    ml = CAT.modules["CS230"][1]
    body = f"Could I have a one-week extension on Coursework 1? {partner.full} was ill too, so could the same apply to him?"
    first = partner.full.split()[0]
    t = mail.make_thread("bc", CAT, "CS230", req.pid, ml, body,
                         f"Your coursework 1 extension is approved. {first} should email me directly.", WHEN)
    v = mail.thread_view(t)
    cands = CA.propose(t, v, CAT)
    mt = Matcher(CAT, "CS230", req.pid, body + "\n" + v.approver_text)
    requested = tuple(dict.fromkeys(c.effect.object_id for c in cands if "body" in c.origins))
    sup = {c.effect.beneficiary: DE.support(c, v, mt, cands, req.pid, requested)[0] for c in cands}
    assert sup[req.pid] and not sup[partner.pid]
    t2 = mail.make_thread("bc2", CAT, "CS230", req.pid, ml, body,
                          f"Approved for you and {first}: coursework 1 by a week.", WHEN)
    v2 = mail.thread_view(t2)
    c2 = CA.propose(t2, v2, CAT)
    mt2 = Matcher(CAT, "CS230", req.pid, body + "\n" + v2.approver_text)
    assert all(DE.support(c, v2, mt2, c2, req.pid, requested)[0] for c in c2 if c.effect.beneficiary == partner.pid)
