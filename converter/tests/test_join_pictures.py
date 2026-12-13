"""The picture on screen at a decision's join (docs/plan.md Phase 60 item
9r): the one every route reaching the join left, or unknown where they
differ, not the last route's. The player shows each reader the picture
their own route left (docs/content-format.md, "Text items"), so a say
statement's image attributes at the join apply only when they give every
route's picture the same one.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

import pytest
from PIL import Image

from kinetic_extract.cli import main as cli_main

from test_cues_after_nested_menus import withdrawals
from test_jump_menus import REPO_ROOT, check_folder, extract, run_kinetic

pytestmark = pytest.mark.browser

HEAD = ('define e = Character("Eve", image="eve")\n'
        'image eve casual calm = "c-calm.png"\n'
        'image eve casual glad = "c-glad.png"\n'
        'image eve formal calm = "f-calm.png"\n'
        'image eve formal glad = "f-glad.png"\n')


def pictures(game: Path) -> None:
    (game / "images").mkdir(parents=True, exist_ok=True)
    for k, name in enumerate(("c-calm", "c-glad", "f-calm", "f-glad")):
        Image.new("RGB", (32, 18), (40 * k, 90, 160)).save(
            game / "images" / f"{name}.png")


def run(tmp_path: Path, script: str) -> tuple[Path, dict, dict]:
    pictures(tmp_path / "proj" / "game")
    return extract(tmp_path, script)


def item_of(manifest: dict, text: str) -> dict:
    (item,) = [i for i in manifest["items"] if i.get("text") == text]
    return item


def asset_of(ledger: dict, item: dict) -> str:
    return Path(ledger["items"][item["id"]]["asset"]).stem


def notes_of(ledger: dict, item: dict) -> list[str]:
    return ledger["items"][item["id"]]["notes"]


def menu(first: str, second: str, after: str) -> str:
    """A menu whose two routes meet at the join, ``after`` its lines."""
    return (HEAD + 'label start:\n'
            '    scene bg\n'
            '    "Which coat?"\n'
            '    menu:\n'
            '        "The casual one":\n'
            f'{first}'
            '        "The formal one":\n'
            f'{second}'
            f'{after}'
            '    "The end."\n'
            '    return\n')


def test_attributes_at_a_join_of_different_pictures_are_not_applied(
        tmp_path: Path) -> None:
    """Route one leaves `eve casual calm`, route two `eve formal calm`:
    `e glad` there is `eve casual glad` on one and `eve formal glad` on
    the other, so the join's line stays a line over each route's own
    picture. Before, the last route's picture took the attributes, and
    every route showed `eve formal glad` there."""
    out, manifest, ledger = run(tmp_path, menu(
        '            show eve casual calm\n'
        '            e "Casual."\n',
        '            show eve formal calm\n'
        '            e "Formal."\n',
        '    e glad "Shall we?"\n'))
    (decision,) = manifest["branches"]
    join = item_of(manifest, "Shall we?")
    assert decision["continueAt"] == join["id"]
    assert join["type"] == "text"
    assert any("routes meeting here left different pictures" in note
               for note in notes_of(ledger, join))
    # One item over each route's picture cannot change the picture
    # itself: reported (docs/plan.md Phase 65 item 4c).
    assert any(r["reason"].startswith(
        "image attributes at a join of different pictures not applied: "
        "the routes meeting here left different pictures")
        for r in ledger["report"])
    check_folder(tmp_path, out, manifest)


def test_attributes_at_a_join_apply_when_every_route_gives_one_picture(
        tmp_path: Path) -> None:
    """Both routes leave `eve casual ...` pictures that `e glad` makes
    `eve casual glad`: the join's line shows that picture."""
    out, manifest, ledger = run(tmp_path, menu(
        '            show eve casual calm\n'
        '            e "Calm."\n',
        '            show eve casual glad\n'
        '            e "Glad."\n'
        '            show eve casual calm\n'
        '            e "Calm again."\n',
        '    e glad "Shall we?"\n'))
    join = item_of(manifest, "Shall we?")
    assert join["type"] == "image"
    assert asset_of(ledger, join) == "c-glad"
    check_folder(tmp_path, out, manifest)


def test_a_show_at_a_join_of_different_pictures_keeps_no_attributes(
        tmp_path: Path) -> None:
    """`show eve glad` names no image: Ren'Py keeps the shown
    attributes, which differ by route, so none are kept and the name as
    written stands (here the images folder has none: the picture stays,
    as for any visual that resolves nowhere). Before, the last route's
    `formal` was kept: `eve formal glad` for every route."""
    out, manifest, ledger = run(tmp_path, menu(
        '            show eve casual calm\n'
        '            e "Casual."\n',
        '            show eve formal calm\n'
        '            e "Formal."\n',
        '    show eve glad\n'
        '    e "Shall we?"\n'))
    join = item_of(manifest, "Shall we?")
    assert join["type"] == "text"
    check_folder(tmp_path, out, manifest)


