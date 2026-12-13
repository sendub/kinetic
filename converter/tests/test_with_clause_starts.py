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

from PIL import Image

from kinetic_extract.cli import main as cli_main
from test_jump_menus import ogg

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


def convert(tmp: Path, script: str) -> tuple[dict, dict]:
    """(manifest, ledger) of ``script`` converted, after checking the
    folder validates."""
    game = tmp / "proj" / "game"
    game.mkdir(parents=True)
    for name, colour in COLOURS.items():
        Image.new("RGB", (64, 36), colour).save(game / f"{name}.png")
    Image.new("RGBA", (16, 30), (255, 255, 0, 255)).save(game / "eve.png")
    Image.new("RGBA", (16, 30), (0, 255, 255, 255)).save(game / "bob.png")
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
    first frame and each dissolved one on screen for its dissolve."""
    pairs = [("hall", "porch"), ("attic", "cellar"), ("hall", "porch"),
             ("attic", "cellar")]
    script = OPENING + "".join(f'    show {a}\n    show {b} with dissolve\n'
                               for a, b in pairs) + '    "A line."\n'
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
    first and the second still folds."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    show hall\n'
        '    pause 0.1\n'
        '    show porch\n'
        '    pause 0.1\n'
        '    show attic\n'
        '    show cellar with dissolve\n'
        '    pause 0.1\n'
        '    show hall\n'
        '    pause 0.1\n'
        '    "A line."\n'))
    kinds = [(i["type"], i.get("moveOn")) for i in manifest["items"]]
    assert kinds == [("image", None), ("animation", "media"),
                     ("image", 0), ("animation", "media"), ("text", None)]
    assert manifest["items"][3]["transition"] == DISSOLVE
    assert ledger["transitions"]["flipBooks"]["animations"] == 2
