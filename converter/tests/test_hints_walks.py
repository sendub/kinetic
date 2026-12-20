"""The hints file's keys, walked to the end (docs/plan.md Phase 68 item
13; what each key does is test_hints.py).

Each case converts with `kinetic extract --hints FILE`, validates
`--strict` with nothing printed, assembles, and `kinetic check --steps
all` walks it to the story's end with exit 0: Play all routes plays every
route once, so an item no walk shows would be exit 3.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import test_hints as hinted
from test_settings_editions import project
from test_settings_walks import FIXTURES, _walk

pytestmark = pytest.mark.browser

# name -> (a fixture's name or a synthetic script, the hints file).
CASES = {
    "kept_and_chain": ("closed_room", {
        "interleave": {"by": "chain"},
        "decisions": {"menu-cabin_cards-61": {"prompt": "Cards?"}}}),
    "kept_refusal": ("closed_room", {
        "scenes": {"keep": ["cabin_door:89"]},
        "classes": {"book_reads": "progress"}}),
    "pins_and_drops": ("parallel_chains", {
        "interleave": {"pins": [{"scene": "bram_1", "after": "ana_2"}]},
        "scenes": {"drop": ["ana_3"], "keep": ["cafe"]}}),
    "versions": ("switches", {"versions": {"drop": [{"side":
                                                     "smugglers"}]}}),
    "board_words": ("job_board", {"decisions": {"game/script.rpy:41": {
        "prompt": "Which job today?",
        "labels": {"Garden work": "Weed the garden"}}}}),
    "roll_and_rule": (hinted.ROLL, {
        "branchRule": "pictures",
        "outcomes": {"game/script.rpy:22": "game/script.rpy:24"}}),
    "no_adapter": ("closed_room", {"adapter": "none"}),
}


@pytest.mark.parametrize("name", sorted(CASES))
def test_hinted_walks_to_the_end(name: str, tmp_path: Path) -> None:
    where, hints = CASES[name]
    game = FIXTURES / where if "\n" not in where \
        else project(tmp_path, "p", where)
    _walk([game], hints, tmp_path)


def test_a_later_build_following_an_if_chain_walks(tmp_path: Path) -> None:
    later = project(tmp_path, "later", hinted.QUESTION)
    _walk([FIXTURES / "meter", later], {"entry": {"follows": [
        {"question": "ep2:game/script.rpy:5",
         "decision": "ep1:game/script.rpy:77"}]}}, tmp_path)
