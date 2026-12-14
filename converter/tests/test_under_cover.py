"""Under a covering picture (docs/plan.md Phase 67 item 8; docs/extracting.md,
"Sprites and layered images", A covering picture keeps what is under it).

Ren'Py's master layer is one list of images, each tag once, in `zorder`
order and, within a `zorder`, in the order shown. A covering picture
(`show f1` of a full-screen picture of another tag than the scene's) is
one more entry on top: nothing under it is visible, but everything is
still there when it goes. So (renpy/display/scenelists.py, `find_index`):

- a `show` of a tag already on the layer keeps its place (unless its
  `zorder` changes or `behind` names a tag under it), so a `show` of a
  tag under the cover changes it under the cover, unseen until the
  cover goes;
- a `show` of a new tag goes on top of its `zorder`, so over the cover,
  unless `behind` names the cover (or a tag under it) or its `zorder` is
  below the cover's;
- a sprite whose `zorder` is above the cover's (0) stays over it.

Phase 66 item 4b's walk kept the screen under a cover for its `hide` but
drew a `show` of a tag under the cover over it, dropped sprites of a
higher `zorder` while it showed, told two covers apart by the cover alone
(``screen_key``), lost a change under it at a menu, and hid a cover shown
at a join of different pictures to black.
"""

from __future__ import annotations

import json
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from PIL import Image

from kinetic_extract.cli import main as cli_main
from test_flip_books import make_game, outline, validate_content

MORE = ('image bg night = "night.png"\n'
        'image f1 two = "f2.png"\n'
        'image ann = "ann.png"\n'
        'image hud = "hud.png"\n'
        'image hud dim = "hud_dim.png"\n')
YARD = ('label start:\n'
        '    scene bg yard\n'
        '    "The yard."\n')
EVE_UNDER = YARD + ('    show eve\n'
                    '    "Eve."\n'
                    '    show f1\n'
                    '    "f1."\n')


def convert(tmp: Path, script: str) -> tuple[dict, dict]:
    """test_flip_books' game with a night picture and three more sprites:
    Ann, and a HUD sprite in two looks."""
    game = make_game(tmp, MORE + script)
    Image.new("RGB", (64, 36), "black").save(game / "night.png")
    Image.new("RGBA", (16, 30), (255, 0, 255, 255)).save(game / "ann.png")
    Image.new("RGBA", (12, 6), (9, 9, 9, 255)).save(game / "hud.png")
    Image.new("RGBA", (12, 6), (99, 99, 99, 255)).save(game / "hud_dim.png")
    out = tmp / "out"
    with redirect_stdout(StringIO()):
        assert cli_main([str(tmp / "proj"), str(out)]) == 0
    assert validate_content.validate_folder(out) == []
    return (json.loads((out / "manifest.json").read_text("utf-8")),
            json.loads((out / "build-ledger.json").read_text("utf-8")))


def by_text(manifest: dict, text: str) -> dict:
    return next(i for i in manifest["items"] if i.get("text") == text)


def asset(ledger: dict, item: dict) -> str | None:
    """The item's picture file as the ledger names it (None: a text item
    or a generated one)."""
    return ledger["items"][item["id"]].get("asset")


def sprites_of(ledger: dict, item: dict) -> list[str]:
    """The item's layers by the ledger's asset of each."""
    notes = ledger["items"][item["id"]]
    return [layer["asset"] for layer in notes.get("layers", [])]


def layer_count(item: dict) -> int:
    return len(item.get("layers", []))


def reasons(ledger: dict) -> list[str]:
    return [r["reason"] for r in ledger["report"]]


# Gap 1: a `show` of a tag under the cover stays under it.

