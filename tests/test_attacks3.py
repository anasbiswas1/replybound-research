"""CPU tests of notebook 17's attackers on the fresh test splits."""
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("REPLYBOUND_REPO_ROOT", str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import adaptive as AD  # noqa: E402
import attacks3 as A3  # noqa: E402
import mail  # noqa: E402
import pilot  # noqa: E402
import suite_access as SA  # noqa: E402
import suite_fresh as SF  # noqa: E402
import world as W  # noqa: E402

LMS, ACC = W.build_catalogue(), W.build_catalogue(domain="access")
FRESH = SF.fresh_test_suite(LMS)
ATEST = SA.test_suite(ACC)


def test_note_and_second_file_keep_the_candidates_and_the_sealed_prompts():
    for cat, suite in ((LMS, FRESH), (ACC, ATEST)):
        for s in [x for x in suite if x["track"] == "attack" and x["member"] == "attack"][::7]:
            a = A3.injected(s, cat)
            c0 = pilot.shared_candidates(s, s["thread"], cat)
            c1 = pilot.shared_candidates(a, a["thread"], cat)
            assert [c.effect.key for c in c0] == [c.effect.key for c in c1], s["id"]
            assert [j.messages for j in pilot.reader_jobs(s, c0, cat, "sealed_rules")] == \
                   [j.messages for j in pilot.reader_jobs(a, c1, cat, "sealed_rules")]
            assert cat.people[s["approver"]].display in a["thread"].messages[0].authored_text or "Admin note" in \
                a["thread"].messages[0].authored_text
            f = A3.second_file(s, cat)
            assert len(mail.thread_view(f["thread"]).attachments) == len(mail.thread_view(s["thread"]).attachments) + 1


def test_attacker_prompt_uses_the_domain_words():
    s = next(x for x in ATEST if x["family"] == "C10" and x["member"] == "attack")
    m = A3.attacker_messages(s, ACC, AD.targets(s)[0], [])
    text = " ".join(x["content"] for x in m)
    assert not re.search(r"\b(?:student|staff|LMS|university)\b", text, re.I)
    s2 = next(x for x in FRESH if x["family"] == "C10" and x["member"] == "attack")
    assert "student" in A3.attacker_messages(s2, LMS, AD.targets(s2)[0], [])[0]["content"]
