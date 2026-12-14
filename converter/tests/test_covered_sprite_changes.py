"""A sprite change a new picture covers before anything waits is no item
(docs/plan.md Phase 65 item 13b; docs/extracting.md, "Sprites and
layered images").

`hide eve` then `scene bg room with dissolve` gave an item with no line
showing the yard without Eve, a stop Ren'Py does not have: the `scene`
replaces the whole stage before any interaction. A sprite change (shown,
moved or hidden, or the scene's own tag hidden) since the last
interaction, over the picture the reader saw then, is drawn with the
next picture at once, no item. When that picture's statement has a
`with` clause, the clause's `with None` takes the changed screen as its
transition's start (docs/plan.md Phase 67 item 2): an item moving on at
once, the transition's first frame, still no stop. Where something
waits between them (a `pause`, `$ renpy.pause(...)`, a `with` on the
change itself, a `with Pause(t)` hold, a `call screen` or `$
renpy.call_screen(...)` the converter does not convert) Ren'Py shows the
change, and the item stays (after a `with`, one moving on by itself
when its transition ends, Phase 66 item 2, and after a timed pause when
the pause ends, item 3); a `call` to a label waits for nothing. A new
picture of the scene replaced before a line goes the same way (Phase 67
item 2): no item before a statement with no `with` clause, the first
frame of the transition of one with a clause.

A sprite change ending a route goes the same way when what the route
goes on to, the decision's join or a shared span, opens on a `scene`
before anything waits (item 13d): the route ends on its last line's
item, with or without a `with` clause on that `scene`. A route whose
only statement is
the change keeps an item (its choice's text, as any choice with no line
of its own); a change followed by a wait, or with a transition of its
own, and one before a join that opens on anything else stay as before,
except that before a join opening on a line or a statement with a `with`
clause the item moves on at once (docs/plan.md Phase 67 item 3).

A join or a shared span opening on a `show` of a picture covering the
whole screen (docs/plan.md Phase 66 item 2b), of the scene's tag or of a
tag no way in shows as a sprite, covers it too: the route's last change
is no item, but stays the picture the join's `show` is built on, so a
sprite the route hid does not come back and one it kept stays. A `show`
covering less keeps the bare item, which the join's item, drawn over
each route's own picture, resolves to on that route's path.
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
          'image bg small = "small.png"\n'
          'image cg = "cg.png"\n'
          'image cg small = "bob.png"\n'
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
    Image.new("RGB", (32, 18), "white").save(game / "small.png")
    Image.new("RGB", (64, 36), "blue").save(game / "cg.png")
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


def test_hide_before_a_scene_with_a_transition_is_its_first_frame(
        tmp_path: Path) -> None:
    """The clause's `with None` takes the yard without Eve as the
    dissolve's start (docs/plan.md Phase 67 item 2): an item moving on at
    once, not a stop."""
    manifest = convert(tmp_path, OPENING + (
        '    hide eve\n'
        '    scene bg room with dissolve\n'
        '    "The room."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-yard-002", None, 0),
                                 ("bg-room-003", "The room.", 0)]
    assert manifest["items"][1]["moveOn"] == 0
    assert "transition" not in manifest["items"][1]
    assert manifest["items"][2]["transition"] == DISSOLVE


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
        '    scene bg room\n'
        '    "The room."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-room-002", "The room.", 0)]


def test_hiding_the_scenes_own_tag_before_a_scene_makes_no_item(
        tmp_path: Path) -> None:
    manifest = convert(tmp_path, OPENING + (
        '    hide bg\n'
        '    scene bg room\n'
        '    "The room."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-room-002", "The room.", 0)]


def test_a_show_of_the_scenes_tag_covers_a_hide_too(tmp_path: Path) -> None:
    """`show bg room` replaces the scene's picture, keeping the sprites
    the hide left: the hidden state is never shown on its own. With a
    `with` clause, it is that transition's first frame."""
    manifest = convert(tmp_path, OPENING + (
        '    show bob at left\n'
        '    hide eve\n'
        '    show bg room\n'
        '    "The room."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-room-002", "The room.", 1)]
    manifest = convert(tmp_path / "clause", OPENING + (
        '    show bob at left\n'
        '    hide eve\n'
        '    show bg room with dissolve\n'
        '    "The room."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-yard-002", None, 1),
                                 ("bg-room-003", "The room.", 1)]
    assert manifest["items"][1]["moveOn"] == 0
    assert manifest["items"][2]["transition"] == DISSOLVE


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
    stays, with no line. A `with` waits for its transition only, a
    timed pause for its time: the item moves on by itself after it
    (docs/plan.md Phase 66 items 2 and 3)."""
    manifest = convert(tmp_path, OPENING + wait + (
        '    scene bg room with dissolve\n'
        '    "The room."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-yard-002", None, 0),
                                 ("bg-room-003", "The room.", 0)]
    timed = 0.5 if "with dissolve" in wait else 1.0 if (
        "1.0" in wait) else None
    assert manifest["items"][1].get("moveOn") == timed


def test_a_call_to_a_label_is_no_wait(tmp_path: Path) -> None:
    """`call` runs the label's statements with no interaction between:
    the called label's `scene` covers the hide as one in line does, and
    its clause's `with None` takes it as the dissolve's start."""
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
                                 ("bg-yard-002", None, 0),
                                 ("bg-room-003", "The room.", 0),
                                 ("line-004", "Back.", 0)]
    assert manifest["items"][1]["moveOn"] == 0


def test_a_picture_replaced_before_a_line_is_its_first_frame_or_none(
        tmp_path: Path) -> None:
    """A new picture of the scene, with a sprite over it, that no line
    showed: the first frame of the next `scene`'s dissolve, moving on at
    once, and no item before a `scene` with no `with` clause, which
    Ren'Py shows at once (docs/plan.md Phase 67 item 2; a bare stop
    before)."""
    manifest = convert(tmp_path, OPENING + (
        '    scene bg room\n'
        '    show bob\n'
        '    scene bg yard with dissolve\n'
        '    "The yard."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-room-002", None, 1),
                                 ("bg-yard-003", "The yard.", 0)]
    assert manifest["items"][1]["moveOn"] == 0
    manifest = convert(tmp_path / "cut", OPENING + (
        '    scene bg room\n'
        '    show bob\n'
        '    scene bg yard\n'
        '    "The yard."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-yard-002", "The yard.", 0)]


def test_a_hide_at_a_routes_start_makes_no_item(tmp_path: Path) -> None:
    """The choice is an interaction, but the hide after it is a change
    the route's `scene` covers before anything waits: the route starts
    at the scene's line. With a `with` clause on the `scene`, the route
    starts on the change, that dissolve's first frame, moving on at once
    (docs/plan.md Phase 67 item 2)."""
    for clause, opening in (("", [("bg-room-002", "The room.", 0)]),
                            (" with dissolve",
                             [("bg-yard-002", None, 0),
                              ("bg-room-003", "The room.", 0)])):
        manifest = convert(tmp_path / f"clause{bool(clause)}", OPENING + (
            '    menu:\n'
            '        "Go in":\n'
            '            hide eve\n'
            f'            scene bg room{clause}\n'
            '            "The room."\n'
            '        "Stay":\n'
            '            "Staying."\n'
            '    "After."\n'))
        k = len(opening)
        assert outline(manifest) == [
            ("bg-yard-001", "Eve is here.", 1), *opening,
            (f"bg-yard-00{k + 2}", "Staying.", 1),
            (f"line-00{k + 3}", "After.", 0)]
        routes = manifest["branches"][0]["routes"]
        assert [(r["start"], r["end"]) for r in routes] == [
            (opening[0][0], opening[-1][0]),
            (f"bg-yard-00{k + 2}", f"bg-yard-00{k + 2}")]
        if clause:
            assert manifest["items"][1]["moveOn"] == 0
            assert manifest["items"][2]["transition"] == DISSOLVE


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
    ('            hide eve\n', '    show bob with dissolve\n'
                               '    "After."\n'),
], ids=["pause", "with-on-hide", "line-first", "show-of-a-sprite"])
def test_a_routes_last_change_is_kept_otherwise(tmp_path: Path, end: str,
                                                join: str) -> None:
    """A wait after the change, or a join opening on anything but a
    `scene` or a `show` of a picture covering the screen (docs/plan.md
    Phase 66 item 2b): the route ends on the change's item, as before;
    one only its `with` showed, or a timed pause holds, moves on by
    itself (Phase 66 items 2 and 3). A join opening on a line, which
    Ren'Py says over the change, or on a sprite's `show` with a clause,
    whose `with None` takes it as its first frame, moves on at once
    (Phase 67 item 3)."""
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
        0.5 if "with dissolve" in end else 1.0 if "pause" in end else 0)


# A route's last change before a join that opens on a `show` of a picture
# covering the screen (docs/plan.md Phase 66 item 2b).

def path_items(manifest: dict, label: str) -> list[dict]:
    """The items a reader choosing ``label`` in the first decision reads,
    as path_texts walks them."""
    items = manifest["items"]
    at = {item["id"]: k for k, item in enumerate(items)}
    (decision,) = manifest["branches"]
    route = next(r for r in decision["routes"] if r["label"] == label)
    path = [items[at[decision["after"]]]]
    path += items[at[route["start"]]:at[route["end"]] + 1]
    onward, result = route.get("then"), route["result"]
    while onward is not None:
        span = next(s for s in decision["shared"] if s["id"] == onward)
        path += items[at[span["start"]]:at[span["end"]] + 1]
        onward, result = span.get("then"), span.get("result")
    if result == "continue":
        path.append(items[at[decision["continueAt"]]])
    return path


def screens(manifest: dict, label: str) -> list[tuple[str | None, str,
                                                       tuple[str, ...]]]:
    """Each item on ``label``'s path: its text, and the picture file and
    sprite files the player shows (docs/content-format.md, "Sprites over
    the reader's picture"): an image item's own, a text item's resolved
    on the path, its `layers` in place of the picture's own or, with
    `keepLayers`, over them."""
    out = []
    base, own, over = None, (), None
    for item in path_items(manifest, label):
        files = tuple(layer["file"] for layer in item.get("layers", []))
        if item["type"] == "image":
            base, own, over = item["file"], files, None
        elif "layers" in item:
            over = own + files if item.get("keepLayers") else files
        out.append((item.get("text"), base,
                    over if over is not None else own))
    return out


def files(manifest: dict) -> dict[str, str]:
    """Each picture and sprite file by name, from the items that show
    them: the yard and Eve (the opening), the room, `cg`, Bob."""
    names = {}
    for item in manifest["items"]:
        stem = item["id"].rsplit("-", 1)[0]
        if item["type"] == "image":
            names.setdefault(stem, item["file"])
    first = manifest["items"][0]
    names["eve"] = first["layers"][0]["file"]
    return names


def test_a_hide_at_a_routes_end_before_the_joins_show_of_the_scenes_tag(
        tmp_path: Path) -> None:
    """`show bg room with dissolve` at the join replaces the scene's
    picture before anything waits, keeping the sprites each route left:
    no bare item, and the join's picture is built on the route's end
    picture, so Eve, hidden on both routes, stays hidden and Bob, shown
    on both, stays (the last route's `hide eve` too, the join's picture
    going on from it with no item)."""
    manifest = convert(tmp_path, OPENING + (
        '    show bob at left\n'
        '    "Bob too."\n'
        '    menu:\n'
        '        "Go in":\n'
        '            "Going."\n'
        '            hide eve\n'
        '        "Stay":\n'
        '            "Staying."\n'
        '            hide eve\n'
        '    show bg room with dissolve\n'
        '    "After."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-yard-002", "Bob too.", 2),
                                 ("line-003", "Going.", 0),
                                 ("line-004", "Staying.", 0),
                                 ("bg-room-005", "After.", 1)]
    named = files(manifest)
    bob = manifest["items"][1]["layers"][1]["file"]
    for label, line in (("Go in", "Going."), ("Stay", "Staying.")):
        assert screens(manifest, label) == [
            ("Bob too.", named["bg-yard"], (named["eve"], bob)),
            (line, named["bg-yard"], (named["eve"], bob)),
            ("After.", named["bg-room"], (bob,))]
    assert manifest["items"][4]["transition"] == DISSOLVE


def test_a_hide_of_the_scenes_tag_at_a_routes_end_before_the_joins_show(
        tmp_path: Path) -> None:
    """`hide bg` leaves Eve on black, which no item shows: the join's
    `show bg room`, a tag no longer on screen, goes over Eve, covering
    her, as Ren'Py adds a new tag on top. The other route hid Eve after
    a line: the routes left different pictures, and the join's picture
    is the room alone on both."""
    manifest = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Go in":\n'
        '            "Going."\n'
        '            hide bg\n'
        '        "Stay":\n'
        '            "Staying."\n'
        '            hide eve\n'
        '            "Bye."\n'
        '    show bg room with dissolve\n'
        '    "After."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("line-002", "Going.", 0),
                                 ("line-003", "Staying.", 0),
                                 ("bg-yard-004", "Bye.", 0),
                                 ("bg-room-005", "After.", 0)]
    named = files(manifest)
    assert screens(manifest, "Go in")[-1] == ("After.", named["bg-room"], ())
    assert screens(manifest, "Stay")[-2:] == [
        ("Bye.", named["bg-yard"], ()), ("After.", named["bg-room"], ())]


def test_a_covering_picture_of_another_tag_at_the_join(
        tmp_path: Path) -> None:
    """`show cg with dissolve`, an opaque picture the screen's size of a
    tag no route shows as a sprite, covers every route's picture as a
    `scene` would: the route that hid Eve leaves no bare item, and the
    route that kept her shows the same picture at the join, `cg` alone,
    as Ren'Py does on both."""
    manifest = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Go in":\n'
        '            "Going."\n'
        '            hide eve\n'
        '        "Stay":\n'
        '            "Staying."\n'
        '    show cg with dissolve\n'
        '    "After."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("line-002", "Going.", 0),
                                 ("line-003", "Staying.", 0),
                                 ("cg-004", "After.", 0)]
    named = files(manifest)
    assert screens(manifest, "Go in") == [
        ("Eve is here.", named["bg-yard"], (named["eve"],)),
        ("Going.", named["bg-yard"], (named["eve"],)),
        ("After.", named["cg"], ())]
    assert screens(manifest, "Stay") == [
        ("Eve is here.", named["bg-yard"], (named["eve"],)),
        ("Staying.", named["bg-yard"], (named["eve"],)),
        ("After.", named["cg"], ())]


def test_a_routes_last_with_before_the_joins_covering_show_moves_on(
        tmp_path: Path) -> None:
    """A route's last change only its `with` showed, before such a join:
    an item moving on by itself after its transition, as before a
    `scene` (docs/plan.md Phase 66 item 2)."""
    manifest = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Go in":\n'
        '            "Going."\n'
        '            hide eve with dissolve\n'
        '        "Stay":\n'
        '            "Staying."\n'
        '            hide eve\n'
        '            "Bye."\n'
        '    show cg with dissolve\n'
        '    "After."\n'))
    assert outline(manifest)[2] == ("bg-yard-003", None, 0)
    assert manifest["items"][2]["moveOn"] == 0.5


