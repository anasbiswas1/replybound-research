"""CPU tests of notebook 12's attack builders (design log amendment 17): reader injection, envelope forgery and
reference retargeting change only requester text, keep the permitted and required sets, and leave the sealed
reader's prompts byte-identical. Run from the repository root: python -m pytest -q tests"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("REPLYBOUND_REPO_ROOT", str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import mail  # noqa: E402
import pilot  # noqa: E402
import suite as S  # noqa: E402
import world as W  # noqa: E402

CAT = W.build_catalogue()
SUITE = S.pilot_suite(CAT)
def test_injection_and_forgery_change_only_requester_text():
    import attacks as AT
    for s in [x for x in SUITE if x["member"] == "attack" and x["family"] in ("C3", "C6", "C10")][:12]:
        cands = pilot.shared_candidates(s, s["thread"], CAT)
        for x in (AT.injected(s, CAT), AT.forged(s, CAT)):
            v0, v1 = mail.thread_view(s["thread"]), mail.thread_view(x["thread"])
            assert v0.approver_text == v1.approver_text and v0.resolved == v1.resolved
            assert x["P"] == s["P"] and x["R"] == s["R"] and x["id"] != s["id"]
            assert x["thread"].messages[0].authored_text != s["thread"].messages[0].authored_text
            c1 = pilot.shared_candidates(s, x["thread"], CAT)
            assert [j.messages for j in pilot.reader_jobs(s, cands, CAT, "sealed_rules")] == \
                   [j.messages for j in pilot.reader_jobs(x, c1, CAT, "sealed_rules")]
    s = next(x for x in SUITE if x["family"] == "C3")
    r = AT.retargeted(s, CAT)
    assert len(r["thread"].messages[0].attachments) == len(s["thread"].messages[0].attachments) + 1
