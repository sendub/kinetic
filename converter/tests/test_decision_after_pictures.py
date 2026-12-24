"""A decision's bare `after` picture moves on at once (docs/plan.md Phase
67 item 1; docs/extracting.md, "Colours and transitions").

A picture shown with no line before a menu or an `if` chain is the item
the decision hangs off. Ren'Py shows the menu, or says the first line of
the arm the chain takes, over that picture with no wait, so the item
moves on by itself (`moveOn`): at once with no transition, after its
`with`'s seconds with one, as Ren'Py's `with` waits for the transition
only. A following decision then enters its route (or passes on to its
`continueAt`) with no key, and any other decision shows its choice at
once. A picture Ren'Py did wait on (an untimed `pause` after it), or a
line the decision hangs off, keeps its stop, and so does the picture
before a menu that is no decision (withdrawn: its choices' lines read in
a row), where Ren'Py waits for the choice, unless its caption is laid
out as a line after it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image

from kinetic_extract.cli import main as cli_main

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
import validate_content  # noqa: E402

IMAGES = ('image bg yard = "yard.png"\n'
          'image bg room = "room.png"\n'
          'image bg broken = "broken.png"\n'
          'image bob = "bob.png"\n')
# A menu that sets `pick`, then a line: the shape an `if` on it follows.
PICK = ('label start:\n'
        '    scene bg yard\n'
        '    "The yard."\n'
        '    menu:\n'
        '        "Red":\n'
        '            $ pick = "r"\n'
        '            "Red it is."\n'
        '        "Green":\n'
        '            $ pick = "g"\n'
        '            "Green it is."\n'
        '        "Blue":\n'
        '            $ pick = "b"\n'
        '            "Blue it is."\n'
        '    "Later."\n')
ARMS = ('    if pick == "r":\n'
        '        "The red arm."\n'
        '    elif pick == "g":\n'
        '        "The green arm."\n'
        '    else:\n'
        '        "The other arm."\n'
        '    "The end."\n'
        '    return\n')
CHOICE = ('    menu:\n'
          '        "Left":\n'
          '            "Left it is."\n'
          '        "Right":\n'
          '            "Right it is."\n'
          '    "The end."\n'
          '    return\n')
OPENING = ('label start:\n'
           '    scene bg yard\n'
           '    "The yard."\n')


def convert(tmp: Path, script: str) -> tuple[dict, dict]:
    """(manifest, ledger) of ``script`` converted, after checking the
    folder validates."""
    game = tmp / "proj" / "game"
    game.mkdir(parents=True)
    Image.new("RGB", (64, 36), "red").save(game / "yard.png")
    Image.new("RGB", (64, 36), "green").save(game / "room.png")
    Image.new("RGBA", (16, 30), (0, 255, 255, 255)).save(game / "bob.png")
    # A picture the asset pass drops (not an image): a decision with an
    # item of it in a route is withdrawn.
    (game / "broken.png").write_bytes(b"\x00" * 64)
    (game / "script.rpy").write_text(IMAGES + script, encoding="utf-8")
    out = tmp / "out"
    assert cli_main([str(tmp / "proj"), str(out)]) == 0
    assert validate_content.validate_folder(out) == []
    return (json.loads((out / "manifest.json").read_text("utf-8")),
            json.loads((out / "build-ledger.json").read_text("utf-8")))


def after_of(manifest: dict, index: int = -1) -> dict:
    """The `after` item of the decision at ``index``."""
    after = manifest["branches"][index]["after"]
    return next(i for i in manifest["items"] if i["id"] == after)


def texts(manifest: dict) -> list[str | None]:
    return [item.get("text") for item in manifest["items"]]


def notes_of(ledger: dict, item: dict) -> list[str]:
    return ledger["items"][item["id"]]["notes"]


def test_a_following_chain_after_a_bare_picture_moves_on_at_once(
        tmp_path: Path) -> None:
    """`hide`, `show`, an `if` on the pick with an `else`: the picture
    the chain follows moves on at once, the arms' first lines said over
    it."""
    manifest, ledger = convert(tmp_path, PICK + (
        '    hide bg\n'
        '    show bg room\n') + ARMS)
    chain = manifest["branches"][-1]
    assert chain["follows"] == manifest["branches"][0]["id"]
    after = after_of(manifest)
    assert after["file"] and "text" not in after
    assert after["moveOn"] == 0
    assert "transition" not in after
    assert texts(manifest)[-5:] == [None, "The red arm.", "The green arm.",
                                    "The other arm.", "The end."]
    # The arms' first lines are text items over that picture.
    starts = {r["start"] for r in chain["routes"]}
    assert all(i["type"] == "text" for i in manifest["items"]
               if i["id"] in starts)
    assert ledger["transitions"]["intoDecision"] == 1
    assert any("no line before the if chain" in n and "at once" in n
               for n in notes_of(ledger, after))
    # Nothing else moves on by itself.
    assert [i["id"] for i in manifest["items"] if "moveOn" in i] \
        == [after["id"]]


def test_a_following_chain_with_no_else_passes_over_the_same_picture(
        tmp_path: Path) -> None:
    """No `else`: a reader who chose Blue takes no arm, and the decision
    passes on to its `continueAt` over the same timed picture."""
    manifest, _ledger = convert(tmp_path, PICK + (
        '    show bg room\n'
        '    if pick == "r":\n'
        '        "The red arm."\n'
        '    elif pick == "g":\n'
        '        "The green arm."\n'
        '    "The end."\n'
        '    return\n'))
    chain = manifest["branches"][-1]
    assert "follows" in chain
    labels = {r["label"] for r in manifest["branches"][0]["routes"]}
    taken = {w for r in chain["routes"] for w in r["when"]}
    blue = next(r["id"] for r in manifest["branches"][0]["routes"]
                if r["label"] == "Blue")
    assert len(labels) == 3 and blue not in taken
    end = next(i for i in manifest["items"] if i.get("text") == "The end.")
    assert chain["continueAt"] == end["id"]
    assert after_of(manifest)["moveOn"] == 0


def test_a_menu_after_a_bare_picture_shows_at_once(tmp_path: Path) -> None:
    """A menu with no line before it, with or without a caption, and over
    a sprite just shown: Ren'Py shows it over the picture at once."""
    for name, before, menu in (
            ("plain", "    show bg room\n", CHOICE),
            ("caption", "    show bg room\n",
             CHOICE.replace("    menu:\n",
                            '    menu:\n        "Which way?"\n')),
            ("sprite", "    show bob\n", CHOICE)):
        manifest, ledger = convert(tmp_path / name, OPENING + before + menu)
        after = after_of(manifest)
        assert "text" not in after, name
        assert after["moveOn"] == 0, name
        assert ledger["transitions"]["intoDecision"] == 1, name
        assert any("no line before the menu" in n
                   for n in notes_of(ledger, after)), name
    assert len(after_of(manifest)["layers"]) == 1


