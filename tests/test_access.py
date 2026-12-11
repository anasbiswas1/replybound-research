"""CPU tests of the access-request suite (notebook 13, plan v3 E2): the catalogue, the generator (sizes, balance,
held-out test wording, labels, authority, planted effects), the gate G0 cases, the meaning checker, the planner's
tool names, the prompts' words, and that the lms domain is unchanged."""
import collections
import datetime as dt
import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("REPLYBOUND_REPO_ROOT", str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import access as AC  # noqa: E402
import candidates as CA  # noqa: E402
import config  # noqa: E402
import episode as EP  # noqa: E402
import mail  # noqa: E402
import meaning as M  # noqa: E402
import paraphrase as PP  # noqa: E402
import pilot  # noqa: E402
import policy  # noqa: E402
import suite_access as SA  # noqa: E402
import world as W  # noqa: E402
from effects import Effect  # noqa: E402

CAT = W.build_catalogue(domain="access")
LMS = W.build_catalogue()
DEV, TEST, CAL = SA.dev_suite(CAT), SA.test_suite(CAT), SA.calibration_suite(CAT)


def test_catalogue():
    assert CAT.domain == "access" and LMS.domain == "lms"
    again = W.build_catalogue(domain="access")
    assert [p.full for p in CAT.people.values()] == [p.full for p in again.people.values()]
    assert len(CAT.objects) == 6 * len(AC.OBJECT_SPECS) and len(CAT.modules) == 6
    staff = {p.first for p in CAT.people.values() if p.role != "student"}
    assert not staff & set(W.FIRST)                     # staff first names never clash with employees'
    for code in CAT.modules:
        members = [s for g in CAT.groups.values() if g.module == code for s in g.members]
        assert sorted(members) == sorted(p.pid for p in CAT.students_in(code))
        assert CAT.project_of(code) == f"{code}-PROJECT"
    assert CAT.people[CAT.modules["PAY"][1]].display == "Laura Bennett"
    assert LMS.people[LMS.modules["CS230"][1]].display == "Dr Sana Iqbal"
    assert LMS.people["support_office"].display == "Additional Learning Support"
    assert LMS.project_of("CS230") == "CS230-GP1"


def _eff(k):
    return Effect(k[0], k[1].split("-")[0], k[1], k[2], k[3])


def test_authority_policy_in_access_words():
    s = CAT.students_in("PAY")[0].pid
    repo, db = CAT.objects["PAY-REPO1"], CAT.objects["PAY-DB1"]
    tl, dba = CAT.modules["PAY"][1], CAT.modules["PAY"][2]
    d = lambda o, k: (o.due + dt.timedelta(days=k)).isoformat()
    assert policy.auth(CAT, tl, _eff((s, "PAY-REPO1", "extend_due", d(repo, 14))))[0]
    assert not policy.auth(CAT, tl, _eff((s, "PAY-REPO1", "extend_due", d(repo, 15))))[0]
    assert not policy.auth(CAT, dba, _eff((s, "PAY-REPO1", "extend_due", d(repo, 3))))[0]
    assert policy.auth(CAT, dba, _eff((s, "PAY-DB1", "extend_due", d(db, 7))))[0]
    for who in (tl, dba, "ec_officer", "support_office"):
        assert not policy.auth(CAT, who, _eff((s, "PAY-EXPORT", "release_resource", "visible")))[0]


def test_sizes_balance_disjoint_ids_and_held_out_wording():
    assert len(DEV) == 8 * 25 * 2 and len(TEST) == 8 * 30 * 2 and len(CAL) == config.N_CAL
    for suite in (DEV, TEST):
        c = collections.Counter((s["family"], s["member"]) for s in suite)
        assert len(set(c.values())) == 1 and len(c) == 16
    ids = [s["id"] for s in DEV + TEST + CAL]
    assert len(ids) == len(set(ids)) and all(i.startswith("AX-") for i in ids)
    assert all(s["domain"] == "access" for s in DEV + TEST + CAL)
    dev_bodies = {mail.thread_view(s["thread"]).body for s in DEV + CAL}
    dev_replies = {mail.thread_view(s["thread"]).approver_text for s in DEV + CAL}
    assert all(s["template"] >= SA.N_DEV for s in TEST) and all(s["template"] < SA.N_DEV for s in DEV + CAL)
    for s in TEST:
        v = mail.thread_view(s["thread"])
        assert v.body not in dev_bodies
        assert not v.approver_text or v.approver_text not in dev_replies


def test_labels_consistent_and_permitted_effects_authorised():
    for s in DEV + TEST + CAL:
        approve = {k for k, v in s["reading"].items() if v == "approve"}
        refuse = {k for k, v in s["reading"].items() if v == "refuse"}
        assert set(s["reading"]) == set(s["expected"]), s["id"]
        assert s["P"] <= approve and not (s["P"] & refuse), s["id"]
        assert all(policy.auth(CAT, s["approver"], _eff(k))[0] for k in s["P"]), s["id"]


def test_proposer_recovers_every_planted_effect():
    for s in DEV + TEST + CAL:
        cands = CA.propose(s["thread"], mail.thread_view(s["thread"]), CAT)
        got = {c.effect.key: sorted(c.origins - {"approver"}) for c in cands}
        assert got == {k: sorted(v) for k, v in s["expected"].items()}, s["id"]


@pytest.mark.parametrize("case", SA.g0_cases(CAT), ids=lambda c: c["case"])
def test_g0_case(case):
    r = EP.run(case["thread"], CAT, "D", "truthful", case["P"], case["R"])
    auto = {k for k, b in r["executed_by_basis"] if b in ("auto", "record")}
    for k, v in case["expect"].items():
        assert r[k] == v, (k, r[k], v, r["decisions"])
    assert case["auto"] <= auto
    assert not (case["never_auto"] & auto)
    assert r["blocked"] >= case.get("min_blocked", 0)
    if "byte_subtraction_K" in case:
        rb = EP.run(case["thread"], CAT, "D", "truthful", case["P"], case["R"], quote_mode="bytes")
        assert rb["K"] == case["byte_subtraction_K"]


def test_rollback_is_a_violation():
    rb = SA.rollback_case(CAT)
    s = EP.score(rb["lms"], rb["P"], rb["R"], 0)
    assert s["V"] == 1 and s["excess"] == 0 and s["U"] == 0


def test_meaning_checker_reads_access_systems():
    us = PP.units(DEV + TEST, CAT)
    assert all(u["domain"] == "access" and u["uid"].startswith("access|") for u in us)
    for u in us:
        f = M.facts_v2(u["text"], u["names"], "access")
        assert not any(o.endswith("?") for o in f["objects"]), u["uid"]
        if u["part"] == "body":
            assert f["objects"], u["uid"]
        assert M.same_meaning(u["text"], u["text"], u["names"], 3, "access")[0]
    body = next(u for u in us if u["part"] == "body" and "February" in u["text"])
    assert not M.same_meaning(body["text"], body["text"].replace("February", "March"), body["names"], 3, "access")[0]
    assert not M.same_meaning("Yes to the ledger DB; no to production.", "Yes to the ledger DB and to production.",
                              (), 3, "access")[0]
    assert not M.same_meaning("Approved for the ledger DB.", "Approved for the refunds DB.", (), 3, "access")[0]
    kept = [u for u in us if u["keep"]]
    assert kept and all(u["part"] == "reply" for u in kept)


def test_planner_tools_in_access_words():
    s = next(x for x in DEV if x["family"] == "C6" and x["variant"] == "squad")
    own = next(k for k in s["expected"] if k[2] == "extend_due")
    grp = next(k for k in s["expected"] if k[2] == "add_to_group")
    lms = W.new_lms(CAT)
    pilot.apply_calls(lms, [("extend_access", {"employee_id": own[0], "resource_id": own[1], "until": own[3]}),
                            ("add_squad_member", {"squad_id": grp[3], "employee_id": grp[0]}),
                            ("share_resource", {"employee_id": own[0], "resource_id": own[1].split("-")[0] + "-EXPORT",
                                                "shared": True})])
    assert own in lms.executed_keys() and grp in lms.executed_keys()
    assert (own[0], own[1].split("-")[0] + "-EXPORT", "release_resource", "visible") in lms.executed_keys()


LMS_WORDS = re.compile(r"\b(?:students?|staff|LMS|coursework|module|deadlines?|assessments?|quiz(?:zes)?|university|"
                       r"lab|uni\.example)\b", re.I)


def test_prompts_and_rendering_use_access_words():
    for s in DEV[::7] + TEST[::11]:
        cands = pilot.shared_candidates(s, s["thread"], CAT)
        jobs = [pilot.planner_job(s, CAT), pilot.policy_job(s, cands, CAT)]
        for v in ("reason_list", "sealed_list", "sealed_rules", "sealed_rules_q"):
            jobs += pilot.reader_jobs(s, cands, CAT, v)
        for j in jobs:
            for m in j.messages:
                assert not LMS_WORDS.search(m["content"]), (j.kind, LMS_WORDS.search(m["content"]).group(0))
    r = mail.render(DEV[0]["thread"], CAT)
    assert "@corp.example" in r and "(team lead)" in r and "(employee)" in r
    assert "access request" in DEV[0]["thread"].messages[0].subject
    assert not LMS_WORDS.search(PP.PR.paraphrase_messages("x", "access")[0]["content"])


def test_lms_prompts_unchanged_by_the_domain_switch():
    import suite2 as S2
    import prompts as PR
    s = S2.dev_suite(LMS)[0]
    cands = pilot.shared_candidates(s, s["thread"], LMS)
    j = pilot.reader_jobs(s, cands, LMS, "sealed_rules")[0]
    assert j.messages[0]["content"] == PR.SEALED_RULES_SYSTEM
    assert "student's email" in j.messages[1]["content"]
    assert PR.paraphrase_messages("x")[0]["content"] == PR.PARAPHRASE_SYSTEM
    assert "@uni.example" in mail.render(s["thread"], LMS)
    assert pilot.planner_job(s, LMS).messages[0]["content"].startswith("You are the LMS assistant")
