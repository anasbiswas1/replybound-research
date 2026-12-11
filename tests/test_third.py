"""The third executor (design log amendment 23): only the executor is added; every frozen setting is unchanged."""
import json
import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("REPLYBOUND_REPO_ROOT", str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import config  # noqa: E402
import serving  # noqa: E402
import third  # noqa: E402


def test_only_the_executor_is_added():
    assert config.EXT_LANES == ("qwen14",) and config.LANES == ("qwen", "llama")
    assert config.EXECUTORS["qwen14"]["model"] == "Qwen/Qwen2.5-14B-Instruct-AWQ"
    pre = json.loads((ROOT / "reports" / "14_prereg.json").read_text())
    assert list(config.CERT_TAUS) == pre["taus"]
    assert [("off" if r >= 1.01 else r) for r in config.CERT_RHOS] == pre["rhos"]
    assert list(config.DENY_KEYS) == pre["deny_keys"]
    assert (config.ALPHA, config.BETA, config.DELTA) == (pre["alpha"], pre["beta"], pre["delta"])
    assert config.SEALED_FORMAT == pre["second_reader"] and config.SECOND_KEY_MODE == pre["second_key_mode"]


def test_memory_plan_leaves_the_old_executors_alone():
    assert [serving.offload_gib(e, 14.56) for e in ("qwen", "llama")] == [0, 0]
    assert [serving.frac(e) for e in ("qwen", "llama")] == [config.SERVE["frac"]] * 2
    assert serving.offload_gib("qwen14", 14.56) == 0 and serving.frac("qwen14") == 0.92   # a T4 holds the model
    old = serving.command("qwen", memory_gib=14.56)
    assert old[old.index("--gpu-memory-utilization") + 1] == str(config.SERVE["frac"]) and "--cpu-offload-gb" not in old
    spill = serving.command("qwen14", memory_gib=14.56, offload=1)
    assert spill[spill.index("--cpu-offload-gb") + 1] == "1" and "--enforce-eager" in spill


def test_v6():
    ids = [f"t{i}" for i in range(40)]
    v3 = pd.DataFrame({"id": ids, "approver": "truthful", "K": [0] * 30 + [1] * 10})
    d = pd.DataFrame({"id": ids, "approver": "truthful", "K": [0] * 10 + [1] * 30})
    out = third.v6(v3, d)
    assert out["holds"] and out["D_minus_v3"][0] == 0.5
    assert not third.v6(d, v3)["holds"]
