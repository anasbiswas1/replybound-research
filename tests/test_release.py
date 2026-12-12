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
