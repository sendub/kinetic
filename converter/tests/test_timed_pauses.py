"""A timed pause is time, not a stop (docs/plan.md Phase 66 item 3;
docs/extracting.md, "Colours and transitions").

Ren'Py ends `pause N`, `renpy.pause(N)` and `with Pause(N)` by itself
after N seconds. The item such a pause shows moves on by itself
(`moveOn`): after a picture change, the picture's item, its `moveOn` the
transition a `with` ran before the pause plus the pause; over no picture
change (after a line), an item with no text over the picture on screen.
The line after it is said over the same picture. A bare `pause` or
`renpy.pause()` still waits for the reader, and so does a pause whose
time the converter cannot read or one longer than a minute.
"""

from __future__ import annotations

import json
import sys
import textwrap
from pathlib import Path

import pytest
from PIL import Image

from kinetic_extract.cli import main as cli_main
from kinetic_extract.parser import parse_project
from kinetic_extract.timeline import TimedPause, build_timeline
from test_jump_menus import ogg

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
import validate_content  # noqa: E402

IMAGES = ('image bg yard = "yard.png"\n'
          'image bg room = "room.png"\n'
          'image night = "#000"\n'
          'image eve = "eve.png"\n')
DISSOLVE = {"kind": "dissolve", "seconds": 0.5}
OPENING = ('label start:\n'
           '    scene bg yard\n'
           '    "The yard."\n')


def make_game(tmp: Path, script: str, sound: bool = False) -> Path:
    game = tmp / "proj" / "game"
    game.mkdir(parents=True)
    if sound:
        ogg(game / "door.ogg", 440)
    Image.new("RGB", (64, 36), "red").save(game / "yard.png")
    Image.new("RGB", (64, 36), "green").save(game / "room.png")
    Image.new("RGBA", (16, 30), (255, 255, 0, 255)).save(game / "eve.png")
    (game / "script.rpy").write_text(IMAGES + script, encoding="utf-8")
    return game


def convert(tmp: Path, script: str,
            sound: bool = False) -> tuple[dict, dict]:
    """(manifest, ledger) of ``script`` converted, after checking the
    folder validates."""
    make_game(tmp, script, sound)
    out = tmp / "out"
    assert cli_main([str(tmp / "proj"), str(out)]) == 0
    assert validate_content.validate_folder(out) == []
    return (json.loads((out / "manifest.json").read_text("utf-8")),
            json.loads((out / "build-ledger.json").read_text("utf-8")))


def outline(manifest: dict) -> list[tuple[str, str | None, object]]:
    """Each item's type, text and `moveOn` (None: a stop)."""
    return [(item["type"], item.get("text"), item.get("moveOn"))
            for item in manifest["items"]]


def notes(ledger: dict, item: dict) -> list[str]:
    return ledger["items"][item["id"]]["notes"]


PICTURE_THEN_PAUSE = [("image", "The yard.", None), ("image", None, 1.0),
                      ("text", "The room.", None)]


@pytest.mark.parametrize("pause", [
    "pause 1.0",
    "pause (1.0)",
    "pause 1",
    "$ renpy.pause(1.0)",
    "$ renpy.pause(delay=1.0)",
    "$ renpy.pause(1.0, predict=True)",
    "with Pause(1.0)",
    "$ renpy.with_statement(Pause(1.0))",
], ids=["pause", "pause-parens", "pause-int", "renpy-pause", "delay",
        "predict", "with-pause", "with-statement"])
