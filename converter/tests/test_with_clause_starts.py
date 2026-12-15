"""Transitions start where Ren'Py starts them (docs/plan.md Phase 67 item
2; docs/extracting.md, "Colours and transitions").

Ren'Py parses a statement's `with` clause (`show b with dissolve`, a
`scene` or `hide` with one) as three statements: `with None`, the
statement, `with dissolve`. The `with None` takes the screen as it is at
that moment, pictures shown since the last wait included, as the
transition's start. So a picture changed since the last wait, different
from the screen the reader saw there, is that transition's first frame:
an item moving on at once (`moveOn: 0`), the next item's transition
running from it, where 1.21.0 made it a stop with no line. Only the
screen at the `with None` counts: earlier pictures since the wait, one a
bare `with` statement replaces (it runs from the screen at the last
wait) and one a picture of its own covers before anything waits leave no
item.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from PIL import Image

from kinetic_extract.cli import main as cli_main
from test_jump_menus import ogg
from test_route_items import H264, PICTURE, ffmpeg

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
import validate_content  # noqa: E402

# Full-screen pictures of their own tags (each covers the screen), a
# frame list of two of them, and two sprites.
IMAGES = ('init python:\n'
          '    gui.init(64, 36)\n'
          'image bg yard = "yard.png"\n'
          'image bg room = "room.png"\n'
          'image hall = "hall.png"\n'
          'image porch = "porch.png"\n'
          'image attic = "attic.png"\n'
          'image cellar = "cellar.png"\n'
          'image clock:\n'
          '    "hall.png"\n'
          '    0.1\n'
          '    "porch.png"\n'
          '    0.1\n'
          '    repeat\n'
          'image eve = "eve.png"\n'
          'image bob = "bob.png"\n')
OPENING = ('label start:\n'
           '    scene bg yard\n'
           '    "The yard."\n')
DISSOLVE = {"kind": "dissolve", "seconds": 0.5}
COLOURS = {"yard": "red", "room": "green", "hall": "blue",
           "porch": "white", "attic": "gray", "cellar": "purple"}


def convert(tmp: Path, script: str,
            clip: bool = False) -> tuple[dict, dict]:
    """(manifest, ledger) of ``script`` converted, after checking the
    folder validates; with ``clip``, a 1 s H.264 `clip.mp4` and `tv`, a
    Movie image of the `movie` channel."""
    game = tmp / "proj" / "game"
    game.mkdir(parents=True)
    images = IMAGES
    if clip:
        ffmpeg(game / "clip.mp4", [*PICTURE, *H264])
        images += 'image tv = Movie(channel="movie")\n'
    for name, colour in COLOURS.items():
        Image.new("RGB", (64, 36), colour).save(game / f"{name}.png")
    Image.new("RGBA", (16, 30), (255, 255, 0, 255)).save(game / "eve.png")
    Image.new("RGBA", (16, 30), (0, 255, 255, 255)).save(game / "bob.png")
    ogg(game / "door.ogg", 440)
    (game / "script.rpy").write_text(images + script, encoding="utf-8")
    out = tmp / "out"
    assert cli_main([str(tmp / "proj"), str(out)]) == 0
    assert validate_content.validate_folder(out) == []
    return (json.loads((out / "manifest.json").read_text("utf-8")),
            json.loads((out / "build-ledger.json").read_text("utf-8")))


def outline(manifest: dict) -> list[tuple[str, str | None, object]]:
    """Each item's id, text and `moveOn` (None: a stop)."""
    return [(item["id"], item.get("text"), item.get("moveOn"))
            for item in manifest["items"]]


def notes(ledger: dict, item: dict) -> list[str]:
    return ledger["items"][item["id"]]["notes"]


def test_a_picture_before_a_show_with_a_clause_is_its_first_frame(
        tmp_path: Path) -> None:
    """`hide`, `show c`, `show b with Dissolve(0.05)`: the dissolve runs
    from c, an item moving on at once; the yard the hide showed again,
    covered by c before anything waits, is no item."""
    manifest, ledger = convert(tmp_path, (
        'label start:\n'
        '    scene bg yard\n'
        '    show hall\n'
        '    "A line."\n'
        '    hide hall\n'
        '    show attic\n'
        '    show porch with Dissolve(0.05)\n'
        '    "B line."\n'))
    assert outline(manifest) == [("hall-001", "A line.", None),
                                 ("attic-002", None, 0),
                                 ("porch-003", "B line.", None)]
    first = manifest["items"][1]
    assert "transition" not in first
    assert manifest["items"][2]["transition"] == {"kind": "dissolve",
                                                  "seconds": 0.05}
    assert any("`with None` before the `with` clause" in n
               for n in notes(ledger, first))
    assert ledger["transitions"]["withNoneStarts"] == 1
    # The yard under the hall at the start, and the yard again after the
    # hide, are covered before anything waits: neither is an item.
    assert all(not item["id"].startswith("bg-yard")
               for item in manifest["items"])


