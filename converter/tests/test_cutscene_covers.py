"""No stop on a picture a cutscene covers (docs/plan.md Phase 67 item 11c;
docs/extracting.md, "Cutscenes").

`renpy.movie_cutscene` plays its movie full screen at once, so a picture
shown just before the call with nothing waiting on it (no line, pause or
`with`) is never on screen before the movie: by item 2b's rule it leaves
no item. It is still the scene Ren'Py shows again once the movie ends,
so the line after the call is said over it. 1.21.0 kept such a picture
as a stop with no line when it was a solid colour (`scene black`, a
`hide` of the scene's tag leaving black), before one cutscene or between
two. A `with` clause on the picture's statement runs and waits before
the movie (`scene black with dissolve`), so that picture keeps its item,
moving on after the transition's seconds.
"""

from __future__ import annotations

from pathlib import Path

from test_with_clause_starts import (CUTSCENE, DISSOLVE, EVE_SAID, OPENING,
                                     convert, kinds, notes)

LINE = '    "A line."\n'


def file_of(manifest: dict, index: int) -> str:
    return manifest["items"][index]["file"]


def test_scene_black_before_a_cutscene_is_no_stop(tmp_path: Path) -> None:
    """A line, `scene black`, the cutscene, a line: the movie covers the
    black at once, so there is no item before the video; the line after
    it is said over the black, the scene Ren'Py shows again."""
    manifest, ledger = convert(tmp_path, OPENING + '    scene black\n'
                               + CUTSCENE + LINE, clip=True)
    assert kinds(manifest) == [("image", "The yard.", None),
                               ("video", None, "media"),
                               ("image", "A line.", None)]
    after = manifest["items"][2]
    assert after["id"].startswith("black-")
    assert after["file"] != file_of(manifest, 0)
    assert any("not shown before the renpy.movie_cutscene" in n
               for n in notes(ledger, after))
    assert ledger["transitions"]["coveredUnwaited"] == 1


def test_scene_black_opening_the_story_before_a_cutscene(
        tmp_path: Path) -> None:
    """The story opens on `scene black` and the cutscene: the video is the
    first item, and the line after it shows the black."""
    manifest, _ = convert(tmp_path, 'label start:\n    scene black\n'
                          + CUTSCENE + LINE, clip=True)
    assert kinds(manifest) == [("video", None, "media"),
                               ("image", "A line.", None)]
    assert manifest["items"][1]["id"].startswith("black-")


def test_a_hide_leaving_black_before_a_cutscene_is_no_stop(
        tmp_path: Path) -> None:
    """`hide bg yard` leaves Ren'Py's empty scene, black, which the movie
    covers before anything shows it: no item before the video."""
    manifest, _ = convert(tmp_path, OPENING + '    hide bg yard\n'
                          + CUTSCENE + LINE, clip=True)
    assert kinds(manifest) == [("image", "The yard.", None),
                               ("video", None, "media"),
                               ("image", "A line.", None)]
    assert manifest["items"][2]["file"] != file_of(manifest, 0)


def test_a_picture_between_two_cutscenes_is_no_stop(tmp_path: Path) -> None:
    """The cutscene, `scene black` (or a picture file), the cutscene
    again, a line: the second movie covers the picture shown between, so
    the two videos follow each other, and the line shows that picture."""
    for name, picture in (("black", "black"), ("hall", "hall")):
        manifest, _ = convert(tmp_path / name, OPENING + CUTSCENE
                              + f'    scene {picture}\n' + CUTSCENE + LINE,
                              clip=True)
        assert kinds(manifest) == [("image", "The yard.", None),
                                   ("video", None, "media"),
                                   ("video", None, "media"),
                                   ("image", "A line.", None)], name
        assert manifest["items"][3]["id"].startswith(f"{picture}-"), name


def test_scene_black_with_a_dissolve_keeps_its_wait(tmp_path: Path) -> None:
    """`scene black with dissolve`, the cutscene: Ren'Py runs the
    dissolve and waits for it before the movie, so the black keeps its
    item, moving on after the dissolve's seconds. Between two cutscenes
    the same, the dissolve running from the yard Ren'Py showed again
    after the first movie, its first frame moving on at once (docs/plan.md
    Phase 67 item 2d)."""
    manifest, _ = convert(tmp_path, OPENING
                          + '    scene black with dissolve\n'
                          + CUTSCENE + LINE, clip=True)
    assert kinds(manifest) == [("image", "The yard.", None),
                               ("image", None, 0.5),
                               ("video", None, "media"),
                               ("image", "A line.", None)]
    assert manifest["items"][1]["transition"] == DISSOLVE
    assert manifest["items"][3]["file"] == file_of(manifest, 1)
    manifest, _ = convert(tmp_path / "between", OPENING + CUTSCENE
                          + '    scene black with dissolve\n'
                          + CUTSCENE + LINE, clip=True)
    assert kinds(manifest) == [("image", "The yard.", None),
                               ("video", None, "media"),
                               ("image", None, 0),
                               ("image", None, 0.5),
                               ("video", None, "media"),
                               ("image", "A line.", None)]
    assert manifest["items"][2]["file"] == file_of(manifest, 0)
    assert manifest["items"][3]["transition"] == DISSOLVE
    assert manifest["items"][5]["file"] == file_of(manifest, 3)


def test_the_line_after_shows_the_covered_picture_not_the_one_before(
        tmp_path: Path) -> None:
    """Eve over the yard at a line, `scene black`, the cutscene, a line:
    the line after the movie shows the black the movie covered, with no
    sprite, not the yard and Eve the reader saw last."""
    manifest, _ = convert(tmp_path, EVE_SAID + '    scene black\n'
                          + CUTSCENE + LINE, clip=True)
    assert [(i["type"], i.get("text"), len(i.get("layers", [])),
             i.get("moveOn")) for i in manifest["items"]] == [
        ("image", "The yard.", 0, None), ("image", "Eve.", 1, None),
        ("video", None, 0, "media"), ("image", "A line.", 0, None)]
    after = manifest["items"][3]
    assert after["id"].startswith("black-")
    assert after["file"] != file_of(manifest, 0)


def test_scene_black_before_a_cutscene_then_a_menu(tmp_path: Path) -> None:
    """`scene black`, the cutscene, a menu: the black is no item before
    the video; the menu shows over it at once after the movie, the
    decision's `after` item moving on at once (docs/plan.md Phase 67
    item 2c)."""
    manifest, _ = convert(tmp_path, OPENING + '    scene black\n' + CUTSCENE
                          + ('    menu:\n'
                             '        "Go":\n'
                             '            "Going."\n'
                             '        "Stay":\n'
                             '            "Staying."\n'), clip=True)
    assert kinds(manifest)[:3] == [("image", "The yard.", None),
                                   ("video", None, "media"),
                                   ("image", None, 0)]
    assert manifest["items"][2]["id"].startswith("black-")
    assert manifest["branches"][0]["after"] == manifest["items"][2]["id"]
