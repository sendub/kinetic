"""A join's `show` of the scene's tag keeps the routes' sprites, and a
picture covers the screen only against a known size (docs/plan.md Phase
66 items 2c and 2d; docs/extracting.md, "Sprites and layered images").

Where routes left different pictures, `show bg room` at their join
replaced each route's picture with the room alone, every route's sprites
dropped with no word, while Ren'Py replaces the picture of the `bg` tag
in its place and keeps the sprites over it. Where every route keeps the
same sprites, the join's picture keeps them; where they differ, one item
cannot show the room under each route's own sprites, so the room shows
alone, reported and counted with the sprites left out.

With no `gui.init`, a picture shown at a join of different pictures was
measured against its own size, so any opaque one, a 16x30 sprite too,
covered the screen. It is measured against the game's size: the
scripts', else the folder's `--width`/`--height`, else the first picture
a `scene` showed; with none known it covers nothing.
"""

from __future__ import annotations

import io
import json
from contextlib import redirect_stdout
from pathlib import Path

import pytest
from PIL import Image

from kinetic_extract.cli import main as cli_main
from test_covered_sprite_changes import (DISSOLVE, IMAGES, OPENING, SIZED,
                                         files, outline, screens)

# tools/, on the path once test_covered_sprite_changes is imported.
import validate_content  # noqa: E402


def convert(tmp: Path, script: str, *args: str) -> tuple[dict, dict, str]:
    """The manifest, ledger and run summary of ``script`` converted with
    test_covered_sprite_changes's pictures (the backgrounds and `cg`
    64x36, `bg small` 32x18, Eve and Bob 16x30 and opaque)."""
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
    printed = io.StringIO()
    with redirect_stdout(printed):
        assert cli_main([str(tmp / "proj"), str(out), *args]) == 0
    assert validate_content.validate_folder(out) == []
    return (json.loads((out / "manifest.json").read_text("utf-8")),
            json.loads((out / "build-ledger.json").read_text("utf-8")),
            printed.getvalue())


def dropped(ledger: dict) -> list[str]:
    """The reports of a join's `show` dropping the routes' sprites."""
    return [r["reason"] for r in ledger["report"]
            if "(route sprites at a join)" in r["reason"]]


# Item 2c: a join's `show` of the scene's tag.

def test_the_same_sprites_on_every_route_are_kept(tmp_path: Path) -> None:
    """One route moves to the room with Eve where she stood, the other
    stays in the yard with her: the join's `show bg room` keeps Eve on
    both, as Ren'Py does."""
    manifest, ledger, _ = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Go in":\n'
        '            scene bg room\n'
        '            show eve at right\n'
        '            "Going."\n'
        '        "Stay":\n'
        '            "Staying."\n'
        '    show bg room with dissolve\n'
        '    "After."\n'))
    last = manifest["items"][-1]
    assert (last["type"], last["text"], len(last["layers"])) == (
        "image", "After.", 1)
    assert last["transition"] == DISSOLVE
    named = files(manifest)
    for label in ("Go in", "Stay"):
        assert screens(manifest, label)[-1] == (
            "After.", named["bg-room"], (named["eve"],))
    assert dropped(ledger) == []
    assert any("keeps the sprites every route" in note
               for note in ledger["items"][last["id"]]["notes"])


@pytest.mark.parametrize("go_in", [
    '            scene bg room\n'
    '            show bob at left\n',
    '            scene cg\n'
    '            show eve at right\n',
    '            show eve at left\n',
], ids=["another-sprite", "another-tags-picture", "another-place"])
def test_differing_sprites_are_dropped_and_reported(tmp_path: Path,
                                                     go_in: str) -> None:
    """The routes keep different sprites over the new room: Bob on one
    and Eve on the other; or, on a route whose picture is another tag's
    (`cg`), none, the room going over that picture and its sprites as a
    new tag on top; or Eve in another place. One item cannot show the
    room under each route's own sprites: the room shows alone on both,
    as before, with a report in the ledger and a count in the run
    summary's sprites line and the ledger's sprites record."""
    manifest, ledger, summary = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Go in":\n') + go_in + (
        '            "Going."\n'
        '        "Stay":\n'
        '            "Staying."\n'
        '    show bg room\n'
        '    "After."\n'))
    last = manifest["items"][-1]
    assert (last["type"], last["text"], last.get("layers")) == (
        "image", "After.", None)
    named = files(manifest)
    for label in ("Go in", "Stay"):
        assert screens(manifest, label)[-1] == ("After.", named["bg-room"],
                                                ())
    (why,) = dropped(ledger)
    assert "'eve'" in why and "one item cannot show" in why
    assert ledger["sprites"]["leftOut"] == {"route sprites at a join": 1}
    assert "route sprites at a join 1" in summary
    assert any("sprites at the join dropped" in note
               for note in ledger["items"][last["id"]]["notes"])