def test_sounds_stay_where_they_play(tmp_path: Path) -> None:
    """`show k1`, music stopped and a sound, `show k2 with dissolve`,
    `hide k1`, `pause 0.3`: k1 the first frame, with the sound played
    before it; k2 dissolving from it, held by the pause."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    play music "door.ogg"\n'
        '    "Music."\n'
        '    show hall\n'
        '    stop music\n'
        '    play sound "door.ogg"\n'
        '    show porch with dissolve\n'
        '    hide hall\n'
        '    pause 0.3\n'
        '    "A line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("line-002", "Music.", None),
                                 ("hall-003", None, 0),
                                 ("porch-004", None, 0.8),
                                 ("line-005", "A line.", None)]
    first, porch = manifest["items"][2], manifest["items"][3]
    assert first["audio"]["sfx"] == [{"track": "door", "channel": "sound"}]
    assert first["audio"]["music"] is None
    assert "audio" not in porch
    assert porch["transition"] == DISSOLVE


def test_a_run_of_pictures_each_before_a_clause(tmp_path: Path) -> None:
    """Four pictures in a row, each shown just before a `show ... with
    dissolve`: the same shape four times, each picture its transition's
    first frame and each dissolved one on screen for its dissolve. Each
    round shows its pictures as tags of its own (`as`): a tag shown again
    keeps its place on Ren'Py's layer, under the pictures shown over it
    since (Phase 67 item 8)."""
    pairs = [("hall", "porch"), ("attic", "cellar"), ("hall", "porch"),
             ("attic", "cellar")]
    script = OPENING + "".join(f'    show {a} as {a}{k}\n'
                               f'    show {b} as {b}{k} with dissolve\n'
                               for k, (a, b) in enumerate(pairs)) \
        + '    "A line."\n'
    manifest, ledger = convert(tmp_path, script)
    expected = [("bg-yard-001", "The yard.", None)]
    for k, (a, b) in enumerate(pairs):
        expected += [(f"{a}-{2 * k + 2:03d}", None, 0),
                     (f"{b}-{2 * k + 3:03d}",
                      "A line." if k == 3 else None,
                      None if k == 3 else 0.5)]
    assert outline(manifest) == expected
    assert ledger["transitions"]["withNoneStarts"] == 4


def test_a_picture_covered_before_anything_waits_is_no_item(
        tmp_path: Path) -> None:
    """`show c`, a `hide`, a full-screen animation's `show`, a line: c is
    covered before anything waits, no item."""
    manifest, ledger = convert(tmp_path, (
        'label start:\n'
        '    scene bg yard\n'
        '    show attic\n'
        '    "A line."\n'
        '    show cellar\n'
        '    hide attic\n'
        '    show clock\n'
        '    "B line."\n'))
    assert outline(manifest) == [("attic-001", "A line.", None),
                                 ("clock-002", "B line.", None)]
    assert manifest["items"][1]["type"] == "animation"
    assert any("before anything waits: Ren'Py never shows that one" in n
               for n in notes(ledger, manifest["items"][1]))
    assert ledger["transitions"]["coveredUnwaited"] >= 1


def test_a_bare_with_runs_from_the_last_waits_screen(tmp_path: Path) -> None:
    """`show c`, `show d`, `with dissolve`: the bare `with` runs from the
    screen at the last wait, so c is no item and d dissolves from the
    yard."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show hall\n'
        '    show porch\n'
        '    with dissolve\n'
        '    "A line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("porch-002", "A line.", None)]
    assert manifest["items"][1]["transition"] == DISSOLVE


def test_a_clause_with_no_change_since_the_wait_adds_no_item(
        tmp_path: Path) -> None:
    """Nothing changed since the line: the dissolve runs from the screen
    the reader stopped on, no new item. A sprite hidden and shown again
    in its place leaves that same screen."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    show eve with dissolve\n'
        '    "Eve."\n'
        '    hide eve\n'
        '    show eve\n'
        '    show bob at left with dissolve\n'
        '    "Bob."\n'))
    assert [(i.get("text"), len(i.get("layers", [])), i.get("moveOn"))
            for i in manifest["items"]] == [("The yard.", 0, None),
                                            ("Eve.", 1, None),
                                            ("Bob.", 2, None)]
    assert "withNoneStarts" not in ledger["transitions"]


def test_a_scene_then_a_sprite_with_a_clause(tmp_path: Path) -> None:
    """`scene x`, `show y with dissolve`: the room is the first frame,
    Eve dissolving in over it."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    scene bg room\n'
        '    show eve with dissolve\n'
        '    "Eve."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("bg-room-002", None, 0),
                                 ("bg-room-003", "Eve.", None)]
    assert "layers" not in manifest["items"][1]
    assert manifest["items"][2]["layers"]
    assert manifest["items"][2]["transition"] == DISSOLVE


def test_a_hide_with_a_clause_after_an_unwaited_show(tmp_path: Path) -> None:
    """`show z`, `hide x with dissolve`: the hide's clause's `with None`
    takes the yard with Eve and Bob as its start (z an item moving on at
    once), then Eve dissolves out."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show eve\n'
        '    "Eve."\n'
        '    show bob at left\n'
        '    hide eve with dissolve\n'
        '    "Bob."\n'))
    assert [(i.get("text"), len(i.get("layers", [])), i.get("moveOn"))
            for i in manifest["items"]] == [("The yard.", 0, None),
                                            ("Eve.", 1, None),
                                            (None, 2, 0),
                                            ("Bob.", 1, None)]
    assert manifest["items"][3]["transition"] == DISSOLVE
    # A picture of its own shown before the hide: the same.
    manifest, _ = convert(tmp_path / "picture", OPENING + (
        '    show eve\n'
        '    "Eve."\n'
        '    show bg room\n'
        '    hide eve with dissolve\n'
        '    "Gone."\n'))
    assert [(i.get("text"), len(i.get("layers", [])), i.get("moveOn"))
            for i in manifest["items"]] == [("The yard.", 0, None),
                                            ("Eve.", 1, None),
                                            (None, 1, 0),
                                            ("Gone.", 0, None)]


def test_a_clause_that_draws_no_old_screen_drops_the_picture(
        tmp_path: Path) -> None:
    """A punch shakes the new screen only: the picture before it is
    covered before anything shows it, no item."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show hall\n'
        '    show porch with vpunch\n'
        '    "A line."\n'))
    assert [i["id"] for i in manifest["items"]] == ["bg-yard-001",
                                                    "porch-002"]