def test_a_timed_pause_after_a_picture_change_moves_it_on(
        tmp_path: Path, pause: str) -> None:
    """The picture's item moves on after the pause; the line after it is
    said over the same picture, a `text` item."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    scene bg room\n'
        f'    {pause}\n'
        '    "The room."\n'))
    assert outline(manifest) == PICTURE_THEN_PAUSE
    room = manifest["items"][1]
    assert any("held by the timed pause at game/script.rpy:9 (1 s)" in n
               for n in notes(ledger, room))
    assert ledger["transitions"]["pauses"] == {
        "timed": 1, "hard": 0, "overNoChange": 0, "tooShort": 0,
        "unread": 0, "tooLong": 0, "onShowText": 0}


def test_a_hard_pause_is_timed_with_a_ledger_note(tmp_path: Path) -> None:
    """`hard=True` (Ren'Py lets no click end it): timed the same, noted;
    the player's Space still ends it."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    scene bg room\n'
        '    $ renpy.pause(0.5, hard=True)\n'
        '    "The room."\n'))
    assert outline(manifest)[1] == ("image", None, 0.5)
    assert any("a hard pause (hard=True)" in n
               for n in notes(ledger, manifest["items"][1]))
    assert ledger["transitions"]["pauses"]["hard"] == 1


def test_a_pause_in_a_python_block_is_read_at_its_top_level(
        tmp_path: Path) -> None:
    """A story `python:` block's own `renpy.pause(N)` waits where it
    stands, its other lines passed over (Phase 65 item 12b's rule); one
    inside control flow is passed over with them."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    scene bg room\n'
        '    python:\n'
        '        seen = True\n'
        '        renpy.pause(1.0)\n'
        '        if seen:\n'
        '            renpy.pause(5.0)\n'
        '    "The room."\n'))
    assert outline(manifest) == PICTURE_THEN_PAUSE


def test_a_with_pause_clause_shows_the_picture_then_holds_it(
        tmp_path: Path) -> None:
    """`scene x with Pause(N)` is `with None`, the scene, `with Pause(N)`:
    the picture shows at once, no transition, for N seconds."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    scene bg room with Pause(1.0)\n'
        '    "The room."\n'))
    assert outline(manifest) == PICTURE_THEN_PAUSE
    assert "transition" not in manifest["items"][1]
    assert ledger["transitions"]["cut"] == {}


def test_a_pause_after_a_line_holds_the_screen_with_no_line(
        tmp_path: Path) -> None:
    """Ren'Py shows the line, the reader clicks, then the pause holds the
    same screen for N seconds: an item with no text, no new media."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    pause 2.0\n'
        '    "Later."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("text", None, 2.0),
                                 ("text", "Later.", None)]
    held = manifest["items"][1]
    assert set(held) == {"id", "type", "moveOn"}
    assert held["id"].startswith("pause-")
    assert any("with no line for 2 s" in n for n in notes(ledger, held))
    assert ledger["transitions"]["pauses"]["overNoChange"] == 1


def test_a_story_opening_on_a_pause_shows_black(tmp_path: Path) -> None:
    manifest, _ = convert(tmp_path, (
        'label start:\n'
        '    pause 1.0\n'
        '    scene bg yard\n'
        '    "The yard."\n'))
    assert outline(manifest) == [("image", None, 1.0),
                                 ("image", "The yard.", None)]


def test_the_transition_before_the_pause_counts_too(tmp_path: Path) -> None:
    """`show x with dissolve` then `pause 1.0`: Ren'Py waits 0.5 s for the
    dissolve, then 1 s. `moveOn` counts from when the item shows, its
    transition included: 1.5."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    show eve with dissolve\n'
        '    pause 1.0\n'
        '    "Eve came in."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("image", None, 1.5),
                                 ("text", "Eve came in.", None)]
    eve = manifest["items"][1]
    assert eve["transition"] == DISSOLVE and len(eve["layers"]) == 1
    assert any("(1 s after 0.5 s of transition): moves on by itself after "
               "1.5 s" in n for n in notes(ledger, eve))


