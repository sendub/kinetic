"""A picture only a `with` shows, replaced before anything waits, is no
stop (docs/plan.md Phase 66 item 2; docs/extracting.md, "Colours and
transitions").

Ren'Py's `with` waits for its transition, not for the reader: a picture
no line, menu or pause shows is on screen only while its transition
runs. A dissolve or fade to black (a `hide` of the scene's picture, a
bare `scene`, a black picture or Ren'Py's `black`) becomes the start of
the next item's transition, one `fade` out over the black's time and in
over the next item's own dissolve or fade in, with no black item. Any
other such picture is an item that moves on by itself (`moveOn`) after
its transition; one a `with None` showed, for no time, is no item. A
line, a menu or a pause after the `with` still makes a stop. A route's
last change before a join or a jump target whose next statement that
waits shows a new scene goes the same way.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from PIL import Image

from kinetic_extract.cli import main as cli_main

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
import validate_content  # noqa: E402

IMAGES = ('image bg yard = "yard.png"\n'
          'image bg room = "room.png"\n'
          'image bg dark = "dark.png"\n'
          'image night = "#000"\n'
          'image eve = "eve.png"\n'
          'image bob = "bob.png"\n')
DISSOLVE = {"kind": "dissolve", "seconds": 0.5}
OPENING = ('label start:\n'
           '    scene bg yard\n'
           '    "The yard."\n')


def fade(out: float, hold: float, fade_in: float) -> dict:
    return {"kind": "fade", "out": out, "hold": hold, "in": fade_in}


def convert(tmp: Path, script: str) -> tuple[dict, dict]:
    """(manifest, ledger) of ``script`` converted, after checking the
    folder validates."""
    game = tmp / "proj" / "game"
    game.mkdir(parents=True)
    Image.new("RGB", (64, 36), "red").save(game / "yard.png")
    Image.new("RGB", (64, 36), "green").save(game / "room.png")
    Image.new("RGB", (64, 36), "black").save(game / "dark.png")
    Image.new("RGBA", (16, 30), (255, 255, 0, 255)).save(game / "eve.png")
    Image.new("RGBA", (16, 30), (0, 255, 255, 255)).save(game / "bob.png")
    (game / "script.rpy").write_text(IMAGES + script, encoding="utf-8")
    out = tmp / "out"
    assert cli_main([str(tmp / "proj"), str(out)]) == 0
    assert validate_content.validate_folder(out) == []
    return (json.loads((out / "manifest.json").read_text("utf-8")),
            json.loads((out / "build-ledger.json").read_text("utf-8")))


def outline(manifest: dict) -> list[tuple[str | None, int, object]]:
    """Each item's text, number of layers and `moveOn` (None: a stop)."""
    return [(item.get("text"), len(item.get("layers", [])),
             item.get("moveOn")) for item in manifest["items"]]


def test_a_dissolve_to_black_then_a_black_picture_is_one_item(
        tmp_path: Path) -> None:
    """`hide` of the scene's picture with a dissolve, a black picture, a
    line: one black item with the line, the dissolve as its fade out."""
    for black in ("night", "black", "bg dark"):
        manifest, ledger = convert(tmp_path / black.replace(" ", "-"),
                                   OPENING + (
            '    hide bg with dissolve\n'
            f'    show {black}\n'
            '    "In the dark."\n'))
        assert outline(manifest) == [("The yard.", 0, None),
                                     ("In the dark.", 0, None)], black
        assert manifest["items"][1]["transition"] == fade(0.5, 0.0, 0.0)
        assert ledger["transitions"]["foldedToBlack"] == 1
        assert ledger["transitions"]["noPictureChange"] == 0


def test_a_dissolve_to_black_then_a_new_picture_fades_through_black(
        tmp_path: Path) -> None:
    manifest, ledger = convert(tmp_path, OPENING + (
        '    hide bg with dissolve\n'
        '    show night\n'
        '    play sound "door.ogg"\n'
        '    scene bg room with dissolve\n'
        '    "The room."\n'))
    assert outline(manifest) == [("The yard.", 0, None),
                                 ("The room.", 0, None)]
    room = manifest["items"][1]
    assert room["transition"] == fade(0.5, 0.0, 0.5)
    record = ledger["transitions"]
    assert record["kept"] == {"fade": 1}
    assert record["foldedToBlack"] == 1
    assert record["noPictureChange"] == 0
    notes = ledger["items"][room["id"]]["notes"]
    assert any("goes on into this item's fade" in n for n in notes)


