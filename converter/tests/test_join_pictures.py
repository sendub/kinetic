"""The picture on screen at a decision's join (docs/plan.md Phase 60 item
9r): the one every route reaching the join left, or unknown where they
differ, not the last route's. The player shows each reader the picture
their own route left (docs/content-format.md, "Text items"), so a say
statement's image attributes at the join apply only when they give every
route's picture the same one.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from test_jump_menus import check_folder, extract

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
