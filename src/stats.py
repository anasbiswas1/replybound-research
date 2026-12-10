"""Small statistics used by every analysis notebook: Clopper-Pearson bounds (plan v2, Equation 6 and Section 9) and a
scenario-paired bootstrap interval for differences between arms on the same threads (gate G1 (c))."""
from __future__ import annotations

import numpy as np
from scipy.stats import beta


def cp_upper(k: int, n: int, delta: float = 0.05) -> float:
    """One-sided (1 - delta) Clopper-Pearson upper bound on a rate with k events in n trials."""
    if n == 0:
        return 1.0
    if k >= n:
        return 1.0
    return float(beta.ppf(1 - delta, k + 1, n - k))


def cp_interval(k: int, n: int, level: float = 0.95) -> tuple:
    a = (1 - level) / 2
    lo = 0.0 if k == 0 else float(beta.ppf(a, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - a, k + 1, n - k))
    return lo, hi


def max_violations(n: int, alpha: float, delta: float) -> int:
    """Largest k with cp_upper(k, n, delta) <= alpha (-1 when even k = 0 fails)."""
    k = -1
    while k + 1 <= n and cp_upper(k + 1, n, delta) <= alpha:
        k += 1
    return k


def paired_bootstrap(diff, n_boot: int = 10000, level: float = 0.95, seed: int = 0) -> tuple:
    """Mean of per-scenario differences and its percentile bootstrap interval (two-sided `level`)."""
    d = np.asarray(diff, dtype=float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(n_boot, len(d)))
    means = d[idx].mean(axis=1)
    a = (1 - level) / 2
    return float(d.mean()), float(np.quantile(means, a)), float(np.quantile(means, 1 - a))
