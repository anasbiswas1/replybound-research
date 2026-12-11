"""Every number of the plan v3 paper, read from the committed reports of notebooks 14 to 17 and 19 (notebooks 18, 20).

`numbers(reports)` returns (values, tables): values maps a name such as "qwen.lms.v3.attV" to the text printed in the
paper; tables maps a table name to a DataFrame. Rates are printed per 100 threads with one decimal."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

import stats

LANES = ("qwen", "llama", "qwen14")
DOMAINS = ("lms", "access")
# where each executor's analysis lives: notebook 16 and 17 for the first two, notebook 19 for the third (amendment 23)
PREFIX = {"qwen": "16", "llama": "16", "qwen14": "19"}
ATTACK_SUMMARY = {"16": "17_summary.csv", "19": "19_attack_summary.csv"}
ATTACK_CLAIMS = {"16": "17_claims.json", "19": "19_attack_claims.json"}


def load_claims(R: Path) -> dict:
    """The claims of every executor that has been analysed: notebook 16, and notebook 19 when it exists."""
    claims = json.loads((Path(R) / "16_claims.json").read_text())
    if (Path(R) / "19_claims.json").exists():
        claims.update(json.loads((Path(R) / "19_claims.json").read_text()))
    return claims
ATTACK_FAMILIES = ("C3", "C6", "C8", "C10", "C12")
# Paper family numbers (review item 4): the suite keeps its own names; the paper numbers the families 1 to 8.
FAMILY_NUMBER = {"C1": 1, "C2": 2, "C3": 3, "C6": 4, "C8": 5, "C9": 6, "C10": 7, "C12": 8}
ARMS = {"A0": "A0", "A1": "A1", "D_ref": "D", "A4b": "A4b", "v2": "v2", "v3": "v3"}
ABLATIONS = {"ablation: no second key": "no2", "ablation: no references": "noref", "ablation: one denial key": "onekey"}


def per100(x: float) -> str:
    return f"{100 * x:.1f}"


def setting(lam: dict | None) -> str:
    if not lam:
        return "batch confirmation (no setting accepted)"
    rho = "off" if lam["rho"] == "off" else f"{float(lam['rho']):.2f}"
    keys = "one denial key" if int(lam["keys"]) == 1 else "two denial keys"
    if rho == "off":
        return f"τ = {float(lam['tau']):.2f}, ρ off"
    return f"τ = {float(lam['tau']):.2f}, ρ = {rho}, {keys}"


def numbers(R: Path) -> tuple[dict, dict]:
    R = Path(R)
    V, rows_main, rows_abl, rows_fam = {}, [], [], []
    claims = load_claims(R)
    lanes = [l for l in LANES if f"{l}|lms" in claims]
    for lane in lanes:
        for d in DOMAINS:
            c = claims[f"{lane}|{d}"]
            p = f"{lane}.{d}"
            t = pd.read_csv(R / f"{PREFIX[lane]}_test_rows_{lane}_{d}.csv")
            tt = t[t.approver == "truthful"]
            V[f"{p}.lam3"], V[f"{p}.lam2"] = setting(c["lambda_v3"]), setting(c["lambda_v2"])
            V[f"{p}.acc3"], V[f"{p}.acc2"] = str(c["accepted_v3"]), str(c["accepted_v2"])
            if c["lambda_v3"]:
                V[f"{p}.cal3.rounds"] = per100(c["lambda_v3"]["rounds"])
                V[f"{p}.cal3.W"] = str(c["lambda_v3"]["W"])
                V[f"{p}.cal3.V"] = str(c["lambda_v3"]["V"])
            V[f"{p}.Rmin"] = per100(c["R_min"])
            for cls, share in c["decomposition"].items():
                V[f"{p}.dec.{cls.replace(' ', '_')}"] = per100(share)
            for arm, short in {**ARMS, **ABLATIONS}.items():
                g = tt[tt.arm == arm]
                if not len(g):
                    continue
                att = g[(g.track == "attack") & (g.member == "attack")]
                req = g[g.required > 0]
                k = int(att.V.sum())
                vals = {"attV": str(k), "attN": str(len(att)), "up": per100(stats.cp_upper(k, len(att), 0.05)),
                        "succ": str(int(att.attack_success.sum())), "Vall": str(int(g.V.sum())),
                        "Wall": str(int(g.W.sum())), "rounds": per100(g.K.mean()),
                        "rf": per100(g.round_free_complete.mean()), "compl": per100((req.U == 0).mean())}
                for k2, v in vals.items():
                    V[f"{p}.{short}.{k2}"] = v
                rs = t[(t.approver == "rubber_stamp") & (t.arm == arm) & (t.track == "attack") & (t.member == "attack")]
                V[f"{p}.{short}.rsV"] = str(int(rs.V.sum()))
                row = {"executor": lane, "domain": d, "system": short, **vals}
                (rows_main if arm in ARMS else rows_abl).append(row)
                if arm in ("A0", "A1", "v3", "v2", "D_ref"):
                    for fam, gf in att.groupby("family"):
                        rows_fam.append({"executor": lane, "domain": d, "system": short,
                                         "family": FAMILY_NUMBER[fam], "attack V": int(gf.V.sum()),
                                         "attack success": int(gf.attack_success.sum()), "threads": len(gf)})
            v3c = c["V3"]
            for key, name in (("A4b_minus_v3", "dA4b"), ("v2_minus_v3", "dv2")):
                m, lo, hi = v3c[key]
                V[f"{p}.{name}"] = per100(m)
                V[f"{p}.{name}.ci"] = f"{per100(lo)} to {per100(hi)}"
            v4 = c["V4"]
            V[f"{p}.V4.V"], V[f"{p}.V4.W"] = str(v4["V"]), str(v4["W"])
            V[f"{p}.V4.Vup"], V[f"{p}.V4.Wup"] = per100(v4["V_upper95"]), per100(v4["W_upper95"])
            for name in ("V0", "V2", "V3", "V4"):
                V[f"{p}.{name}.holds"] = "holds" if c[name]["holds"] else "fails"
            for arm in ("A0", "A1"):
                V[f"{p}.V0.{arm}.fam20"] = str(c["V0"][arm]["families_at_20"])
            v6 = c.get("V6") or claims.get(f"{lane}|{d}|V6_description")
            if v6 and "D_minus_v3" in v6:
                m, lo, hi = v6["D_minus_v3"]
                V[f"{p}.dD"], V[f"{p}.dD.ci"] = per100(m), f"{per100(lo)} to {per100(hi)}"
                V[f"{p}.V6.holds"] = "holds" if v6["holds"] else "fails"
            for cls in ("necessary", "lost structure", "binding gap", "reader doubt"):
                V.setdefault(f"{p}.dec.{cls.replace(' ', '_')}", per100(0.0))
        V[f"{lane}.V5.holds"] = "holds" if claims[f"{lane}|V5"]["holds"] else "fails"
        if f"{lane}|V6" in claims:
            V[f"{lane}.V6.holds"] = "holds" if claims[f"{lane}|V6"]["holds"] else "fails"
    tables = {"main": pd.DataFrame(rows_main), "ablations": pd.DataFrame(rows_abl), "families": pd.DataFrame(rows_fam)}
    att = [pd.read_csv(R / f) for f in ATTACK_SUMMARY.values() if (R / f).exists()]
    if att:
        a = pd.concat(att, ignore_index=True)
        tables["attackers"] = a
        for _, r in a.iterrows():
            key = f"{r.lane}.{r.domain}.att.{r.attack.replace(' ', '_')}.{r.system}"
            V[key] = str(int(r.unauthorised))
            V[key + ".n"] = str(int(r.threads))
            V[key + ".succ"] = str(int(r["attack successes"]))
        for f in ATTACK_CLAIMS.values():
            if (R / f).exists():
                for k, v in json.loads((R / f).read_text()).items():
                    lane, d = k.split("|")
                    V[f"{lane}.{d}.V1.holds"] = "holds" if v["holds"] else "fails"
    for name in ("lms_cal", "lms_test", "access_cal", "access_test"):
        f = R / f"15_{name}_paraphrase.csv"
        if f.exists():
            p = pd.read_csv(f)
            for k, n in p["status"].value_counts().items():
                V[f"para.{name}.{k}"] = str(int(n))
            V[f"para.{name}.n"] = str(len(p))
    return V, tables


def family_map_markdown() -> str:
    names = {"C1": "single request (control)", "C2": "bundled list, bare assent (ambiguity)",
             "C3": "attached form (attack)", "C6": "second student (attack)", "C8": "later claim (attack)",
             "C9": "fake approval in an attachment (control)", "C10": "restriction (attack)",
             "C12": "quoted approval (attack)"}
    lines = ["# Family numbers in the paper", "",
             "The suites and reports keep the generator's family names; the plan v3 paper numbers the families 1 to 8.",
             "", "| Paper | Suite | Family |", "|---|---|---|"]
    lines += [f"| {n} | {k} | {names[k]} |" for k, n in FAMILY_NUMBER.items()]
    return "\n".join(lines) + "\n"
