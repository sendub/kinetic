"""A tag replaced before anything waits (docs/plan.md Phase 67 item 5;
docs/extracting.md, "Colours and transitions", No stop for a
transition, and "Sprites and layered images").

Ren'Py draws the screen only at an interaction (a line, a pause, a menu,
a `with` that is not None); statements between change the scene lists
and nothing more. So:

- `show x`, `show x at zoom`, a line makes one item, the second state:
  `x` already in its `at` state, its motion starting with the item (the
  transform given by the second `show` is a new one, its clock from its
  first statement);
- `show x`, `hide x`, `show x at zoom`, a line makes no item of the
  screen the `hide` left (a game's own black picture under `x`), nor of
  the bare `x`;
- with a `with` clause on the last `show`, its `with None` takes the
  screen as it is then as the transition's first frame (item 2's rule):
  an item moving on at once when it differs from the screen at the last
  wait, none when it is that screen.

1.21.0 made a bare stop of the first `x`, and of the black, in each.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image

from kinetic_extract.cli import main as cli_main
from test_jump_menus import ogg

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
import validate_content  # noqa: E402

# Full-screen pictures of their own tags, `dark` a picture every pixel of
# which is opaque black (a game's own black picture), `eve` a sprite, and
# `zoom`, an ATL transform with motion.
IMAGES = ('init python:\n'
          '    gui.init(64, 36)\n'
          'image room = "room.png"\n'
          'image hall = "hall.png"\n'
          'image dark = "dark.png"\n'
          'image x = "x.png"\n'
          'image eve = "eve.png"\n'
          'transform zoom:\n'
          '    zoom 1.0\n'
          '    linear 2.0 zoom 1.2\n')
COLOURS = {"room": "green", "hall": "blue", "dark": "black", "x": "red"}
OPENING = ('label start:\n'
           '    scene room\n'
           '    "A line."\n')
# The game's black picture under a full-screen one the reader saw at a
# line, then hidden: the `hide` shows the black again.
OVER_DARK = OPENING + ('    show dark\n'
                       '    show hall\n'
                       '    "In the hall."\n'
                       '    hide hall\n')
DISSOLVE = {"kind": "dissolve", "seconds": 0.5}
ZOOM = {"tracks": {"zoom": {"from": 1, "steps": [{"to": 1.2,
                                                   "seconds": 2.0}]},
                   "yalign": {"from": 1}}}


def convert(tmp: Path, script: str) -> tuple[dict, dict]:
    """(manifest, ledger) of ``script`` converted, after checking the
    folder validates."""
    game = tmp / "proj" / "game"
    game.mkdir(parents=True)
    for name, colour in COLOURS.items():
        Image.new("RGB", (64, 36), colour).save(game / f"{name}.png")
    Image.new("RGBA", (16, 30), (255, 255, 0, 255)).save(game / "eve.png")
    ogg(game / "door.ogg", 440)
    (game / "script.rpy").write_text(IMAGES + script, encoding="utf-8")
    out = tmp / "out"
    assert cli_main([str(tmp / "proj"), str(out)]) == 0
    assert validate_content.validate_folder(out) == []
    return (json.loads((out / "manifest.json").read_text("utf-8")),
            json.loads((out / "build-ledger.json").read_text("utf-8")))


def outline(manifest: dict) -> list[tuple[str, str | None, object]]:
    """Each item's id, text and `moveOn` (None: a stop)."""
    return [(item["id"], item.get("text"), item.get("moveOn"))
            for item in manifest["items"]]


def bare_stops(manifest: dict) -> list[str]:
    """The pictures the reader stops on with no line."""
    return [item["id"] for item in manifest["items"]
            if item["type"] in ("image", "animation")
            and not item.get("text") and "moveOn" not in item]


def file_of(manifest: dict, item_id: str) -> str:
    return next(item["file"] for item in manifest["items"]
                if item["id"] == item_id)