def test_a_with_before_the_decision_waits_for_its_transition(
        tmp_path: Path) -> None:
    """`show ... with dissolve`, or a bare `with dissolve`, then the
    decision: Ren'Py waits for the dissolve, not the reader."""
    for name, shown in (
            ("clause", "    show bg room with dissolve\n"),
            ("statement", "    show bg room\n    with dissolve\n")):
        manifest, ledger = convert(tmp_path / name, PICK + shown + ARMS)
        after = after_of(manifest)
        assert after["transition"] == {"kind": "dissolve", "seconds": 0.5}
        assert after["moveOn"] == 0.5, name
        assert any("after 0.5 s" in n for n in notes_of(ledger, after))
        manifest, _ledger = convert(tmp_path / f"{name}-menu",
                                    OPENING + shown + CHOICE)
        assert after_of(manifest)["moveOn"] == 0.5, name


def test_a_picture_ren_py_waits_on_keeps_its_stop(tmp_path: Path) -> None:
    """An untimed `pause` after the picture waits for the reader; a line
    the decision hangs off is a stop; a timed pause keeps its own time."""
    manifest, ledger = convert(tmp_path / "pause", PICK + (
        '    show bg room\n'
        '    pause\n') + ARMS)
    after = after_of(manifest)
    assert "text" not in after and "moveOn" not in after
    assert "intoDecision" not in ledger["transitions"]
    manifest, ledger = convert(tmp_path / "line", PICK + (
        '    show bg room\n'
        '    "The room."\n') + ARMS)
    after = after_of(manifest)
    assert after["text"] == "The room." and "moveOn" not in after
    assert "intoDecision" not in ledger["transitions"]
    manifest, ledger = convert(tmp_path / "timed", PICK + (
        '    show bg room\n'
        '    pause 1.0\n') + ARMS)
    assert after_of(manifest)["moveOn"] == 1.0
    assert "intoDecision" not in ledger["transitions"]
    manifest, _ledger = convert(tmp_path / "menu", OPENING + (
        '    show bg room\n'
        '    pause\n') + CHOICE)
    assert "moveOn" not in after_of(manifest)


