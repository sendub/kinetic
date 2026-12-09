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
from pathlib import Path

import pytest
from PIL import Image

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
    and the walk cannot know the asset pass will withdraw it."""
    out, manifest, ledger = run(tmp_path, menu(
        '            show eve casual calm\n'
        '            e "Casual."\n',
        '            show eve formal calm\n'
        '            e @ glad "Formal, briefly glad."\n',
        '    "They set off."\n'))
    join = item_of(manifest, "They set off.")
    assert join["type"] == "image"
    assert asset_of(ledger, join) == "f-calm"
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
# then the picture on screen at the line `You lose.`.
SPAN_PICTURES = """\
const [library, folder, paths] = process.argv.slice(2);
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
    const at = await game.spaceUntil((c) => c.text === "You lose.");
    const shown = (await game.trace()).records
      .filter((r) => r.kind === "item").map((r) => r.itemId);
    out.push({ picks, file: at.file, id: at.id, shown,
               errors: game.errors() });
  } finally {
    await game.close();
  }
}
console.log(JSON.stringify(out));
"""


def test_each_way_into_a_span_shows_its_own_picture_there(
        tmp_path: Path) -> None:
    """In the player, a reader through Fight sees the casual coat at the
    span's first line and one through Run's nested route Hide the formal
    coat, each the picture their own route left, as Ren'Py shows it."""
    if shutil.which("node") is None:
        pytest.skip("node is not on PATH")
    if not (REPO_ROOT / "player" / "node_modules").is_dir():
        pytest.skip("player/node_modules is missing (npm ci in player/)")
    out, manifest, _ledger = run(tmp_path, nested_span_script(
        "eve formal calm"))
    play = tmp_path / "read"
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    script = tmp_path / "pictures.mjs"
    script.write_text(SPAN_PICTURES, encoding="utf-8")
    library = REPO_ROOT / "player" / "scripts" / "testing" / "kinetic.mjs"
    proc = subprocess.run(
        ["node", str(script), str(library), str(play),
         json.dumps([[1], [2, 1]])],
        capture_output=True, text=True, cwd=tmp_path, env=dict(os.environ),
        timeout=600)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    fight, hide = json.loads(proc.stdout)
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
