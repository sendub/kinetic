"""Two transitions in a row (docs/plan.md Phase 67 item 4;
docs/extracting.md, "Colours and transitions", No stop for a
transition).

Ren'Py runs each `with` as an interaction that waits for its transition,
not for the reader. A dissolve or fade to black, a black picture, then
another statement with a `with` clause before any line, is two waits in a
row with no stop between them:

- where the second transition is a dissolve or a black fade, the two fold
  into the second item's `fade`, which draws exactly what Ren'Py draws:
  the old picture out to black over the first transition's `out`, black
  held for the rest of it and the second's own `out` and `hold` (black to
  black), then the new picture in over the second's `in` (a dissolve's
  seconds);
- where no fold is exact (a wipe, a fade through a colour), the black is
  an item that moves on after its transition (`moveOn`);
- at a route's end, before a join opening on `scene ... with fade` (or a
  line, a `scene`), the black moves on after its transition: the black a
  `show black with fade` leaves, and the game's black picture shown
  after a dissolve to black, which 1.21.0 made a stop. The join's item
  is every way in's, so the black cannot fold into it; each way in keeps
  its own black item.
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

# Full-screen pictures of their own tags, and `dark`, a picture every
# pixel of which is opaque black, as a game's own black picture is.
IMAGES = ('init python:\n'
          '    gui.init(64, 36)\n'
          'image hall = "hall.png"\n'
          'image porch = "porch.png"\n'
          'image attic = "attic.png"\n'
          'image room = "room.png"\n'
          'image dark = "dark.png"\n')
COLOURS = {"hall": "blue", "porch": "white", "attic": "gray",
           "room": "green", "dark": "black"}
OPENING = ('label start:\n'
           '    scene hall\n'
           '    "A line."\n')


def convert(tmp: Path, script: str) -> tuple[dict, dict]:
    """(manifest, ledger) of ``script`` converted, after checking the
    folder validates."""
    game = tmp / "proj" / "game"
    game.mkdir(parents=True)
    for name, colour in COLOURS.items():
        Image.new("RGB", (64, 36), colour).save(game / f"{name}.png")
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


def fade(out: float, hold: float, fade_in: float) -> dict:
    return {"kind": "fade", "out": out, "hold": hold, "in": fade_in}


def in_a_row(second: str, first: str = "dissolve") -> str:
    """A line over the hall, the hall hidden with ``first`` (black), the
    game's black picture, then the porch shown with ``second``, a line."""
    return OPENING + (f'    hide hall with {first}\n'
                      '    show dark\n'
                      f'    show porch with {second}\n'
                      '    "B line."\n')


def test_a_dissolve_to_black_then_a_fade_is_one_fade(tmp_path: Path) -> None:
    """`hide hall with dissolve`, `show dark`, `show porch with fade`: the
    dissolve's 0.5 s out, the fade's out (black to black) held, its in."""
    manifest, ledger = convert(tmp_path, in_a_row("fade"))
    assert outline(manifest) == [("hall-001", "A line.", None),
                                 ("porch-002", "B line.", None)]
    assert manifest["items"][1]["transition"] == fade(0.5, 0.5, 0.5)
    assert ledger["transitions"]["foldedToBlack"] == 1
    assert bare_stops(manifest) == []


def test_a_dissolve_to_black_then_a_dissolve(tmp_path: Path) -> None:
    manifest, _ = convert(tmp_path, in_a_row("dissolve"))
    assert outline(manifest) == [("hall-001", "A line.", None),
                                 ("porch-002", "B line.", None)]
    assert manifest["items"][1]["transition"] == fade(0.5, 0.0, 0.5)


def test_a_dissolve_to_black_then_a_long_dissolve(tmp_path: Path) -> None:
    manifest, _ = convert(tmp_path, in_a_row("Dissolve(2.0)"))
    assert outline(manifest) == [("hall-001", "A line.", None),
                                 ("porch-002", "B line.", None)]
    assert manifest["items"][1]["transition"] == fade(0.5, 0.0, 2.0)


def test_a_fade_to_black_then_a_fade(tmp_path: Path) -> None:
    """The first fade's in goes from black to black, held, as does the
    second's out."""
    manifest, _ = convert(tmp_path, in_a_row("fade", first="fade"))
    assert outline(manifest) == [("hall-001", "A line.", None),
                                 ("porch-002", "B line.", None)]
    assert manifest["items"][1]["transition"] == fade(0.5, 1.0, 0.5)


def test_sounds_between_go_to_the_folded_item(tmp_path: Path) -> None:
    """A sound played before the black picture and music after it, as
    games often do between the two transitions: still one fade."""
    game_sounds = OPENING + ('    hide hall with dissolve\n'
                             '    play sound "door.ogg"\n'
                             '    show dark\n'
                             '    play music "door.ogg"\n'
                             '    show porch with fade\n'
                             '    "B line."\n')
    manifest, _ = convert(tmp_path, game_sounds)
    assert [item["id"] for item in manifest["items"]] == ["hall-001",
                                                         "porch-002"]
    assert manifest["items"][1]["transition"] == fade(0.5, 0.5, 0.5)


