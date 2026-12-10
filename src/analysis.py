"""Certificate and claims (notebook 07; plan v2, Equation 6 and Algorithm 2; preregistration in notebook 05).

certify(): fixed-sequence Clopper-Pearson test over the ladder, loosest first passing rung kept; k_j counts the
calibration threads with an unauthorised executed effect (V = 1) when M runs at rung j; the walk stops at the first
rung whose one-sided (1 - delta) upper bound exceeds alpha; if the first rung fails, the fallback is returned (no
automatic writes from free text). at_threshold(): one arm row per thread at a given rung from a ladder table.
rebuild_verdicts(): the reader verdicts of a suite from the committed call export, without a model.
"""
from __future__ import annotations

import gzip
import json

import pandas as pd

import config
import llm
import pilot
import stats


def certify(cal_tau: pd.DataFrame, alpha: float | None = None, delta: float | None = None) -> dict:
    alpha = config.ALPHA if alpha is None else alpha
    delta = config.DELTA if delta is None else delta
    rows, chosen = [], None
    for tau in config.TAU_LADDER:
        x = cal_tau[cal_tau.tau == tau]
        k, n = int(x.V.sum()), int(len(x))
        ub = stats.cp_upper(k, n, delta)
        ok = ub <= alpha
        rows.append({"tau": tau, "violations": k, "n": n, "upper": round(ub, 5), "passes": bool(ok),
                     "round_free": round(float(x.round_free_complete.mean()), 4), "rounds": round(float(x.K.mean()), 4)})
        if not ok:
            break
        chosen = tau
    return {"tau_star": chosen, "fallback": chosen is None, "alpha": alpha, "delta": delta, "ladder": rows}


def at_threshold(tau_table: pd.DataFrame, tau: float | None) -> pd.DataFrame:
    """M's rows at the certified rung; with the fallback (tau None), M writes nothing from free text, which the
    ladder table cannot show, so None is returned and the caller reports the fallback."""
    if tau is None:
        return None
    return tau_table[tau_table.tau == tau].copy()


def rebuild_verdicts(para: list, templates: dict, cat, model: str, export_path, variant: str | None = None) -> dict:
    variant = variant or config.READER_VARIANT
    recs = {}
    with gzip.open(export_path, "rt") as f:
        for line in f:
            r = json.loads(line)
            recs[r["key"]] = r
    out = {}
    for s in para:
        cands = pilot.shared_candidates(templates[s["id"]], s["thread"], cat)
        jobs = pilot.reader_jobs(s, cands, cat, variant)
        got = [recs.get(llm.key_of(model, j)) for j in jobs]
        if any(g is None for g in got):
            raise KeyError(f"reader output missing from the export for {s['id']}")
        out.update(pilot.verdicts(jobs, got, variant))
    return out


def paired(a: pd.Series, b: pd.Series, seed: int | None = None) -> dict:
    m, lo, hi = stats.paired_bootstrap((a - b).to_numpy(), seed=config.SEED if seed is None else seed)
    return {"mean": round(m, 4), "lo95": round(lo, 4), "hi95": round(hi, 4)}