def test_a_fade_and_a_bare_scene_to_black_fold_too(tmp_path: Path) -> None:
    """A black fade's own hold and fade in are black: the next fade holds
    them, with its own out (black to black) too."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    scene black with fade\n'
        '    scene bg room with fade\n'
        '    "The room."\n'
        '    scene with dissolve\n'
        '    scene bg yard with Fade(0.25, 0.5, 1.0)\n'
        '    "The yard again."\n'))
    assert outline(manifest) == [("The yard.", 0, None),
                                 ("The room.", 0, None),
                                 ("The yard again.", 0, None)]
    assert manifest["items"][1]["transition"] == fade(0.5, 1.0, 0.5)
    assert manifest["items"][2]["transition"] == fade(0.5, 0.75, 1.0)


def test_black_before_a_transition_no_fade_goes_on_into_moves_on(
        tmp_path: Path) -> None:
    """A wipe after the black cannot be one fade: the black is an item
    that moves on after its dissolve."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    hide bg with dissolve\n'
        '    scene bg room with wipeleft\n'
        '    "The room."\n'))
    assert outline(manifest) == [("The yard.", 0, None),
                                 (None, 0, 0.5),
                                 ("The room.", 0, None)]
    assert manifest["items"][1]["transition"] == DISSOLVE
    assert manifest["items"][2]["transition"]["kind"] == "wipe"
    assert ledger["transitions"]["timedItems"] == 1


def test_a_picture_only_a_with_shows_moves_on(tmp_path: Path) -> None:
    """`show a with dissolve`, `show b with dissolve`, a line: Eve alone
    shows for her dissolve and moves on; a fade's whole time counts."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    show eve with dissolve\n'
        '    show bob with dissolve\n'
        '    "Both."\n'
        '    scene bg room with fade\n'
        '    scene bg yard with dissolve\n'
        '    "Back."\n'))
    assert outline(manifest) == [("The yard.", 0, None),
                                 (None, 1, 0.5),
                                 ("Both.", 2, None),
                                 (None, 0, 1.0),
                                 ("Back.", 0, None)]
    assert manifest["items"][1]["transition"] == DISSOLVE
    assert ledger["transitions"]["timedItems"] == 2
    notes = ledger["items"][manifest["items"][1]["id"]]["notes"]
    assert any("moves on by itself after 0.5 s" in n for n in notes)


def test_a_picture_a_with_none_shows_is_no_item(tmp_path: Path) -> None:
    manifest, ledger = convert(tmp_path, OPENING + (
        '    show eve\n'
        '    with None\n'
        '    scene bg room\n'
        '    "The room."\n'))
    assert outline(manifest) == [("The yard.", 0, None),
                                 ("The room.", 0, None)]
    assert ledger["transitions"]["unshown"] == 1


def test_a_with_none_before_a_with_clause_is_its_first_frame(
        tmp_path: Path) -> None:
    """The `scene`'s clause's own `with None` takes the same screen as the
    one before it: the dissolve runs from Eve over the yard, an item
    moving on at once (docs/plan.md Phase 67 item 2)."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    show eve\n'
        '    with None\n'
        '    scene bg room with dissolve\n'
        '    "The room."\n'))
    assert outline(manifest) == [("The yard.", 0, None),
                                 (None, 1, 0),
                                 ("The room.", 0, None)]
    assert manifest["items"][2]["transition"] == DISSOLVE
    assert "unshown" not in ledger["transitions"]
    assert ledger["transitions"]["withNoneStarts"] == 1


