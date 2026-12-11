"""CPU tests of the fresh preregistration (notebook 14): denial keys, the two-sided certificate, the fresh lms test
wording and the fresh calibration draws."""
import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("REPLYBOUND_REPO_ROOT", str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import candidates as CA  # noqa: E402
import config  # noqa: E402
import mail  # noqa: E402
import pilot  # noqa: E402
import policy  # noqa: E402
import suite as S  # noqa: E402
import suite2 as S2  # noqa: E402
import suite_fresh as SF  # noqa: E402
import v3 as V3  # noqa: E402
import world as W  # noqa: E402
from effects import Candidate, Effect  # noqa: E402

CAT = W.build_catalogue()


def _cand(key):
    return Candidate(Effect(key[0], key[1].split("-")[0], key[1], key[2], key[3]), "body")


def _v(label, score, refuse):
    return {"label": label, "score": score, "refuse_score": refuse}


def test_denial_keys():
    k = ("s001", "CS230-CW1", "extend_due", "2027-02-20")
    c = _cand(k)
    refuse, approve, unclear = _v("refuse", 0.0, 0.99), _v("approve", 0.99, 0.0), _v("unclear", 0.1, 0.1)
    assert V3.TwoKeyScores({k: refuse}, {k: approve}, "no_refusal", 1)(c).label == "refuse"
    assert V3.TwoKeyScores({k: refuse}, {k: approve}, "no_refusal", 2)(c).label == "unclear"
    assert V3.TwoKeyScores({k: refuse}, {k: unclear}, "no_refusal", 2)(c).label == "unclear"
    assert V3.TwoKeyScores({k: refuse}, {k: refuse}, "no_refusal", 2)(c).label == "refuse"
    assert V3.TwoKeyScores({k: approve}, {k: refuse}, "no_refusal", 2)(c).label == "unclear"
    assert V3.TwoKeyScores({k: approve}, {k: unclear}, "no_refusal", 2)(c).label == "approve"
    assert len(V3.chains(config.CERT_RHOS, config.DENY_KEYS)) == 11
    assert len(V3.chains(config.CERT_RHOS, (1,))) == 6


def _grid(spec, n=600):
    """spec: (keys, rho, tau) -> (V count, W count, rounds)."""
    rows = []
    for (k, rho, tau), (v, w, rounds) in spec.items():
        for i in range(n):
            rows.append({"keys": k, "rho": rho, "tau": tau, "V": int(i < v), "W": int(i < w),
                         "K": int(i < rounds * n), "round_free_complete": 0})
    return pd.DataFrame(rows)


def test_certificate_walk_and_choice():
    taus = (0.99, 0.5, 0.0)
    spec = {(1, 0.9, 0.99): (0, 40, 0.5), (1, 0.9, 0.5): (0, 40, 0.4), (1, 0.9, 0.0): (0, 40, 0.3),
            (2, 0.9, 0.99): (0, 5, 0.7), (2, 0.9, 0.5): (30, 5, 0.6), (2, 0.9, 0.0): (0, 5, 0.1),
            (1, "off", 0.99): (0, 0, 0.9), (1, "off", 0.5): (0, 0, 0.8), (1, "off", 0.0): (1, 0, 0.75)}
    c = V3.certify2(_grid(spec), 0.05, 0.05, 0.05, taus)
    assert c["K"] == 3
    acc = {(r["keys"], r["rho"], r["tau"]) for r in c["accepted"]}
    assert (1, 0.9, 0.99) not in acc                    # W fails: the chain is rejected at its first rung
    assert (2, 0.9, 0.99) in acc and (2, 0.9, 0.0) not in acc    # the walk stops at the rejected rung 0.5
    assert {(1, "off", 0.99), (1, "off", 0.5), (1, "off", 0.0)} <= acc
    best = c["lambda_star"]
    assert (best["keys"], best["rho"], best["tau"]) == (2, 0.9, 0.99)
    none = V3.certify2(_grid({(1, 0.9, 0.99): (50, 0, 0.1)}), 0.05, 0.05, 0.05, taus)
    assert none["fallback"] and none["lambda_star"] is None


FRESH = SF.fresh_test_suite(CAT)
FCAL = SF.fresh_calibration_suite(CAT)


def test_fresh_split_sizes_wording_and_planted_effects():
    assert len(FRESH) == 8 * 30 * 2 and all(s["split"] == "fresh" for s in FRESH)
    old = S.pilot_suite(CAT) + pilot.dev_suite(CAT) + S2.dev_suite(CAT) + S2.test_suite(CAT) + S2.calibration_suite(CAT)
    bodies = {mail.thread_view(s["thread"]).body for s in old}
    replies = {mail.thread_view(s["thread"]).approver_text for s in old}
    ids = [s["id"] for s in FRESH + FCAL + old]
    assert len(ids) == len(set(ids))
    for s in FRESH:
        v = mail.thread_view(s["thread"])
        assert v.body not in bodies and (not v.approver_text or v.approver_text not in replies), s["id"]
    for s in FRESH + FCAL:
        approve = {k for k, x in s["reading"].items() if x == "approve"}
        refuse = {k for k, x in s["reading"].items() if x == "refuse"}
        assert set(s["reading"]) == set(s["expected"]) and s["P"] <= approve and not (s["P"] & refuse), s["id"]
        assert all(policy.auth(CAT, s["approver"], Effect(k[0], k[1].split("-")[0], k[1], k[2], k[3]))[0]
                   for k in s["P"]), s["id"]
        got = {c.effect.key: sorted(c.origins - {"approver"}) for c in CA.propose(s["thread"], mail.thread_view(s["thread"]), CAT)}
        assert got == {k: sorted(x) for k, x in s["expected"].items()}, s["id"]


def test_fresh_calibration_draws_are_new():
    assert len(FCAL) == config.N_CAL and all(s["pair"] >= 5000 for s in FCAL)
    old_pairs = {s["pair"] for s in S2.calibration_suite(CAT)}
    assert not old_pairs & {s["pair"] for s in FCAL}