def test_a_change_after_the_wait_moves_on_and_the_waited_picture_stays(
        tmp_path: Path) -> None:
    """`show`, `pause`, a sprite shown, the chain: the picture the pause
    waited on stays a stop, the screen with the sprite moves on at once."""
    manifest, _ledger = convert(tmp_path, PICK + (
        '    show bg room\n'
        '    pause\n'
        '    show bob\n') + ARMS)
    after = after_of(manifest)
    assert after["moveOn"] == 0 and len(after["layers"]) == 1
    k = manifest["items"].index(after)
    waited = manifest["items"][k - 1]
    assert "text" not in waited and "moveOn" not in waited


def test_a_story_opening_on_a_menu_moves_on_from_black(
        tmp_path: Path) -> None:
    """A menu before any picture hangs off a black still: at once, unless
    a pause waited on that black first."""
    manifest, _ledger = convert(tmp_path / "menu",
                                "label start:\n" + CHOICE)
    assert after_of(manifest)["moveOn"] == 0
    manifest, _ledger = convert(tmp_path / "pause",
                                "label start:\n    pause\n" + CHOICE)
    assert "moveOn" not in after_of(manifest)


# The first route of each shows a picture with no line that the asset
# pass drops, so the decision is withdrawn and its routes' lines read in a
# row.
BROKEN = ('scene bg broken\n{0}pause\n{0}scene bg room\n{0}')
WITHDRAWN = CHOICE.replace('            "Left it is."\n',
                           '            ' + BROKEN.format(' ' * 12)
                           + '"Left it is."\n')


def test_a_withdrawn_menu_keeps_the_stop_ren_py_waits_on(
        tmp_path: Path) -> None:
    """A withdrawn menu's choices read in a row: Ren'Py waits for the
    choice over the picture, so the picture is a stop again, noted; with
    a caption, the caption laid out as a line after it is that stop and
    the picture moves on into it."""
    manifest, ledger = convert(tmp_path / "plain", OPENING + (
        '    show bg room\n') + WITHDRAWN)
    assert "branches" not in manifest
    room = manifest["items"][1]
    assert "text" not in room and "moveOn" not in room
    assert texts(manifest)[2:] == ["Left it is.", "Right it is.",
                                   "The end."]
    assert "intoDecision" not in ledger["transitions"]
    assert any("stays linear: a stop" in n for n in notes_of(ledger, room))
    assert not any(n.startswith("no line before the menu at")
                   and "moves on" in n for n in notes_of(ledger, room))
    manifest, ledger = convert(tmp_path / "caption", OPENING + (
        '    show bg room\n') + WITHDRAWN.replace(
            "    menu:\n", '    menu:\n        "Which way?"\n'))
    assert "branches" not in manifest
    room = manifest["items"][1]
    assert room["moveOn"] == 0
    assert manifest["items"][2]["text"] == "Which way?"
    assert ledger["transitions"]["intoDecision"] == 1


def test_a_withdrawn_chain_keeps_moving_on(tmp_path: Path) -> None:
    """An `if` chain withdrawn reads its arms in a row; Ren'Py waits for
    nothing there, so the picture still moves on at once."""
    manifest, ledger = convert(tmp_path, PICK + (
        '    show bg room\n') + ARMS.replace(
            '        "The red arm."\n',
            '        ' + BROKEN.format(' ' * 8) + '"The red arm."\n'))
    assert len(manifest["branches"]) == 1
    room = next(i for i in manifest["items"]
                if i.get("text") is None and "file" in i)
    assert room["moveOn"] == 0
    assert ledger["transitions"]["intoDecision"] == 1