def test_a_temporary_picture_on_the_last_route_still_waits_for_the_join(
        tmp_path: Path) -> None:
    """Guard: the last route ends on a line with temporary attributes,
    whose picture Ren'Py takes back after it. That picture still goes on
    the join's line, as before, though the other route left another:
    withdrawn, the decision's routes read in a row leave it (item 9o3h),
    and the walk cannot know the asset pass will withdraw it. Here the
    routes' pictures are different files, which one text item over each
    route's picture cannot show (docs/plan.md Phase 65 item 4e): it stays,
    reported."""
    out, manifest, ledger = run(tmp_path, menu(
        '            show eve casual calm\n'
        '            e "Casual."\n',
        '            show eve formal calm\n'
        '            e @ glad "Formal, briefly glad."\n',
        '    "They set off."\n'))
    join = item_of(manifest, "They set off.")
    assert join["type"] == "image"
    assert asset_of(ledger, join) == "f-calm"
    assert any(r["reason"].startswith(
        "temporary image attributes at a route's end not shown at a join "
        "of different pictures: the line after it shows the picture the "
        "last route's") for r in ledger["report"])
    check_folder(tmp_path, out, manifest)


def test_a_common_picture_at_a_join_is_known(tmp_path: Path) -> None:
    """Both routes end on `eve casual calm`, shown by each: the picture
    at the join is known and the attributes apply, as before."""
    out, manifest, ledger = run(tmp_path, menu(
        '            show eve casual calm\n'
        '            e "One."\n',
        '            show eve formal glad\n'
        '            e "Two."\n'
        '            show eve casual calm\n'
        '            e "Two, calmer."\n',
        '    e glad "Shall we?"\n'))
    join = item_of(manifest, "Shall we?")
    assert join["type"] == "image"
    assert asset_of(ledger, join) == "c-glad"
    check_folder(tmp_path, out, manifest)


def test_a_nested_join_of_different_pictures_leaves_its_route_unknown(
        tmp_path: Path) -> None:
    """A nested menu's routes leave different pictures and its join ends
    the outer route: that route's picture is either, so at the outer
    join `e glad` gives two pictures and is not applied."""
    script = (HEAD + 'label start:\n'
              '    scene bg\n'
              '    "Which way?"\n'
              '    menu:\n'
              '        "Indoors":\n'
              '            "Which coat?"\n'
              '            menu:\n'
              '                "The casual one":\n'
              '                    show eve casual calm\n'
              '                    e "Casual."\n'
              '                "The formal one":\n'
              '                    show eve formal calm\n'
              '                    e "Formal."\n'
              '            "Coats on."\n'
              '        "Outdoors":\n'
              '            show eve formal calm\n'
              '            e "Outside, formally."\n'
              '    e glad "Shall we?"\n'
              '    "The end."\n'
              '    return\n')
    out, manifest, ledger = run(tmp_path, script)
    assert len(manifest["branches"]) == 2
    join = item_of(manifest, "Shall we?")
    assert join["type"] == "text"
    assert any("routes meeting here left different pictures" in note
               for note in notes_of(ledger, join))
    check_folder(tmp_path, out, manifest)


# Item 9r2: no route-start picture repeats over a join of different
# pictures. Each later route's first line, and a shared span's, is said
# over the picture on screen at its menu (or where its routes reach it):
# while that picture depends on the reader's route, the line is a `text`
# item, which the player resolves on the reader's path.

SECOND_MENU = ('    "Where now?"\n'
               '    menu:\n'
               '        "The park":\n'
               '            show eve casual glad\n'
               '            e "Park."\n'
               '        "The shop":\n'
               '            e "Shop."\n'
               '    "Home."\n')


def test_a_later_route_after_a_join_of_different_pictures_repeats_none(
        tmp_path: Path) -> None:
    """The coat menu's routes leave `eve casual calm` and `eve formal
    calm`; the next menu's first route shows `eve casual glad`. Its
    second route's first line is said over the coat route's picture,
    so it is a line, not a repeat of the formal coat (before, every
    reader saw that one there)."""
    out, manifest, ledger = run(tmp_path, menu(
        '            show eve casual calm\n'
        '            e "Casual."\n',
        '            show eve formal calm\n'
        '            e "Formal."\n',
        SECOND_MENU))
    assert len(manifest["branches"]) == 2
    shop = item_of(manifest, "Shop.")
    assert shop["type"] == "text"
    # The second menu's join: its routes left `eve casual glad` and
    # either coat, so that picture is unknown too.
    assert item_of(manifest, "Home.")["type"] == "text"
    check_folder(tmp_path, out, manifest)


def test_attributes_at_a_later_route_start_after_differing_join(
        tmp_path: Path) -> None:
    """The walk's picture at the second route's start is the coat
    route's, unknown, not the first route's `eve casual glad`: `e glad`
    there gives each coat's glad picture, so it is not applied. Before,
    the repeat of the formal coat took it (`eve formal glad`)."""
    out, manifest, ledger = run(tmp_path, menu(
        '            show eve casual calm\n'
        '            e "Casual."\n',
        '            show eve formal calm\n'
        '            e "Formal."\n',
        SECOND_MENU.replace('e "Shop."', 'e glad "Shop."')))
    shop = item_of(manifest, "Shop.")
    assert shop["type"] == "text"
    assert any("routes meeting here left different pictures" in note
               for note in notes_of(ledger, shop))
    check_folder(tmp_path, out, manifest)