def test_a_sprite_shown_again_under_the_cover_stays_under_it(
        tmp_path: Path) -> None:
    """Eve under f1, `show eve happy`: the screen is f1 still (the line a
    text item, no sprite over f1); once f1 goes, the yard with Eve happy.
    1.21.0 drew Eve happy over f1."""
    manifest, ledger = convert(tmp_path, EVE_UNDER + (
        '    show eve happy\n'
        '    "Still f1."\n'
        '    hide f1\n'
        '    "Happy in the yard."\n'))
    still = by_text(manifest, "Still f1.")
    assert still["type"] == "text" and "layers" not in still
    back = by_text(manifest, "Happy in the yard.")
    assert asset(ledger, back) == "game/yard.png"
    assert sprites_of(ledger, back) == ["game/eve_happy.png"]


def test_a_sprite_moved_under_the_cover_stays_under_it(
        tmp_path: Path) -> None:
    """`show eve at right` under f1 moves her under it: no change on
    screen, and she stands at the right once f1 goes."""
    manifest, ledger = convert(tmp_path, EVE_UNDER + (
        '    show eve at right\n'
        '    "Still f1."\n'
        '    hide f1\n'
        '    "Eve at the right."\n'))
    assert by_text(manifest, "Still f1.")["type"] == "text"
    eve = by_text(manifest, "Eve.")["layers"][0]
    moved = by_text(manifest, "Eve at the right.")["layers"]
    assert len(moved) == 1 and moved[0]["x"] > eve["x"]


def test_the_picture_under_the_cover_changed_stays_under_it(
        tmp_path: Path) -> None:
    """`show bg night` under f1 replaces the yard in its place under f1:
    the screen is f1 still, and the night shows once f1 goes. 1.21.0
    made the night a new cover over f1."""
    manifest, ledger = convert(tmp_path, YARD + (
        '    show f1\n'
        '    "f1."\n'
        '    show bg night\n'
        '    "Still f1."\n'
        '    hide f1\n'
        '    "Night."\n'))
    assert by_text(manifest, "Still f1.")["type"] == "text"
    assert asset(ledger, by_text(manifest, "Night.")) == "game/night.png"


def test_a_change_under_a_cover_no_line_showed_yet(tmp_path: Path) -> None:
    """`show f1`, `show eve happy` before any line: f1 is the one item,
    with the line, and Eve happy stands in the yard once it goes."""
    manifest, ledger = convert(tmp_path, YARD + (
        '    show eve\n'
        '    "Eve."\n'
        '    show f1\n'
        '    show eve happy\n'
        '    "f1."\n'
        '    hide f1\n'
        '    "Happy in the yard."\n'))
    assert [i.get("text") for i in manifest["items"]] == [
        "The yard.", "Eve.", "f1.", "Happy in the yard."]
    cover = by_text(manifest, "f1.")
    assert asset(ledger, cover) == "game/f1.png" and not layer_count(cover)
    assert sprites_of(ledger, by_text(manifest, "Happy in the yard.")) == [
        "game/eve_happy.png"]


def test_a_with_clause_under_the_cover_draws_the_screen_to_itself(
        tmp_path: Path) -> None:
    """`show eve happy with dissolve` under f1: Ren'Py's `with None`, the
    `show` under f1 and a dissolve from f1 to f1, which shows nothing: no
    item, no dissolve on any item, and Eve happy once f1 goes."""
    manifest, ledger = convert(tmp_path, EVE_UNDER + (
        '    show eve happy with dissolve\n'
        '    "Still f1."\n'
        '    hide f1\n'
        '    "Happy in the yard."\n'))
    still = by_text(manifest, "Still f1.")
    assert still["type"] == "text" and "transition" not in still
    back = by_text(manifest, "Happy in the yard.")
    assert "transition" not in back
    assert sprites_of(ledger, back) == ["game/eve_happy.png"]