def test_a_sprite_hidden_on_one_route_stays_hidden(tmp_path: Path) -> None:
    """Eve and Bob in the yard; one route hides Bob as its last statement,
    the other moves to the room with Eve where she stood. The join's `show
    bg room` keeps Eve, the sprite both routes left, and Bob does not come
    back; the hiding route leaves no bare item (docs/plan.md Phase 66 item
    2b)."""
    manifest, ledger, _ = convert(tmp_path, OPENING + (
        '    show bob at left\n'
        '    "Bob too."\n'
        '    menu:\n'
        '        "Go in":\n'
        '            "Going."\n'
        '            hide bob\n'
        '        "Stay":\n'
        '            scene bg room\n'
        '            show eve at right\n'
        '            "Staying."\n'
        '    show bg room with dissolve\n'
        '    "After."\n'))
    assert outline(manifest) == [("bg-yard-001", "Eve is here.", 1),
                                 ("bg-yard-002", "Bob too.", 2),
                                 ("line-003", "Going.", 0),
                                 ("bg-room-004", "Staying.", 1),
                                 ("bg-room-005", "After.", 1)]
    named = files(manifest)
    for label in ("Go in", "Stay"):
        assert screens(manifest, label)[-1] == (
            "After.", named["bg-room"], (named["eve"],))
    assert dropped(ledger) == []


def test_a_sprite_hidden_on_one_route_only_differs(tmp_path: Path) -> None:
    """One route hides Eve, the other keeps her: the routes' sprites
    differ, so the join's room shows alone, reported, and Eve does not
    come back on the route that hid her."""
    manifest, ledger, _ = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Go in":\n'
        '            "Going."\n'
        '            hide eve\n'
        '            "Gone."\n'
        '        "Stay":\n'
        '            "Staying."\n'
        '    show bg room\n'
        '    "After."\n'))
    named = files(manifest)
    for label in ("Go in", "Stay"):
        assert screens(manifest, label)[-1] == ("After.", named["bg-room"],
                                                ())
    assert len(dropped(ledger)) == 1


# Item 2d: covering with no known game size.

def test_a_small_opaque_picture_at_a_join_is_a_sprite(tmp_path: Path
                                                       ) -> None:
    """No `gui.init`: Bob, 16x30 and opaque, shown at a join of different
    pictures, is measured against the first picture a `scene` showed
    (64x36), so he covers nothing and is drawn over each route's own
    picture (before, against his own size, he covered the screen and
    replaced both)."""
    manifest, _ledger, _ = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Go in":\n'
        '            scene bg room\n'
        '            "Going."\n'
        '        "Stay":\n'
        '            "Staying."\n'
        '    show bob at left\n'
        '    "After."\n'))
    last = manifest["items"][-1]
    assert last["type"] == "text" and last["keepLayers"] is True
    bob = last["layers"][0]["file"]
    named = files(manifest)
    assert screens(manifest, "Go in")[-1] == ("After.", named["bg-room"],
                                              (bob,))
    assert screens(manifest, "Stay")[-1] == ("After.", named["bg-yard"],
                                             (named["eve"], bob))


# A story that never uses `scene`: with no `gui.init`, no size is known.
NO_SCENE = ('label start:\n'
            '    show bg yard\n'
            '    show eve at right\n'
            '    "Eve is here."\n'
            '    menu:\n'
            '        "Go in":\n'
            '            show bg room\n'
            '            "Going."\n'
            '        "Stay":\n'
            '            hide eve\n'
            '            "Staying."\n'
            '    show cg\n'
            '    "After."\n')


def test_with_no_size_known_a_picture_covers_nothing(tmp_path: Path
                                                      ) -> None:
    """No `gui.init`, no `--width`/`--height` and no `scene`: `cg`, opaque
    and as large as every picture, shown at a join of different pictures,
    is drawn over each route's own picture, not taken as covering the
    screen."""
    manifest, _ledger, _ = convert(tmp_path, NO_SCENE)
    last = manifest["items"][-1]
    assert last["type"] == "text" and last["text"] == "After."
    assert len(last["layers"]) == 1


@pytest.mark.parametrize("sized", ["gui.init", "--width/--height"])
def test_with_a_known_size_a_covering_picture_still_covers(
        tmp_path: Path, sized: str) -> None:
    """The same with the game's size known, from the scripts or the
    folder's given size: `cg` covers the screen, an image item of its own
    on both routes."""
    if sized == "gui.init":
        manifest, _ledger, _ = convert(tmp_path, SIZED + NO_SCENE)
    else:
        manifest, _ledger, _ = convert(tmp_path, NO_SCENE, "--width", "64",
                                       "--height", "36")
    last = manifest["items"][-1]
    assert (last["type"], last["text"], last.get("layers")) == (
        "image", "After.", None)
    named = files(manifest)
    for label in ("Go in", "Stay"):
        assert screens(manifest, label)[-1] == ("After.", named["cg"], ())


def test_a_small_picture_shown_first_is_still_the_scene(tmp_path: Path
                                                         ) -> None:
    """Nothing on screen and no size known: the first picture shown is the
    stage, the scene's picture as before (its tag keeps the sprites over
    it)."""
    manifest, _ledger, _ = convert(tmp_path, (
        'label start:\n'
        '    show bg small\n'
        '    show eve\n'
        '    "Small."\n'))
    (item,) = manifest["items"]
    assert (item["id"], len(item["layers"])) == ("bg-small-001", 1)
