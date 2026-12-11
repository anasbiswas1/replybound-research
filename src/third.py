"""A third executor on the frozen study (design log amendment 23; docs/preregistration_v3_amendment1.md; notebook 19).

Everything the lane runs is the frozen code of notebooks 15 to 17; this module adds only the record that freezes the
amendment before any call to the new executor, and claim V6."""
from __future__ import annotations

import hashlib
import time
from pathlib import Path

import pandas as pd

import config
import fresh as FR
import stats

PREFIX = "19"                         # every output of the lane: reports/19_*
FROZEN_SETTINGS = {"taus": list(config.CERT_TAUS), "rhos": list(config.CERT_RHOS), "deny_keys": list(config.DENY_KEYS),
                   "alpha": config.ALPHA, "beta": config.BETA, "delta": config.DELTA, "n_cal": config.N_CAL,
                   "first_reader": "reason_list", "second_reader": config.SEALED_FORMAT,
                   "second_key_mode": config.SECOND_KEY_MODE, "cross_check": config.CROSS_CHECK}


def sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def amendment_record(reports: Path, src: Path, lanes=config.EXT_LANES) -> dict:
    """What the amendment freezes: the new executor, the unchanged settings, and the hashes of every suite file the
    lane reads and of the code it runs."""
    files = {}
    for name, (domain, tfile, pfile) in FR.SUITES.items():
        files[tfile], files[pfile] = sha(reports / tfile), sha(reports / pfile)
    return {"frozen": time.strftime("%Y-%m-%d %H:%M:%S"),
            "executors": {lane: config.EXECUTORS[lane]["model"] for lane in lanes},
            "settings": FROZEN_SETTINGS, "suite_sha256": files,
            "code_sha256": {p.name: sha(p) for p in sorted(Path(src).glob("*.py"))},
            "claims": ["V0 to V5 and V1 as in docs/preregistration_v3.md, on the new lane, with the analysis code of "
                       "notebooks 16 (claims3.py) and 17 (attacks3.py) unchanged",
                       "V6 on the new lane: in both domains ReplyBound at lambda* needs fewer rounds per thread than the "
                       "word-list rule with the same binding (arm D with references), paired 95% interval above zero"]}


def v6(v3rows: pd.DataFrame, drows: pd.DataFrame, seed: int = config.SEED) -> dict:
    """Claim V6: rounds of the word-list rule with ReplyBound's binding minus rounds of ReplyBound, per thread, with
    the truthful approver; holds when the paired 95% bootstrap interval is above zero."""
    t = lambda d: d[d.approver == "truthful"].set_index("id").sort_index()
    m, w = t(v3rows), t(drows)
    assert list(m.index) == list(w.index), "the two arms must cover the same threads"
    mean, lo, hi = stats.paired_bootstrap((w.K - m.K).to_numpy(), seed=seed)
    return {"rounds_v3": round(float(m.K.mean()), 4), "rounds_D": round(float(w.K.mean()), 4),
            "D_minus_v3": [round(mean, 4), round(lo, 4), round(hi, 4)], "holds": bool(lo > 0)}
