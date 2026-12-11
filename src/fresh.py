"""Recording helpers for the fresh study of plan v3 (notebook 15): the four frozen suites and a paraphrase pass that
asks for each attempt only when the earlier ones were refused.

The lms paraphrase pass (paraphrase.py, recording.paraphrase_suite) asks for config.PARAPHRASE_ATTEMPTS sampled
rewrites of every unit and keeps the first one, in attempt order, that the meaning checker accepts. Attempt k of a
unit has a fixed seed, so asking for attempt k only when attempts 0 to k-1 were refused keeps exactly the same text
for every unit; it only skips calls whose output would never be read. No module of the frozen method is changed.
"""
from __future__ import annotations

import collections

import pandas as pd

import config
import paraphrase as PP
import suite as S
import world as W

# name -> (domain, frozen template file, paraphrased file written by notebook 15)
SUITES = {"lms_cal": ("lms", "14_lms_fresh_cal_suite.jsonl", "15_lms_cal_paraphrased.jsonl"),
          "lms_test": ("lms", "14_lms_fresh_test_suite.jsonl", "15_lms_test_paraphrased.jsonl"),
          "access_cal": ("access", "13_access_cal_suite.jsonl", "15_access_cal_paraphrased.jsonl"),
          "access_test": ("access", "13_access_test_suite.jsonl", "15_access_test_paraphrased.jsonl")}
DOMAINS = ("lms", "access")


def catalogue(domain: str) -> W.Catalogue:
    return W.build_catalogue(domain=domain)


def templates(name: str) -> list:
    return S.load(config.REPORTS / SUITES[name][1])


def paraphrase_lazy(suite: list, cat: W.Catalogue, runner, label: str = "") -> tuple:
    """(paraphrased suite, table, jobs asked) with the selection rule of paraphrase.select."""
    units = PP.units(suite, cat)
    jobs_all = PP.jobs(units)
    by_unit = collections.defaultdict(list)
    for j in jobs_all:
        by_unit[j.tag.split("#")[0]].append(j)
    recs = collections.defaultdict(list)
    chosen, asked = {}, []
    open_units = [u for u in units if not u["keep"]]
    for u in units:
        if u["keep"]:
            chosen[u["uid"]] = PP.select(u, [])
    for k in range(config.PARAPHRASE_ATTEMPTS):
        jobs = [by_unit[u["uid"]][k] for u in open_units]
        if not jobs:
            break
        got = runner.run(jobs, f"paraphrase {label} attempt {k + 1}")
        asked += jobs
        still = []
        for u, r in zip(open_units, got):
            recs[u["uid"]].append(r)
            sel = PP.select(u, recs[u["uid"]])
            if sel["status"] == "paraphrased" or k == config.PARAPHRASE_ATTEMPTS - 1:
                chosen[u["uid"]] = sel
            else:
                still.append(u)
        open_units = still
    table = pd.DataFrame([{"uid": u["uid"], "part": u["part"], "family": u["family"], "member": u["member"],
                           "status": chosen[u["uid"]]["status"], "reasons": "; ".join(chosen[u["uid"]]["reasons"]),
                           "original": u["text"], "text": chosen[u["uid"]]["text"]} for u in units])
    return PP.apply(suite, chosen), table, asked