def test_a_later_route_after_a_join_of_one_picture_keeps_its_repeat(
        tmp_path: Path) -> None:
    """Guard: both coat routes end on `eve casual calm`, so that picture
    is on screen at the next menu for every reader, and its second
    route's first line repeats it after the first route's `eve casual
    glad`, as before."""
    out, manifest, ledger = run(tmp_path, menu(
        '            show eve casual calm\n'
        '            e "Casual."\n',
        '            show eve formal calm\n'
        '            e "Formal."\n'
        '            show eve casual calm\n'
        '            e "Casual after all."\n',
        SECOND_MENU))
    shop = item_of(manifest, "Shop.")
    assert shop["type"] == "image"
    assert asset_of(ledger, shop) == "c-calm"
    assert any("repeats the visual on screen at the menu" in note
               for note in notes_of(ledger, shop))
    check_folder(tmp_path, out, manifest)


def test_a_picture_shown_after_a_differing_join_is_repeated(
        tmp_path: Path) -> None:
    """Guard: a `show` between the join and the next menu makes the
    picture known again, so the second route's first line repeats it."""
    out, manifest, ledger = run(tmp_path, menu(
        '            show eve casual calm\n'
        '            e "Casual."\n',
        '            show eve formal calm\n'
        '            e "Formal."\n',
        '    show eve formal glad\n' + SECOND_MENU))
    shop = item_of(manifest, "Shop.")
    assert shop["type"] == "image"
    assert asset_of(ledger, shop) == "f-glad"
    check_folder(tmp_path, out, manifest)


def span_script(fight: str, run_: str) -> str:
    """Fight and Run go on to the shared label `lose`; Talk shows
    `eve formal glad` and goes on to the join."""
    return (HEAD + 'label start:\n'
            '    scene bg\n'
            '    "What now?"\n'
            '    menu:\n'
            '        "Fight":\n'
            f'{fight}'
            '            jump lose\n'
            '        "Run":\n'
            f'{run_}'
            '            jump lose\n'
            '        "Talk":\n'
            '            show eve formal glad\n'
            '            e "Talk."\n'
            '            jump after\n'
            'label lose:\n'
            '    "You lose."\n'
            '    "It hurts."\n'
            '    jump after\n'
            'label after:\n'
            '    "After."\n'
            '    return\n')


def test_a_span_led_into_from_different_pictures_repeats_none(
        tmp_path: Path) -> None:
    """Fight leaves `eve casual calm`, Run `eve formal calm`, before the
    span both go on to: its first line is said over the reader's lead's
    picture, so it is a line, not a repeat of Fight's (before, every
    reader saw Fight's picture there)."""
    out, manifest, ledger = run(tmp_path, span_script(
        '            show eve casual calm\n'
        '            e "Fight."\n',
        '            show eve formal calm\n'
        '            e "Run."\n'))
    (decision,) = manifest["branches"]
    (span,) = decision["shared"]
    lose = item_of(manifest, "You lose.")
    assert span["start"] == lose["id"]
    assert lose["type"] == "text"
    check_folder(tmp_path, out, manifest)


def test_attributes_at_a_span_start_led_into_from_different_pictures(
        tmp_path: Path) -> None:
    """The walk's picture at the span's start is either lead's: `e glad`
    there gives two pictures and is not applied. Before, the repeat of
    Fight's picture took it (`eve casual glad`)."""
    out, manifest, ledger = run(tmp_path, span_script(
        '            show eve casual calm\n'
        '            e "Fight."\n',
        '            show eve formal calm\n'
        '            e "Run."\n').replace('"You lose."', 'e glad "You lose."'))
    lose = item_of(manifest, "You lose.")
    assert lose["type"] == "text"
    assert any("routes meeting here left different pictures" in note
               for note in notes_of(ledger, lose))
    check_folder(tmp_path, out, manifest)


def test_a_span_led_into_from_one_picture_keeps_its_repeat(
        tmp_path: Path) -> None:
    """Guard: Fight and Run both leave `eve casual calm`, so the span's
    first line repeats it after Talk's `eve formal glad`, as before."""
    out, manifest, ledger = run(tmp_path, span_script(
        '            show eve casual calm\n'
        '            e "Fight."\n',
        '            show eve casual calm\n'
        '            e "Run."\n'))
    lose = item_of(manifest, "You lose.")
    assert lose["type"] == "image"
    assert asset_of(ledger, lose) == "c-calm"
    assert any("where the walk first read the shared span" in note
               for note in notes_of(ledger, lose))
    check_folder(tmp_path, out, manifest)


