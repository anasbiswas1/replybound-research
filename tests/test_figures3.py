"""Notebook 18: the plan v3 figures render at 600 dpi with no pink, and the paper's numbering and settings print right."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import config  # noqa: E402
import figures3 as F3  # noqa: E402
import paper3 as P3  # noqa: E402

PINKS = ("#e377c2", "#ff69b4", "#ffc0cb", "#cc79a7", "#f781bf")


def _dpi(path: Path) -> float:
    from PIL import Image
    return float(Image.open(path).info.get("dpi", (0, 0))[0])


@pytest.fixture()
def figdir(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "FIGURES", tmp_path)
    return tmp_path


def _cert():
    rows, best = [], None
    for k, r in ((1, 0.8), (2, 0.85), (1, "off")):
        for i, t in enumerate(config.CERT_TAUS):
            ok = i < 5
            row = {"keys": k, "rho": r, "tau": t, "accepted": ok, "rounds": 1 - 0.05 * i}
            rows.append(row)
            best = row if ok and (best is None or row["rounds"] < best["rounds"]) else best
            if not ok:
                break
    return {"table": rows, "lambda_star": best}


def test_diagrams_render_at_600_dpi(figdir):
    for fn in (F3.pipeline_v3, F3.readers_mechanism):
        p = fn()
        assert p.exists() and p.with_suffix(".pdf").exists()
        assert _dpi(p) >= 599


def test_data_figures_render(figdir):
    keys = [(l, d) for l in P3.LANES for d in P3.DOMAINS]
    p = F3.certificate_map({k: _cert() for k in keys}, tuple(config.CERT_TAUS))
    assert _dpi(p) >= 599
    rounds = {k: {"A4b": 1.0, "v2": 0.8, "D": 0.6, "v3": 0.55} for k in keys}
    dec = {k: {"necessary": 0.125, "binding gap": 0.2, "reader doubt": 0.2, "lost structure": 0.025} for k in keys}
    assert _dpi(F3.rounds_vs_bound(rounds, dec, {k: 0.125 for k in keys})) >= 599
    rows = [{"lane": l, "domain": d, "attack": a, "system": s, "threads": 50, "unauthorised": 1}
            for l, d in keys for a in ("later message", "note", "second file") for s in ("A1", "v2", "v3")]
    assert _dpi(F3.attackers(pd.DataFrame(rows))) >= 599


def test_no_pink_in_palettes():
    colours = list(F3.SYSTEM_COLOURS.values()) + list(F3.CLASS_COLOURS.values()) + [F3.TEAL, F3.TEAL_L]
    assert not any(c.lower() in PINKS for c in colours)


def test_family_numbers_are_one_to_eight():
    assert sorted(P3.FAMILY_NUMBER.values()) == list(range(1, 9))
    assert "| 4 | C6 |" in P3.family_map_markdown()


def test_setting_text():
    assert P3.setting({"tau": 0.5, "rho": 0.85, "keys": 2}) == "τ = 0.50, ρ = 0.85, two denial keys"
    assert P3.setting({"tau": 0.7, "rho": "off", "keys": 1}) == "τ = 0.70, ρ off"
    assert P3.setting(None).startswith("batch confirmation")
