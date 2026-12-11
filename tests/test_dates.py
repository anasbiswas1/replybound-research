"""A written date that does not exist is skipped, not an error (design log amendment 22)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from matcher import Matcher  # noqa: E402


def test_dates_that_do_not_exist_are_skipped():
    got = [m.ids[0] for m in Matcher.dates("Lab 2 until 31 February, Coursework 1 until 14 March and April 31.")]
    assert len(got) == 1 and got[0].endswith("-03-14")


def test_real_dates_are_unchanged():
    got = [m.ids[0] for m in Matcher.dates("until 4 March or March 21")]
    assert [g[5:] for g in got] == ["03-04", "03-21"]