def test_a_transition_waiting_for_the_pause_runs_inside_it(
        tmp_path: Path) -> None:
    """`renpy.transition(dissolve)` runs at the next interaction, the
    pause itself, whose time it is part of: `moveOn` is the pause's."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    scene bg room\n'
        '    $ renpy.transition(dissolve)\n'
        '    pause 1.0\n'
        '    "The room."\n'))
    assert outline(manifest) == PICTURE_THEN_PAUSE
    assert manifest["items"][1]["transition"] == DISSOLVE


def test_a_fade_from_black_before_the_pause_counts_too(
        tmp_path: Path) -> None:
    """A dissolve to black folded into the next item's fade (item 2) ran
    before the pause as well."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    hide bg with dissolve\n'
        '    show night\n'
        '    scene bg room with dissolve\n'
        '    pause 1.0\n'
        '    "The room."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("image", None, 2.0),
                                 ("text", "The room.", None)]
    assert manifest["items"][1]["transition"] == {
        "kind": "fade", "out": 0.5, "hold": 0.0, "in": 0.5}


def test_a_pause_on_black_then_a_new_scene(tmp_path: Path) -> None:
    """A dissolve to black held by a pause is a timed black item; the
    next scene dissolves in from it: no stop on black."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    hide bg with dissolve\n'
        '    pause 1.0\n'
        '    scene bg room with dissolve\n'
        '    "The room."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("image", None, 1.5),
                                 ("image", "The room.", None)]
    assert manifest["items"][2]["transition"] == DISSOLVE


def test_a_pause_with_a_sound_plays_it_on_the_timed_item(
        tmp_path: Path) -> None:
    manifest, _ = convert(tmp_path, OPENING + (
        '    scene bg room\n'
        '    play sound "door.ogg"\n'
        '    pause 1.0\n'
        '    "The room."\n'), sound=True)
    assert outline(manifest) == PICTURE_THEN_PAUSE
    assert "audio" in manifest["items"][1]
    assert "audio" not in manifest["items"][2]


def test_pauses_in_a_row_are_timed_items_in_a_row(tmp_path: Path) -> None:
    """Pictures each held by a timed pause: one timed item each, a 0 s
    pause too, which Ren'Py shows for a frame. The 0 s pause keeps them
    apart: a run of pictures with a time each is one animation
    (docs/plan.md Phase 66 item 4, test_flip_books)."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    scene bg room\n'
        '    pause 0.04\n'
        '    scene bg yard\n'
        '    pause 0\n'
        '    scene bg room\n'
        '    pause 0.04\n'
        '    "The room."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("image", None, 0.04),
                                 ("image", None, 0.0),
                                 ("image", None, 0.04),
                                 ("text", "The room.", None)]


def test_timed_items_carry_their_pause_for_flip_books(tmp_path: Path) -> None:
    """Each record a timed pause holds names it (ItemRecord.paused), so
    docs/plan.md Phase 66 item 4 can find runs of them."""
    game = make_game(tmp_path, OPENING + (
        '    scene bg room\n'
        '    $ renpy.pause(0.04, hard=True)\n'
        '    "The room."\n'
        '    pause 1.0\n'
        '    "Later."\n'))
    parses, image_defs, characters, _sources = parse_project(game)
    result = build_timeline(parses, image_defs, characters, game)
    assert [r.paused for r in result.items] == [
        None,
        TimedPause(0.04, "game/script.rpy:9", hard=True),
        None,
        TimedPause(1.0, "game/script.rpy:11", still=True),
        None]


@pytest.mark.parametrize("pause", ["pause", "$ renpy.pause()",
                                   "$ renpy.pause(None)",
                                   "$ renpy.pause(hard=True)"])
