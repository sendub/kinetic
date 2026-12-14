"""A `show` covering the screen keeps the picture under it (docs/plan.md
Phase 66 item 4b; docs/extracting.md, "Sprites and layered images").

In Ren'Py, `show f1` of a tag other than the scene's draws f1 on the
master layer over what is there, which stays under it: `hide f1` shows
that again. The walk kept only f1, so the `hide` left black, and the
common flip-book shape (`show fN`, `pause`, `hide fN`, then a line) put
its line over black. Now a covering picture remembers the screen it was
drawn over; a `hide` of its tag shows that screen again, with the sprites
shown over the covering picture since, and a `hide` of an image under it
takes that image from under it, the screen unchanged. A `scene` clears
everything, as before.
"""

from __future__ import annotations

from pathlib import Path

from test_flip_books import convert, outline

YARD = ('label start:\n'
        '    scene bg yard\n'
        '    "The yard."\n')
MORE = ('image ann = "eve_happy.png"\n'
        'image cover a = "f1.png"\n'
        'image cover b = "f2.png"\n')


def assets(ledger: dict, manifest: dict) -> list[str | None]:
    """Each item's picture file as the ledger names it (None: none, or a
    generated one)."""
    return [ledger["items"][item["id"]].get("asset")
            for item in manifest["items"]]


def layer_files(item: dict) -> list[str]:
    return [layer["file"] for layer in item.get("layers", [])]


def reports(ledger: dict) -> list[str]:
    return [r["reason"] for r in ledger["report"]]