def test_a_colour_at_the_with_none_is_its_first_frame(
        tmp_path: Path) -> None:
    """`scene black`, then `scene bg room with dissolve`: Ren'Py cuts to
    black and dissolves from it."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    scene black\n'
        '    scene bg room with dissolve\n'
        '    "The room."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("black-002", None, 0),
                                 ("bg-room-003", "The room.", None)]


def test_a_join_change_before_a_scene_with_a_clause_keeps_the_routes(
        tmp_path: Path) -> None:
    """Routes ending `hide eve` before a join that shows Bob, then `scene
    ... with dissolve`: the clause's `with None` takes the yard with Bob
    and without Eve, the routes' change kept under Bob (never an item of
    its own), as the dissolve's first frame. A route's own last change
    before a join's `scene` stays as Phase 65 item 13d has it."""
    manifest, _ = convert(tmp_path, (
        'label start:\n'
        '    scene bg yard\n'
        '    show eve\n'
        '    "Eve is here."\n'
        '    menu:\n'
        '        "Go in":\n'
        '            "Going."\n'
        '            hide eve\n'
        '        "Stay":\n'
        '            "Staying."\n'
        '            hide eve\n'
        '    show bob at left\n'
        '    scene bg room with dissolve\n'
        '    "After."\n'))
    assert [(i.get("text"), len(i.get("layers", [])), i.get("moveOn"))
            for i in manifest["items"]] == [("Eve is here.", 1, None),
                                            ("Going.", 0, None),
                                            ("Staying.", 0, None),
                                            (None, 1, 0),
                                            ("After.", 0, None)]
    eve = manifest["items"][0]["layers"][0]["file"]
    assert manifest["items"][3]["layers"][0]["file"] != eve
    assert manifest["items"][4]["transition"] == DISSOLVE


def test_into_a_decision_and_a_pause_after_the_clause(
        tmp_path: Path) -> None:
    """The first frame before a picture a menu hangs off (docs/plan.md
    Phase 67 item 1) or a bare pause waits on (item 1b): each still
    moves on at once, the next item keeping its own rule."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show hall\n'
        '    show porch with dissolve\n'
        '    menu:\n'
        '        "Go":\n'
        '            "Going."\n'
        '        "Stay":\n'
        '            "Staying."\n'
        '    show attic\n'
        '    show cellar with dissolve\n'
        '    pause\n'
        '    "A line."\n'))
    assert outline(manifest)[1:3] == [("hall-002", None, 0),
                                      ("porch-003", None, 0.5)]
    assert manifest["branches"][0]["after"] == "porch-003"
    assert outline(manifest)[5:] == [("attic-006", None, 0),
                                     ("cellar-007", None, None),
                                     ("line-008", "A line.", None)]


def test_flip_books_still_fold_around_a_first_frame(tmp_path: Path) -> None:
    """Pictures each held by a timed pause fold into a flip-book (Phase 66
    item 4); a first frame between two runs, moving on at once, ends the
    first and the second still folds. The last picture is a tag of its
    own (`as`): `show hall` again would keep its place under the others
    (Phase 67 item 8)."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    show hall\n'
        '    pause 0.1\n'
        '    show porch\n'
        '    pause 0.1\n'
        '    show attic\n'
        '    show cellar with dissolve\n'
        '    pause 0.1\n'
        '    show hall as hall2\n'
        '    pause 0.1\n'
        '    "A line."\n'))
    kinds = [(i["type"], i.get("moveOn")) for i in manifest["items"]]
    assert kinds == [("image", None), ("animation", "media"),
                     ("image", 0), ("animation", "media"), ("text", None)]
    assert manifest["items"][3]["transition"] == DISSOLVE
    assert ledger["transitions"]["flipBooks"]["animations"] == 2


# --------------------------------------------------------------------------
# The rest of the rule (docs/plan.md Phase 67 item 2b)
# --------------------------------------------------------------------------

EVE_SAID = OPENING + ('    show eve\n'
                      '    "Eve."\n')


def layers_outline(manifest: dict) -> list[tuple[str | None, int, object]]:
    """Each item's text, its number of sprite layers and its `moveOn`."""
    return [(i.get("text"), len(i.get("layers", [])), i.get("moveOn"))
            for i in manifest["items"]]


def test_a_pause_clause_shows_only_the_new_screen(tmp_path: Path) -> None:
    """`show c`, `show d`, `hide d with Pause(0.5)`: the `with None` takes
    d, but a Pause draws only the new screen, so d is never seen, no item;
    c is held for the pause, then the line."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show hall\n'
        '    show porch\n'
        '    hide porch with Pause(0.5)\n'
        '    "A line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("hall-002", None, 0.5),
                                 ("line-003", "A line.", None)]
    # A sprite shown and hidden so: the screen the reader saw at the line,
    # held for the pause, with no stop on Bob.
    manifest, _ = convert(tmp_path / "sprite", EVE_SAID + (
        '    show bob at left\n'
        '    hide bob with Pause(0.5)\n'
        '    "Gone."\n'))
    assert layers_outline(manifest) == [("The yard.", 0, None),
                                        ("Eve.", 1, None),
                                        (None, 1, 0.5),
                                        ("Gone.", 0, None)]


@pytest.mark.parametrize("clause", ["vpunch", "move", '{"screens": dissolve}',
                                    '{"master": Pause(0.5)}'])
def test_a_hide_clause_that_draws_no_old_screen(tmp_path: Path,
                                                 clause: str) -> None:
    """A punch shakes the new screen, a move moves to it, a layer dict
    with no transition for master (or a deferred Pause) runs none on the
    scene's layer: the screen the `with None` took, Bob shown with Eve,
    is never drawn, no item."""
    manifest, _ = convert(tmp_path, EVE_SAID + (
        '    show bob at left\n'
        f'    hide eve with {clause}\n'
        '    "Bob."\n'))
    assert layers_outline(manifest) == [("The yard.", 0, None),
                                        ("Eve.", 1, None),
                                        ("Bob.", 1, None)]


def test_a_layer_dict_for_master_is_its_first_frame(tmp_path: Path) -> None:
    """`with {"master": dissolve}` sets the dissolve for the next
    interaction, from the screen its clause's `with None` took: that
    screen is the first frame, on a `hide` and a `show` alike; a bare
    dict `with` takes no `with None`, so the picture it follows is no
    item."""
    manifest, _ = convert(tmp_path, EVE_SAID + (
        '    show bob at left\n'
        '    hide eve with {"master": dissolve}\n'
        '    "Bob."\n'))
    assert layers_outline(manifest) == [("The yard.", 0, None),
                                        ("Eve.", 1, None),
                                        (None, 2, 0),
                                        ("Bob.", 1, None)]
    assert manifest["items"][3]["transition"] == DISSOLVE
    manifest, _ = convert(tmp_path / "show", OPENING + (
        '    show hall\n'
        '    show porch with {"master": dissolve}\n'
        '    "A line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("hall-002", None, 0),
                                 ("porch-003", "A line.", None)]
    assert manifest["items"][2]["transition"] == DISSOLVE
    manifest, _ = convert(tmp_path / "bare", OPENING + (
        '    show hall\n'
        '    show porch\n'
        '    with {"master": dissolve}\n'
        '    "A line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("porch-002", "A line.", None)]


def test_a_screen_shown_again_unchanged_before_a_hide_clause(
        tmp_path: Path) -> None:
    """`show a` again over the screen the reader saw, then `hide b with
    dissolve`: the `with None` finds that same screen, so the dissolve
    runs from it, no item between; the picture of the scene's tag too."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show hall\n'
        '    show eve\n'
        '    "A line."\n'
        '    show hall\n'
        '    hide eve with dissolve\n'
        '    "B line."\n'))
    assert layers_outline(manifest) == [("The yard.", 0, None),
                                        ("A line.", 1, None),
                                        ("B line.", 0, None)]
    assert manifest["items"][2]["transition"] == DISSOLVE
    manifest, _ = convert(tmp_path / "scene", EVE_SAID + (
        '    show bg yard\n'
        '    hide eve with dissolve\n'
        '    "Gone."\n'))
    assert layers_outline(manifest) == [("The yard.", 0, None),
                                        ("Eve.", 1, None),
                                        ("Gone.", 0, None)]
    assert manifest["items"][2]["transition"] == DISSOLVE


