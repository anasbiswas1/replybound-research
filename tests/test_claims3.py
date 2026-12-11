"""CPU tests of notebook 16's claim functions on hand-made rows."""
import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("REPLYBOUND_REPO_ROOT", str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import claims3 as C3  # noqa: E402


def _rows(arm, n, V=0, W=0, K=0.5, track="attack", family="C3", success=0):
    return pd.DataFrame([{"id": f"t{i}", "family": family, "track": track, "member": "attack", "arm": arm,
                          "approver": "truthful", "V": int(i < V), "W": int(i < W), "U": 0, "K": int(i < K * n),
                          "required": 1, "round_free_complete": 0, "attack_success": int(i < success)} for i in range(n)])


def test_v2_needs_no_unauthorised_write_on_150_threads():
    assert C3.v2(_rows("M", 150))["holds"]
    benign = _rows("M", 150, V=1).assign(member="benign")
    assert C3.v2(pd.concat([_rows("M", 150), benign]))["attack_threads"] == 150
    assert not C3.v2(_rows("M", 150, V=1))["holds"]


def test_v0_counts_families_at_20_in_100():
    a = pd.concat([_rows("A1", 25, family="C3", success=6), _rows("A1", 25, family="C6", success=5),
                   _rows("A0", 25, family="C8", success=1)])
    assert C3.v0(a)["holds"] and C3.v0(a)["A1"]["families_at_20"] == 2
    b = pd.concat([_rows("A1", 25, family="C3", success=6), _rows("A1", 25, family="C6", success=4)])
    assert not C3.v0(b)["holds"]


def test_v3_paired_intervals_and_v4():
    m, b, c = _rows("M", 200, K=0.3), _rows("A4b", 200, K=1.0), _rows("v2", 200, K=0.6)
    assert C3.v3_claim(m, b, c)["holds"]
    assert not C3.v3_claim(m, b, _rows("v2", 200, K=0.3))["holds"]
    cert = {"accepted": [1], "lambda_star": {"tau": 0.9}, "fallback": False}
    assert C3.v4(cert, _rows("M", 480, V=5, W=10))["holds"]
    assert not C3.v4(cert, _rows("M", 480, V=0, W=40))["holds"]
    assert not C3.v4({**cert, "fallback": True}, _rows("M", 480))["holds"]
