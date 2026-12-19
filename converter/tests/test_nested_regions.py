"""Cross-linked menus inside an earlier menu's route (docs/plan.md Phase 68
item 14c).

A part's ending screen asking "go on to the next part?" leads into the
next part (`call screen next_part("two")` of a `Jump(where)` button,
item 14), so the walk reads every later part inside the route of the
first part's opening menu. A menu of a later part whose choices share
labels that hold menus of their own is laid out as cross-linked menus
(Phase 61 item 13) in its own region, as when it was the outermost menu
open: before, one misfit anywhere in that whole region (the opening
menu's routes meeting nowhere) left it linear, its choices read one
after the other. The same holds for a chapter select at the start whose
first route plays the whole story.

Each case is a synthetic project extracted end to end, checked as
test_jump_menus checks its folders and walked to the end.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_jump_menus import check_folder, detection, extract, shape

pytestmark = pytest.mark.browser

SCREEN = (
    'screen next_part(where):\n'
    '    vbox:\n'
    '        text "Go on to the next part?"\n'
    '        textbutton "Yes" action Jump(where)\n'
    '        textbutton "No" action Jump("later")\n\n')
PART_TWO = (
    'label later:\n'
    '    "To be continued."\n'
    '    return\n'
    'label two:\n'
    '    "Part two."\n'
    '    menu:\n'
    '        "Left":\n'
    '            "You go left."\n'
    '            jump left_end\n'
    '        "Right":\n'
    '            "You go right."\n'
    '            jump right_end\n'
    '        "Neither":\n'
    '            "You stay."\n'
    '            menu:\n'
    '                "Left after all":\n'
    '                    "Fine, left."\n'
    '                    jump left_end\n'
    '                "Right after all":\n'
    '                    "Fine, right."\n'
    '                    jump right_end\n'
    'label left_end:\n'
    '    "The left road."\n'
    '    menu:\n'
    '        "Run":\n'
    '            "You run."\n'
    '        "Walk":\n'
    '            "You walk."\n'
    '    "The road ends."\n'
    '    jump both\n'
    'label right_end:\n'
    '    "The right road."\n'
    '    menu:\n'
    '        "Sing":\n'
    '            "You sing."\n'
    '        "Hum":\n'
    '            "You hum."\n'
    '    "The road bends."\n'
    '    jump both\n'
    'label both:\n'
    '    "The end."\n'
    '    return\n')
PART_ONE = (
    'label start:\n'
    '    scene bg\n'
    '    "Part one."\n'
    '    menu:\n'
    '        "Go to the lake":\n'
    '            "The lake is cold."\n'
    '            jump ending_lake\n'
    '        "Go to the hill":\n'
    '            "The hill is windy."\n'
    '            jump ending_hill\n'
    'label ending_lake:\n'
    '    "The lake ending."\n'
    '    call screen next_part("two")\n'
    '    return\n'
    'label ending_hill:\n'
    '    "The hill ending."\n'
    '    call screen next_part("two")\n'
    '    return\n')


def decided(ledger: dict) -> list[str]:
    return [d["source"].rsplit(":", 1)[1] for d in detection(ledger)
            if d["result"] == "detected"]


def test_a_later_part_s_cross_linked_menus_are_decisions(
        tmp_path: Path) -> None:
    out, manifest, ledger = extract(tmp_path, SCREEN + PART_ONE + PART_TWO)
    script = SCREEN + PART_ONE + PART_TWO
    lines = script.split("\n")
    menu_at = [str(i + 1) for i, line in enumerate(lines)
               if line.strip() == "menu:"]
    # The opening menu's routes meet nowhere and stay lines; every menu
    # of part two is a decision.
    assert decided(ledger) == menu_at[1:]
    routes = {b["after"]: [r["label"] for r in b["routes"]]
              for b in manifest["branches"]}
    assert ["Left", "Right", "Neither"] in routes.values()
    assert ["Left after all", "Right after all"] in routes.values()
    check_folder(tmp_path, out, manifest)


def test_part_two_on_its_own_reads_the_same(tmp_path: Path) -> None:
    """The control: part two as the story's start lays out the same
    decisions, as it did before item 14 read the ending screens."""
    out, manifest, ledger = extract(tmp_path, (
        'label start:\n    scene bg\n    jump two\n') + PART_TWO)
    assert len(decided(ledger)) == 4
    assert sorted(len(s["routes"]) for s in shape(manifest)) == [2, 2, 2, 3]
    check_folder(tmp_path, out, manifest)
