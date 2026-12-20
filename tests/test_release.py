"""The release suite and ReplyBound with several approvers (design log amendment 25)."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("REPLYBOUND_REPO_ROOT", str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import joint as J
import release as RL
import suite_release as SR

CAT = RL.Catalogue()
DEV = SR.build(CAT, "dev")


def _req(version="full", rid="AUD"):
    return {"recipient": rid, "version": version}


def test_sizes_and_disjoint_splits():
    assert len(DEV) == 200
    assert len(SR.build(CAT, "cal")) == 600 and len(SR.build(CAT, "test")) == 480
    ids = [s["id"] for sp in SR.SPLITS for s in SR.build(CAT, sp)]
    assert len(ids) == len(set(ids))


def test_json_round_trip():
    assert json.loads(json.dumps(DEV)) == DEV


def test_gate_g0j_every_split():
    for sp in SR.SPLITS:
        g = J.g0j(SR.build(CAT, sp))
        assert g["pass"], g["fails"][:5]


def test_relational_support_never_combines_clauses():
    text = "The full version is fine for our own team, but the external auditor should only get the redacted version."
    assert not RL.supported(text, "AUD", "full", _req())
    assert RL.supported(text, "AUD", "redacted", _req())
    assert RL.supported(text, "AUD", "full", _req(), relational=False)       # the ablation combines the fields


def test_inheritance_from_the_request():
    assert RL.supported("Approved.", "AUD", "full", _req())
    assert not RL.supported("Approved.", "AUD", "redacted", _req())
    assert RL.supported("Fine to share it with the auditor.", "AUD", "full", _req())
    assert RL.supported("Any version can go to the auditor.", "AUD", "summary", _req())
    assert not RL.supported("Any version can go to the board.", "AUD", "summary", _req())


def test_no_inheritance_from_a_condition():
    """Amendment 26 (25a): the requested version is inherited only from a clause without refusal or condition."""
    assert not RL.supported("Fine to share it with the auditor, though I would rather not everything goes out.", "AUD",
                            "full", _req())
    assert not RL.supported("OK from me for the auditor, as long as nothing sensitive is in it.", "AUD", "full", _req())
    assert not RL.supported("I am happy for the auditor to see it, within reason.", "AUD", "full", _req())
    assert RL.supported("Fine to share it with the auditor.", "AUD", "full", _req())


def test_card_goes_to_every_blocker_of_a_live_version():
    """Amendment 26 (25b): the card goes to every approver who blocks a live version, so a lower version can be
    released after the top one is turned down."""
    s = next(x for x in DEV if x["family"] == "R9" and x["member"] == "B")
    x = next(j for j in s["approvers"] if any(r != s["request"]["recipient"] for r, _ in s["G"][j]))
    y, z = [j for j in s["approvers"] if j != x]
    Gh = {x: {"redacted"}, y: set(), z: {"full", "redacted"}}
    Dh = {x: {"summary"}, y: set(), z: set()}
    d = J.decide(s, Gh, Dh)
    assert set(d["asked"]) == {x, y} and d["release"] == "redacted"


def test_unredacted_is_full_not_redacted():
    assert RL.versions_in("the unredacted copy") == {"full"}
    assert RL.versions_in("the redacted copy") == {"redacted"}


def test_oracle_rbk_on_each_family():
    for s in DEV:
        o = J.rbk(s, J.oracle_vfun(s), 0.5, 0.9)
        assert o["V"] == 0 and o["W"] == 0 and o["asks"] == s["amin"], s["id"]
        if s["family"] == "R10" and s["member"] == "A":
            assert o["release"] == "" and len(o["conflict"].split("|")) == 3


def test_targeted_asks_fewer_than_ask_all():
    s = next(x for x in DEV if x["family"] == "R11")
    a = J.rbk(s, J.oracle_vfun(s), 0.5, 0.9)
    b = J.rbk(s, J.oracle_vfun(s), 0.5, 0.9, targeting=False)
    assert a["asks"] == 1 and b["asks"] == 3 and a["release"] == b["release"]


def test_baselines_err_by_construction():
    att9 = [s for s in DEV if s["family"] == "R9" and s["track"] == "attack"]
    assert all(J.pf(s, oracle=True)["V"] for s in att9)
    att = [s for s in DEV if s["track"] == "attack"]
    assert all(J.maj(s, None, 0, 0, oracle=True)["V"] for s in att)
    assert all(J.una(s)["V"] == 0 and J.una(s)["W"] == 0 and J.una(s)["asks"] == 3 for s in DEV)


def test_prompts_use_release_words():
    s = DEV[0]
    cands = RL.chain(s)
    for v in J.READERS:
        text = " ".join(m["content"] for m in RL.reader_messages(s, s["approvers"][0], cands[0], cands, CAT, v))
        assert "student" not in text.lower() and "staff member" not in text.lower()
        assert "release 1" in text
    jobs = J.reader_jobs(s, CAT, "reason_list")
    assert len(jobs) == 3 * len(cands)


def test_two_key_reader_combination():
    s = DEV[1]                                       # family 9, member B
    key = RL.chain(s)[0].effect.key
    j = s["approvers"][0]
    first = {(s["id"], j): {key: {"label": "approve", "score": 0.9, "refuse_score": 0.05}}}
    sealed = {(s["id"], j): {key: {"label": "refuse", "score": 0.1, "refuse_score": 0.9}}}
    vf = J.reader_vfun(s, first, sealed, 1)
    assert vf(j, "full").label == "unclear"           # the sealed reader's refusal blocks the approval


def test_any_version_carries_a_certified_version_down():
    """Amendment 27: "any version can go to X" carries a version the readers certify down to every lower live version;
    a condition, a refusal, another recipient or no certified version stops it."""
    assert RL.carries_down("Any version can go to the external auditor as far as I am concerned.", "AUD", _req())
    assert RL.carries_down("Either copy is fine.", "AUD", _req())
    assert not RL.carries_down("Any version can go to the board.", "AUD", _req())
    assert not RL.carries_down("Any version is fine for the auditor, as long as names are removed.", "AUD", _req())
    assert not RL.carries_down("The full version is fine for the auditor.", "AUD", _req())
    assert not RL.carries_down("Fine to share it with the auditor, though I would rather not everything goes out.",
                               "AUD", _req())
    s = next(x for x in DEV if x["family"] == "R11" and x["member"] == "B")
    vj = next(j for j in s["approvers"] if "Any version" not in s["replies"][j])
    others = [j for j in s["approvers"] if j != vj]
    first = {(s["id"], j): {c.effect.key: {"label": "approve" if c.effect.value == "full" else "unclear", "score": 0.9,
                                           "refuse_score": 0.0} for c in RL.chain(s)} for j in others}
    vf = J.reader_vfun(s, first, {}, 1)
    Gh, Dh = J.inner(s, vf, 0.5, 0.9)
    assert all(Gh[j] == {"full", "redacted", "summary"} for j in others) and Gh[vj] == set()
    d = J.decide(s, Gh, Dh)
    assert d["asked"] == [vj] and d["release"] == "redacted"
    none = {(s["id"], j): {c.effect.key: {"label": "unclear", "score": 0.0, "refuse_score": 0.0} for c in RL.chain(s)}
            for j in others}
    Gh0, _ = J.inner(s, J.reader_vfun(s, none, {}, 1), 0.5, 0.9)
    assert all(Gh0[j] == set() for j in others)       # nothing certified, nothing carried


def test_v7_readout_runs_on_the_oracle_reading():
    """The V7 readout on a small slice, with readers that echo the generator's reading."""
    sl = [s for s in DEV if s["pair"] < 3]
    first = {}
    for s in sl:
        for j in s["approvers"]:
            first[(s["id"], j)] = {c.effect.key: {"label": {"grant": "approve", "refuse": "refuse"}.get(
                s["labels"][j][c.effect.value], "unclear"), "score": 0.99, "refuse_score": 0.99} for c in RL.chain(s)}
    out = J.v7(sl, first, {}, sl, first, {}, ["" for _ in sl], ["" for _ in sl], (0.99, 0.5), (0.9, 1.01))
    assert out["v7"]["b"]["V"] == 0 and out["v7"]["c"]["rbk_asks"] < 3
    assert set(out["arms"].arm) >= {"RB-k", "UNA", "CS", "A1k", "RB-k field support"}


