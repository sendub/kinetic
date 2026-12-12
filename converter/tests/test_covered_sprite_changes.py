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
change, and the item stays (after a `with`, one moving on by itself
when its transition ends, Phase 66 item 2); a `call` to a label waits
for nothing. A new picture of the scene replaced before a line is still
a bare item, as before.

A sprite change ending a route goes the same way when what the route
goes on to, the decision's join or a shared span, opens on a `scene`
before anything waits (item 13d): the route ends on its last line's
item. A route whose only statement is the change keeps an item (its
choice's text, as any choice with no line of its own); a change followed
by a wait, or with a transition of its own, and one before a join that
opens on anything else stay as before.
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


def path_texts(manifest: dict, label: str) -> list[str | None]:
    """The texts a reader choosing ``label`` in the first decision reads
    from its `after` item: the route's items, the shared span its `then`
    names, then the item its `continueAt` names (each a real item)."""
    items = manifest["items"]
    at = {item["id"]: k for k, item in enumerate(items)}
    (decision,) = manifest["branches"]
    route = next(r for r in decision["routes"] if r["label"] == label)

    def run(first: str, last: str) -> list[str | None]:
        assert at[first] <= at[last]
        return [item.get("text") for item in items[at[first]:at[last] + 1]]

    texts = [items[at[decision["after"]]].get("text")]
    texts += run(route["start"], route["end"])
    onward = route.get("then")
    while onward is not None:
        span = next(s for s in decision["shared"] if s["id"] == onward)
        texts += run(span["start"], span["end"])
        onward, result = span.get("then"), span.get("result")
    if route.get("then") is None:
        result = route["result"]
    if result == "continue":
        texts.append(items[at[decision["continueAt"]]].get("text"))
    return texts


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
    stays, with no line. A `with` waits for its transition only: the
    item moves on by itself after it (docs/plan.md Phase 66 item 2)."""
    manifest = convert(tmp_path, OPENING + wait + (
        '    scene bg room with dissolve\n'
        '    "The room."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-yard-002", None, 0),
                                 ("bg-room-003", "The room.", 0)]
    timed = "with dissolve" in wait
    assert manifest["items"][1].get("moveOn") == (0.5 if timed else None)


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


CHOICES = ('    menu:\n'
           '        "Go in":\n'
           '            "Going."\n'
           '            hide eve\n'
           '        "Stay":\n'
           '            "Staying."\n')
JOIN = ('    scene bg room with dissolve\n'
        '    "After."\n')


def test_a_hide_at_a_routes_end_before_the_joins_scene_makes_no_item(
        tmp_path: Path) -> None:
    """A route's last change, before the join's `scene`: drawn with the
    scene at once, as in a route; the route ends on its line's item, and
    the next route's first line, over the picture at the menu again, is a
    text item (no repeat: nothing else was shown since)."""
    manifest = convert(tmp_path, OPENING + CHOICES + JOIN)
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("line-002", "Going.", 0),
                                 ("line-003", "Staying.", 0),
                                 ("bg-room-004", "After.", 0)]
    routes = manifest["branches"][0]["routes"]
    assert [(r["start"], r["end"]) for r in routes] == [
        ("line-002", "line-002"), ("line-003", "line-003")]
    assert manifest["branches"][0]["continueAt"] == "bg-room-004"
    assert path_texts(manifest, "Go in") == ["Eve is here.", "Going.",
                                             "After."]
    assert manifest["items"][3]["transition"] == DISSOLVE


def test_every_routes_last_hide_before_the_joins_scene_makes_no_item(
        tmp_path: Path) -> None:
    """Every route ending so, one through a `jump` to the join's label,
    one with a code line and the label between it and the `scene`."""
    manifest = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Go in":\n'
        '            "Going."\n'
        '            hide eve\n'
        '        "Stay":\n'
        '            "Staying."\n'
        '            show bob at left\n'
        '            hide eve\n'
        '            jump after\n'
        'label after:\n'
        '    $ seen = True\n'
        '    scene bg room with dissolve\n'
        '    "After."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("line-002", "Going.", 0),
                                 ("line-003", "Staying.", 0),
                                 ("bg-room-004", "After.", 0)]
    assert path_texts(manifest, "Go in") == ["Eve is here.", "Going.",
                                             "After."]
    assert path_texts(manifest, "Stay") == ["Eve is here.", "Staying.",
                                            "After."]


def test_a_route_of_two_ending_on_a_line(tmp_path: Path) -> None:
    """One route of two ends on the change, the other on a line: only the
    change goes."""
    manifest = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Go in":\n'
        '            "Going."\n'
        '            show eve at left\n'
        '        "Stay":\n'
        '            "Staying."\n') + JOIN)
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("line-002", "Going.", 0),
                                 ("line-003", "Staying.", 0),
                                 ("bg-room-004", "After.", 0)]
    assert path_texts(manifest, "Stay") == ["Eve is here.", "Staying.",
                                            "After."]


def test_a_route_made_only_of_the_change_keeps_an_item(
        tmp_path: Path) -> None:
    """A route with no line of its own has its choice's text as its line
    (a route needs an item), said over the change as before."""
    manifest = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Leave":\n'
        '            hide eve\n'
        '        "Go in":\n'
        '            "Going."\n'
        '            hide eve\n') + JOIN)
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-yard-002", "Leave", 0),
                                 ("bg-yard-003", "Going.", 1),
                                 ("bg-room-004", "After.", 0)]
    assert path_texts(manifest, "Leave") == ["Eve is here.", "Leave",
                                             "After."]
    assert path_texts(manifest, "Go in") == ["Eve is here.", "Going.",
                                             "After."]


def test_a_hide_ending_a_route_into_a_shared_span_and_the_span(
        tmp_path: Path) -> None:
    """Routes going on to a shared span that opens on a `scene`, and the
    span's own last change before the join's `scene`, go too."""
    manifest = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Fight":\n'
        '            "You swing."\n'
        '            hide eve\n'
        '            jump lose\n'
        '        "Run":\n'
        '            "You run."\n'
        '            hide eve\n'
        '            jump lose\n'
        '        "Talk":\n'
        '            "You talk."\n'
        '            jump after\n'
        'label lose:\n'
        '    scene bg room\n'
        '    show eve\n'
        '    "You lose."\n'
        '    hide eve\n'
        '    jump after\n'
        'label after:\n'
        '    scene bg yard\n'
        '    "After."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("line-002", "You swing.", 0),
                                 ("line-003", "You run.", 0),
                                 ("line-004", "You talk.", 0),
                                 ("bg-room-005", "You lose.", 1),
                                 ("bg-yard-006", "After.", 0)]
    assert path_texts(manifest, "Fight") == [
        "Eve is here.", "You swing.", "You lose.", "After."]
    assert path_texts(manifest, "Talk") == ["Eve is here.", "You talk.",
                                            "After."]


@pytest.mark.parametrize("end, join", [
    ('            hide eve\n            pause 1.0\n', JOIN),
    ('            hide eve with dissolve\n', JOIN),
    ('            hide eve\n', '    "Between."\n' + JOIN),
    ('            hide eve\n', '    show bg room with dissolve\n'
                               '    "After."\n'),
], ids=["pause", "with-on-hide", "line-first", "show-not-scene"])
def test_a_routes_last_change_is_kept_otherwise(tmp_path: Path, end: str,
                                                join: str) -> None:
    """A wait after the change, or a join opening on anything but a
    `scene`: the route ends on the change's item, as before; one only its
    `with` showed moves on by itself (docs/plan.md Phase 66 item 2)."""
    manifest = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Go in":\n'
        '            "Going."\n') + end + (
        '        "Stay":\n'
        '            "Staying."\n') + join)
    assert outline(manifest)[:4] == [("bg-yard-001", "Eve is here.", 1),
                                     ("line-002", "Going.", 0),
                                     ("bg-yard-003", None, 0),
                                     ("bg-yard-004", "Staying.", 1)]
    routes = manifest["branches"][0]["routes"]
    assert routes[0]["end"] == "bg-yard-003"
    assert manifest["items"][2].get("moveOn") == (
        0.5 if "with dissolve" in end else None)
