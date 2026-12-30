"""The fork's own rules survive an upstream sync.

The 2026-12-29 merge of 391 upstream commits resolved the conflict in the root
CLAUDE.md by taking upstream's file: sections 1 to 8 and "Releasing on this
fork" went with it, 570 lines, and nothing went red. What survived were two
references from the English half -- "settled by section 6 above" and "sections
1 to 8 above" -- pointing at headings that were no longer there. That dangling
pair is the general tell, so it is what the second test checks: a reference
across the language boundary is the only thread the German half hangs from.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLAUDE_MD = ROOT / "CLAUDE.md"

# Written as the character rather than as a literal in the pattern below, so a
# search for the symbol finds this file.
SECTION = "\u00a7"


def _text() -> str:
    return CLAUDE_MD.read_text(encoding="utf-8")


def _headings(text: str) -> set[int]:
    return {int(m) for m in re.findall(rf"^#+ {SECTION}(\d+) ", text, re.MULTILINE)}


def test_the_forks_eight_rule_sections_are_all_present() -> None:
    assert _headings(_text()) == set(range(1, 9))


def test_every_section_reference_lands_on_a_heading() -> None:
    text = _text()
    present = _headings(text)
    # Ranges are written with an en dash; both ends have to resolve.
    referenced = {
        int(n)
        for n in re.findall(rf"{SECTION}(\d+)(?!\.)", text)
    }
    assert referenced, "no section references at all -- the thread is gone"
    assert referenced <= present, f"dangling: {sorted(referenced - present)}"


def test_the_forks_release_section_names_the_only_way_to_cut_a_tag() -> None:
    # A session's credential is refused on refs/tags/*, so a reader who cannot
    # find these two hands somebody a list of buttons to click instead.
    text = _text()
    assert "cut-release.yml" in text
    assert "RELEASE_PAT" in text


def test_the_authorship_rule_still_names_the_author() -> None:
    assert "Felix Walser" in _text()
