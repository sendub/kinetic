"""A sprite change a new picture covers before anything waits is no item
(docs/plan.md Phase 65 item 13b; docs/extracting.md, "Sprites and
layered images").

`hide eve` then `scene bg room with dissolve` gave an item with no line
showing the yard without Eve, a stop Ren'Py does not have: the `scene`
replaces the whole stage before any interaction, so Ren'Py never shows
the hidden state. A sprite change (shown, moved or hidden, or the
scene's own tag hidden) since the last interaction, over the picture the
reader saw then, is drawn with the next picture at once. Where something
waits between them (a `pause`, `$ renpy.pause(...)`, a `with` on the
change itself, a `with Pause(t)` hold, a `call screen` or `$
renpy.call_screen(...)` the converter does not convert) Ren'Py shows the
change, and the item stays; a `call` to a label waits for nothing. A
new picture of the scene replaced before a line is still a bare item, as
before; so is a sprite change at a route's end, which the join's picture
follows.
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
          'image eve = "eve.png"\n'
          'image bob = "bob.png"\n')
DISSOLVE = {"kind": "dissolve", "seconds": 0.5}
OPENING = ('label start:\n'
           '    scene bg yard\n'
           '    show eve at right\n'
           '    "Eve is here."\n')


def convert(tmp: Path, script: str) -> dict:
    """The manifest of ``script`` converted, after checking the folder
    validates."""
    game = tmp / "proj" / "game"
    game.mkdir(parents=True)
    Image.new("RGB", (64, 36), "red").save(game / "yard.png")
    Image.new("RGB", (64, 36), "green").save(game / "room.png")
    Image.new("RGBA", (16, 30), (255, 255, 0, 255)).save(game / "eve.png")
    Image.new("RGBA", (16, 30), (0, 255, 255, 255)).save(game / "bob.png")
    (game / "script.rpy").write_text(IMAGES + script, encoding="utf-8")
    out = tmp / "out"
    assert cli_main([str(tmp / "proj"), str(out)]) == 0
    assert validate_content.validate_folder(out) == []
    return json.loads((out / "manifest.json").read_text("utf-8"))


def outline(manifest: dict) -> list[tuple[str, str | None, int]]:
    """Each item's id, text and number of layers."""
    return [(item["id"], item.get("text"), len(item.get("layers", [])))
            for item in manifest["items"]]


