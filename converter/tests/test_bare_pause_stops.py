"""A pause that waits for the reader keeps its stop (docs/plan.md Phase 67
item 1b; docs/extracting.md, "Colours and transitions").

A bare `pause` or `renpy.pause()` (and a pause whose time the converter
cannot read, or one longer than a minute) waits for a click on the
screen as it is, with no line. The picture changed since the last stop
is its own item there, a stop with no text, and the line after it is
said over the same picture, a `text` item. With no change since the last
stop (after a line, or at a route's start over its menu's picture) the
pause makes no item: Ren'Py waits a click on the screen the reader
already stopped on.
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
          'image eve = "eve.png"\n')
OPENING = ('label start:\n'
           '    scene bg yard\n'
           '    "The yard."\n')
# The picture alone at the pause, a stop; the line after it over it.
PICTURE_THEN_LINE = [("image", "The yard.", None), ("image", None, None),
                     ("text", "A line.", None)]


def convert(tmp: Path, script: str) -> tuple[dict, dict]:
    """(manifest, ledger) of ``script`` converted, after checking the
    folder validates."""
    game = tmp / "proj" / "game"
    game.mkdir(parents=True)
    Image.new("RGB", (64, 36), "red").save(game / "yard.png")
    Image.new("RGB", (64, 36), "green").save(game / "room.png")
    Image.new("RGBA", (16, 30), (255, 255, 0, 255)).save(game / "eve.png")
    (game / "script.rpy").write_text(IMAGES + script, encoding="utf-8")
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


def file_of(manifest: dict, index: int) -> str:
    return manifest["items"][index]["file"]


@pytest.mark.parametrize("pause", [
    "pause",
    "$ renpy.pause()",
    "$ renpy.pause(None)",
    "$ renpy.pause(hard=True)",
    "python:\n        renpy.pause()",
], ids=["pause", "renpy-pause", "none", "hard", "python-block"])
def test_a_shown_picture_is_its_own_stop_at_the_pause(
        tmp_path: Path, pause: str) -> None:
    """`show`, a bare pause, a line: Ren'Py stops on the room alone, then
    says the line over it."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    show bg room\n'
        f'    {pause}\n'
        '    "A line."\n'))
    assert outline(manifest) == PICTURE_THEN_LINE
    stop = manifest["items"][1]
    assert file_of(manifest, 1) != file_of(manifest, 0)
    assert "transition" not in stop
    assert any("waits for the reader on this picture" in n
               for n in notes(ledger, stop))
    assert ledger["transitions"]["pauseStops"] == 1
    assert "pauses" not in ledger["transitions"]


def test_a_scene_then_a_pause_is_its_own_stop(tmp_path: Path) -> None:
    manifest, ledger = convert(tmp_path, OPENING + (
        '    scene bg room\n'
        '    pause\n'
        '    "A line."\n'))
    assert outline(manifest) == PICTURE_THEN_LINE
    assert ledger["transitions"]["pauseStops"] == 1


def test_a_picture_shown_with_a_dissolve_then_a_pause_keeps_it(
        tmp_path: Path) -> None:
    """The dissolve runs into the stop on the room; the line is said over
    it with no transition of its own."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show bg room with dissolve\n'
        '    pause\n'
        '    "A line."\n'))
    assert outline(manifest) == PICTURE_THEN_LINE
    assert manifest["items"][1]["transition"] == {"kind": "dissolve",
                                                  "seconds": 0.5}
    assert "transition" not in manifest["items"][2]


def test_a_sprite_shown_then_a_pause_is_its_own_stop(tmp_path: Path) -> None:
    """A sprite over the picture the reader stopped on is a change: the
    yard with Eve is a stop, the line said over it."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show eve\n'
        '    pause\n'
        '    "A line."\n'))
    assert outline(manifest) == PICTURE_THEN_LINE
    assert manifest["items"][1]["layers"]


@pytest.mark.parametrize("pause", ["pause how_long", "pause 100"],
                         ids=["unread", "too-long"])
def test_a_pause_kept_as_a_stop_is_its_own_stop_too(
        tmp_path: Path, pause: str) -> None:
    """A time the converter cannot read, or one over a minute, waits for
    the reader as a bare pause does."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    show bg room\n'
        f'    {pause}\n'
        '    "A line."\n'))
    assert outline(manifest) == PICTURE_THEN_LINE
    assert ledger["transitions"]["pauseStops"] == 1


def test_a_line_then_a_pause_makes_no_item(tmp_path: Path) -> None:
    """No picture change since the line: Ren'Py waits a click on the same
    screen, no new item."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    pause\n'
        '    "A line."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("text", "A line.", None)]
    assert "pauseStops" not in ledger["transitions"]


def test_two_pauses_make_one_stop(tmp_path: Path) -> None:
    manifest, ledger = convert(tmp_path, OPENING + (
        '    show bg room\n'
        '    pause\n'
        '    pause\n'
        '    "A line."\n'))
    assert outline(manifest) == PICTURE_THEN_LINE
    assert ledger["transitions"]["pauseStops"] == 1


def test_a_story_opening_on_a_pause_stops_on_black(tmp_path: Path) -> None:
    manifest, ledger = convert(tmp_path, (
        'label start:\n'
        '    pause\n'
        '    scene bg yard\n'
        '    "The yard."\n'))
    assert outline(manifest) == [("image", None, None),
                                 ("image", "The yard.", None)]
    assert any("Ren'Py waits for the reader on black" in n
               for n in notes(ledger, manifest["items"][0]))


def test_a_route_opening_on_a_pause_makes_no_item(tmp_path: Path) -> None:
    """A route starts over its menu's picture: a pause there waits on the
    screen the reader chose on, no new item; a picture the route shows
    first is its own stop."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Stay":\n'
        '            pause\n'
        '            "A line."\n'
        '        "Go in":\n'
        '            show bg room\n'
        '            pause\n'
        '            "Inside."\n'
        '    "The end."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("text", "A line.", None),
                                 ("image", None, None),
                                 ("text", "Inside.", None),
                                 ("text", "The end.", None)]
    starts = [r["start"] for r in manifest["branches"][0]["routes"]]
    assert starts == [manifest["items"][1]["id"], manifest["items"][2]["id"]]
    assert ledger["transitions"]["pauseStops"] == 1


def test_a_temporary_attribute_gone_back_is_a_stop_at_the_pause(
        tmp_path: Path) -> None:
    """`e @ happy` shows Eve happy for its line only: at the pause after
    it Ren'Py shows her as before, a stop, the next line said over it."""
    manifest, _ = convert(tmp_path, (
        'define e = Character("Eve", image="eve")\n'
        'image eve happy = "room.png"\n'
        'label start:\n'
        '    scene bg yard\n'
        '    show eve\n'
        '    "The yard."\n'
        '    e @ happy "Smile."\n'
        '    pause\n'
        '    "Next."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("image", "Smile.", None),
                                 ("image", None, None),
                                 ("text", "Next.", None)]
    assert file_of(manifest, 2) == file_of(manifest, 0)
