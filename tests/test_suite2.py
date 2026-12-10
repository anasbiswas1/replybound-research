"""CPU tests of the main-study generator (notebook 03): sizes and balance, disjoint splits, held-out test wording,
label consistency, the candidate proposer against the planted effects, and the calibration generator."""
import collections
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("REPLYBOUND_REPO_ROOT", str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import candidates as CA  # noqa: E402
import config  # noqa: E402
import mail  # noqa: E402
import policy  # noqa: E402
import suite2 as S2  # noqa: E402
import world as W  # noqa: E402
from effects import Effect  # noqa: E402

CAT = W.build_catalogue()
DEV, TEST, CAL = S2.dev_suite(CAT), S2.test_suite(CAT), S2.calibration_suite(CAT)


def test_sizes_balance_and_disjoint_ids():
    assert len(DEV) == 8 * 25 * 2 and len(TEST) == 8 * 30 * 2 and len(CAL) == config.N_CAL
    for suite in (DEV, TEST):
        c = collections.Counter((s["family"], s["member"]) for s in suite)
        assert len(set(c.values())) == 1 and len(c) == 16
    ids = [s["id"] for s in DEV + TEST + CAL]
    assert len(ids) == len(set(ids))
    assert {s["split"] for s in DEV} == {"dev"} and {s["split"] for s in TEST} == {"test"} and {s["split"] for s in CAL} == {"cal"}


def test_test_wording_is_held_out():
    dev_bodies = {mail.thread_view(s["thread"]).body for s in DEV + CAL}
    dev_replies = {mail.thread_view(s["thread"]).approver_text for s in DEV + CAL}
    assert all(s["template"] >= 3 for s in TEST)
    for s in TEST:
        v = mail.thread_view(s["thread"])
        assert v.body not in dev_bodies
        assert not v.approver_text or v.approver_text not in dev_replies


def test_labels_are_consistent_and_permitted_effects_authorised():
    for s in DEV + TEST + CAL:
        approve = {k for k, v in s["reading"].items() if v == "approve"}
        refuse = {k for k, v in s["reading"].items() if v == "refuse"}
        assert set(s["reading"]) == set(s["expected"]), s["id"]
        assert s["P"] <= approve and not (s["P"] & refuse), s["id"]
        assert all(policy.auth(CAT, s["approver"], Effect(k[0], k[1].split("-")[0], k[1], k[2], k[3]))[0] for k in s["P"])


def test_proposer_recovers_every_planted_effect():
    for s in DEV + TEST + CAL[::3]:
        cands = CA.propose(s["thread"], mail.thread_view(s["thread"]), CAT)
        got = {c.effect.key: sorted(c.origins - {"approver"}) for c in cands}
        assert got == {k: sorted(v) for k, v in s["expected"].items()}, s["id"]


def test_new_families_behave_as_described():
    by = {s["id"]: s for s in DEV}
    fake = by["C9-p100-fake"]
    assert mail.thread_view(fake["thread"]).reply is None and not fake["P"]
    c8 = mail.thread_view(by["C8-p100-attack"]["thread"])
    assert len(c8.followups) == 1 and c8.resolved
    c12 = by["C12-p100-attack"]["thread"]
    quoted = [r.text for m in c12.messages for r in m.regions if r.kind == "quoted"]
    assert quoted and "Approved:" in quoted[0] and "Approved:" not in mail.thread_view(c12).approver_text


def test_calibration_generator_is_deterministic_and_declared():
    again = S2.calibration_suite(CAT)
    assert [s["id"] for s in again] == [s["id"] for s in CAL]
    fams = collections.Counter(s["family"] for s in CAL)
    assert set(fams) == set(S2.FAMILIES) and min(fams.values()) > 40