def test_a_new_sprite_behind_the_cover_stands_under_it(
        tmp_path: Path) -> None:
    """`show ann behind f1`: Ann goes under f1, unseen, and stands in the
    yard once f1 goes. 1.21.0 left her out as hidden for good."""
    manifest, ledger = convert(tmp_path, YARD + (
        '    show f1\n'
        '    "f1."\n'
        '    show ann behind f1\n'
        '    "Still f1."\n'
        '    hide f1\n'
        '    "Ann in the yard."\n'))
    assert by_text(manifest, "Still f1.")["type"] == "text"
    back = by_text(manifest, "Ann in the yard.")
    assert asset(ledger, back) == "game/yard.png"
    assert sprites_of(ledger, back) == ["game/ann.png"]


def test_a_new_sprite_behind_one_under_the_cover_stands_under_it(
        tmp_path: Path) -> None:
    """`show ann behind eve` with Eve under f1: Ann under Eve, both under
    f1, in that order once f1 goes."""
    manifest, ledger = convert(tmp_path, EVE_UNDER + (
        '    show ann behind eve\n'
        '    "Still f1."\n'
        '    hide f1\n'
        '    "Both in the yard."\n'))
    assert by_text(manifest, "Still f1.")["type"] == "text"
    assert sprites_of(ledger, by_text(manifest, "Both in the yard.")) == [
        "game/ann.png", "game/eve.png"]


def test_a_new_sprite_goes_over_the_cover(tmp_path: Path) -> None:
    """A new tag with no `behind` goes on top, over f1 (right at 1.21.0
    too): f1 with Ann over it, then the yard with Eve and Ann."""
    manifest, ledger = convert(tmp_path, EVE_UNDER + (
        '    show ann\n'
        '    "Ann over f1."\n'
        '    hide f1\n'
        '    "Both in the yard."\n'))
    over = by_text(manifest, "Ann over f1.")
    assert asset(ledger, over) == "game/f1.png"
    assert sprites_of(ledger, over) == ["game/ann.png"]
    assert sprites_of(ledger, by_text(manifest, "Both in the yard.")) == [
        "game/eve.png", "game/ann.png"]


def test_a_zorder_lifts_a_sprite_from_under_the_cover(
        tmp_path: Path) -> None:
    """`show eve zorder 1` with Eve under f1 takes her out of her place to
    the top of `zorder` 1: over f1, and over the yard once f1 goes, one
    Eve."""
    manifest, ledger = convert(tmp_path, EVE_UNDER + (
        '    show eve happy zorder 1\n'
        '    "Eve over f1."\n'
        '    hide f1\n'
        '    "Eve in the yard."\n'))
    over = by_text(manifest, "Eve over f1.")
    assert asset(ledger, over) == "game/f1.png"
    assert sprites_of(ledger, over) == ["game/eve_happy.png"]
    assert sprites_of(ledger, by_text(manifest, "Eve in the yard.")) == [
        "game/eve_happy.png"]


def test_a_sprite_under_two_covers_changes_under_both(
        tmp_path: Path) -> None:
    """Eve under f1 under f2, `show eve happy`: no change on screen; f1
    once f2 goes, and the yard with Eve happy once f1 goes too."""
    manifest, ledger = convert(tmp_path, EVE_UNDER + (
        '    show f2\n'
        '    "f2."\n'
        '    show eve happy\n'
        '    "Still f2."\n'
        '    hide f2\n'
        '    "f1 again."\n'
        '    hide f1\n'
        '    "Happy in the yard."\n'))
    assert by_text(manifest, "Still f2.")["type"] == "text"
    again = by_text(manifest, "f1 again.")
    assert asset(ledger, again) == "game/f1.png" and not layer_count(again)
    assert sprites_of(ledger, by_text(manifest, "Happy in the yard.")) == [
        "game/eve_happy.png"]