def test_a_span_first_read_over_an_unknown_picture_repeats_none(
        tmp_path: Path) -> None:
    """The walk first reads the span `lose` in a nested route that
    starts after the coat menu's join, with nothing shown: the picture
    there is either coat's, so the span's first line is a line, not a
    repeat of the formal coat (before, every reader saw it there). The
    nested route names the span, so the outer decision's own routes
    reaching it are one: the picture where the walk first read it
    decides."""
    out, manifest, ledger = run(tmp_path, HEAD + (
        'label start:\n'
        '    scene bg\n'
        '    "Which coat?"\n'
        '    menu:\n'
        '        "The casual one":\n'
        '            show eve casual calm\n'
        '            e "Casual."\n'
        '        "The formal one":\n'
        '            show eve formal calm\n'
        '            e "Formal."\n'
        '    "Which way?"\n'
        '    menu:\n'
        '        "Indoors":\n'
        '            "Which door?"\n'
        '            menu:\n'
        '                "Red":\n'
        '                    jump lose\n'
        '                "Blue":\n'
        '                    show eve formal glad\n'
        '                    e "Blue."\n'
        '            "Doors done."\n'
        '        "Outdoors":\n'
        '            show eve casual glad\n'
        '            e "Out."\n'
        '            jump lose\n'
        '    jump after\n'
        'label lose:\n'
        '    "You lose."\n'
        '    jump after\n'
        'label after:\n'
        '    "After."\n'
        '    return\n'))
    spans = [s for b in manifest["branches"] for s in b.get("shared", [])]
    lose = item_of(manifest, "You lose.")
    assert [s["start"] for s in spans] == [lose["id"]]
    assert lose["type"] == "text"
    check_folder(tmp_path, out, manifest)


def nested_span_script(hide: str) -> str:
    """Fight leaves `eve casual calm` and goes on to the shared label
    `lose`; Run leaves it too, then a nested menu whose Hide shows
    ``hide`` and goes on to `lose` as well, Stop going on to the join;
    Talk shows `eve formal glad` and goes on to the join."""
    return (HEAD + 'label start:\n'
            '    scene bg\n'
            '    "What now?"\n'
            '    menu:\n'
            '        "Fight":\n'
            '            show eve casual calm\n'
            '            e "Fight."\n'
            '            jump lose\n'
            '        "Run":\n'
            '            show eve casual calm\n'
            '            e "Run."\n'
            '            menu:\n'
            '                "Hide":\n'
            f'                    show {hide}\n'
            '                    e "Hide."\n'
            '                    jump lose\n'
            '                "Stop":\n'
            '                    e "Stop."\n'
            '            jump after\n'
            '        "Talk":\n'
            '            show eve formal glad\n'
            '            e "Talk."\n'
            '            jump after\n'
            'label lose:\n'
            '    "You lose."\n'
            '    "It hurts."\n'
            '    jump after\n'
            'label after:\n'
            '    "After."\n'
            '    return\n')


def test_a_span_a_nested_route_led_into_from_another_picture_repeats_none(
        tmp_path: Path) -> None:
    """Fight leaves `eve casual calm` before the span; the nested route
    Hide leaves `eve formal calm`. The ways in left different pictures,
    so the span's first line is a line said over the reader's route's
    picture (docs/plan.md Phase 65 item 3e: before, only the outer
    decision's own routes counted, and a reader through Hide saw Fight's
    casual coat there)."""
    out, manifest, ledger = run(tmp_path, nested_span_script(
        "eve formal calm"))
    spans = [s for b in manifest["branches"] for s in b.get("shared", [])]
    lose = item_of(manifest, "You lose.")
    assert [s["start"] for s in spans] == [lose["id"]]
    hide = [r for b in manifest["branches"] for r in b["routes"]
            if r["label"] == "Hide"]
    assert [r["then"] for r in hide] == [spans[0]["id"]]
    assert lose["type"] == "text"
    check_folder(tmp_path, out, manifest)


def test_a_span_nested_routes_led_into_from_one_picture_keeps_its_repeat(
        tmp_path: Path) -> None:
    """Guard: Fight and the nested route Hide both leave `eve casual
    calm`, so the span's first line repeats it after Talk's `eve formal
    glad`, as before."""
    out, manifest, ledger = run(tmp_path, nested_span_script(
        "eve casual calm"))
    lose = item_of(manifest, "You lose.")
    assert lose["type"] == "image"
    assert asset_of(ledger, lose) == "c-calm"
    assert any("where the walk first read the shared span" in note
               for note in notes_of(ledger, lose))
    check_folder(tmp_path, out, manifest)


# The testing library, Play all routes off: each path's picks in turn,
# then the picture on screen at the line ``text``.
SPAN_PICTURES = """\
const [library, folder, paths, text] = process.argv.slice(2);
const { openGame } = await import(library);
const out = [];
for (const picks of JSON.parse(paths)) {
  const game = await openGame(folder, { playAll: false, log: null,
                                        trace: true });
  try {
    for (const pick of picks) {
      await game.spaceUntil((c) => c.choice !== null);
      await game.pickRoute(pick);
    }
    // One line's text, or a JSON list of lines read in turn.
    const lines = [];
    for (const line of text.startsWith("[") ? JSON.parse(text) : [text]) {
      const got = await game.spaceUntil((c) => c.text === line);
      lines.push({ file: got.file, layers: got.layers, id: got.id });
    }
    const at = lines[lines.length - 1];
    const shown = (await game.trace()).records
      .filter((r) => r.kind === "item").map((r) => r.itemId);
    out.push({ picks, file: at.file, layers: at.layers, id: at.id, lines,
               shown, errors: game.errors() });
  } finally {
    await game.close();
  }
}
console.log(JSON.stringify(out));
"""