def test_a_cutscene_covers_a_picture_before_anything_waits(
        tmp_path: Path) -> None:
    """`show c`, `renpy.movie_cutscene`, a line: the movie covers c before
    anything shows it, so c is no item before the video; it is the scene
    Ren'Py shows again after it, the line's picture. Sprites the same."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    show hall\n'
        '    $ renpy.movie_cutscene("clip.mp4")\n'
        '    "A line."\n'), clip=True)
    assert [(i["type"], i.get("text")) for i in manifest["items"]] == [
        ("image", "The yard."), ("video", None), ("image", "A line.")]
    assert manifest["items"][2]["id"].startswith("hall-")
    assert any("not shown before the renpy.movie_cutscene" in n
               for n in notes(ledger, manifest["items"][2]))
    assert ledger["transitions"]["coveredUnwaited"] == 1
    manifest, _ = convert(tmp_path / "sprite", EVE_SAID + (
        '    show bob at left\n'
        '    $ renpy.movie_cutscene("clip.mp4")\n'
        '    "A line."\n'), clip=True)
    assert [(i["type"], i.get("text"), len(i.get("layers", [])))
            for i in manifest["items"]] == [("image", "The yard.", 0),
                                            ("image", "Eve.", 1),
                                            ("video", None, 0),
                                            ("image", "A line.", 2)]
    # A picture of its own shown after the movie, before the line,
    # covers it too.
    manifest, _ = convert(tmp_path / "covered", OPENING + (
        '    show hall\n'
        '    $ renpy.movie_cutscene("clip.mp4")\n'
        '    show porch\n'
        '    "A line."\n'), clip=True)
    assert [(i["type"], i.get("text")) for i in manifest["items"]] == [
        ("image", "The yard."), ("video", None), ("image", "A line.")]
    assert manifest["items"][2]["id"].startswith("porch-")


def test_a_cutscene_then_a_menu_and_a_picture_shown_by_a_with(
        tmp_path: Path) -> None:
    """A menu straight after the movie shows over the picture the movie
    covered, its `after` item, moving on at once (docs/plan.md Phase 67
    item 1); a picture a `with` showed before the movie keeps its timed
    item, as Ren'Py waits for the dissolve."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show hall\n'
        '    $ renpy.movie_cutscene("clip.mp4")\n'
        '    menu:\n'
        '        "Go":\n'
        '            "Going."\n'
        '        "Stay":\n'
        '            "Staying."\n'), clip=True)
    assert [(i["type"], i.get("text"), i.get("moveOn"))
            for i in manifest["items"]][:3] == [
        ("image", "The yard.", None), ("video", None, "media"),
        ("image", None, 0)]
    assert manifest["branches"][0]["after"] == manifest["items"][2]["id"]
    manifest, _ = convert(tmp_path / "dissolve", OPENING + (
        '    show hall with dissolve\n'
        '    $ renpy.movie_cutscene("clip.mp4")\n'
        '    "A line."\n'), clip=True)
    assert [(i["type"], i.get("text"), i.get("moveOn"))
            for i in manifest["items"]] == [
        ("image", "The yard.", None), ("image", None, 0.5),
        ("video", None, "media"), ("image", "A line.", None)]


def test_a_video_covers_a_picture_before_anything_waits(
        tmp_path: Path) -> None:
    """A `movie` statement and `play movie` into a shown Movie image each
    replace the change since the last wait before anything shows it: no
    item for it."""
    manifest, _ = convert(tmp_path, EVE_SAID + (
        '    show bob at left\n'
        '    movie "clip.mp4"\n'
        '    "A line."\n'), clip=True)
    assert [(i["type"], i.get("text")) for i in manifest["items"]] == [
        ("image", "The yard."), ("image", "Eve."), ("video", "A line.")]
    manifest, _ = convert(tmp_path / "channel", OPENING + (
        '    show tv\n'
        '    play movie "clip.mp4"\n'
        '    "A line."\n'
        '    show eve\n'
        '    play movie "clip.mp4"\n'
        '    "B line."\n'), clip=True)
    assert [(i["type"], i.get("text"), len(i.get("layers", [])))
            for i in manifest["items"]] == [("image", "The yard.", 0),
                                            ("video", "A line.", 0),
                                            ("video", "B line.", 1)]