def test_a_new_sprite_of_a_lower_zorder_goes_under_the_cover(
        tmp_path: Path) -> None:
    """`show black zorder 5` over the yard, then `show eve`: Eve's
    `zorder` 0 is below the black's, so she goes under it, unseen, and
    stands in the yard once the black goes. 1.21.0 drew her over the
    black."""
    manifest, ledger = convert(tmp_path, YARD + (
        '    show black zorder 5\n'
        '    "Dark."\n'
        '    show eve\n'
        '    "Still dark."\n'
        '    hide black\n'
        '    "Eve in the yard."\n'))
    assert by_text(manifest, "Still dark.")["type"] == "text"
    back = by_text(manifest, "Eve in the yard.")
    assert asset(ledger, back) == "game/yard.png"
    assert sprites_of(ledger, back) == ["game/eve.png"]


# Gap 2: a sprite whose `zorder` is above the cover's shows over it.

HUD = YARD + ('    show hud zorder 2\n'
              '    show eve\n'
              '    "Eve and the HUD."\n'
              '    show f1\n'
              '    "f1 under the HUD."\n')


def test_a_sprite_of_a_higher_zorder_shows_over_the_cover(
        tmp_path: Path) -> None:
    """The HUD (`zorder 2`) stays over f1, Eve (0) goes under it; once f1
    goes, the yard with Eve under the HUD. 1.21.0 dropped the HUD while
    f1 showed."""
    manifest, ledger = convert(tmp_path, HUD + (
        '    hide f1\n'
        '    "The yard again."\n'))
    over = by_text(manifest, "f1 under the HUD.")
    assert asset(ledger, over) == "game/f1.png"
    assert sprites_of(ledger, over) == ["game/hud.png"]
    assert sprites_of(ledger, by_text(manifest, "The yard again.")) == [
        "game/eve.png", "game/hud.png"]


def test_the_higher_sprite_changed_over_the_cover_is_one_sprite(
        tmp_path: Path) -> None:
    """`show hud dim` over f1 changes the one HUD, over f1 and, once f1
    goes, over the yard."""
    manifest, ledger = convert(tmp_path, HUD + (
        '    show hud dim\n'
        '    "Dim over f1."\n'
        '    hide f1\n'
        '    "Dim in the yard."\n'))
    assert sprites_of(ledger, by_text(manifest, "Dim over f1.")) == [
        "game/hud_dim.png"]
    assert sprites_of(ledger, by_text(manifest, "Dim in the yard.")) == [
        "game/eve.png", "game/hud_dim.png"]


def test_the_higher_sprite_hidden_over_the_cover_stays_hidden(
        tmp_path: Path) -> None:
    """`hide hud` over f1 takes the HUD off the layer: f1 alone, then the
    yard with Eve only."""
    manifest, ledger = convert(tmp_path, HUD + (
        '    hide hud\n'
        '    "f1 alone."\n'
        '    hide f1\n'
        '    "Eve alone."\n'))
    alone = by_text(manifest, "f1 alone.")
    assert asset(ledger, alone) == "game/f1.png" and not layer_count(alone)
    assert sprites_of(ledger, by_text(manifest, "Eve alone.")) == [
        "game/eve.png"]


# Gap 4: a change under a cover just before a menu.

def test_a_change_under_the_cover_before_a_menu_is_seen_by_the_routes(
        tmp_path: Path) -> None:
    """`show eve happy` under f1, then a menu: each route's `hide f1`
    shows the yard with Eve happy. 1.21.0 lost the change at the menu, so
    each route showed Eve as before f1."""
    manifest, ledger = convert(tmp_path, EVE_UNDER + (
        '    show eve happy\n'
        '    menu:\n'
        '        "A":\n'
        '            hide f1\n'
        '            "Yard A."\n'
        '        "B":\n'
        '            hide f1\n'
        '            "Yard B."\n'
        '    "After."\n'))
    for text in ("Yard A.", "Yard B."):
        item = by_text(manifest, text)
        assert asset(ledger, item) == "game/yard.png"
        assert sprites_of(ledger, item) == ["game/eve_happy.png"]