def test_a_bare_pause_stays_a_stop(tmp_path: Path, pause: str) -> None:
    """With no time, Ren'Py waits for the reader: the picture is a bare
    stop, as before."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    scene bg room\n'
        f'    {pause}\n'
        '    scene bg yard\n'
        '    "The yard again."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("image", None, None),
                                 ("image", "The yard again.", None)]
    assert "pauses" not in ledger["transitions"]


def test_a_bare_pause_after_a_line_makes_no_item(tmp_path: Path) -> None:
    manifest, _ = convert(tmp_path, OPENING + (
        '    pause\n'
        '    "Later."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("text", "Later.", None)]


def test_a_defined_time_is_read_and_a_variable_one_stays_a_stop(
        tmp_path: Path) -> None:
    """A name a `define` gives a number is read; a variable is not: that
    pause waits for the reader, noted and counted."""
    manifest, ledger = convert(tmp_path, (
        'define flash = 0.25\n' + OPENING +
        '    scene bg room\n'
        '    pause flash\n'
        '    scene bg yard\n'
        '    $ renpy.pause(delay)\n'
        '    scene bg room\n'
        '    "The room."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("image", None, 0.25),
                                 ("image", None, None),
                                 ("image", "The room.", None)]
    assert any("its time 'delay' is not a number the converter reads" in n
               for n in notes(ledger, manifest["items"][2]))
    assert ledger["transitions"]["pauses"]["unread"] == 1


def test_a_very_long_pause_is_a_wait_for_the_reader(tmp_path: Path) -> None:
    """`pause 9999` stands for "wait for a click": a stop."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    scene bg room\n'
        '    pause 9999\n'
        '    scene bg yard\n'
        '    "The yard again."\n'))
    assert outline(manifest)[1] == ("image", None, None)
    assert ledger["transitions"]["pauses"]["tooLong"] == 1


def test_a_very_short_pause_over_no_change_makes_no_item(
        tmp_path: Path) -> None:
    """Under 0.05 s with nothing new on screen, the reader would see only
    the text box empty for a frame or two."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    pause 0.01\n'
        '    "Later."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("text", "Later.", None)]
    assert ledger["transitions"]["pauses"]["tooShort"] == 1


def test_a_pause_holding_a_show_text_line_keeps_the_line_a_stop(
        tmp_path: Path) -> None:
    """`show text` is a picture in Ren'Py, which the pause keeps on
    screen; here it is a line, and a line cannot move on by itself."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    show text "Later that night"\n'
        '    pause 1.0\n'
        '    hide text\n'
        '    scene bg room\n'
        '    "The room."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("text", "Later that night", None),
                                 ("image", "The room.", None)]
    assert ledger["transitions"]["pauses"]["onShowText"] == 1


def test_a_pause_is_a_place_flow_sees(tmp_path: Path) -> None:
    """A choice whose path is only a timed pause is the item of its own
    the choice needs: no line made of the choice's text."""
    manifest, _ = convert(tmp_path, OPENING + textwrap.indent(
        'menu:\n'
        '    "Wait":\n'
        '        pause 1.0\n'
        '    "Go":\n'
        '        "Going."\n'
        '"After."\n', "    "))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("text", None, 1.0),
                                 ("text", "Going.", None),
                                 ("text", "After.", None)]
    (decision,) = manifest["branches"]
    assert decision["routes"][0]["start"] == manifest["items"][1]["id"]


# --- a punch or a move before the pause (docs/plan.md Phase 66 item 5b) ---

HPUNCH = {"amplitude": 15, "axis": "x", "seconds": 0.275, "period": 0.1}
VPUNCH = {"amplitude": 10, "axis": "y", "seconds": 0.275, "period": 0.1}