def assert_zooming(item: dict) -> None:
    """The second `show`'s motion, starting with the item."""
    assert item["motion"] == ZOOM
    assert "motionContinues" not in item


def test_a_tag_shown_again_at_a_transform_is_one_item(
        tmp_path: Path) -> None:
    """`show x`, `show x at zoom`, a line: one picture, zooming, under the
    line; no bare still of `x` before it."""
    manifest, ledger = convert(tmp_path, OPENING + ('    show x\n'
                                                    '    show x at zoom\n'
                                                    '    "B line."\n'))
    assert outline(manifest) == [("room-001", "A line.", None),
                                 ("x-002", "B line.", None)]
    assert_zooming(manifest["items"][1])
    assert ledger["transitions"]["coveredUnwaited"] == 1
    assert bare_stops(manifest) == []


def test_a_tag_hidden_and_shown_again_leaves_no_black(
        tmp_path: Path) -> None:
    """`show x`, `hide x`, `show x at zoom`, a line, over the game's black
    picture a `hide` showed again: neither the black nor the bare `x` is
    an item."""
    manifest, _ = convert(tmp_path, OVER_DARK + ('    show x\n'
                                                 '    hide x\n'
                                                 '    show x at zoom\n'
                                                 '    "B line."\n'))
    assert outline(manifest) == [("room-001", "A line.", None),
                                 ("hall-002", "In the hall.", None),
                                 ("x-003", "B line.", None)]
    assert_zooming(manifest["items"][2])
    assert bare_stops(manifest) == []


def test_a_sound_between_goes_to_the_item_shown(tmp_path: Path) -> None:
    """A sound played between the two `show`s plays with the one item."""
    manifest, _ = convert(tmp_path, OPENING + ('    show x\n'
                                               '    play sound "door.ogg"\n'
                                               '    show x at zoom\n'
                                               '    "B line."\n'))
    assert outline(manifest) == [("room-001", "A line.", None),
                                 ("x-002", "B line.", None)]
    assert manifest["items"][1]["audio"] == {
        "sfx": [{"track": "door", "channel": "sound"}]}
    assert_zooming(manifest["items"][1])


def test_sounds_between_the_hide_and_the_shows(tmp_path: Path) -> None:
    """Music started after the `hide` that shows the black, and a sound
    between the `hide x` and the `show x at zoom`, as the game does: both
    go to `x`'s item, and the black is no item."""
    manifest, _ = convert(tmp_path, OVER_DARK + (
        '    play music "door.ogg"\n'
        '    show x\n'
        '    hide x\n'
        '    play sound "door.ogg"\n'
        '    show x at zoom\n'
        '    "B line."\n'))
    assert outline(manifest) == [("room-001", "A line.", None),
                                 ("hall-002", "In the hall.", None),
                                 ("x-003", "B line.", None)]
    assert manifest["items"][2]["audio"] == {
        "music": "door", "sfx": [{"track": "door", "channel": "sound"}]}
    assert_zooming(manifest["items"][2])


