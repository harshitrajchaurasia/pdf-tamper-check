import sys
from pathlib import Path

import fitz

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from tamper import compare  # noqa: E402

ORIGINAL = (ROOT / "docs/sample-original.pdf").read_bytes()
EDITED = (ROOT / "docs/sample-edited.pdf").read_bytes()


def test_same_file_is_clean():
    report = compare(ORIGINAL, ORIGINAL)
    assert not report["edited"] and not report["images"]


def test_edit_is_found_by_every_check():
    report = compare(ORIGINAL, EDITED)
    assert report["edited"]
    assert all(report["checks"].values()), report["checks"]
    assert any("$1,940.00" in f and "$7,940.00" in f for f in report["checks"]["Text"])


def test_each_changed_spot_gets_a_mark_and_a_closeup():
    report = compare(ORIGINAL, EDITED)
    assert report["checks"]["Appearance"] == ["Page 1 looks different in 2 places"]
    assert [page for page, before, after in report["closeups"] if before != after] == [1, 1]


def test_original_is_recovered_from_the_copy():
    assert compare(ORIGINAL, EDITED)["earlier"] == [ORIGINAL]


def test_full_rewrite_still_shows_the_text_change():
    """Saving as a new file removes the old version, but not the change."""
    rewritten = fitz.open(stream=EDITED, filetype="pdf").tobytes(garbage=4, deflate=True)
    report = compare(ORIGINAL, rewritten)
    assert not report["earlier"]
    assert report["checks"]["Text"] and report["checks"]["Appearance"]


def test_web_page_uses_the_same_checker():
    assert (ROOT / "docs/tamper.py").read_text() == (ROOT / "tamper.py").read_text()


def test_saving_again_is_not_called_an_edit():
    """Another program saving the original changes its bytes and dates, not what a reader sees."""
    saved = fitz.open(stream=ORIGINAL, filetype="pdf").tobytes(garbage=4, deflate=True)
    report = compare(ORIGINAL, saved)
    assert report["edited"] and not report["seen"]
    assert compare(ORIGINAL, EDITED)["seen"] and not compare(ORIGINAL, ORIGINAL)["seen"]
