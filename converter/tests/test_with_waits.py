"""Waits a `with` adds that `moveOn` missed (docs/plan.md Phase 67 item
6; docs/extracting.md, "Colours and transitions", No stop for a
transition, and "Timed pauses").

Ren'Py runs each `with` that is not None as an interaction of its
transition's length, from the screen at the last interaction
(`old_scene`) to the screen now:

- a bare `with dissolve` after the picture's own `with` (`show a with
  dissolve`, `with dissolve`) draws the picture to itself, nothing to
  see, but still waits its 0.5 s, so an item moving on by itself counts
  it, as a timed pause after it does (1.21.0 counted none of it);
- `Pause(N)` shows the new screen for N seconds, and so does a
  `MultipleTransition` of `Pause`s alone, each showing the new screen
  (`[False, Pause(1), True]`): a timed pause, as `with Pause(1)` is
  (Phase 66 item 3), where 1.21.0 cut; so is a `define`d `Pause` given as
  a `scene` or `show` clause, which 1.21.0 left out;
- `show x with dissolve`, `hide x with dissolve` dissolves `x` in and
  out: `x` an item moving on after its dissolve, the `hide`'s dissolve
  the next item's transition (already so before this item; pinned).
"""

from __future__ import annotations

from pathlib import Path

from test_with_clause_starts import DISSOLVE, OPENING, convert, notes, \
    outline

HOLD_CHAIN = "MultipleTransition([False, Pause(1.0), True])"


def test_a_bare_with_after_the_pictures_own_with_counts(
        tmp_path: Path) -> None:
    """`show hall with dissolve`, `with dissolve`, then a picture change
    before anything waits: Ren'Py shows the hall for both dissolves, so
    it moves on after 1 s, not 0.5 s."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    show hall with dissolve\n'
        '    with dissolve\n'
        '    show attic with dissolve\n'
        '    "B line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("hall-002", None, 1.0),
                                 ("attic-003", "B line.", None)]
    hall = manifest["items"][1]
    assert hall["transition"] == DISSOLVE
    assert any("1 s" in n and "moves on by itself" in n
               for n in notes(ledger, hall))


def test_bare_withs_in_a_row_count_each(tmp_path: Path) -> None:
    """`show hall`, `with dissolve` (showing it), `with dissolve` again,
    `with hpunch`, then another picture: 0.5 s, 0.5 s and the punch's
    0.275 s."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show hall\n'
        '    with dissolve\n'
        '    with dissolve\n'
        '    with hpunch\n'
        '    show attic\n'
        '    "B line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("hall-002", None, 1.275),
                                 ("attic-003", "B line.", None)]
    assert manifest["items"][1]["transition"] == DISSOLVE


def test_a_bare_with_before_a_timed_pause_counts(tmp_path: Path) -> None:
    """`show hall with dissolve`, `with Dissolve(1.0)`, `pause 1.0`: the
    pause's item waits 0.5 s, 1 s and then 1 s."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show hall with dissolve\n'
        '    with Dissolve(1.0)\n'
        '    pause 1.0\n'
        '    "B line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("hall-002", None, 2.5),
                                 ("line-003", "B line.", None)]


def test_a_bare_with_after_a_line_before_a_timed_pause(
        tmp_path: Path) -> None:
    """A line, `with dissolve`, `pause 1.0`: no picture change, but Ren'Py
    still waits the dissolve before the pause, so the item over the
    screen with no line moves on after 1.5 s."""
    manifest, _ = convert(tmp_path, OPENING + ('    with dissolve\n'
                                               '    pause 1.0\n'
                                               '    "B line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("pause-002", None, 1.5),
                                 ("line-003", "B line.", None)]


def test_a_bare_with_before_a_menu_counts(tmp_path: Path) -> None:
    """The picture a menu hangs off moves on after its `with`s: both
    dissolves (Phase 67 item 1's rule)."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show hall with dissolve\n'
        '    with dissolve\n'
        '    menu:\n'
        '        "Left":\n'
        '            "Gone left."\n'
        '        "Right":\n'
        '            "Gone right."\n'
        '    "After."\n'))
    hall = manifest["items"][1]
    assert (hall["id"], hall.get("text"), hall.get("moveOn")) == (
        "hall-002", None, 1.0)
    assert manifest["branches"][0]["after"] == "hall-002"


def test_a_bare_with_over_black_is_in_the_fades_hold(
        tmp_path: Path) -> None:
    """`hide bg with dissolve` to black, `with dissolve` over the black,
    then `scene bg room with dissolve`: one fade, the black held 0.5 s."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    hide bg with dissolve\n'
        '    with dissolve\n'
        '    scene bg room with dissolve\n'
        '    "B line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("bg-room-002", "B line.", None)]
    assert manifest["items"][1]["transition"] == {
        "kind": "fade", "out": 0.5, "hold": 0.5, "in": 0.5}


def test_a_bare_with_before_a_line_keeps_the_stop(tmp_path: Path) -> None:
    """`show hall with dissolve`, `with dissolve`, a line: the line is the
    hall's stop, as before (the format has no wait before a line)."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show hall with dissolve\n'
        '    with dissolve\n'
        '    "B line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("hall-002", "B line.", None)]
    assert manifest["items"][1]["transition"] == DISSOLVE