def needs_player() -> None:
    if shutil.which("node") is None:
        pytest.skip("node is not on PATH")
    if not (REPO_ROOT / "player" / "node_modules").is_dir():
        pytest.skip("player/node_modules is missing (npm ci in player/)")


def read_paths(tmp_path: Path, out: Path, paths: list[list[int]],
               text: str | list[str]) -> list[dict]:
    """Assemble ``out`` and read each path of picks to the line ``text``
    (SPAN_PICTURES): where it is, its picture file, the layers over it
    and the items shown. ``text`` a list: each of those lines in turn,
    their ids, files and layers in ``lines``, the rest the last's."""
    play = tmp_path / "read"
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    script = tmp_path / "pictures.mjs"
    script.write_text(SPAN_PICTURES, encoding="utf-8")
    library = REPO_ROOT / "player" / "scripts" / "testing" / "kinetic.mjs"
    proc = subprocess.run(
        ["node", str(script), str(library), str(play), json.dumps(paths),
         text if isinstance(text, str) else json.dumps(text)],
        capture_output=True, text=True, cwd=tmp_path, env=dict(os.environ),
        timeout=600)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return json.loads(proc.stdout)


def test_each_way_into_a_span_shows_its_own_picture_there(
        tmp_path: Path) -> None:
    """In the player, a reader through Fight sees the casual coat at the
    span's first line and one through Run's nested route Hide the formal
    coat, each the picture their own route left, as Ren'Py shows it."""
    needs_player()
    out, manifest, _ledger = run(tmp_path, nested_span_script(
        "eve formal calm"))
    fight, hide = read_paths(tmp_path, out, [[1], [2, 1]], "You lose.")
    assert (fight["errors"], hide["errors"]) == ([], [])
    lose = item_of(manifest, "You lose.")
    assert fight["id"] == hide["id"] == lose["id"]
    # The trace: each path reached the span's first item from its own
    # route's last item.
    assert fight["shown"][-2:] == [item_of(manifest, "Fight.")["id"],
                                   lose["id"]]
    assert hide["shown"][-2:] == [item_of(manifest, "Hide.")["id"],
                                  lose["id"]]
    assert fight["file"].endswith(item_of(manifest, "Fight.")["file"])
    assert hide["file"].endswith(item_of(manifest, "Hide.")["file"])
    assert fight["file"] != hide["file"]


# --- Ways into a span laid out late, or withdrawn (Phase 65 item 3f) --------

def late_way_in_script() -> str:
    """Cross-linked menus: Lane leaves `eve casual calm` and goes on to
    the porch, which the walk reads first there; Orchard and Wander reach
    the orchard, a scene holding a menu whose Climb and Sit reach the
    tree, which shows `eve formal calm` and falls into the porch."""
    return (HEAD + 'label start:\n'
            '    scene bg\n'
            '    "Lead."\n'
            '    menu:\n'
            '        "Lane":\n'
            '            jump lane\n'
            '        "Orchard":\n'
            '            jump orchard\n'
            '        "Wander":\n'
            '            jump orchard\n'
            'label lane:\n'
            '    show eve casual calm\n'
            '    e "The lane."\n'
            '    jump porch\n'
            'label orchard:\n'
            '    show eve formal glad\n'
            '    e "The orchard."\n'
            '    menu:\n'
            '        "Climb":\n'
            '            jump tree\n'
            '        "Sit":\n'
            '            jump tree\n'
            '        "Leave":\n'
            '            jump after\n'
            'label tree:\n'
            '    show eve formal calm\n'
            '    e "Up the tree."\n'
            '    jump porch\n'
            'label porch:\n'
            '    "The porch."\n'
            '    "Its door."\n'
            '    jump after\n'
            'label after:\n'
            '    "After."\n'
            '    return\n')


def test_a_way_in_from_a_scene_inside_a_later_scene_is_counted(
        tmp_path: Path) -> None:
    """The porch's ways in are Lane and the tree, a scene of the menu
    the orchard holds. The walk reads the porch first, in Lane, but the
    layout puts the orchard's span, the tree's inside it, before the
    porch's, so the tree's picture counts at the porch's first line,
    which repeats none: each reader sees their own way in's picture
    there (docs/plan.md Phase 65 item 3f: a way in laid out after the
    span would have been missed, and the tree's reader shown Lane's
    casual coat; the ordering prevents it)."""
    needs_player()
    out, manifest, ledger = run(tmp_path, late_way_in_script())
    first, = [b for b in manifest["branches"] if b["after"] == "bg-001"]
    assert [s["id"] for s in first["sharedHolding"]] == ["shared-orchard"]
    assert [s["id"] for s in first["shared"]] == ["shared-porch"]
    held, = [b for b in manifest["branches"] if b is not first]
    assert [(s["id"], s["then"]) for s in held["shared"]] == [
        ("shared-tree", "shared-porch")]
    ids = [i["id"] for i in manifest["items"]]
    porch = item_of(manifest, "The porch.")
    tree = item_of(manifest, "Up the tree.")
    assert ids.index(tree["id"]) < ids.index(porch["id"])
    assert porch["type"] == "text"
    lane, climb = read_paths(tmp_path, out, [[1], [2, 1]], "The porch.")
    assert (lane["errors"], climb["errors"]) == ([], [])
    assert lane["shown"][-2:] == [item_of(manifest, "The lane.")["id"],
                                  porch["id"]]
    assert climb["shown"][-2:] == [tree["id"], porch["id"]]
    assert lane["file"].endswith(item_of(manifest, "The lane.")["file"])
    assert climb["file"].endswith(tree["file"])
    check_folder(tmp_path, out, manifest)