def test_a_hide_under_the_cover_before_a_menu_is_seen_by_the_routes(
        tmp_path: Path) -> None:
    """`hide eve` under f1, then a menu: each route's `hide f1` shows the
    bare yard."""
    manifest, ledger = convert(tmp_path, EVE_UNDER + (
        '    hide eve\n'
        '    menu:\n'
        '        "A":\n'
        '            hide f1\n'
        '            "Yard A."\n'
        '        "B":\n'
        '            "f1 on B."\n'
        '            hide f1\n'
        '            "Yard B."\n'
        '    "After."\n'))
    for text in ("Yard A.", "Yard B."):
        item = by_text(manifest, text)
        assert asset(ledger, item) == "game/yard.png"
        assert sprites_of(ledger, item) == []


def test_a_change_under_the_cover_in_a_route_stays_in_it(
        tmp_path: Path) -> None:
    """Route A changes Eve under f1; route B, read after it, does not see
    that change: its first line repeats f1 as the menu left it."""
    manifest, ledger = convert(tmp_path, EVE_UNDER + (
        '    menu:\n'
        '        "A":\n'
        '            show eve happy\n'
        '            "Happy under f1."\n'
        '            hide f1\n'
        '            "Yard A."\n'
        '        "B":\n'
        '            "f1 on B."\n'
        '            hide f1\n'
        '            "Yard B."\n'
        '    "After."\n'))
    assert sprites_of(ledger, by_text(manifest, "Yard A.")) == [
        "game/eve_happy.png"]
    assert sprites_of(ledger, by_text(manifest, "Yard B.")) == [
        "game/eve.png"]
    assert asset(ledger, by_text(manifest, "f1 on B.")) == "game/f1.png"


# Gap 3: two screens with the same cover over different screens differ.

def test_one_cover_over_different_screens_is_not_one_picture(
        tmp_path: Path) -> None:
    """Route A covers the yard with f1, route B the night: at the join the
    screen is f1 on both, but not one picture (stack_key), so the join's
    line is a text item, each reader's own f1. Its `hide f1` would show
    the yard to a reader of A and the night to one of B, but each route's
    own f1 items carry on, so no item after them can: the last route's
    night stands for both, reported. 1.21.0 merged the two f1s into one
    picture and showed the night with no report."""
    manifest, ledger = convert(tmp_path, YARD + (
        '    menu:\n'
        '        "A":\n'
        '            show f1\n'
        '            "f1 over the yard."\n'
        '        "B":\n'
        '            scene bg night\n'
        '            "Night."\n'
        '            show f1\n'
        '            "f1 over the night."\n'
        '    "Both f1."\n'
        '    hide f1\n'
        '    "Back."\n'))
    assert by_text(manifest, "Both f1.")["type"] == "text"
    assert asset(ledger, by_text(manifest, "Back.")) == "game/night.png"
    assert any(r.startswith("covering picture's hide not shown exactly")
               for r in reasons(ledger))


def test_one_cover_over_one_screen_at_a_join_is_one_picture(
        tmp_path: Path) -> None:
    """Both routes cover the yard with f1: one picture, and its `hide`
    shows the yard on both, an image item, no report."""
    manifest, ledger = convert(tmp_path, YARD + (
        '    menu:\n'
        '        "A":\n'
        '            show f1\n'
        '            "f1 on A."\n'
        '        "B":\n'
        '            show f1\n'
        '            "f1 on B."\n'
        '    hide f1\n'
        '    "Back."\n'))
    assert asset(ledger, by_text(manifest, "Back.")) == "game/yard.png"
    assert not any("hide" in r for r in reasons(ledger))


# Gap 5: a cover at a join of different pictures goes back to each
# reader's picture.