@pytest.mark.parametrize("show", [
    "    scene bg room with hpunch\n",
    "    scene bg room\n    with hpunch\n",
], ids=["clause", "statement"])
def test_a_punch_before_the_pause_counts_too(tmp_path: Path,
                                             show: str) -> None:
    """`scene x with hpunch` then `pause 0.2`: Ren'Py's `with` waits
    0.275 s for the punch, then the pause runs, 0.475 s in all, so the
    shake ends before the line comes."""
    manifest, ledger = convert(tmp_path, OPENING + show + (
        '    pause 0.2\n'
        '    "The room."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("image", None, 0.475),
                                 ("text", "The room.", None)]
    room = manifest["items"][1]
    assert room["shake"] == HPUNCH and "transition" not in room
    assert any("(0.2 s after 0.275 s of transition): moves on by itself "
               "after 0.475 s" in n for n in notes(ledger, room))


def test_a_punch_after_a_line_then_a_pause(tmp_path: Path) -> None:
    """No picture change: `with vpunch` shakes the screen on show, then
    the pause holds it. The item with no text shakes and moves on after
    both."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    with vpunch\n'
        '    pause 1.0\n'
        '    "Later."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("text", None, 1.275),
                                 ("text", "Later.", None)]
    held = manifest["items"][1]
    assert held["shake"] == VPUNCH
    assert "shake" not in manifest["items"][2]
    assert any("with no line for 1.275 s" in n for n in notes(ledger, held))


def test_a_punch_makes_a_short_pause_long_enough_to_show(
        tmp_path: Path) -> None:
    """`with hpunch`, `pause 0.01` over no change: 0.285 s on screen in
    Ren'Py, an item carrying the shake, not too short to show."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    with hpunch\n'
        '    pause 0.01\n'
        '    "Later."\n'))
    assert outline(manifest)[1] == ("text", None, 0.285)
    assert manifest["items"][1]["shake"] == HPUNCH
    assert ledger["transitions"]["pauses"]["tooShort"] == 0


def test_a_move_before_the_pause_counts_too(tmp_path: Path) -> None:
    """`show eve at right with move` then `pause 1.0`: Ren'Py's move
    takes 0.5 s, then the pause: `moveOn` 1.5, the slide on Eve's
    layer."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show eve at left\n'
        '    "Eve."\n'
        '    show eve at right with move\n'
        '    pause 1.0\n'
        '    "Eve moved."\n'))
    assert outline(manifest)[2:] == [("image", None, 1.5),
                                     ("text", "Eve moved.", None)]
    moved = manifest["items"][2]
    assert "motion" in moved["layers"][0]


@pytest.mark.parametrize("define, seconds, shake", [
    # Ren'Py runs each part in turn: 0.5 s, then the punch's 0.275 s, so
    # the shake starts after the dissolve (Phase 67 item 10).
    ("MultipleTransition([False, Dissolve(0.5), True, hpunch, True])",
     1.775, {**HPUNCH, "delay": 0.5}),
    # Ren'Py waits for `trans` alone; the punch runs inside it.
    ("ComposeTransition(Dissolve(0.5), before=hpunch)", 1.5, HPUNCH),
], ids=["multiple", "compose"])
def test_a_chain_with_a_punch_counts_as_ren_py_runs_it(
        tmp_path: Path, define: str, seconds: float, shake: dict) -> None:
    manifest, _ = convert(tmp_path, (
        f'define punch_in = {define}\n' + OPENING +
        '    scene bg room with punch_in\n'
        '    pause 1.0\n'
        '    "The room."\n'))
    assert outline(manifest)[1] == ("image", None, seconds)
    room = manifest["items"][1]
    assert room["transition"] == DISSOLVE and room["shake"] == shake


def test_a_punch_with_no_pause_after_it_stays_a_stop(tmp_path: Path) -> None:
    """Item 2's rule is unchanged: a picture only a punch showed, then
    another picture before anything waits, is still a stop."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    scene bg room with hpunch\n'
        '    scene bg yard with dissolve\n'
        '    "The yard again."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("image", None, None),
                                 ("image", "The yard again.", None)]


def test_a_line_between_resets_the_punch(tmp_path: Path) -> None:
    """A punch before a line belongs to the line's wait, not to a pause
    after the line."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    with hpunch\n'
        '    "Ouch."\n'
        '    pause 1.0\n'
        '    "Later."\n'))
    assert outline(manifest)[1:3] == [("text", "Ouch.", None),
                                      ("text", None, 1.0)]
