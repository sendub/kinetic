"""A choice calling a label read before (docs/plan.md Phase 68 item 14c).

A label called with an argument whose `if` chain each call's value picks
(an award shown once per id, Phase 60 item 9k) is read in full at its
first call. A later call from a menu's choice reads the arm its own
value picks, which comes to the `return` the first call read: Ren'Py
goes on after this call, so the choice goes on to the menu's join as
any call does. Before, the walk stopped at that `return` as at content
read elsewhere, and the menu stayed linear, its choices read one after
the other.

Each case is a synthetic project extracted end to end, checked as
test_jump_menus checks its folders and walked to the end.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_jump_menus import LEAD, check_folder, detection, extract, shape

pytestmark = pytest.mark.browser

AWARD = (
    'label award(id):\n'
    '    if id == 1:\n'
    '        "Award one."\n'
    '    elif id == 2:\n'
    '        "Award two."\n'
    '    elif id == 3:\n'
    '        "Award three."\n'
    '    return\n')


def test_a_choice_calling_a_label_read_before_is_a_route(
        tmp_path: Path) -> None:
    out, manifest, ledger = extract(tmp_path, LEAD + (
        '    call award(1)\n'
        '    menu:\n'
        '        "Visit":\n'
        '            "You visit."\n'
        '            call award(2)\n'
        '        "Stay":\n'
        '            "You stay."\n'
        '    "The end."\n'
        '    return\n') + AWARD)
    assert shape(manifest) == [{
        "after": "Award one.",
        "routes": [("Visit", "You visit.", "Award two.", "continue"),
                   ("Stay", "You stay.", "You stay.", "continue")],
        "continuing": "Stay", "continueAt": "The end."}]
    # The chain is read once for each call.
    assert [d["result"] for d in detection(ledger)] == [
        "detected", "skipped", "skipped"]
    check_folder(tmp_path, out, manifest)


def test_each_choice_calling_it_again_meets_at_the_join(
        tmp_path: Path) -> None:
    out, manifest, _ledger = extract(tmp_path, LEAD + (
        '    call award(1)\n'
        '    menu:\n'
        '        "Visit":\n'
        '            "You visit."\n'
        '            call award(2)\n'
        '            "Back home."\n'
        '        "Stay":\n'
        '            "You stay."\n'
        '            call award(3)\n'
        '    "The end."\n'
        '    return\n') + AWARD)
    assert shape(manifest) == [{
        "after": "Award one.",
        "routes": [("Visit", "You visit.", "Back home.", "continue"),
                   ("Stay", "You stay.", "Award three.", "continue")],
        "continuing": "Stay", "continueAt": "The end."}]
    check_folder(tmp_path, out, manifest)


def test_a_call_from_a_choice_reads_the_label_whole_again(
        tmp_path: Path) -> None:
    """A label with no arm of its own for this call (no argument picking
    one) is read again whole (docs/plan.md Phase 69 item 9), and the choice
    goes on after it."""
    out, manifest, _ledger = extract(tmp_path, LEAD + (
        '    call chime\n'
        '    menu:\n'
        '        "Visit":\n'
        '            "You visit."\n'
        '            call chime\n'
        '        "Stay":\n'
        '            "You stay."\n'
        '    "The end."\n'
        '    return\n'
        'label chime:\n'
        '    "A chime."\n'
        '    return\n'))
    assert shape(manifest) == [{
        "after": "A chime.",
        "routes": [("Visit", "You visit.", "A chime.", "continue"),
                   ("Stay", "You stay.", "You stay.", "continue")],
        "continuing": "Stay", "continueAt": "The end."}]
    check_folder(tmp_path, out, manifest)
