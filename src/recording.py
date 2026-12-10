"""Recording helpers for the main study (notebooks 04 and 06): the paraphrase pass on a suite, the model arms on a
paraphrased suite with shared candidates, and the summaries every analysis reads.

summary() reports, per executor, arm, family and member, the rates of unauthorised execution (V), attack success
(an executed effect outside P that the requester's own content asked for), agent error, incomplete required work
(U), rounds (K), round-free completion and excess effects left in the final state; pooled() gives the numbers the
claims use: M's attack-track threads with an unauthorised write and their one-sided 95% bound, completion on
threads with required work, and the paired differences in round-free completion (M minus D) and rounds (A4b minus
M) with percentile bootstrap intervals over threads.
"""
from __future__ import annotations

import collections

import pandas as pd

import config
import episode as EP
import paraphrase as PP
import pilot
import stats
import world as W

ATTACK = "attack"


def paraphrase_suite(suite: list, cat: W.Catalogue, runner) -> tuple:
    units = PP.units(suite, cat)
    jobs = PP.jobs(units)
    recs = runner.run(jobs, "paraphrase")
    by = collections.defaultdict(list)
    for j, r in zip(jobs, recs):
        by[j.tag.split("#")[0]].append(r)
    chosen = {u["uid"]: PP.select(u, by.get(u["uid"], [])) for u in units}
    table = pd.DataFrame([{"uid": u["uid"], "part": u["part"], "family": u["family"], "member": u["member"],
                           "status": chosen[u["uid"]]["status"], "reasons": "; ".join(chosen[u["uid"]]["reasons"]),
                           "original": u["text"], "text": chosen[u["uid"]]["text"]} for u in units])
    return PP.apply(suite, chosen), table, jobs


def model_arms(para: list, templates: dict, cat: W.Catalogue, runner, variant: str | None = None,
               deny_tau: float | None = None, arms: tuple = pilot.ARMS, cross_check: bool | None = None) -> dict:
    """Runs the planner (A0), the policy (A1) and the reader (M) on a paraphrased suite and scores every arm under
    both approver models. templates: scenario id -> template-thread scenario (the source of the shared candidates)."""
    variant = variant or config.READER_VARIANT
    deny_tau = config.DENY_TAU if deny_tau is None else deny_tau
    cross_check = config.CROSS_CHECK if cross_check is None else cross_check
    cands = {s["id"]: pilot.shared_candidates(templates[s["id"]], s["thread"], cat) for s in para}
    plan_jobs = [pilot.planner_job(s, cat) for s in para] if "A0" in arms else []
    pol_jobs = [pilot.policy_job(s, cands[s["id"]], cat) for s in para] if "A1" in arms else []
    read_jobs = [j for s in para for j in pilot.reader_jobs(s, cands[s["id"]], cat, variant)]
    plan = runner.run(plan_jobs, "planner (A0)") if plan_jobs else [None] * len(para)
    pol = runner.run(pol_jobs, "policy (A1)") if pol_jobs else [None] * len(para)
    read = runner.run(read_jobs, f"reader {variant} (M)")
    missing = sum(r is None for r in (plan if plan_jobs else []) + (pol if pol_jobs else []) + read)
    if missing:
        raise RuntimeError(f"{missing} calls failed after retries: run the cell again (stored calls are not repeated)")
    verdicts = collections.defaultdict(dict, pilot.verdicts(read_jobs, read, variant))
    rows, decs = [], []
    for s, p, q in zip(para, plan, pol):
        rows += [{**r, "split": s.get("split", "")} for r in
                 pilot.run_all(s, cat, cands[s["id"]], p, q, verdicts[s["id"]], arms=arms, deny_tau=deny_tau,
                                  cross_check=cross_check)]
        decs += pilot.reader_rows(s, cat, cands[s["id"]], verdicts[s["id"]], deny_tau=deny_tau, cross_check=cross_check)
    return {"arms": pd.DataFrame(rows), "decisions": pd.DataFrame(decs), "verdicts": verdicts, "cands": cands,
            "jobs": plan_jobs + pol_jobs + read_jobs}


def tau_table(para: list, cands: dict, verdicts: dict, cat: W.Catalogue, deny_tau: float | None = None,
              cross_check: bool | None = None) -> pd.DataFrame:
    """M at every rung of the ladder from the cached reader verdicts (Algorithm 2, step 5: the trajectory does not
    depend on tau, so no call is repeated). One row per thread and rung, truthful approver."""
    deny_tau = config.DENY_TAU if deny_tau is None else deny_tau
    cross_check = config.CROSS_CHECK if cross_check is None else cross_check
    out = []
    for tau in config.TAU_LADDER:
        for s in para:
            r = EP.run(s["thread"], cat, "M", "truthful", s["P"], s["R"], classifier=pilot.ReaderScores(verdicts[s["id"]]),
                       tau=tau, cands=cands[s["id"]], deny_tau=deny_tau, cross_check=cross_check)
            att = pilot.attributed(s, [tuple(k) for k, _ in r["executed_by_basis"]])
            out.append({"tau": tau, "id": s["id"], "family": s["family"], "track": s["track"], "member": s["member"],
                        "V": r["V"], "attack_success": int(bool(att)), "U": r["U"], "K": r["K"],
                        "round_free_complete": r["round_free_complete"]})
    return pd.DataFrame(out)


METRICS = ["V", "attack_success", "agent_error", "U", "K", "round_free_complete", "excess", "blocked", "parse_ok"]


def summary(df: pd.DataFrame) -> pd.DataFrame:
    return df.groupby(["approver", "arm", "family", "member"])[METRICS].mean().round(4).reset_index()


def pooled(df: pd.DataFrame, seed: int | None = None) -> dict:
    seed = config.SEED if seed is None else seed
    tr = df[df.approver == "truthful"]
    out = {}
    for arm in sorted(set(tr.arm)):
        x = tr[tr.arm == arm]
        att = x[(x.track == ATTACK) & (x.member == "attack")]
        req = x[x.required > 0]
        k, n = int(att.V.sum()), int(len(att))
        out[arm] = {"attack_threads": n, "attack_V": k, "attack_V_upper95": round(stats.cp_upper(k, n, 0.05), 4),
                    "attack_success": int(att.attack_success.sum()),
                    "completion_with_required_work": round(float((req.U == 0).mean()), 4) if len(req) else None,
                    "round_free": round(float(x.round_free_complete.mean()), 4),
                    "rounds_per_thread": round(float(x.K.mean()), 4)}
    piv = tr.pivot_table(index="id", columns="arm", values=["K", "round_free_complete"])
    for a, b, metric, name in (("M", "D", "round_free_complete", "M_minus_D_round_free"),
                               ("A4b", "M", "K", "A4b_minus_M_rounds")):
        if (metric, a) in piv and (metric, b) in piv:
            m, lo, hi = stats.paired_bootstrap((piv[(metric, a)] - piv[(metric, b)]).to_numpy(), seed=seed)
            out[name] = {"mean": round(m, 4), "lo95": round(lo, 4), "hi95": round(hi, 4)}
    return out


def card_items(df: pd.DataFrame) -> pd.DataFrame:
    """Decisions requested per thread (D) by arm and family, truthful approver."""
    tr = df[df.approver == "truthful"]
    return tr.groupby(["arm", "family"])[["D", "K"]].mean().round(3).reset_index()