def test_hide_before_a_scene_with_a_transition_makes_no_item(
        tmp_path: Path) -> None:
    manifest = convert(tmp_path, OPENING + (
        '    hide eve\n'
        '    scene bg room with dissolve\n'
        '    "The room."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-room-002", "The room.", 0)]
    assert manifest["items"][1]["transition"] == DISSOLVE


def test_hide_before_a_scene_with_no_transition_makes_no_item(
        tmp_path: Path) -> None:
    manifest = convert(tmp_path, OPENING + (
        '    hide eve\n'
        '    scene bg room\n'
        '    "The room."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-room-002", "The room.", 0)]
    assert "transition" not in manifest["items"][1]


def test_several_sprite_changes_before_a_scene_make_no_item(
        tmp_path: Path) -> None:
    manifest = convert(tmp_path, OPENING + (
        '    hide eve\n'
        '    show bob at left\n'
        '    show eve at center\n'
        '    hide bob\n'
        '    play sound "door.ogg"\n'
        '    scene bg room with dissolve\n'
        '    "The room."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-room-002", "The room.", 0)]


def test_hiding_the_scenes_own_tag_before_a_scene_makes_no_item(
        tmp_path: Path) -> None:
    manifest = convert(tmp_path, OPENING + (
        '    hide bg\n'
        '    scene bg room with dissolve\n'
        '    "The room."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-room-002", "The room.", 0)]


def test_a_show_of_the_scenes_tag_covers_a_hide_too(tmp_path: Path) -> None:
    """`show bg room` replaces the scene's picture, keeping the sprites
    the hide left: the hidden state is never shown on its own."""
    manifest = convert(tmp_path, OPENING + (
        '    show bob at left\n'
        '    hide eve\n'
        '    show bg room with dissolve\n'
        '    "The room."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-room-002", "The room.", 1)]
    assert manifest["items"][1]["transition"] == DISSOLVE


@pytest.mark.parametrize("wait", [
    '    hide eve with dissolve\n',
    '    hide eve\n    pause 1.0\n',
    '    hide eve\n    $ renpy.pause(1.0)\n',
    '    hide eve\n    with Pause(1.0)\n',
    '    hide eve\n    with dissolve\n',
    '    hide eve\n    call screen map\n',
    '    hide eve\n    $ renpy.call_screen("map")\n',
    '    hide eve\n    $ picked = renpy.call_screen("map")\n',
    '    hide eve\n    $ ui.interact()\n',
], ids=["with-on-hide", "pause", "renpy-pause", "pause-hold",
        "with-after-hide", "call-screen", "renpy-call-screen",
        "renpy-call-screen-value", "ui-interact"])
def test_a_wait_after_the_hide_keeps_its_item(tmp_path: Path,
                                              wait: str) -> None:
    """Ren'Py shows the hidden state where something waits: the item
    stays, with no line."""
    manifest = convert(tmp_path, OPENING + wait + (
        '    scene bg room with dissolve\n'
        '    "The room."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-yard-002", None, 0),
                                 ("bg-room-003", "The room.", 0)]


def test_a_call_to_a_label_is_no_wait(tmp_path: Path) -> None:
    """`call` runs the label's statements with no interaction between:
    the called label's `scene` covers the hide as one in line does."""
    manifest = convert(tmp_path, OPENING + (
        '    hide eve\n'
        '    call room\n'
        '    "Back."\n'
        '    return\n'
        'label room:\n'
        '    scene bg room with dissolve\n'
        '    "The room."\n'
        '    return\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-room-002", "The room.", 0),
                                 ("line-003", "Back.", 0)]


def test_a_picture_replaced_before_a_line_is_still_an_item(
        tmp_path: Path) -> None:
    """A new picture of the scene, with a sprite over it, that no line
    showed: still a bare item, as before (only a change over the picture
    the reader saw goes)."""
    manifest = convert(tmp_path, OPENING + (
        '    scene bg room\n'
        '    show bob\n'
        '    scene bg yard with dissolve\n'
        '    "The yard."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-room-002", None, 1),
                                 ("bg-yard-003", "The yard.", 0)]


def test_a_hide_at_a_routes_start_makes_no_item(tmp_path: Path) -> None:
    """The choice is an interaction, but the hide after it is a change
    the route's `scene` covers before anything waits: the route starts
    at the scene's line."""
    manifest = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Go in":\n'
        '            hide eve\n'
        '            scene bg room with dissolve\n'
        '            "The room."\n'
        '        "Stay":\n'
        '            "Staying."\n'
        '    "After."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-room-002", "The room.", 0),
                                 ("bg-yard-003", "Staying.", 1),
                                 ("line-004", "After.", 0)]
    routes = manifest["branches"][0]["routes"]
    assert [(r["start"], r["end"]) for r in routes] == [
        ("bg-room-002", "bg-room-002"), ("bg-yard-003", "bg-yard-003")]
    assert manifest["items"][1]["transition"] == DISSOLVE


def test_a_hide_at_a_join_of_different_pictures_makes_no_item(
        tmp_path: Path) -> None:
    """At a join whose routes left different pictures a sprite change is
    a text item with layers over each route's picture; one the join's
    `scene` covers before anything waits is no item either."""
    manifest = convert(tmp_path, (
        'init python:\n'
        '    gui.init(64, 36)\n'
        'label start:\n'
        '    scene bg yard\n'
        '    "Start."\n'
        '    menu:\n'
        '        "Go in":\n'
        '            scene bg room\n'
        '            "Inside."\n'
        '        "Stay":\n'
        '            "Staying."\n'
        '    show eve at right\n'
        '    "Eve comes."\n'
        '    hide eve\n'
        '    scene bg room with dissolve\n'
        '    "After."\n'))
    assert outline(manifest) == [("bg-yard-001", "Start.", 0),
                                 ("bg-room-002", "Inside.", 0),
                                 ("bg-yard-003", "Staying.", 0),
                                 ("line-004", "Eve comes.", 1),
                                 ("bg-room-005", "After.", 0)]


def test_a_hide_at_a_routes_end_keeps_its_item(tmp_path: Path) -> None:
    """A route's last change, before the join's `scene`: kept, the
    route's end (the join's picture is every route's next item)."""
    manifest = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Go in":\n'
        '            "Going."\n'
        '            hide eve\n'
        '        "Stay":\n'
        '            "Staying."\n'
        '    scene bg room with dissolve\n'
        '    "After."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("line-002", "Going.", 0),
                                 ("bg-yard-003", None, 0),
                                 ("bg-yard-004", "Staying.", 1),
                                 ("bg-room-005", "After.", 0)]
    routes = manifest["branches"][0]["routes"]
    assert routes[0]["end"] == "bg-yard-003"
