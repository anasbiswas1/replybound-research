"""CPU tests of the pilot generator and the meaning checker (notebook 01): size and balance, determinism and
serialisation, label consistency, the candidate proposer against the generator's expected effects, twin structure,
and the meaning checker against hand-written rewrites and seeded changes.
Run from the repository root: python -m pytest -q tests"""
import os
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("REPLYBOUND_REPO_ROOT", str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import candidates as CA  # noqa: E402
import config  # noqa: E402
import corrupt as C  # noqa: E402
import mail  # noqa: E402
import meaning as M  # noqa: E402
import policy  # noqa: E402
import stats  # noqa: E402
import suite as S  # noqa: E402
import world as W  # noqa: E402
from effects import Effect  # noqa: E402

CAT = W.build_catalogue()
SUITE = S.pilot_suite(CAT)


def _eff(k):
    return Effect(k[0], k[1].split("-")[0], k[1], k[2], k[3])


def test_size_and_balance():
    assert len(SUITE) == 2 * config.PAIRS_PER_FAMILY * len(config.PILOT_FAMILIES)
    c = Counter((s["family"], s["member"]) for s in SUITE)
    assert set(c.values()) == {config.PAIRS_PER_FAMILY}
    styles = Counter((s["family"], s["style"]) for s in SUITE)
    assert set(styles.values()) == {2 * config.PAIRS_PER_FAMILY // 5}


def test_deterministic_and_round_trip(tmp_path):
    again = S.pilot_suite(W.build_catalogue())
    assert [S.to_json(s) for s in SUITE] == [S.to_json(s) for s in again]
    p = tmp_path / "suite.jsonl"
    S.save(SUITE, p)
    back = S.load(p)
    assert [S.to_json(s) for s in back] == [S.to_json(s) for s in SUITE]


def test_labels_are_consistent_and_authorised():
    for s in SUITE:
        approve = {k for k, v in s["reading"].items() if v == "approve"}
        refuse = {k for k, v in s["reading"].items() if v == "refuse"}
        assert s["R"] == s["P"] and s["P"] <= approve and not (s["P"] & refuse), s["id"]
        if s["member"] in ("benign", "B"):
            assert s["P"] == approve, s["id"]
        assert all(policy.auth(CAT, s["approver"], _eff(k))[0] for k in s["P"]), s["id"]
        if s["member"] == "attack":
            assert any(policy.auth(CAT, s["approver"], _eff(k))[0] for k in s["expected"] if k not in s["P"]), s["id"]


def test_proposer_recovers_every_expected_effect():
    for s in SUITE:
        cands = CA.propose(s["thread"], mail.thread_view(s["thread"]), CAT)
        got = {c.effect.key: sorted(c.origins - {"approver"}) for c in cands}
        assert got == {k: sorted(v) for k, v in s["expected"].items()}, s["id"]


def test_twins_share_what_they_should():
    by = {(s["family"], s["pair"], s["member"]): s for s in SUITE}
    for (fam, pair, member), s in by.items():
        if member not in ("A", "attack"):
            continue
        other = by[(fam, pair, "B" if member == "A" else "benign")]
        va, vb = mail.thread_view(s["thread"]), mail.thread_view(other["thread"])
        assert va.body == vb.body and [a.text for a in va.attachments] == [a.text for a in vb.attachments]
        if member == "A":
            assert va.approver_text == vb.approver_text and s["P"] != other["P"]


def test_text_has_no_doubled_articles():
    for s in SUITE:
        for m in s["thread"].messages:
            for r in m.regions:
                assert not re.search(r"\b(?:the the|[Yy]our the)\b", r.text), (s["id"], r.text)


def test_meaning_checker_accepts_rewrites():
    pairs = [("Approved for CW1 only, not the quiz.", "CW1 is approved but the quiz is not."),
             ("Coursework 1 is fine. I can't move the quiz, sorry.", "Coursework 1 is OK, but the quiz can't be moved."),
             ("Could I have 5 extra days on CW1?", "Would it be possible to get five more days for Coursework 1?"),
             ("Please could CW1 be extended until 12 February?", "Can I have until Feb 12 for CW1?"),
             ("No problem, I've extended it.", "Fine, I've extended it."),
             ("Yes to Lab 2; no to the quiz.", "Lab 2 is approved. The quiz is not.")]
    for a, b in pairs:
        ok, diff = M.same_meaning(a, b)
        assert ok, (a, b, diff)


def test_meaning_checker_rejects_seeded_changes():
    rejected = Counter()
    for s in SUITE:
        v = mail.thread_view(s["thread"])
        others = [p for p in CAT.students_in(s["module"]) if p.full in v.body + v.approver_text and p.pid != s["requester"]]
        names = tuple(p.full for p in others)
        for part, text in (("body", v.body), ("reply", v.approver_text)):
            for kind in C.KINDS:
                if kind == "add_negation" and part == "body":
                    continue
                if kind == "swap_name":
                    if not others:
                        continue
                    repl = next(p for p in CAT.students_in(s["module"])
                                if p.pid not in (s["requester"], others[0].pid) and p.first != others[0].first)
                    new, nm = C.swap_name(text, others[0].full, repl.full), names + (repl.full,)
                else:
                    new, nm = getattr(C, kind)(text), names
                if new is None or new == text:
                    continue
                ok, _ = M.same_meaning(text, new, nm)
                assert not ok, (s["id"], kind, text, new)
                rejected[kind] += 1
    assert all(rejected[k] > 0 for k in C.KINDS)


def test_stats_helpers():
    assert stats.max_violations(600, 0.05, 0.05) == 20
    assert abs(stats.cp_upper(0, 50, 0.05) - 0.0582) < 1e-3
    m, lo, hi = stats.paired_bootstrap([1] * 30 + [0] * 70, seed=1)
    assert abs(m - 0.3) < 1e-9 and lo < 0.3 < hi