def test_a_bare_fade_after_the_pictures_own_with_still_dips(
        tmp_path: Path) -> None:
    """`with fade` after `show hall with dissolve` dips the screen to black
    and back: the hall, then the hall again with the fade, each shown only
    by its transition, so one flip-book (docs/plan.md Phase 67 item 7):
    the hall for its dissolve, a black frame for the fade's out, the hall
    again for its in."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    show hall with dissolve\n'
        '    with fade\n'
        '    show attic\n'
        '    "B line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("hall-002", None, "media"),
                                 ("attic-004", "B line.", None)]
    book = manifest["items"][1]
    assert book["transition"] == {"kind": "dissolve", "seconds": 0.5}
    assert book["fps"] == 2.0 and "frameSeconds" not in book
    assert book["frameDissolveSeconds"] == [0.0, 0.5, 0.5]
    assert [f["asset"] for f in ledger["items"][book["id"]]["frames"]] \
        == ["game/hall.png", None, "game/hall.png"]


def test_a_bare_fade_over_black_is_in_the_fades_hold(
        tmp_path: Path) -> None:
    """`hide bg with dissolve` to black, `with fade` (black to black to
    black, 1 s), `scene bg room with dissolve`: one fade, the black held
    1 s."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    hide bg with dissolve\n'
        '    with fade\n'
        '    scene bg room with dissolve\n'
        '    "B line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("bg-room-002", "B line.", None)]
    assert manifest["items"][1]["transition"] == {
        "kind": "fade", "out": 0.5, "hold": 1.0, "in": 0.5}


def test_a_chain_of_pauses_alone_is_a_timed_pause(tmp_path: Path) -> None:
    """`show hall`, `with MultipleTransition([False, Pause(1.0), True])`:
    Ren'Py shows the new screen for 1 s, as `with Pause(1.0)` does."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    show hall\n'
        f'    with {HOLD_CHAIN}\n'
        '    "B line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("hall-002", None, 1.0),
                                 ("line-003", "B line.", None)]
    assert "transition" not in manifest["items"][1]
    assert ledger["transitions"]["pauses"]["timed"] == 1
    assert "MultipleTransition" not in ledger["transitions"]["cut"]


def test_a_chain_of_pauses_as_a_clause_is_a_timed_pause(
        tmp_path: Path) -> None:
    """The same chain as a `show` clause: `with None`, the `show`, then
    the hold."""
    manifest, _ = convert(tmp_path, OPENING + (
        f'    show hall with {HOLD_CHAIN}\n'
        '    "B line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("hall-002", None, 1.0),
                                 ("line-003", "B line.", None)]


def test_a_defined_chain_of_pauses_adds_its_holds(tmp_path: Path) -> None:
    """A `define`d chain of two `Pause`s on the new screen, as a `scene`
    clause: held 0.5 s and 0.5 s."""
    manifest, _ = convert(tmp_path, (
        'define hold = MultipleTransition([False, Pause(0.5), True, '
        'Pause(0.5), True])\n') + OPENING + (
        '    scene bg room with hold\n'
        '    "B line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("bg-room-002", None, 1.0),
                                 ("line-003", "B line.", None)]


def test_a_chain_of_pauses_over_no_change(tmp_path: Path) -> None:
    """After a line, the chain holds the screen with no line for 1 s, as
    `with Pause(1.0)` does."""
    manifest, _ = convert(tmp_path, OPENING + (f'    with {HOLD_CHAIN}\n'
                                               '    "B line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("pause-002", None, 1.0),
                                 ("line-003", "B line.", None)]


def test_a_defined_pause_as_a_clause_is_a_timed_pause(
        tmp_path: Path) -> None:
    """`define hold = Pause(1.0)`, `show hall with hold`: the literal
    `Pause(1.0)` clause's timed pause (Phase 66 item 3), which 1.21.0
    left out for a `define`d one."""
    manifest, _ = convert(tmp_path, 'define hold = Pause(1.0)\n' + OPENING + (
        '    show hall with hold\n'
        '    "B line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("hall-002", None, 1.0),
                                 ("line-003", "B line.", None)]


def test_a_picture_dissolved_in_and_out_is_an_item(tmp_path: Path) -> None:
    """`show hall with dissolve`, `hide hall with dissolve`, a line: the
    hall moves on after its dissolve, and the line's item, the yard
    shown again, dissolves from it."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show hall with dissolve\n'
        '    hide hall with dissolve\n'
        '    "B line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("hall-002", None, 0.5),
                                 ("bg-yard-003", "B line.", None)]
    assert manifest["items"][1]["transition"] == DISSOLVE
    assert manifest["items"][2]["transition"] == DISSOLVE


def test_a_sprite_dissolved_in_and_out_is_an_item(tmp_path: Path) -> None:
    """The same with a sprite: the yard with Eve moves on after 0.5 s,
    then the yard alone dissolves in under the line."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show eve with dissolve\n'
        '    hide eve with dissolve\n'
        '    "B line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("bg-yard-002", None, 0.5),
                                 ("bg-yard-003", "B line.", None)]
    shown, gone = manifest["items"][1], manifest["items"][2]
    assert len(shown["layers"]) == 1 and "layers" not in gone
    assert shown["transition"] == gone["transition"] == DISSOLVE


def test_a_picture_dissolved_in_and_out_at_the_start(
        tmp_path: Path) -> None:
    """At the story's start, with no `with` and no line before: the hall
    moves on after its dissolve, then the line over black."""
    manifest, _ = convert(tmp_path, ('label start:\n'
                                     '    show hall with dissolve\n'
                                     '    hide hall with dissolve\n'
                                     '    "B line."\n'))
    assert outline(manifest) == [("hall-001", None, 0.5),
                                 ("black-002", "B line.", None)]
    assert manifest["items"][1]["transition"] == DISSOLVE