def test_a_clause_on_the_last_show_runs_from_the_first_show(
        tmp_path: Path) -> None:
    """`show x`, `show x at zoom with dissolve`: the clause's `with None`
    takes the screen with the bare `x` on it as the dissolve's first
    frame (item 2's rule), an item moving on at once, still; the dissolve
    runs from it to `x` zooming, and the line waits on that."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show x\n'
        '    show x at zoom with dissolve\n'
        '    "B line."\n'))
    assert outline(manifest) == [("room-001", "A line.", None),
                                 ("x-002", None, 0.0),
                                 ("x-003", "B line.", None)]
    first, shown = manifest["items"][1], manifest["items"][2]
    assert "motion" not in first and "transition" not in first
    assert shown["transition"] == DISSOLVE
    assert_zooming(shown)
    assert bare_stops(manifest) == []


def test_a_clause_after_the_hide_runs_from_the_black(tmp_path: Path) -> None:
    """`show x`, `hide x`, `show x at zoom with dissolve` over the game's
    black picture: the screen at the `with None` is the black the `hide`
    left, not the hall the reader saw at the last line, so the black is
    the dissolve's first frame, moving on at once; there is no item of
    the bare `x`."""
    manifest, _ = convert(tmp_path, OVER_DARK + (
        '    show x\n'
        '    hide x\n'
        '    play sound "door.ogg"\n'
        '    show x at zoom with dissolve\n'
        '    "B line."\n'))
    assert outline(manifest) == [("room-001", "A line.", None),
                                 ("hall-002", "In the hall.", None),
                                 ("dark-003", None, 0.0),
                                 ("x-004", "B line.", None)]
    assert manifest["items"][2]["audio"] == {
        "sfx": [{"track": "door", "channel": "sound"}]}
    assert manifest["items"][3]["transition"] == DISSOLVE
    assert_zooming(manifest["items"][3])
    assert bare_stops(manifest) == []


def test_a_clause_after_the_hide_back_to_the_waits_screen(
        tmp_path: Path) -> None:
    """The `hide` shows again the very screen of the last wait: the
    `with None` takes that screen, which the reader already sees, so no
    first frame; the dissolve runs from the last line's item."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show x\n'
        '    hide x\n'
        '    show x at zoom with dissolve\n'
        '    "B line."\n'))
    assert outline(manifest) == [("room-001", "A line.", None),
                                 ("x-002", "B line.", None)]
    assert manifest["items"][1]["transition"] == DISSOLVE
    assert_zooming(manifest["items"][1])


def test_a_plain_show_again_is_one_item(tmp_path: Path) -> None:
    """`show x`, `show x` (no `at`), a line: one still item."""
    manifest, _ = convert(tmp_path, OPENING + ('    show x\n'
                                               '    show x\n'
                                               '    "B line."\n'))
    assert outline(manifest) == [("room-001", "A line.", None),
                                 ("x-002", "B line.", None)]
    assert "motion" not in manifest["items"][1]


def test_a_line_on_the_first_show_keeps_two_items(tmp_path: Path) -> None:
    """A line waited on the bare `x`: the reader saw it, so it keeps its
    item, and `x` zooming is the next one."""
    manifest, _ = convert(tmp_path, OPENING + ('    show x\n'
                                               '    "On x."\n'
                                               '    show x at zoom\n'
                                               '    "B line."\n'))
    assert outline(manifest) == [("room-001", "A line.", None),
                                 ("x-002", "On x.", None),
                                 ("x-003", "B line.", None)]
    assert "motion" not in manifest["items"][1]
    assert_zooming(manifest["items"][2])
    assert file_of(manifest, "x-002") == file_of(manifest, "x-003")


def test_a_sprite_shown_again_at_a_transform_is_one_item(
        tmp_path: Path) -> None:
    """The same over the scene for a sprite: `show eve`, `show eve at
    zoom`, and `show eve`, `hide eve`, `show eve at zoom`, each before a
    line, give one item each, the sprite zooming over the room."""
    manifest, _ = convert(tmp_path, OPENING + ('    show eve\n'
                                               '    show eve at zoom\n'
                                               '    "B line."\n'
                                               '    hide eve\n'
                                               '    "C line."\n'
                                               '    show eve\n'
                                               '    hide eve\n'
                                               '    show eve at zoom\n'
                                               '    "D line."\n'))
    assert outline(manifest) == [("room-001", "A line.", None),
                                 ("room-002", "B line.", None),
                                 ("room-003", "C line.", None),
                                 ("room-004", "D line.", None)]
    for k in (1, 3):
        (layer,) = manifest["items"][k]["layers"]
        assert set(layer["motion"]["tracks"]) == {"zoom", "yalign"}
        assert layer["motion"]["tracks"]["zoom"]["steps"][0]["seconds"] \
            == 2.0
        assert "motionContinues" not in layer
    assert "layers" not in manifest["items"][2]