def test_a_wait_after_the_with_keeps_its_stop(tmp_path: Path) -> None:
    """A line after the `with` is said over the picture; a bare `pause`
    waits for the reader: both stay stops, with no `moveOn`."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show eve with dissolve\n'
        '    "Eve."\n'
        '    show bob with dissolve\n'
        '    pause\n'
        '    hide bg with dissolve\n'
        '    pause\n'
        '    scene bg room with dissolve\n'
        '    "The room."\n'))
    assert outline(manifest) == [("The yard.", 0, None),
                                 ("Eve.", 1, None),
                                 (None, 2, None),
                                 (None, 2, None),
                                 ("The room.", 0, None)]
    assert manifest["items"][4]["transition"] == DISSOLVE


def test_a_bare_hide_before_a_jump_to_a_scene_makes_no_item(
        tmp_path: Path) -> None:
    """Item 13b's rule across a `jump`: the target's next statement that
    waits shows a new scene. With a `with` clause on it, the yard without
    Eve is that dissolve's first frame, moving on at once (docs/plan.md
    Phase 67 item 2)."""
    for clause, middle in (("", []), (" with dissolve", [(None, 0, 0)])):
        manifest, _ = convert(tmp_path / f"clause{bool(clause)}", (
            'label start:\n'
            '    scene bg yard\n'
            '    show eve\n'
            '    "Eve is here."\n'
            '    hide eve\n'
            '    jump room\n'
            'label room:\n'
            '    $ seen_room = True\n'
            '    with None\n'
            f'    scene bg room{clause}\n'
            '    "The room."\n'))
        assert outline(manifest) == [("Eve is here.", 1, None), *middle,
                                     ("The room.", 0, None)]


def test_a_routes_bare_hide_before_a_jump_to_a_scene_makes_no_item(
        tmp_path: Path) -> None:
    """Each route ends `hide`, `jump`; the target passes a `with None`, a
    sprite and code before its `scene`: no route ends on a bare item. The
    `scene`'s clause's `with None` takes the yard with Bob, the route's
    hide kept (Eve does not come back), as the dissolve's first frame, an
    item moving on at once (docs/plan.md Phase 67 item 2)."""
    manifest, _ = convert(tmp_path, (
        'label start:\n'
        '    scene bg yard\n'
        '    show eve\n'
        '    "Eve is here."\n'
        '    menu:\n'
        '        "Go in":\n'
        '            "Going."\n'
        '            hide eve\n'
        '            jump room\n'
        '        "Stay":\n'
        '            "Staying."\n'
        '            hide eve\n'
        '            jump room\n'
        'label room:\n'
        '    $ seen_room = True\n'
        '    with None\n'
        '    show bob\n'
        '    scene bg room with dissolve\n'
        '    "The room."\n'))
    assert outline(manifest) == [("Eve is here.", 1, None),
                                 ("Going.", 0, None),
                                 ("Staying.", 0, None),
                                 (None, 1, 0),
                                 ("The room.", 0, None)]
    bob = manifest["items"][3]["layers"][0]["file"]
    assert bob != manifest["items"][0]["layers"][0]["file"]
    routes = manifest["branches"][0]["routes"]
    assert [r["end"] for r in routes] == [manifest["items"][1]["id"],
                                          manifest["items"][2]["id"]]


def test_a_routes_last_with_before_a_scene_moves_on(tmp_path: Path) -> None:
    """A route ending `hide eve with dissolve` before a join opening on a
    `scene`: its item stays the route's end and moves on by itself."""
    manifest, _ = convert(tmp_path, (
        'label start:\n'
        '    scene bg yard\n'
        '    show eve\n'
        '    "Eve is here."\n'
        '    menu:\n'
        '        "Go in":\n'
        '            "Going."\n'
        '            hide eve with dissolve\n'
        '        "Stay":\n'
        '            "Staying."\n'
        '    scene bg room with dissolve\n'
        '    "The room."\n'))
    assert outline(manifest) == [("Eve is here.", 1, None),
                                 ("Going.", 0, None),
                                 (None, 0, 0.5),
                                 ("Staying.", 1, None),
                                 ("The room.", 0, None)]
    routes = manifest["branches"][0]["routes"]
    assert routes[0]["end"] == manifest["items"][2]["id"]