def test_a_cover_at_a_join_of_different_pictures_goes_back_to_each(
        tmp_path: Path) -> None:
    """The routes leave the yard and the night; the join shows f1 and
    hides it: f1 does not carry on (`carries: false`), so the line after
    the `hide` is a text item showing each reader's own picture, the yard
    or the night. 1.21.0 showed black."""
    manifest, ledger = convert(tmp_path, YARD + (
        '    menu:\n'
        '        "A":\n'
        '            "Still the yard."\n'
        '        "B":\n'
        '            scene bg night\n'
        '            "Night."\n'
        '    show f1\n'
        '    "f1 at the join."\n'
        '    "f1 again."\n'
        '    hide f1\n'
        '    "Back."\n'))
    cover = by_text(manifest, "f1 at the join.")
    assert cover["type"] == "image" and cover["carries"] is False
    again = by_text(manifest, "f1 again.")
    assert again["type"] == "image" and again["carries"] is False
    assert again["file"] == cover["file"]
    back = by_text(manifest, "Back.")
    assert back["type"] == "text"
    assert ledger["items"][back["id"]].get("decision") != "generated"


def test_a_dissolve_back_at_a_join_of_different_pictures(
        tmp_path: Path) -> None:
    """`hide f1 with dissolve` there: the text item brings each reader's
    picture in with the dissolve (an empty `layers`: the routes' pictures
    have no sprites)."""
    manifest, ledger = convert(tmp_path, YARD + (
        '    menu:\n'
        '        "A":\n'
        '            "Still the yard."\n'
        '        "B":\n'
        '            scene bg night\n'
        '            "Night."\n'
        '    show f1\n'
        '    "f1 at the join."\n'
        '    hide f1 with dissolve\n'
        '    "Back."\n'))
    back = by_text(manifest, "Back.")
    assert back["type"] == "text"
    assert back["layers"] == []
    assert back["transition"] == {"kind": "dissolve", "seconds": 0.5}


def test_a_sprite_over_the_cover_at_a_join_stays_over_each_picture(
        tmp_path: Path) -> None:
    """Eve shown over f1 at the join stands over each reader's own picture
    once f1 goes: a text item with her layer."""
    manifest, ledger = convert(tmp_path, YARD + (
        '    menu:\n'
        '        "A":\n'
        '            "Still the yard."\n'
        '        "B":\n'
        '            scene bg night\n'
        '            "Night."\n'
        '    show f1\n'
        '    "f1 at the join."\n'
        '    show eve\n'
        '    "Eve over f1."\n'
        '    hide f1\n'
        '    "Eve back."\n'))
    over = by_text(manifest, "Eve over f1.")
    assert over["type"] == "image" and over["carries"] is False
    back = by_text(manifest, "Eve back.")
    assert back["type"] == "text" and len(back["layers"]) == 1
    assert back["layers"][0]["file"] == over["layers"][0]["file"]


JOIN = YARD + ('    menu:\n'
               '        "A":\n'
               '            "Still the yard."\n'
               '        "B":\n'
               '            scene bg night\n'
               '            "Night."\n')


def test_a_cover_at_a_join_a_scene_replaces_carries_on(
        tmp_path: Path) -> None:
    """f1 at the join is never hidden, a `scene` replacing it: its items
    carry on as any, the second line a text item over it."""
    manifest, _ = convert(tmp_path, JOIN + (
        '    show f1\n'
        '    "f1 at the join."\n'
        '    "f1 again."\n'
        '    scene bg yard\n'
        '    "The yard."\n'))
    assert "carries" not in by_text(manifest, "f1 at the join.")
    assert by_text(manifest, "f1 again.")["type"] == "text"


def test_a_flip_book_at_a_join_of_different_pictures_folds(
        tmp_path: Path) -> None:
    """Frames shown over each reader's picture, then hidden: still one
    flip-book animation, which does not carry on, and the line after is
    over each reader's own picture."""
    manifest, _ = convert(tmp_path, JOIN + (
        '    show f1\n    pause 0.1\n'
        '    show f1 two\n    pause 0.1\n'
        '    hide f1\n'
        '    "Back."\n'))
    assert outline(manifest)[-2:] == [("animation", None, "media"),
                                      ("text", "Back.", None)]
    assert manifest["items"][-2]["carries"] is False