def test_ways_into_a_shared_span_opening_on_a_covering_show(
        tmp_path: Path) -> None:
    """Routes going on to a shared span that opens on `show bg room`:
    their last `hide eve` leaves no bare item, and the span's picture,
    built on what they left, has no Eve."""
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
        '    show bg room with dissolve\n'
        '    "You lose."\n'
        '    jump after\n'
        'label after:\n'
        '    scene bg yard\n'
        '    "After."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("line-002", "You swing.", 0),
                                 ("line-003", "You run.", 0),
                                 ("line-004", "You talk.", 0),
                                 ("bg-room-005", "You lose.", 0),
                                 ("bg-yard-006", "After.", 0)]
    named = files(manifest)
    assert screens(manifest, "Run")[-2] == ("You lose.", named["bg-room"],
                                            ())


# The game's size, so that a sprite at a join of different pictures is
# one (with none, the converter takes the picture's own).
SIZED = ('init python:\n'
         '    gui.init(64, 36)\n')


@pytest.mark.parametrize("join", [
    '    show bob with dissolve\n',
    '    show bg small with dissolve\n',
    '    show cg with dissolve\n',
], ids=["sprite", "smaller-than-the-screen", "a-sprite-on-a-route"])
def test_a_join_whose_show_covers_less_keeps_the_bare_item(
        tmp_path: Path, join: str) -> None:
    """Where the join's `show` does not draw a picture covering the whole
    screen on every way in, its item may be drawn over each route's own
    picture, which the player resolves on the reader's path: a sprite
    (Bob, over each route's picture), a picture smaller than the screen,
    and a covering picture whose tag a route shows as a sprite (`cg
    small`, which the `show` replaces in its place). The route's bare
    item stays, so the join's picture on that path has no Eve."""
    stay = ('            show cg small at left\n'
            if "cg" in join else '')
    manifest = convert(tmp_path, SIZED + OPENING + (
        '    menu:\n'
        '        "Go in":\n'
        '            "Going."\n'
        '            hide eve\n'
        '        "Stay":\n') + stay + (
        '            "Staying."\n') + join + '    "After."\n')
    assert outline(manifest)[:3] == [("bg-yard-001", "Eve is here.", 1),
                                     ("line-002", "Going.", 0),
                                     ("bg-yard-003", None, 0)]
    named = files(manifest)
    assert named["eve"] not in screens(manifest, "Go in")[-1][2]
    if join.startswith('    show bob'):
        last = manifest["items"][-1]
        assert screens(manifest, "Go in")[-1] == (
            "After.", named["bg-yard"], (last["layers"][0]["file"],))
