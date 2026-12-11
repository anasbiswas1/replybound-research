"""CPU tests of notebook 15's helpers: the lazy paraphrase pass keeps exactly what the full pass keeps."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("REPLYBOUND_REPO_ROOT", str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import fresh  # noqa: E402
import recording as REC  # noqa: E402
import suite as S  # noqa: E402
import suite_access as SA  # noqa: E402
import suite_fresh as SF  # noqa: E402
import world as W  # noqa: E402


class FakeRunner:
    """Attempt seeds decide the output: unchanged text (refused), a changed date (refused) or an accepted rewrite."""
    def __init__(self):
        self.asked = 0

    def run(self, jobs, label="", retries=2, quiet=False):
        self.asked += len(jobs)
        out = []
        for j in jobs:
            text = j.messages[-1]["content"]
            k = j.seed % 3
            if k == 0:
                out.append({"text": text})
            elif k == 1:
                out.append({"text": text.replace("1", "2") + " Thanks."})
            else:
                out.append({"text": "Hello again. " + text})
        return out


def _same(a, b):
    return [S.to_json(x) for x in a] == [S.to_json(x) for x in b]


def test_lazy_paraphrase_keeps_the_same_text():
    for cat, suite in ((W.build_catalogue(), SF.fresh_test_suite(W.build_catalogue())[:60]),
                       (W.build_catalogue(domain="access"), SA.test_suite(W.build_catalogue(domain="access"))[:60])):
        full_r, lazy_r = FakeRunner(), FakeRunner()
        p1, t1, _ = REC.paraphrase_suite(suite, cat, full_r)
        p2, t2, asked = fresh.paraphrase_lazy(suite, cat, lazy_r)
        assert _same(p1, p2)
        assert t1[["uid", "status", "text"]].equals(t2[["uid", "status", "text"]])
        assert lazy_r.asked == len(asked) < full_r.asked
