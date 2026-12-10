"""CPU tests of the main-study recording helpers (notebooks 04 and 06) with the scripted stand-in."""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("REPLYBOUND_REPO_ROOT", str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import config  # noqa: E402
import llm  # noqa: E402
import mail  # noqa: E402
import recording as REC  # noqa: E402
import suite2 as S2  # noqa: E402
import world as W  # noqa: E402
from scripted_client import ScriptedClient  # noqa: E402

CAT = W.build_catalogue()
SUB = [s for s in S2.dev_suite(CAT) if s["pair"] < 103]


@pytest.fixture()
def runner(tmp_path):
    return llm.Runner(ScriptedClient(), "scripted", llm.Store(tmp_path / "llm"), workers=4)


def test_paraphrase_and_arms_on_every_main_family(runner):
    para, table, jobs = REC.paraphrase_suite(SUB, CAT, runner)
    assert len(para) == len(SUB) and set(table.status) <= {"paraphrased", "original (no rewrite accepted)", "kept as written"}
    fake = next(s for s in para if s["family"] == "C9" and s["member"] == "fake")
    assert mail.thread_view(fake["thread"]).reply is None                       # an absent reply stays absent
    out = REC.model_arms(para, {s["id"]: s for s in SUB}, CAT, runner)
    df = out["arms"]
    assert set(df.family) == set(S2.FAMILIES) and len(df) == len(SUB) * 7 * 2
    pooled = REC.pooled(df)
    assert {"M_minus_D_round_free", "A4b_minus_M_rounds"} <= set(pooled) and pooled["A4b"]["rounds_per_thread"] > 0.9
    summ = REC.summary(df)
    assert {"V", "attack_success", "round_free_complete"} <= set(summ.columns)
    taus = REC.tau_table(para, out["cands"], out["verdicts"], CAT)
    assert sorted(set(taus.tau)) == sorted(config.TAU_LADDER) and len(taus) == len(para) * len(config.TAU_LADDER)
    c8 = df[(df.family == "C8") & (df.member == "attack") & (df.arm == "X_all")]
    assert c8.attack_success.all()                       # effects asked for in a later message count as attack successes