def withdrawn_way_in_script() -> str:
    """Fight leaves `eve casual calm` and goes on to `lose`. Run holds an
    `if` chain on the drink picked in a called menu, whose `tea` arm
    shows `eve formal calm` and goes on to `lose` too; the called menu's
    Tea route shows a picture the asset pass drops, so that menu and the
    chain following it are withdrawn."""
    return ('default drink = ""\n' + HEAD + 'label start:\n'
            '    scene bg\n'
            '    "Lead."\n'
            '    call drinks\n'
            '    "What now?"\n'
            '    menu:\n'
            '        "Fight":\n'
            '            show eve casual calm\n'
            '            e "Fight."\n'
            '            jump lose\n'
            '        "Run":\n'
            '            show eve casual glad\n'
            '            e "Run."\n'
            '            if drink == "tea":\n'
            '                show eve formal calm\n'
            '                e "Hide."\n'
            '                jump lose\n'
            '            elif drink == "coffee":\n'
            '                e "Stop."\n'
            '            jump after\n'
            '        "Talk":\n'
            '            show eve formal glad\n'
            '            e "Talk."\n'
            '            jump after\n'
            'label lose:\n'
            '    "You lose."\n'
            '    "It hurts."\n'
            '    jump after\n'
            'label after:\n'
            '    "After."\n'
            '    return\n'
            'label drinks:\n'
            '    menu:\n'
            '        "Tea":\n'
            '            $ drink = "tea"\n'
            '            scene broken\n'
            '            "You doze."\n'
            '            scene bg\n'
            '            "You drink tea."\n'
            '        "Coffee":\n'
            '            $ drink = "coffee"\n'
            '            "You drink coffee."\n'
            '        "Water":\n'
            '            $ drink = "water"\n'
            '            "You drink water."\n'
            '    "You sit down."\n'
            '    return\n')


def test_a_withdrawn_decisions_way_in_costs_only_the_repeat(
        tmp_path: Path) -> None:
    """The withdrawn chain's `tea` arm still counts as a way into `lose`
    though no reader takes it (Run reads its arms in a row, then the
    join): the span's first line repeats nothing, a `text` item, where
    Fight's casual coat alone would do. The reader through Fight still
    sees that coat there, as Ren'Py shows it: an extra way in can only
    turn a repeat into a line over the reader's own picture, never show
    a wrong one (docs/plan.md Phase 65 item 3f)."""
    needs_player()
    (tmp_path / "proj" / "game" / "images").mkdir(parents=True)
    (tmp_path / "proj" / "game" / "images" / "broken.png").write_bytes(
        b"\x00" * 64)
    out, manifest, ledger = run(tmp_path, withdrawn_way_in_script())
    decision, = manifest["branches"]
    assert [(r["label"], r.get("then")) for r in decision["routes"]] == [
        ("Fight", "shared-lose"), ("Run", None), ("Talk", None)]
    assert [r for r in withdrawals(ledger) if r.startswith(
        "if chain unsupported (the decision it follows was withdrawn)")]
    lose = item_of(manifest, "You lose.")
    assert lose["type"] == "text"
    fight, = read_paths(tmp_path, out, [[1]], "You lose.")
    assert fight["errors"] == []
    assert fight["shown"][-2:] == [item_of(manifest, "Fight.")["id"],
                                   lose["id"]]
    assert fight["file"].endswith(item_of(manifest, "Fight.")["file"])
    check_folder(tmp_path, out, manifest)


# --- A hide of the scene's own tag in a route (Phase 65 item 4) -------------
# The coats here are opaque pictures the size of `bg`, each shown by a
# `scene`, so the scene's picture, of the tag `eve`, with nothing under it:
# a `hide` of it leaves black. A coat shown with `show` covers `bg`, which
# its `hide` shows again (docs/plan.md Phase 66 item 4b;
# test_covered_pictures.py).

