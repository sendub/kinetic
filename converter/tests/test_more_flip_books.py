"""More flip-books (docs/plan.md Phase 67 item 7; docs/extracting.md,
"Colours and transitions").

A picture shown only by a `with` (Phase 66 item 2's timed item, on
screen for its transition before the next picture change) can be a
flip-book frame, as a picture held by a timed pause is (Phase 66 item
4): its frame lasts its transition, and a dissolve into it dissolves
over that whole frame. A run whose frames all carry the same still
sprites, unchanged, is one animation with those sprites as its layers,
drawn over every frame as Ren'Py draws them. A run whose sprites change,
move or play stays timed picture items.
"""

from __future__ import annotations

import json
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from kinetic_extract.cli import main as cli_main
from kinetic_extract.media_cli import main as media_main
from test_flip_books import OPENING, convert, frame_assets, make_game, outline

# Three pictures, each shown only by its dissolve before the next.
WITH_RUN = ('    scene f1 with dissolve\n'
            '    scene f2 with dissolve\n'
            '    scene f3 with dissolve\n')
# Eve over each of three pictures, unchanged.
EVE_OPENING = OPENING + '    show eve\n    "Eve."\n'


def test_pictures_shown_only_by_a_dissolve_are_frames(
        tmp_path: Path) -> None:
    """Each picture a dissolve showed before the next picture change is
    a frame lasting its dissolve, dissolving in over all of it; the
    picture the line is said over is the next item, dissolving in from
    the held last frame."""
    manifest, ledger = convert(tmp_path, OPENING + WITH_RUN
                               + '    "After."\n')
    assert outline(manifest) == [("image", "The yard.", None),
                                 ("animation", None, "media"),
                                 ("image", "After.", None)]
    book, after = manifest["items"][1], manifest["items"][2]
    assert frame_assets(ledger, book) == ["game/f1.png", "game/f2.png"]
    assert book["fps"] == 2.0 and "frameSeconds" not in book
    assert book["frameDissolveSeconds"] == [0.0, 0.5]
    assert book["transition"] == {"kind": "dissolve", "seconds": 0.5}
    assert book["loopCount"] == 1 and book["holdLastFrame"] is True
    assert after["transition"] == {"kind": "dissolve", "seconds": 0.5}
    assert ledger["items"][after["id"]]["asset"] == "game/f3.png"
    notes = ledger["items"][book["id"]]["notes"]
    assert notes[0].startswith(
        "a flip-book of 2 pictures, each held by a timed pause or shown "
        "only by its transition (game/script.rpy:11, game/script.rpy:12)")
    assert "frame 1: 0.5 s, shown only by the transition at " \
        "game/script.rpy:12" in notes
    assert not any(note.startswith("frame 1: shown only by")
                   for note in notes)
    assert ledger["transitions"]["flipBooks"] == {
        "animations": 1, "pictures": 2, "frameDissolves": 1}


def test_a_run_of_dissolves_and_pauses_was_already_one_animation(
        tmp_path: Path) -> None:
    """`show f with dissolve`, `pause 0.1` for each picture: each frame
    lasts its dissolve and its pause (Phase 66 item 4, unchanged)."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    show f1 with dissolve\n    pause 0.1\n'
        '    show f2 with dissolve\n    pause 0.1\n'
        '    show f3 with dissolve\n    pause 0.1\n'
        '    "After."\n'))
    assert outline(manifest)[1:] == [("animation", None, "media"),
                                     ("text", "After.", None)]
    book = manifest["items"][1]
    assert book["frameDissolveSeconds"] == [0.0, 0.5, 0.5]
    assert book["fps"] == 1 / 0.6 and "frameSeconds" not in book


def test_dissolve_frames_and_paused_frames_mix(tmp_path: Path) -> None:
    """A picture a dissolve showed and one a pause held fold into one
    run, each frame its own time."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    scene f1 with dissolve\n'
        '    scene f2\n    pause 0.1\n'
        '    scene f3 with Dissolve(0.2)\n'
        '    scene f1\n    pause 0.1\n'
        '    "After."\n'))
    assert outline(manifest)[1:] == [("animation", None, "media"),
                                     ("text", "After.", None)]
    book = manifest["items"][1]
    assert frame_assets(ledger, book) == [
        "game/f1.png", "game/f2.png", "game/f3.png", "game/f1.png"]
    assert book["frameSeconds"] == [0.5, 0.1, 0.2, 0.1]
    assert book["frameDissolveSeconds"] == [0.0, 0.0, 0.2, 0.0]