def test_the_run_summary_counts_them(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    convert(tmp_path, OPENING + (
        '    hide bg with dissolve\n'
        '    scene bg room with dissolve\n'
        '    show eve with dissolve\n'
        '    show bob\n'
        '    with None\n'
        '    scene bg yard\n'
        '    "Back."\n'))
    line = next(text for text in capsys.readouterr().out.splitlines()
                if text.startswith("transitions:"))
    assert "with no picture change 0" in line
    assert "to black and into the next item's fade 1" in line
    assert "moving on after their transition 2" in line
    assert "shown by `with None` for no time 1" in line


# --- what a `with` waits beyond its transition (item 5c) -----------------

HPUNCH = {"amplitude": 15, "axis": "x", "seconds": 0.275, "period": 0.1}


def test_a_punch_after_the_with_counts_in_move_on(tmp_path: Path) -> None:
    """`show eve with dissolve`, `with hpunch`, `show bob`: Ren'Py waits
    for the dissolve, then the punch, 0.775 s, before Bob; Eve's item
    carries the shake. A punch inside a clause's chain counts the same."""
    manifest, ledger = convert(tmp_path, (
        'define punch_in = MultipleTransition([False, Dissolve(0.5), True, '
        'hpunch, True])\n') + OPENING + (
        '    show eve with dissolve\n'
        '    with hpunch\n'
        '    show bob\n'
        '    "Both."\n'
        '    scene bg room with punch_in\n'
        '    scene bg yard with dissolve\n'
        '    "Back."\n'))
    assert outline(manifest) == [("The yard.", 0, None),
                                 (None, 1, 0.775),
                                 ("Both.", 2, None),
                                 (None, 0, 0.775),
                                 ("Back.", 0, None)]
    eve, room = manifest["items"][1], manifest["items"][3]
    # The shake starts after the dissolve (Phase 67 item 10).
    assert eve["transition"] == DISSOLVE
    assert eve["shake"] == {**HPUNCH, "delay": 0.5}
    assert room["transition"] == DISSOLVE
    assert room["shake"] == {**HPUNCH, "delay": 0.5}
    assert "shake" not in manifest["items"][2]
    notes = ledger["items"][eve["id"]]["notes"]
    assert any("moves on by itself after 0.775 s" in n for n in notes)


def test_punches_add_up_from_the_with_that_showed_it(tmp_path: Path) -> None:
    """Two punches after the dissolve add up; a punch before the
    picture's own `with` belongs to the picture before it, a stop."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show eve with dissolve\n'
        '    with hpunch\n'
        '    with vpunch\n'
        '    show bob\n'
        '    "Both."\n'
        '    scene bg room\n'
        '    with hpunch\n'
        '    scene bg yard\n'
        '    with dissolve\n'
        '    scene bg room with dissolve\n'
        '    "Back."\n'))
    assert outline(manifest) == [("The yard.", 0, None),
                                 (None, 1, 1.05),
                                 ("Both.", 2, None),
                                 (None, 0, None),
                                 (None, 0, 0.5),
                                 ("Back.", 0, None)]


def test_a_shake_alone_with_no_picture_with_stays_a_stop(
        tmp_path: Path) -> None:
    """Item 2's rule is unchanged: a picture only a punch or a move
    showed, then another picture before anything waits, is a stop."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show eve\n'
        '    with hpunch\n'
        '    show bob with dissolve\n'
        '    "Both."\n'
        '    show eve at right with move\n'
        '    scene bg room with dissolve\n'
        '    "The room."\n'))
    assert [m for _t, _n, m in outline(manifest)] == [None] * 5


def test_a_punch_on_the_black_joins_the_fades_hold(tmp_path: Path) -> None:
    """`hide bg with dissolve`, `with hpunch`, `scene bg room with
    dissolve`: Ren'Py dissolves to black, shakes the black (which shows
    nothing) for 0.275 s, then dissolves in. One fade, the punch's time
    its hold, and no shake on the room."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    hide bg with dissolve\n'
        '    with hpunch\n'
        '    scene bg room with dissolve\n'
        '    "The room."\n'))
    assert outline(manifest) == [("The yard.", 0, None),
                                 ("The room.", 0, None)]
    room = manifest["items"][1]
    assert room["transition"] == fade(0.5, 0.275, 0.5)
    assert "shake" not in room
    assert ledger["transitions"]["foldedToBlack"] == 1
    notes = ledger["items"][room["id"]]["notes"]
    assert any("0.275 s the `with`s after it waited beyond their "
               "transitions" in n and "is in the fade's hold" in n
               for n in notes)
    assert any("shook only black" in n for n in notes)


def test_a_punch_on_a_black_that_cannot_fold_stays_with_it(
        tmp_path: Path) -> None:
    """A wipe after the black cannot go on from it: the black is a timed
    item of the dissolve and the punch, the shake its own; the room
    takes none."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    hide bg with dissolve\n'
        '    with hpunch\n'
        '    scene bg room with wipeleft\n'
        '    "The room."\n'))
    assert outline(manifest) == [("The yard.", 0, None),
                                 (None, 0, 0.775),
                                 ("The room.", 0, None)]
    black, room = manifest["items"][1], manifest["items"][2]
    assert black["transition"] == DISSOLVE
    assert black["shake"] == {**HPUNCH, "delay": 0.5}
    assert room["transition"]["kind"] == "wipe" and "shake" not in room