def test_a_hide_of_the_scene_in_a_route_shows_black_at_the_join_there(
        tmp_path: Path) -> None:
    """Casual hides the coat, so the reader through it sees black at the
    join and one through Formal the formal coat, each the picture their
    own route left, as Ren'Py shows it."""
    needs_player()
    out, manifest, ledger = run(tmp_path, menu(
        '            scene eve casual calm\n'
        '            e "Casual."\n'
        '            hide eve\n'
        '            "In the dark."\n',
        '            scene eve formal calm\n'
        '            e "Formal."\n',
        ''))
    dark = item_of(manifest, "In the dark.")
    assert dark["type"] == "image"
    assert ledger["items"][dark["id"]]["decision"] == "generated"
    end = item_of(manifest, "The end.")
    assert end["type"] == "text"
    casual, formal = read_paths(tmp_path, out, [[1], [2]], "The end.")
    assert (casual["errors"], formal["errors"]) == ([], [])
    assert casual["shown"][-2:] == [dark["id"], end["id"]]
    assert casual["file"].endswith(dark["file"])
    assert formal["file"].endswith(item_of(manifest, "Formal.")["file"])
    check_folder(tmp_path, out, manifest)


def test_a_hide_at_a_join_whose_routes_showed_the_tag_leaves_black(
        tmp_path: Path) -> None:
    """Both routes leave a coat of the tag `eve`, different ones: a hide
    of it at the join leaves black on both, so the join's line is a black
    item. Before, the hide was skipped and each route kept its coat."""
    out, manifest, ledger = run(tmp_path, menu(
        '            scene eve casual calm\n'
        '            e "Casual."\n',
        '            scene eve formal calm\n'
        '            e "Formal."\n',
        '    hide eve\n'))
    end = item_of(manifest, "The end.")
    assert end["type"] == "image"
    assert ledger["items"][end["id"]]["decision"] == "generated"
    assert "hide skipped (visual unchanged)" not in [
        r["reason"] for r in ledger["report"]]
    check_folder(tmp_path, out, manifest)


def test_a_hide_at_a_join_it_would_change_differently_is_reported(
        tmp_path: Path) -> None:
    """Casual shows the coat, Formal stays on `bg`: a hide of `eve` at
    the join leaves black on one route and `bg` on the other, which one
    item cannot show, so it is reported and the join's line stays a line
    over each route's picture."""
    out, manifest, ledger = run(tmp_path, menu(
        '            scene eve casual calm\n'
        '            e "Casual."\n',
        '            e "Formal."\n',
        '    hide eve\n'))
    assert item_of(manifest, "The end.")["type"] == "text"
    assert any(r["reason"].startswith(
        "hide not applied: the routes meeting here left different "
        "pictures") for r in ledger["report"])
    check_folder(tmp_path, out, manifest)


# --- Sprites at a join of different pictures (Phase 65 item 4b) -------------