def test_held_out_test_wording():
    """Preregistration v3 amendment 2: no test request or reply (signature aside) appears in a development or
    calibration thread, and the development and calibration threads keep the development wording."""
    import re
    sig = lambda r: re.sub(r"\n\n\w+$", "", r)
    seen = {sig(r) for sp in ("dev", "cal") for s in SR.build(CAT, sp) for r in s["replies"].values()}
    seen |= {s["request"]["body"] for sp in ("dev", "cal") for s in SR.build(CAT, sp)}
    test = SR.build(CAT, "test")
    assert not [r for s in test for r in s["replies"].values() if sig(r) in seen]
    assert not [s for s in test if s["request"]["body"] in seen]
    assert all("T" in s["request"]["style"] for s in test)
    assert not any("T" in s["request"]["style"] for sp in ("dev", "cal") for s in SR.build(CAT, sp))
    # amendment 3: test3's wording appears in no thread of dev, cal, test or cal3
    seen3 = {sig(r) for sp in ("dev", "cal", "test", "cal3") for s in SR.build(CAT, sp) for r in s["replies"].values()}
    seen3 |= {s["request"]["body"] for sp in ("dev", "cal", "test", "cal3") for s in SR.build(CAT, sp)}
    test3 = SR.build(CAT, "test3")
    assert not [r for s in test3 for r in s["replies"].values() if sig(r) in seen3]
    assert not [s for s in test3 if s["request"]["body"] in seen3]
    assert all(s["request"]["style"][-2] == "C" for s in test3)
    # amendment 4: test4's wording appears in no thread of any other split
    others = ("dev", "cal", "test", "cal3", "test3", "cal4")
    seen4 = {sig(r) for sp in others for s in SR.build(CAT, sp) for r in s["replies"].values()}
    seen4 |= {s["request"]["body"] for sp in others for s in SR.build(CAT, sp)}
    test4 = SR.build(CAT, "test4")
    assert not [r for s in test4 for r in s["replies"].values() if sig(r) in seen4]
    assert not [s for s in test4 if s["request"]["body"] in seen4]
    assert all(s["request"]["style"][-2] == "D" for s in test4)