def test_a_hide_of_the_covering_picture_shows_the_one_under_it(
        tmp_path: Path) -> None:
    """The item's own case: the line after `hide f1` is over the yard,
    not black, and the ledger says why."""
    manifest, ledger = convert(tmp_path, YARD + (
        '    show f1\n    pause 0.5\n    hide f1\n'
        '    "A line."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("image", None, 0.5),
                                 ("image", "A line.", None)]
    assert assets(ledger, manifest) == ["game/yard.png", "game/f1.png",
                                        "game/yard.png"]
    line = manifest["items"][2]
    assert ledger["items"][line["id"]]["decision"] != "generated"
    assert ledger["items"][line["id"]]["notes"][0].startswith(
        "the picture 'f1' of tag 'f1' hidden at game/script.rpy:13: the "
        "picture it covered, 'bg yard', shows again")
    assert ledger["transitions"]["revealed"] == 1


def test_the_flip_book_shape_folds_and_its_line_is_over_the_yard(
        tmp_path: Path) -> None:
    """`show fN`, `pause`, `hide fN`, three times, then a line: one
    animation of the three frames, holding its last, then the line over
    the yard again, its own picture item, as Ren'Py shows the yard once
    the last frame is hidden."""
    manifest, ledger = convert(tmp_path, YARD + (
        '    show f1\n    pause 0.04\n    hide f1\n'
        '    show f2\n    pause 0.04\n    hide f2\n'
        '    show f3\n    pause 0.04\n    hide f3\n'
        '    "After."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("animation", None, "media"),
                                 ("image", "After.", None)]
    book = manifest["items"][1]
    assert [f["asset"] for f in ledger["items"][book["id"]]["frames"]] == [
        "game/f1.png", "game/f2.png", "game/f3.png"]
    assert book["holdLastFrame"] is True
    assert assets(ledger, manifest)[2] == "game/yard.png"
    assert manifest["items"][2]["file"] == manifest["items"][0]["file"]
    assert ledger["transitions"]["flipBooks"]["animations"] == 1


def test_stacked_covers_hidden_from_the_top(tmp_path: Path) -> None:
    """f2 over f1 over the yard: each `hide` shows the one under it."""
    manifest, ledger = convert(tmp_path, YARD + (
        '    show f1\n    "f1."\n'
        '    show f2\n    "f2."\n'
        '    hide f2\n    "f1 again."\n'
        '    hide f1\n    "The yard again."\n'))
    assert [i.get("text") for i in manifest["items"]] == [
        "The yard.", "f1.", "f2.", "f1 again.", "The yard again."]
    assert assets(ledger, manifest) == [
        "game/yard.png", "game/f1.png", "game/f2.png", "game/f1.png",
        "game/yard.png"]
    assert ledger["transitions"]["revealed"] == 2


def test_a_hide_under_a_cover_changes_nothing_on_screen(
        tmp_path: Path) -> None:
    """Hidden in the order shown: `hide f1` takes f1 from under f2, the
    screen as it was (the next line a `text` item over f2, no report),
    and `hide f2` then shows the yard, not f1."""
    manifest, ledger = convert(tmp_path, YARD + (
        '    show f1\n    "f1."\n'
        '    show f2\n    "f2."\n'
        '    hide f1\n    "Still f2."\n'
        '    hide f2\n    "The yard again."\n'))
    assert [(i["type"], i.get("text")) for i in manifest["items"]] == [
        ("image", "The yard."), ("image", "f1."), ("image", "f2."),
        ("text", "Still f2."), ("image", "The yard again.")]
    assert assets(ledger, manifest)[4] == "game/yard.png"
    assert "hide skipped (visual unchanged)" not in reports(ledger)


def test_frames_shown_without_hides_and_hidden_after(
        tmp_path: Path) -> None:
    """Frames left on the layer, each over the one before, then all
    hidden: the line is over the yard."""
    manifest, ledger = convert(tmp_path, YARD + (
        '    show f1\n    pause 0.1\n'
        '    show f2\n    pause 0.1\n'
        '    show f3\n    pause 0.1\n'
        '    hide f1\n    hide f2\n    hide f3\n'
        '    "After."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("animation", None, "media"),
                                 ("image", "After.", None)]
    assert assets(ledger, manifest)[2] == "game/yard.png"


def test_a_sprite_shown_over_the_cover_stays_over_the_picture_under(
        tmp_path: Path) -> None:
    """Eve shown over f1 stands on the yard once f1 is hidden, as she is
    over f1 on Ren'Py's layer and the yard is under both."""
    manifest, ledger = convert(tmp_path, YARD + (
        '    show f1\n    "f1."\n'
        '    show eve\n    "Eve over f1."\n'
        '    hide f1\n    "Eve in the yard."\n'))
    over, after = manifest["items"][2], manifest["items"][3]
    assert assets(ledger, manifest)[2:] == ["game/f1.png", "game/yard.png"]
    assert len(layer_files(over)) == 1
    assert layer_files(after) == layer_files(over)


def test_a_tag_shown_again_is_one_image_of_its_tag(tmp_path: Path) -> None:
    """f1, f2 over it, then f1 again: Ren'Py's layer holds one image of a
    tag and keeps it in its place (Phase 67 item 8: 1.21.0 drew it over
    f2), so the screen is f2 still, `hide f1` takes it from under f2, and
    once f2 is hidden the yard shows, not f1 again."""
    manifest, ledger = convert(tmp_path, YARD + (
        '    show f1\n    "f1."\n'
        '    show f2\n    "f2."\n'
        '    show f1\n    "f1 again."\n'
        '    hide f1\n    "f2 again."\n'
        '    hide f2\n    "The yard again."\n'))
    assert [i["type"] for i in manifest["items"]][3:] == ["text", "text",
                                                          "image"]
    assert assets(ledger, manifest)[5] == "game/yard.png"


def test_sprites_under_and_over_the_cover_keep_their_order(
        tmp_path: Path) -> None:
    """Eve was in the yard before f1, Ann shown over f1: once f1 goes,
    Eve then Ann, as Ren'Py's layer holds them. Eve shown again while f1
    covers her changes in her own place, under f1 (Phase 67 item 8: 1.21.0
    drew her over it), one Eve, not two."""
    manifest, ledger = convert(tmp_path, MORE + (
        'label start:\n'
        '    scene bg yard\n'
        '    show eve\n'
        '    "Eve."\n'
        '    show f1\n    "f1."\n'
        '    show ann\n    "Ann over f1."\n'
        '    hide f1\n    "Both in the yard."\n'
        '    show f1\n    "f1 again."\n'
        '    show eve happy\n    "Eve happy under f1."\n'
        '    hide f1\n    "Happy in the yard."\n'))
    by_text = {i.get("text"): i for i in manifest["items"]}
    eve = layer_files(by_text["Eve."])
    ann = layer_files(by_text["Ann over f1."])
    assert len(eve) == len(ann) == 1
    assert layer_files(by_text["Both in the yard."]) == eve + ann
    assert by_text["Eve happy under f1."]["type"] == "text"
    happy = ledger["items"][by_text["Happy in the yard."]["id"]]
    assert [layer["asset"] for layer in happy["layers"]] == [
        "game/eve_happy.png", "game/eve_happy.png"]
    assert ledger["items"][by_text["Happy in the yard."]["id"]]["asset"] \
        == "game/yard.png"


def test_a_scene_clears_what_was_under(tmp_path: Path) -> None:
    """`scene f2` clears the layer: a `hide f1` after it changes nothing,
    reported as before, and `hide f2` leaves black."""
    manifest, ledger = convert(tmp_path, YARD + (
        '    show f1\n    "f1."\n'
        '    scene f2\n    "f2."\n'
        '    hide f1\n    "Still f2."\n'
        '    hide f2\n    "Black."\n'))
    assert [(i["type"], i.get("text")) for i in manifest["items"]][2:] == [
        ("image", "f2."), ("text", "Still f2."), ("image", "Black.")]
    black = manifest["items"][4]
    assert ledger["items"][black["id"]]["decision"] == "generated"
    assert "hide skipped (visual unchanged)" in reports(ledger)
    assert "revealed" not in ledger["transitions"]


def test_a_hide_with_dissolve_dissolves_back_to_the_yard(
        tmp_path: Path) -> None:
    manifest, ledger = convert(tmp_path, YARD + (
        '    show f1\n    "f1."\n'
        '    hide f1 with dissolve\n    "The yard again."\n'))
    back = manifest["items"][2]
    assert assets(ledger, manifest)[2] == "game/yard.png"
    assert back["transition"] == {"kind": "dissolve", "seconds": 0.5}


def test_a_dip_to_black_and_back_is_one_fade(tmp_path: Path) -> None:
    """`show black with dissolve`, `hide black with dissolve`: the
    `with None` of the hide's clause waits for nothing, so the black is
    shown only by its `with` (Phase 66 item 2): one item, the yard
    again, fading out through black and in, with no stop on black."""
    manifest, ledger = convert(tmp_path, YARD + (
        '    show black with dissolve\n'
        '    hide black with dissolve\n'
        '    "The yard again."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("image", "The yard again.", None)]
    assert manifest["items"][1]["transition"] == {
        "kind": "fade", "out": 0.5, "hold": 0.0, "in": 0.5}
    assert assets(ledger, manifest)[1] == "game/yard.png"


def test_a_sprite_dissolved_in_and_out_moves_on_by_itself(
        tmp_path: Path) -> None:
    """The same for a sprite: Eve, shown only by her dissolve, moves on
    when it ends, and the next item dissolves her out."""
    manifest, _ = convert(tmp_path, YARD + (
        '    show eve with dissolve\n'
        '    hide eve with dissolve\n'
        '    "Gone."\n'))
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("image", None, 0.5),
                                 ("image", "Gone.", None)]
    assert layer_files(manifest["items"][1])
    assert not layer_files(manifest["items"][2])


def test_a_hidden_black_shows_the_yard_again(tmp_path: Path) -> None:
    """`show black` over the yard, a line, `hide black`: the yard. Before,
    the `hide` was skipped and the next line said over black."""
    manifest, ledger = convert(tmp_path, YARD + (
        '    show black\n    "Dark."\n'
        '    hide black\n    "Light."\n'))
    assert assets(ledger, manifest) == ["game/yard.png", None,
                                        "game/yard.png"]
    assert "hide skipped (visual unchanged)" not in reports(ledger)


def test_a_hide_of_the_picture_under_leaves_its_sprites(
        tmp_path: Path) -> None:
    """`hide bg` under f1 takes the yard away under it; once f1 goes,
    Eve stands on black, as Ren'Py's empty scene."""
    manifest, ledger = convert(tmp_path, YARD + (
        '    show eve\n    "Eve."\n'
        '    show f1\n    "f1."\n'
        '    hide bg\n    hide f1\n'
        '    "Eve on black."\n'))
    end = manifest["items"][-1]
    assert ledger["items"][end["id"]]["decision"] == "generated"
    assert layer_files(end) == layer_files(manifest["items"][1])


def test_routes_covering_the_same_picture_show_it_at_the_join(
        tmp_path: Path) -> None:
    """Each route covers the yard with its own picture of the tag
    `cover`: a `hide cover` at the join shows the yard on both, one
    image item."""
    manifest, ledger = convert(tmp_path, MORE + YARD + (
        '    menu:\n'
        '        "A":\n'
        '            show cover a\n'
        '            "Cover a."\n'
        '        "B":\n'
        '            show cover b\n'
        '            "Cover b."\n'
        '    hide cover\n'
        '    "The yard again."\n'))
    end = [i for i in manifest["items"]
           if i.get("text") == "The yard again."][0]
    assert end["type"] == "image"
    assert ledger["items"][end["id"]]["asset"] == "game/yard.png"