def test_no_exact_fold_moves_on_after_its_transition(tmp_path: Path) -> None:
    """A wipe draws more than black coming in, so the black stays an item,
    moving on after the dissolve that showed it."""
    manifest, _ = convert(tmp_path, in_a_row("wiperight"))
    assert outline(manifest) == [("hall-001", "A line.", None),
                                 ("black-002", None, 0.5),
                                 ("porch-003", "B line.", None)]
    assert bare_stops(manifest) == []


def two_ways(end: str, join: str) -> str:
    """A menu whose two routes each end with ``end`` (a placeholder
    ``{tag}`` naming the route's own picture), then jump to ``join``."""
    return OPENING + (
        '    menu:\n'
        '        "Go out":\n'
        '            scene porch\n'
        '            "On the porch."\n'
        + end.format(tag="porch") +
        '            jump join\n'
        '        "Go up":\n'
        '            scene attic\n'
        '            "In the attic."\n'
        + end.format(tag="attic") +
        '            jump join\n'
        'label join:\n' + join)


HIDE_TO_DARK = ('            hide {tag} with dissolve\n'
                '            show dark\n')
JOIN_FADE = ('    scene room with fade\n'
             '    "In the room."\n')


def test_a_route_ending_on_black_after_a_dissolve_moves_on(
        tmp_path: Path) -> None:
    """Each route's dissolve to black, then the game's black picture,
    before a join opening on `scene ... with fade`: the black, the start
    of the join's fade on every way in, moves on after the dissolve (the
    join's item is every way in's, so the fade cannot go on into it)."""
    manifest, ledger = convert(tmp_path, two_ways(HIDE_TO_DARK, JOIN_FADE))
    assert outline(manifest) == [("hall-001", "A line.", None),
                                 ("porch-002", "On the porch.", None),
                                 ("dark-003", None, 0.5),
                                 ("attic-004", "In the attic.", None),
                                 ("dark-005", None, 0.5),
                                 ("room-006", "In the room.", None)]
    for item in manifest["items"][2], manifest["items"][4]:
        assert item["transition"] == fade(0.5, 0.0, 0.0)
    assert manifest["items"][5]["transition"] == fade(0.5, 0.0, 0.5)
    routes = manifest["branches"][0]["routes"]
    assert [route["end"] for route in routes] == ["dark-003", "dark-005"]
    assert ledger["transitions"]["timedItems"] == 2


def test_a_route_ending_on_black_after_a_fade(tmp_path: Path) -> None:
    """A fade to black's in goes from black to black: the black picture
    moves on after the whole fade."""
    manifest, _ = convert(tmp_path, two_ways(
        '            hide {tag} with fade\n'
        '            show dark\n', JOIN_FADE))
    got = outline(manifest)
    assert [got[2], got[4]] == [("dark-003", None, 1.0),
                                ("dark-005", None, 1.0)]
    assert manifest["items"][2]["transition"] == fade(0.5, 0.5, 0.0)


def test_a_route_ending_on_black_before_a_line_said_over_it(
        tmp_path: Path) -> None:
    """The join opens on a line, which Ren'Py says over the black once
    the dissolve has run: the black moves on to it after the dissolve."""
    manifest, _ = convert(tmp_path, two_ways(HIDE_TO_DARK,
                                             '    "In the dark."\n'))
    got = outline(manifest)
    assert [got[2], got[4], got[5]] == [("dark-003", None, 0.5),
                                        ("dark-005", None, 0.5),
                                        ("line-006", "In the dark.", None)]
    assert bare_stops(manifest) == []


def test_only_the_way_in_ending_on_black_moves_on(tmp_path: Path) -> None:
    """One route ends on the black, the other on its line: the ways in
    disagree, so the join's item keeps its own fade, and only the black
    route's last item moves on."""
    manifest, _ = convert(tmp_path, two_ways(
        '', JOIN_FADE).replace(
        '            "On the porch."\n',
        '            "On the porch."\n' + HIDE_TO_DARK.format(tag="porch")))
    assert outline(manifest) == [("hall-001", "A line.", None),
                                 ("porch-002", "On the porch.", None),
                                 ("dark-003", None, 0.5),
                                 ("attic-004", "In the attic.", None),
                                 ("room-005", "In the room.", None)]
    assert manifest["items"][4]["transition"] == fade(0.5, 0.0, 0.5)


def test_a_route_ending_show_black_with_fade(tmp_path: Path) -> None:
    """`show black with fade` ending each route before the join's `scene
    ... with fade`: the black moves on after its fade."""
    manifest, _ = convert(tmp_path, two_ways(
        '            show black with fade\n', JOIN_FADE))
    got = outline(manifest)
    assert [got[2], got[4], got[5]] == [("black-003", None, 1.0),
                                        ("black-005", None, 1.0),
                                        ("room-006", "In the room.", None)]
    assert bare_stops(manifest) == []