def test_a_fade_shown_only_by_its_with_goes_through_black(
        tmp_path: Path) -> None:
    """`scene f2 with fade` before the next picture change: a black frame
    for the fade's out, then f2 dissolving in from it over the fade's
    in, as Phase 66 item 4's fades between paused frames."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    scene f1 with dissolve\n'
        '    scene f2 with fade\n'
        '    scene f3 with dissolve\n'
        '    "After."\n'))
    assert outline(manifest)[1:] == [("animation", None, "media"),
                                     ("image", "After.", None)]
    book = manifest["items"][1]
    assert book["fps"] == 2.0 and "frameSeconds" not in book
    assert book["frameDissolveSeconds"] == [0.0, 0.5, 0.5]
    assert frame_assets(ledger, book) == ["game/f1.png", None,
                                          "game/f2.png"]


def test_a_run_over_one_unchanged_sprite_is_one_animation(
        tmp_path: Path) -> None:
    """Eve over each picture, the same sprite in the same place: one
    animation with Eve as its layer over every frame; the line after it
    is said over the held last frame with her."""
    manifest, ledger = convert(tmp_path, EVE_OPENING + (
        '    scene f1\n    show eve\n    pause 0.1\n'
        '    scene f2\n    show eve\n    pause 0.1\n'
        '    scene f3\n    show eve\n    pause 0.1\n'
        '    "After."\n'))
    assert outline(manifest)[2:] == [("animation", None, "media"),
                                     ("text", "After.", None)]
    eve_line, book = manifest["items"][1], manifest["items"][2]
    assert frame_assets(ledger, book) == ["game/f1.png", "game/f2.png",
                                          "game/f3.png"]
    assert book["fps"] == 10.0
    assert book["layers"] == eve_line["layers"]
    assert any(note.startswith("its sprites, the same over every frame")
               for note in ledger["items"][book["id"]]["notes"])


def test_dissolve_frames_over_one_unchanged_sprite(tmp_path: Path) -> None:
    """Each picture shown with Eve by a bare `with dissolve`: the frames
    dissolve under her, as Ren'Py's dissolve leaves her pixels as they
    are."""
    manifest, _ = convert(tmp_path, EVE_OPENING + (
        '    scene f1\n    show eve\n    with dissolve\n'
        '    scene f2\n    show eve\n    with dissolve\n'
        '    scene f3\n    show eve\n    with dissolve\n'
        '    "After."\n'))
    assert outline(manifest)[2:] == [("animation", None, "media"),
                                     ("image", "After.", None)]
    book, after = manifest["items"][2], manifest["items"][3]
    assert len(book["frames"]) == 2
    assert book["frameDissolveSeconds"] == [0.0, 0.5]
    assert book["layers"] == after["layers"] \
        == manifest["items"][1]["layers"]


def test_a_run_whose_sprite_changes_stays_timed_items(
        tmp_path: Path) -> None:
    """Eve's expression changes at the second picture: no frames of one
    animation, each picture stays the timed item it was."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    scene f1\n    show eve\n    pause 0.1\n'
        '    scene f2\n    show eve happy\n    pause 0.1\n'
        '    scene f3\n    show eve\n    pause 0.1\n'
        '    "After."\n'))
    assert outline(manifest)[1:] == [("image", None, 0.1),
                                     ("image", None, 0.1),
                                     ("image", None, 0.1),
                                     ("text", "After.", None)]
    assert "flipBooks" not in ledger["transitions"]


def test_a_sprite_moved_or_shown_at_one_frame_ends_the_run(
        tmp_path: Path) -> None:
    """Eve in another place at the third picture, and with no sprite at
    the first: only the two pictures with Eve in the same place fold."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    scene f1 with dissolve\n'
        '    scene f2\n    show eve\n    with dissolve\n'
        '    scene f3\n    show eve\n    with dissolve\n'
        '    scene f1\n    show eve at left\n    with dissolve\n'
        '    "After."\n'))
    assert outline(manifest)[1:] == [("image", None, 0.5),
                                     ("animation", None, "media"),
                                     ("image", "After.", None)]
    assert len(manifest["items"][2]["frames"]) == 2


def test_a_fade_between_frames_with_a_sprite_ends_the_run(
        tmp_path: Path) -> None:
    """Ren'Py's fade takes Eve to black with the picture, which a black
    frame under her layer would not draw: the faded picture starts a run
    of its own."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    scene f1\n    show eve\n    pause 0.1\n'
        '    scene f2\n    show eve\n    pause 0.1\n'
        '    scene f3\n    show eve\n    with fade\n    pause 0.1\n'
        '    scene f1\n    show eve\n    pause 0.1\n'
        '    "After."\n'))
    assert outline(manifest)[1:] == [("animation", None, "media"),
                                     ("animation", None, "media"),
                                     ("text", "After.", None)]
    assert manifest["items"][2]["transition"]["kind"] == "fade"
    assert "frameDissolveSeconds" not in manifest["items"][2]


def test_a_moving_sprite_keeps_the_run_timed_items(tmp_path: Path) -> None:
    """A sprite with motion of its own over each picture: the player's
    clock for it is the item's, so each picture stays its timed item."""
    manifest, ledger = convert(tmp_path, (
        'transform bob:\n'
        '    yoffset 0\n'
        '    linear 1.0 yoffset 10\n'
        '    repeat\n') + OPENING + (
        '    scene f1\n    show eve at bob\n    pause 0.1\n'
        '    scene f2\n    show eve at bob\n    pause 0.1\n'
        '    "After."\n'))
    assert outline(manifest)[1:] == [("image", None, 0.1),
                                     ("image", None, 0.1),
                                     ("text", "After.", None)]
    assert "flipBooks" not in ledger["transitions"]


def test_a_flip_book_with_a_sprite_rebuilds_from_the_ledger(
        tmp_path: Path) -> None:
    """`kinetic media rebuild` makes every frame and the layer again."""
    make_game(tmp_path, EVE_OPENING + (
        '    scene f1\n    show eve\n    with dissolve\n'
        '    scene f2\n    show eve\n    with dissolve\n'
        '    scene f3\n    show eve\n    pause 0.1\n'
        '    "After."\n'))
    proj, out = tmp_path / "proj", tmp_path / "out"
    with redirect_stdout(StringIO()):
        assert cli_main([str(proj), str(out)]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    book = manifest["items"][2]
    assert book["type"] == "animation" and len(book["frames"]) == 3
    assert len(book["layers"]) == 1
    rebuilt = tmp_path / "rebuilt"
    with redirect_stdout(StringIO()) as said:
        assert media_main(["rebuild", str(proj), str(out),
                           "--out", str(rebuilt)]) == 0
    assert f"{len(ledger['media'])} matched, 0 failed" in said.getvalue()
    for ref in [*book["frames"], book["layers"][0]["file"]]:
        assert (rebuilt / ref).read_bytes() == (out / ref).read_bytes()