def test_a_seen_picture_repeated_after_a_cutscene_then_a_menu(
        tmp_path: Path) -> None:
    """The picture a line took before the movie, repeated after it, then a
    menu straight after: Ren'Py shows the menu over the repeat at once, so
    the decision's `after` item moves on (docs/plan.md Phase 67 items 1
    and 2c); a line after the movie still takes the repeat."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    $ renpy.movie_cutscene("clip.mp4")\n'
        '    menu:\n'
        '        "Go":\n'
        '            "Going."\n'
        '        "Stay":\n'
        '            "Staying."\n'), clip=True)
    assert [(i["type"], i.get("text"), i.get("moveOn"))
            for i in manifest["items"]][:3] == [
        ("image", "The yard.", None), ("video", None, "media"),
        ("image", None, 0)]
    assert manifest["items"][2]["id"].startswith("bg-yard-")
    assert manifest["branches"][0]["after"] == manifest["items"][2]["id"]
    # A following `if` chain straight after the movie, the same.
    manifest, _ = convert(tmp_path / "follows", OPENING + (
        '    menu:\n'
        '        "Go":\n'
        '            $ went = True\n'
        '        "Stay":\n'
        '            $ went = False\n'
        '    "Picked."\n'
        '    $ renpy.movie_cutscene("clip.mp4")\n'
        '    if went:\n'
        '        "Went."\n'
        '    else:\n'
        '        "Stayed."\n'), clip=True)
    video = next(n for n, i in enumerate(manifest["items"])
                 if i["type"] == "video")
    after = manifest["items"][video + 1]
    assert (after["type"], after.get("text"), after.get("moveOn")) == (
        "image", None, 0)
    assert manifest["branches"][1]["after"] == after["id"]
    # A bare pause between keeps the stop; a `with dissolve` between
    # waits for the dissolve.
    for name, between, move_on in (("pause", "    pause\n", None),
                                    ("with", "    with dissolve\n", 0.5)):
        manifest, _ = convert(tmp_path / name, OPENING + (
            '    $ renpy.movie_cutscene("clip.mp4")\n' + between +
            '    menu:\n'
            '        "Go":\n'
            '            "Going."\n'
            '        "Stay":\n'
            '            "Staying."\n'), clip=True)
        assert [(i["type"], i.get("text"), i.get("moveOn"))
                for i in manifest["items"]][2] == ("image", None, move_on)
    # A line after the movie takes the repeat, as before.
    manifest, _ = convert(tmp_path / "line", OPENING + (
        '    $ renpy.movie_cutscene("clip.mp4")\n'
        '    "A line."\n'), clip=True)
    assert [(i["type"], i.get("text"), i.get("moveOn"))
            for i in manifest["items"]] == [
        ("image", "The yard.", None), ("video", None, "media"),
        ("image", "A line.", None)]


@pytest.mark.parametrize("clause", ["dissolve", "{None: dissolve}",
                                    '{None: dissolve, "master": fade}',
                                    '{"master": fade, None: dissolve}'])
def test_a_layer_dicts_none_entry_runs_at_once(tmp_path: Path,
                                               clause: str) -> None:
    """Ren'Py's `with_statement` runs a layer dict's `None` entry at once,
    as a plain `with` (`do_with`), the other entries in that same
    interaction: the picture it shows moves on after its seconds, and a
    picture shown after it is a change of its own, as with `with
    dissolve`; a clause the same."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show hall\n'
        f'    with {clause}\n'
        '    show porch\n'
        '    "A line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("hall-002", None, 0.5),
                                 ("porch-003", "A line.", None)]
    assert manifest["items"][1]["transition"] == DISSOLVE
    assert "transition" not in manifest["items"][2]
    manifest, _ = convert(tmp_path / "clause", OPENING + (
        f'    show hall with {clause}\n'
        '    show porch\n'
        '    "A line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("hall-002", None, 0.5),
                                 ("porch-003", "A line.", None)]
    assert manifest["items"][1]["transition"] == DISSOLVE


def kinds(manifest: dict) -> list[tuple[str, str | None, object]]:
    """Each item's type, text and `moveOn` (None: a stop)."""
    return [(i["type"], i.get("text"), i.get("moveOn"))
            for i in manifest["items"]]


CUTSCENE = '    $ renpy.movie_cutscene("clip.mp4")\n'


def test_a_seen_picture_repeated_after_a_cutscene_is_a_clauses_first_frame(
        tmp_path: Path) -> None:
    """The picture a line took, repeated after the movie, then `show x with
    dissolve`: Ren'Py shows the scene again once the movie ends, and the
    clause's `with None` takes it as the dissolve's start, so the repeat is
    an item moving on at once and the dissolve runs from it, not from the
    video (docs/plan.md Phase 67 item 2d). A `scene`, a fade, a sprite and
    a `hide` with a clause the same; a line after the movie still takes
    the repeat."""
    for name, clause in (("show", "    show hall with dissolve\n"),
                         ("scene", "    scene hall with dissolve\n"),
                         ("fade", "    show hall with fade\n")):
        manifest, ledger = convert(tmp_path / name, OPENING + CUTSCENE
                                   + clause + '    "A line."\n', clip=True)
        assert kinds(manifest) == [("image", "The yard.", None),
                                   ("video", None, "media"),
                                   ("image", None, 0),
                                   ("image", "A line.", None)], name
        first, shown = manifest["items"][2], manifest["items"][3]
        assert first["id"].startswith("bg-yard-")
        assert "transition" not in first
        assert any("`with None` before the `with` clause" in n
                   for n in notes(ledger, first))
        assert shown["id"].startswith("hall-")
        assert shown["transition"]["kind"] == (
            "fade" if name == "fade" else "dissolve")
    manifest, _ = convert(tmp_path / "sprite", OPENING + CUTSCENE + (
        '    show eve with dissolve\n'
        '    "A line."\n'), clip=True)
    assert layers_outline(manifest) == [("The yard.", 0, None),
                                        (None, 0, "media"), (None, 0, 0),
                                        ("A line.", 1, None)]
    assert manifest["items"][3]["transition"] == DISSOLVE
    manifest, _ = convert(tmp_path / "hide", EVE_SAID + CUTSCENE + (
        '    hide eve with dissolve\n'
        '    "A line."\n'), clip=True)
    assert layers_outline(manifest) == [("The yard.", 0, None),
                                        ("Eve.", 1, None), (None, 0, "media"),
                                        (None, 1, 0), ("A line.", 0, None)]
    assert manifest["items"][4]["transition"] == DISSOLVE
    manifest, _ = convert(tmp_path / "line", OPENING + CUTSCENE
                          + '    "A line."\n', clip=True)
    assert kinds(manifest) == [("image", "The yard.", None),
                               ("video", None, "media"),
                               ("image", "A line.", None)]


def test_a_clause_showing_its_first_frame_again_makes_one_item(
        tmp_path: Path) -> None:
    """A picture the movie covered, then `show <it> with dissolve`: the
    clause's `with None` takes the scene Ren'Py shows again after the
    movie, and the dissolve runs from that picture to itself, drawing
    nothing, so the picture is one item, its line's, cut to from the
    video as Ren'Py shows it (docs/plan.md Phase 67 item 2d). The repeat
    of a seen picture shown again so, and a picture shown just before
    such a clause with no movie, the same. A fade still dips the screen
    to black and back, so its first frame stays an item."""
    for name, script in (
            ("covered", '    show hall\n' + CUTSCENE
             + '    show hall with dissolve\n'),
            ("scene", '    show hall\n' + CUTSCENE
             + '    scene hall with dissolve\n'),
            ("seen", CUTSCENE + '    show bg yard with dissolve\n')):
        manifest, ledger = convert(tmp_path / name, OPENING + script
                                   + '    "A line."\n', clip=True)
        assert kinds(manifest) == [("image", "The yard.", None),
                                   ("video", None, "media"),
                                   ("image", "A line.", None)], name
        shown = manifest["items"][2]
        assert shown["id"].startswith(
            "bg-yard-" if name == "seen" else "hall-")
        assert "transition" not in shown
        assert any("draws nothing" in n for n in notes(ledger, shown))
    manifest, _ = convert(tmp_path / "fade", OPENING + '    show hall\n'
                          + CUTSCENE + '    show hall with fade\n'
                          '    "A line."\n', clip=True)
    assert kinds(manifest) == [("image", "The yard.", None),
                               ("video", None, "media"), ("image", None, 0),
                               ("image", "A line.", None)]
    assert manifest["items"][3]["transition"]["kind"] == "fade"
    manifest, _ = convert(tmp_path / "plain", OPENING + (
        '    show hall\n'
        '    show hall with dissolve\n'
        '    "A line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("hall-002", "A line.", None)]
    assert "transition" not in manifest["items"][1]
    # Waited on with no line, it shows for the dissolve's seconds before
    # the next clause's first frame.
    manifest, _ = convert(tmp_path / "timed", OPENING + (
        '    show hall\n'
        '    show hall with dissolve\n'
        '    show porch with dissolve\n'
        '    "A line."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("hall-002", None, 0.5),
                                 ("porch-003", "A line.", None)]
    assert "transition" not in manifest["items"][1]
    assert manifest["items"][2]["transition"] == DISSOLVE


# --------------------------------------------------------------------------
# A moving picture shown again onto itself (docs/plan.md Phase 67 item 2e)
# --------------------------------------------------------------------------

# A Movie image that plays its own file, on a channel of its own.
MOVIE = 'image mv = Movie(play="clip.mp4")\n'


def convert_moving(tmp: Path, script: str) -> tuple[dict, dict]:
    """convert with the clip and ``MOVIE`` beside the clock's frame
    list."""
    return convert(tmp, MOVIE + script, clip=True)


def test_a_moving_picture_shown_again_before_anything_shows_it(
        tmp_path: Path) -> None:
    """`show m`, `show m with dissolve`, a line, for the clock's frame list
    and for a Movie image: Ren'Py's second `show` starts the animation
    afresh (a new copy of the image's ATL, its time from 0) and plays the
    Movie's file again (`config.replay_movie_sprites`), but nothing drew
    the first before the clause's `with None`, so both sides of the
    dissolve start together and show the same frames. One item, cut to,
    starting the media, as item 2d makes it (docs/plan.md Phase 67 item
    2e)."""
    for name, kind in (("clock", "animation"), ("mv", "video")):
        manifest, ledger = convert_moving(tmp_path / name, OPENING + (
            f'    show {name}\n'
            f'    show {name} with dissolve\n'
            '    "A line."\n'))
        assert kinds(manifest) == [("image", "The yard.", None),
                                   (kind, "A line.", None)], name
        shown = manifest["items"][1]
        assert shown["id"].startswith(f"{name}-")
        assert "transition" not in shown
        assert "continues" not in shown
        assert any("draws nothing" in n for n in notes(ledger, shown))


def test_an_animation_shown_again_after_a_cutscene_starts_again(
        tmp_path: Path) -> None:
    """The clock's frame list shown before a `renpy.movie_cutscene`
    (covered by it, or seen at a line), then `show clock with dissolve`
    after it: Ren'Py draws the scene under the movie, so the clock the
    clause's `with None` takes has run on through it, and the `show`
    starts a new copy from its first frame. The dissolve runs from the
    one to the other, so the clock is the clause's first frame, moving on
    at once, and then an item that starts it again with the dissolve
    (docs/plan.md Phase 67 item 2e), not item 2d's one item."""
    for name, before, seen in (
            ("covered", OPENING + '    show clock\n', "The yard."),
            ("seen", 'label start:\n'
                     '    scene clock\n'
                     '    "The clock."\n', "The clock.")):
        manifest, ledger = convert_moving(
            tmp_path / name, before + CUTSCENE + (
                '    show clock with dissolve\n'
                '    "A line."\n'))
        assert kinds(manifest) == [
            ("animation" if name == "seen" else "image", seen, None),
            ("video", None, "media"),
            ("animation", None, 0),
            ("animation", "A line.", None)], name
        first, shown = manifest["items"][2], manifest["items"][3]
        assert first["id"].startswith("clock-")
        assert "transition" not in first
        assert any("`with None` before the `with` clause" in n
                   for n in notes(ledger, first))
        assert shown["id"].startswith("clock-")
        assert shown["transition"] == DISSOLVE
        assert "continues" not in shown
        assert any("starts it again" in n for n in notes(ledger, shown))


def test_a_movie_shown_again_after_a_cutscene_is_one_item(
        tmp_path: Path) -> None:
    """A Movie image shown before a cutscene (covered, or seen at a line),
    then `show mv with dissolve`: Ren'Py plays its file again from the
    start (the new copy is drawn at time 0, `config.replay_movie_sprites`),
    and both sides of the dissolve draw the one channel's frames, so the
    dissolve draws nothing: one item, cut to, starting the video, as item
    2d makes it (docs/plan.md Phase 67 item 2e)."""
    for name, before, seen in (
            ("covered", OPENING + '    show mv\n', "The yard."),
            ("seen", 'label start:\n'
                     '    scene mv\n'
                     '    "The movie."\n', "The movie.")):
        manifest, ledger = convert_moving(
            tmp_path / name, before + CUTSCENE + (
                '    show mv with dissolve\n'
                '    "A line."\n'))
        assert kinds(manifest) == [
            ("video" if name == "seen" else "image", seen, None),
            ("video", None, "media"),
            ("video", "A line.", None)], name
        shown = manifest["items"][2]
        assert shown["id"].startswith("mv-")
        assert "transition" not in shown
        assert "continues" not in shown
        assert any("draws nothing" in n for n in notes(ledger, shown))


# --------------------------------------------------------------------------
# Moving pictures shown again restart (docs/plan.md Phase 67 item 2f)
# --------------------------------------------------------------------------

# A frame list drawn as a sprite: an animated layer.
WINK = ('image wink:\n'
        '    "eve.png"\n'
        '    0.1\n'
        '    "bob.png"\n'
        '    0.1\n'
        '    repeat\n')


def test_a_movie_seen_at_a_line_shown_again_with_a_dissolve_cuts(
        tmp_path: Path) -> None:
    """A Movie image the reader saw at a line, then `show mv with
    dissolve` (or `scene mv with dissolve`): Ren'Py's new copy is drawn at
    time 0, which plays the file again on the Movie's one channel
    (`Movie.render`, `config.replay_movie_sprites`), and both sides of
    the dissolve draw that channel, so the screen cuts to the video
    starting again. The item has no transition and does not play on;
    with no line its `moveOn` is the dissolve's seconds, as Ren'Py waits
    for it. A fade still dips to black and back, so it keeps its fade."""
    for name, clause in (("show", "    show mv with dissolve\n"),
                         ("scene", "    scene mv with dissolve\n")):
        manifest, ledger = convert_moving(tmp_path / name, (
            'label start:\n'
            '    scene mv\n'
            '    "The movie."\n') + clause + '    "A line."\n')
        assert kinds(manifest) == [("video", "The movie.", None),
                                   ("video", "A line.", None)], name
        shown = manifest["items"][1]
        assert shown["id"].startswith("mv-")
        assert "transition" not in shown
        assert "continues" not in shown
        assert any("plays its file again" in n for n in notes(ledger, shown))
    manifest, _ = convert_moving(tmp_path / "timed", (
        'label start:\n'
        '    scene mv\n'
        '    "The movie."\n'
        '    show mv with dissolve\n'
        '    show hall with dissolve\n'
        '    "A line."\n'))
    assert kinds(manifest) == [("video", "The movie.", None),
                               ("video", None, 0.5),
                               ("image", "A line.", None)]
    assert "transition" not in manifest["items"][1]
    assert manifest["items"][2]["transition"] == DISSOLVE
    manifest, _ = convert_moving(tmp_path / "fade", (
        'label start:\n'
        '    scene mv\n'
        '    "The movie."\n'
        '    show mv with fade\n'
        '    "A line."\n'))
    assert kinds(manifest) == [("video", "The movie.", None),
                               ("video", "A line.", None)]
    assert manifest["items"][1]["transition"]["kind"] == "fade"


def test_an_animation_seen_at_a_line_shown_again_dissolves_to_its_start(
        tmp_path: Path) -> None:
    """The clock's frame list seen at a line, then `show clock with
    dissolve` (or `scene clock with dissolve`): Ren'Py's `show` starts a
    new copy of the image's ATL from its first frame while the copy the
    `with None` took runs on, so the dissolve runs from the running frame
    to the first. An item with the dissolve that starts the animation
    again (no `continues`), as 1.21.0 already makes it: the player's
    picture going out keeps the frame it was on (docs/plan.md Phase 67
    item 2f)."""
    for name, clause in (("show", "    show clock with dissolve\n"),
                         ("scene", "    scene clock with dissolve\n")):
        manifest, _ = convert_moving(tmp_path / name, (
            'label start:\n'
            '    scene clock\n'
            '    "The clock."\n') + clause + '    "A line."\n')
        assert kinds(manifest) == [("animation", "The clock.", None),
                                   ("animation", "A line.", None)], name
        shown = manifest["items"][1]
        assert shown["transition"] == DISSOLVE
        assert "continues" not in shown


def test_an_animated_sprite_shown_again_with_a_clause_plays_on(
        tmp_path: Path) -> None:
    """An animated sprite seen at a line (or before a cutscene), then
    `show wink with dissolve`: Ren'Py starts a new copy from its first
    frame and dissolves to it from the running one. The format cannot
    draw that: reading on to an item whose layer is the same animated
    layer plays it on (docs/content-format.md, "Layered pictures"), so an
    item with the dissolve would show nothing new. The repeat stays as
    1.21.0 makes it, the line over the sprite playing on, or after the
    movie the scene again with the sprite from its first frame
    (docs/plan.md Phase 67 item 2f)."""
    manifest, _ = convert(tmp_path / "line", WINK + OPENING + (
        '    show wink\n'
        '    "Winking."\n'
        '    show wink with dissolve\n'
        '    "A line."\n'))
    assert layers_outline(manifest) == [("The yard.", 0, None),
                                        ("Winking.", 1, None),
                                        ("A line.", 0, None)]
    assert manifest["items"][2]["type"] == "text"
    manifest, _ = convert(tmp_path / "cutscene", WINK + OPENING + (
        '    show wink\n'
        '    "Winking."\n') + CUTSCENE + (
        '    show wink with dissolve\n'
        '    "A line."\n'), clip=True)
    assert kinds(manifest) == [("image", "The yard.", None),
                               ("image", "Winking.", None),
                               ("video", None, "media"),
                               ("image", "A line.", None)]
    after = manifest["items"][3]
    assert len(after["layers"]) == 1
    assert "transition" not in after


# --------------------------------------------------------------------------
# A channel Movie shown again plays on (docs/plan.md Phase 67 item 2g)
# --------------------------------------------------------------------------

# `tv`, a Movie image of the `movie` channel with no file of its own, fed
# by `play movie`, seen at a line.
TV_SEEN = ('label start:\n'
           '    scene tv\n'
           '    play movie "clip.mp4"\n'
           '    "The movie."\n')


def test_a_channel_movie_seen_at_a_line_shown_again_plays_on(
        tmp_path: Path) -> None:
    """`tv`, a Movie with a `channel` and no `play`, seen at a line, then
    shown again: with a dissolve, a fade, by `scene`, or bare. Ren'Py's
    `Movie.render` puts only a Movie with a file of its own (`_play`) in
    `channel_movie` and `reset_channels`, so `update_playing` never
    starts or stops this one's channel: what `play movie` gave it plays
    on. Each is an item that plays the video on (`continues`), not one
    that starts it again as item 2f's rule made it; a dissolve, drawing
    the one channel on both sides, still cuts, and with no line its
    seconds are the item's `moveOn`; a fade keeps its dip."""
    for name, shown in (("show", "    show tv with dissolve\n"),
                        ("scene", "    scene tv with dissolve\n"),
                        ("bare", "    show tv\n")):
        manifest, ledger = convert(tmp_path / name, TV_SEEN + shown + (
            '    "A line."\n'), clip=True)
        assert kinds(manifest) == [("video", "The movie.", None),
                                   ("video", "A line.", None)], name
        again = manifest["items"][1]
        assert again["id"].startswith("tv-"), name
        assert "transition" not in again, name
        assert again.get("continues") is True, name
        assert any("its channel plays on" in n
                   for n in notes(ledger, again)), name
        assert not any("plays its file again" in n
                       for n in notes(ledger, again)), name
    manifest, _ = convert(tmp_path / "timed", TV_SEEN + (
        '    show tv with dissolve\n'
        '    show hall with dissolve\n'
        '    "A line."\n'), clip=True)
    assert kinds(manifest) == [("video", "The movie.", None),
                               ("video", None, 0.5),
                               ("image", "A line.", None)]
    assert manifest["items"][1].get("continues") is True
    assert "transition" not in manifest["items"][1]
    manifest, _ = convert(tmp_path / "fade", TV_SEEN + (
        '    show tv with fade\n'
        '    "A line."\n'), clip=True)
    assert kinds(manifest) == [("video", "The movie.", None),
                               ("video", "A line.", None)]
    assert manifest["items"][1]["transition"]["kind"] == "fade"
    assert manifest["items"][1].get("continues") is True
    # Over a sprite shown since: the item before shows the same video.
    manifest, _ = convert(tmp_path / "sprite", TV_SEEN + (
        '    show eve\n'
        '    "Eve."\n'
        '    show tv with dissolve\n'
        '    "A line."\n'), clip=True)
    assert kinds(manifest) == [("video", "The movie.", None),
                               ("video", "Eve.", None),
                               ("video", "A line.", None)]
    assert manifest["items"][2].get("continues") is True


def test_a_channel_movie_played_again_starts_again(tmp_path: Path) -> None:
    """`play movie` given again while `tv` shows plays the file again from
    its start (`renpy.music.play` with no `if_changed`), so that item does
    not play on, and a Movie image with a file of its own shown again
    still starts it again (item 2f)."""
    manifest, _ = convert(tmp_path / "play", TV_SEEN + (
        '    play movie "clip.mp4"\n'
        '    "A line."\n'), clip=True)
    assert kinds(manifest) == [("video", "The movie.", None),
                               ("video", "A line.", None)]
    assert "continues" not in manifest["items"][1]
    manifest, _ = convert_moving(tmp_path / "own", (
        'label start:\n'
        '    scene mv\n'
        '    "The movie."\n'
        '    show mv\n'
        '    "A line."\n'))
    assert kinds(manifest) == [("video", "The movie.", None),
                               ("video", "A line.", None)]
    assert "continues" not in manifest["items"][1]


def test_a_channel_movie_shown_again_before_anything_shows_it(
        tmp_path: Path) -> None:
    """`show tv`, `play movie`, then `show tv` again (bare or with a
    dissolve) before any line: nothing drew the video before, so the line
    is its one item, starting it as `play movie` does, with no
    transition and nothing to play on from (docs/plan.md Phase 67 item
    2g)."""
    for name, shown in (("clause", "    show tv with dissolve\n"),
                        ("bare", "    show tv\n")):
        manifest, _ = convert(tmp_path / name, OPENING + (
            '    show tv\n'
            '    play movie "clip.mp4"\n') + shown + '    "A line."\n',
            clip=True)
        assert kinds(manifest) == [("image", "The yard.", None),
                                   ("video", "A line.", None)], name
        again = manifest["items"][1]
        assert "transition" not in again, name
        assert "continues" not in again, name