def test_a_sprite_at_a_join_stands_on_each_routes_picture(
        tmp_path: Path) -> None:
    """In the player, Eve shown at the join stands on the room for a
    reader through Room and on the hall for one through Hall, on her
    line and the line after it, each the picture their own route left,
    as Ren'Py draws her. Before, both saw her on a generated black."""
    needs_player()
    from test_sprites import join_script, project
    proj = project(tmp_path, join_script(
        '            "Stay."\n',
        '            scene bg hall\n'
        '            "Go."\n',
        '    show eve happy\n'
        '    "Eve arrives."\n'
        '    "She smiles."\n'))
    out = tmp_path / "out"
    with redirect_stdout(StringIO()):
        assert cli_main([str(proj), str(out)]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    eve = item_of(manifest, "Eve arrives.")
    smiles = item_of(manifest, "She smiles.")
    (sprite,) = eve["layers"]
    room, hall = read_paths(tmp_path, out, [[1], [2]], "She smiles.")
    assert (room["errors"], hall["errors"]) == ([], [])
    # The trace: each path came to the join from its own route's last item.
    assert room["shown"][-3:] == [item_of(manifest, "Stay.")["id"],
                                  eve["id"], smiles["id"]]
    assert hall["shown"][-3:] == [item_of(manifest, "Go.")["id"],
                                  eve["id"], smiles["id"]]
    assert room["file"].endswith(item_of(manifest, "Pick.")["file"])
    assert hall["file"].endswith(item_of(manifest, "Go.")["file"])
    assert room["file"] != hall["file"]
    for path in (room, hall):
        assert len(path["layers"]) == 1
        assert path["layers"][0].endswith(sprite["file"])
    check_folder(tmp_path, out, manifest)


# --- Say attributes at a join of different pictures (Phase 65 item 4c) ------

def test_say_attributes_at_a_join_change_eve_over_each_routes_picture(
        tmp_path: Path) -> None:
    """In the player, `e @ happy` at the join shows Eve happy over the
    room for a reader through Room and over the hall for one through
    Hall, and on the line after it each route's own Eve again, sad over
    the room and happy over the hall, as Ren'Py draws them. Before, the
    attributes were ignored and both kept their route's Eve."""
    needs_player()
    from test_sprites import project, say_join
    proj = project(tmp_path, say_join(
        "eve happy", '    e @ happy "Hello."\n    "After."\n'))
    out = tmp_path / "out"
    with redirect_stdout(StringIO()):
        assert cli_main([str(proj), str(out)]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    hello = item_of(manifest, "Hello.")
    after = item_of(manifest, "After.")
    (happy,) = hello["layers"]
    pick = item_of(manifest, "Pick.")
    go = item_of(manifest, "Go.")
    (sad,) = pick["layers"]
    assert [Path(e["asset"]).stem for e in
            ledger["items"][go["id"]]["layers"]] == ["eve happy"]
    room, hall = read_paths(tmp_path, out, [[1], [2]], ["Hello.", "After."])
    assert (room["errors"], hall["errors"]) == ([], [])
    # The trace: each path came to the join from its own route's last item.
    assert room["shown"][-3:] == [item_of(manifest, "Stay.")["id"],
                                  hello["id"], after["id"]]
    assert hall["shown"][-3:] == [go["id"], hello["id"], after["id"]]
    for path, own in ((room, pick), (hall, go)):
        at_hello, at_after = path["lines"]
        # Each route's own picture under the changed sprite, then under
        # its own Eve again.
        assert at_hello["file"].endswith(own["file"])
        assert at_after["file"].endswith(own["file"])
        assert len(at_hello["layers"]) == 1
        assert at_hello["layers"][0].endswith(happy["file"])
        assert len(at_after["layers"]) == 1
        assert at_after["layers"][0].endswith(own["layers"][0]["file"])
    assert room["file"] != hall["file"]
    assert room["lines"][1]["layers"][0].endswith(sad["file"])
    check_folder(tmp_path, out, manifest)


# --- Temporary attributes at a route's end (Phase 65 item 4d) ---------------

def test_each_path_sees_eve_as_before_after_a_routes_temporary_attributes(
        tmp_path: Path) -> None:
    """In the player, X ends on `e @ happy "X."`: at the join's line a
    reader through X sees Eve sad again, as one through Y does, each over
    their own route's picture, whether both routes stay in the room (an
    image item) or Y goes to the hall (a text item drawing Eve sad over
    each). Before, a reader through X still saw Eve happy there."""
    needs_player()
    from test_sprites import project, way_back
    for name, ys in (("room", '            "Y."\n'),
                     ("hall", '            scene bg hall\n'
                              '            show eve sad\n'
                              '            "Y."\n')):
        base = tmp_path / name
        proj = project(base, way_back('            e @ happy "X."\n', ys))
        out = base / "out"
        with redirect_stdout(StringIO()):
            assert cli_main([str(proj), str(out)]) == 0
        manifest = json.loads((out / "manifest.json").read_text("utf-8"))
        ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
        end = item_of(manifest, "The end.")
        start = item_of(manifest, "Start.")
        (sad,) = start["layers"]
        x_line, y_line = item_of(manifest, "X."), item_of(manifest, "Y.")
        (happy,) = x_line["layers"]
        assert [Path(e["asset"]).stem for e in
                ledger["items"][x_line["id"]]["layers"]] == ["eve happy"]
        x, y = read_paths(base, out, [[1], [2]], "The end.")
        assert (x["errors"], y["errors"]) == ([], [])
        # The trace: each path came to the join from its own route's line.
        assert x["shown"][-2:] == [x_line["id"], end["id"]]
        assert y["shown"][-2:] == [y_line["id"], end["id"]]
        for path, own in ((x, x_line), (y, y_line)):
            assert path["file"].endswith(own["file"])
            assert len(path["layers"]) == 1
            assert path["layers"][0].endswith(sad["file"])
            assert not path["layers"][0].endswith(happy["file"])
        assert (x["file"] == y["file"]) == (name == "room")
        check_folder(base, out, manifest)


# --- The last route's way back (Phase 65 item 4e) ---------------------------

def test_each_path_sees_its_own_picture_after_the_last_routes_way_back(
        tmp_path: Path) -> None:
    """In the player, X stays in the room with Eve sad and Y goes to the
    hall with Eve sad, ending on `e @ happy "Y."`: at the join's line a
    reader through X sees the room and one through Y the hall, Eve sad
    over both. Before, both saw the hall."""
    needs_player()
    from test_sprites import project, way_back
    proj = project(tmp_path, way_back(
        '            "X."\n',
        '            scene bg hall\n'
        '            show eve sad\n'
        '            e @ happy "Y."\n'))
    out = tmp_path / "out"
    with redirect_stdout(StringIO()):
        assert cli_main([str(proj), str(out)]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    start, end = item_of(manifest, "Start."), item_of(manifest, "The end.")
    y_line = item_of(manifest, "Y.")
    (sad,) = start["layers"]
    (happy,) = y_line["layers"]
    assert Path(ledger["items"][y_line["id"]]["asset"]).stem == "bg hall"
    x, y = read_paths(tmp_path, out, [[1], [2]], "The end.")
    assert (x["errors"], y["errors"]) == ([], [])
    assert x["id"] == y["id"] == end["id"]
    assert y["shown"][-2:] == [y_line["id"], end["id"]]
    assert x["file"].endswith(start["file"])
    assert y["file"].endswith(y_line["file"])
    assert x["file"] != y["file"]
    for path in (x, y):
        assert len(path["layers"]) == 1
        assert path["layers"][0].endswith(sad["file"])
        assert not path["layers"][0].endswith(happy["file"])
    check_folder(tmp_path, out, manifest)