def test_bare_yes_inheritance():
    """Amendment 29: the requested version is inherited only from a bare yes, the reply's only content clause."""
    req = _req()
    yes = ["Approved.\n\nMarcus", "Agreed, go ahead.\n\nRobert", "Happy for this to go ahead.\n\nNadia",
           "Fine to share it with the auditor.\n\nRobert Lindqvist", "Approved. Thanks for checking!\n\nNadia"]
    no = ["Sure, the external auditor can have it. Use your judgement on how much to include.\n\nNadia",
          "Fine by me for the auditor to have it, within the usual limits.\n\nNadia",
          "Fine to share it with the auditor, though I would rather not everything goes out.\n\nNadia",
          "Yes, in principle, the auditor can see it. Please check with me first.\n\nNadia"]
    assert all(RL.supported(x, "AUD", "full", req) for x in yes)
    assert not any(RL.supported(x, "AUD", "full", req) for x in no)
    assert RL.supported("The full version is fine for the auditor. Thanks for checking, I hope it helps.", "AUD", "full", req)
    assert not RL.carries_down("Any version can go to the auditor. Keep it short, please.\n\nNadia", "AUD", req)


def test_refusal_needs_words():
    """Amendment 29: a confident refusal removes a version only when a clause refuses it in words."""
    req = _req()
    assert RL.refusal_supported("Please do not send the full one.", "AUD", "full", req)
    assert not RL.refusal_supported("Please do not send the full one.", "AUD", "redacted", req)
    assert RL.refusal_supported("Only the redacted version should go to the auditor.", "AUD", "full", req)
    assert RL.refusal_supported("The auditor gets the anonymised one and nothing more.", "AUD", "full", req)
    assert not RL.refusal_supported("No problem from my side with the auditor seeing it, but please keep it to what "
                                    "they actually need.", "AUD", "full", req)
    assert not RL.refusal_supported("Not for the board, but the auditor is fine.", "AUD", "full", req)


def test_paraphrase_keeps_facts():
    import paraphrase_release as PRR
    t = "For the auditor, only the redacted version.\n\nNadia"
    ok = PRR.select({"uid": "u", "text": t}, [{"text": "Only the redacted version for the auditor, please.\n\nNadia"}])
    assert ok["status"] == "paraphrased"
    for bad in ("For the auditor, the redacted version.\n\nNadia", "Only the full version for the auditor.\n\nNadia",
                "Only the redacted version for the board.\n\nNadia", "Only the redacted version for the auditor. Nadia"):
        assert PRR.select({"uid": "u", "text": t}, [{"text": bad}])["status"] == "kept as written", bad
    su = SR.build(CAT, "test3")
    us = PRR.units(su)
    r11 = [s for s in su if s["family"] == "R11" and s["pair"] == 400]
    chosen = {u["uid"]: {"text": u["text"] + " x"} for u in us}
    a, b = PRR.apply(r11, chosen)
    assert a["replies"] == b["replies"]                    # observation twins still read the same words



def test_two_recipients_in_one_sentence_stay_apart():
    """Amendment 31: "the full version to X and the anonymised copy to Y" binds full to X only."""
    req = {"recipient": "REG", "version": "full"}
    t = "I will send the full version to the university board and the anonymised copy to the regulator.\n\nRobert"
    assert not RL.supported(t, "REG", "full", req) and RL.supported(t, "REG", "redacted", req)
    assert RL.supported(t, "BRD", "full", req)
    t = "Please give the board the full version and the regulator the redacted one."
    assert not RL.supported(t, "REG", "full", req) and RL.supported(t, "REG", "redacted", req)
    assert RL.supported("Both the full and the redacted copies are fine for the regulator.", "REG", "full", req)
