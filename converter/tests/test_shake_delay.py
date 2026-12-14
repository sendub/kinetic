"""A shake after its item's transition (docs/plan.md Phase 67 item 10;
docs/content-format.md, "Shakes"; docs/extracting.md, "Colours and
transitions").

Ren'Py's `with` waits for its transition before the next statement runs,
and a statement's `with` clause is `with None`, the statement, `with t`.
So `show x with dissolve`, then `with hpunch`, dissolves x in and then
shakes it: the item carries the dissolve and a `shake` whose `delay` is
the dissolve's seconds (with anything the `with`s waited before the
punch). A punch that is the picture's own transition (`show x with
hpunch`, a lone `with hpunch`), or one a `ComposeTransition` runs inside
its transition, shakes as the item comes in: no `delay`. A
`MultipleTransition` runs its parts in turn, so a punch after a dissolve
in one starts after it.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_transition_stops import DISSOLVE, OPENING, convert, fade

HPUNCH = {"amplitude": 15, "axis": "x", "seconds": 0.275, "period": 0.1}
VPUNCH = {"amplitude": 10, "axis": "y", "seconds": 0.275, "period": 0.1}


def item_with(manifest: dict, text: str) -> dict:
    return next(item for item in manifest["items"]
                if item.get("text") == text)


# --- the shake after the dissolve ------------------------------------------

@pytest.mark.parametrize("show, transition, delay", [
    # A statement's `with` clause, then a `with` statement.
    ("    show bg room with dissolve\n    with hpunch\n", DISSOLVE, 0.5),
    # A bare `with` that gives the change its dissolve, then the punch.
    ("    scene bg room\n    with Dissolve(0.8)\n    with hpunch\n",
     {"kind": "dissolve", "seconds": 0.8}, 0.8),
    # A fade: out, hold and in all run before the punch.
    ("    scene bg room with fade\n    with hpunch\n",
     fade(0.5, 0.0, 0.5), 1.0),
    # A `with` drawing the screen to itself still waits (Phase 67 item 6).
    ("    show bg room with dissolve\n    with dissolve\n    with hpunch\n",
     DISSOLVE, 1.0),
    # A dissolve to black going on into the room's dissolve: one fade.
    ("    hide bg with dissolve\n    scene bg room with dissolve\n"
     "    with hpunch\n", fade(0.5, 0.0, 0.5), 1.0),
], ids=["clause", "statement", "fade", "two-withs", "through-black"])
def test_a_punch_after_the_dissolve_starts_after_it(
        tmp_path: Path, show: str, transition: dict, delay: float) -> None:
    manifest, _ = convert(tmp_path, OPENING + show + '    "Ouch."\n')
    ouch = item_with(manifest, "Ouch.")
    assert ouch["transition"] == transition
    assert ouch["shake"] == {**HPUNCH, "delay": delay}
    assert "moveOn" not in ouch


def test_a_say_statement_s_punch_comes_after_the_dissolve(
        tmp_path: Path) -> None:
    """`"Ouch!" with hpunch` runs the punch at the line's own interaction,
    after the `show`'s dissolve."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show bg room with dissolve\n'
        '    "Ouch." with vpunch\n'))
    ouch = item_with(manifest, "Ouch.")
    assert ouch["transition"] == DISSOLVE
    assert ouch["shake"] == {**VPUNCH, "delay": 0.5}


def test_a_timed_item_moves_on_after_the_dissolve_and_the_shake(
        tmp_path: Path) -> None:
    """`show eve with dissolve`, `with hpunch`, `show bob`: Eve's item
    moves on after 0.775 s, the shake from 0.5 s to its end."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show eve with dissolve\n'
        '    with hpunch\n'
        '    show bob\n'
        '    "Both."\n'))
    eve = manifest["items"][1]
    assert (eve.get("text"), eve["moveOn"]) == (None, 0.775)
    assert eve["transition"] == DISSOLVE
    assert eve["shake"] == {**HPUNCH, "delay": 0.5}
    assert eve["shake"]["delay"] + eve["shake"]["seconds"] == eve["moveOn"]
    assert "shake" not in item_with(manifest, "Both.")


def test_a_timed_pause_after_the_punch_counts_both(tmp_path: Path) -> None:
    manifest, _ = convert(tmp_path, OPENING + (
        '    scene bg room with dissolve\n'
        '    with vpunch\n'
        '    pause 1.0\n'
        '    "Later."\n'))
    room = manifest["items"][1]
    assert (room.get("text"), room["moveOn"]) == (None, 1.775)
    assert room["shake"] == {**VPUNCH, "delay": 0.5}


def test_a_punch_after_a_dissolve_in_one_multiple_transition(
        tmp_path: Path) -> None:
    """MultipleTransition runs its parts in turn: the punch after the
    0.4 s dissolve."""
    manifest, _ = convert(tmp_path, (
        'define punch_in = MultipleTransition([False, Dissolve(0.4), True, '
        'hpunch, True])\n') + OPENING + (
        '    scene bg room with punch_in\n'
        '    "Ouch."\n'))
    ouch = item_with(manifest, "Ouch.")
    assert ouch["transition"] == {"kind": "dissolve", "seconds": 0.4}
    assert ouch["shake"] == {**HPUNCH, "delay": 0.4}


# --- the shake as the item comes in -----------------------------------------

@pytest.mark.parametrize("show", [
    # The punch is the picture's own transition.
    "    show bg room with hpunch\n",
    "    scene bg room\n    with hpunch\n",
    # No picture change: the screen shakes as the line comes.
    "    with hpunch\n",
    # ComposeTransition runs the punch inside its dissolve.
    "    show bg room with ComposeTransition(dissolve, after=hpunch)\n",
    # The punch first, then the dissolve.
    "    scene bg room\n    with hpunch\n    with dissolve\n",
], ids=["clause", "statement", "no-change", "compose", "punch-first"])
def test_a_punch_that_is_the_transition_has_no_delay(
        tmp_path: Path, show: str) -> None:
    manifest, _ = convert(tmp_path, OPENING + show + '    "Ouch."\n')
    assert item_with(manifest, "Ouch.")["shake"] == HPUNCH


def test_a_punch_after_a_pause_shakes_the_next_item_at_once(
        tmp_path: Path) -> None:
    """The pause's item ends the dissolve's; the punch shakes the line's
    item as it comes."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show bg room with dissolve\n'
        '    pause 1.0\n'
        '    with hpunch\n'
        '    "Ouch."\n'))
    assert "shake" not in manifest["items"][1]
    assert item_with(manifest, "Ouch.")["shake"] == HPUNCH


def test_a_sprite_punched_in_after_the_scene_s_dissolve(
        tmp_path: Path) -> None:
    """`scene bg room with dissolve`, `show eve with vpunch`: the room is
    an item moving on after its dissolve, and Eve's item shakes as it
    comes in."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    scene bg room with dissolve\n'
        '    show eve with vpunch\n'
        '    "Ouch."\n'))
    room = manifest["items"][1]
    assert room["moveOn"] == 0.5 and "shake" not in room
    assert item_with(manifest, "Ouch.")["shake"] == VPUNCH
