"""A cutscene moves on when its movie ends (docs/plan.md Phase 67 item
11b; docs/extracting.md, "Cutscenes").

Ren'Py's `renpy.movie_cutscene(filename, delay=None, loops=0,
stop_music=True)` (renpy/exports.py, read in 8.2.4 and the same in every
copy from 7.1 to 8.2) plays the file `loops + 1` times on the movie
channel and returns, with no wait, when the channel stops (`delay` None
or below 0: `soundstopbehavior("movie")`) or after `delay` seconds
(`delay` above 0: `pausebehavior(delay)`), or when the reader clicks.
With `loops=-1` the channel loops forever, so with no positive `delay`
only a click ends it. The video item therefore moves on when its counted
passes end, or after its `holdSeconds` (`moveOn: "media"`), except a
cutscene looping forever, which keeps its stop.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from kinetic_extract import cutscenes
from test_with_clause_starts import OPENING, convert, kinds, notes

MENU = ('    menu:\n'
        '        "Go":\n'
        '            "Going."\n'
        '        "Stay":\n'
        '            "Staying."\n')


def cutscene(args: str = "") -> str:
    return f'    $ renpy.movie_cutscene("clip.mp4"{args})\n'


def video(manifest: dict) -> dict:
    (item,) = [i for i in manifest["items"] if i["type"] == "video"]
    return item


@pytest.mark.parametrize("code, moves_on", [
    ('renpy.movie_cutscene("intro.webm")', True),
    ('renpy.movie_cutscene("intro.webm", loops=2)', True),
    ('renpy.movie_cutscene("intro.webm", delay=3)', True),
    ('renpy.movie_cutscene("intro.webm", delay=-1)', True),
    ('renpy.movie_cutscene("intro.webm", delay=None, loops=0)', True),
    ('renpy.movie_cutscene("intro.webm", 3, -1)', True),
    ('renpy.movie_cutscene("intro.webm", loops=n)', True),
    ('renpy.movie_cutscene("intro.webm", loops=-1)', False),
    ('renpy.movie_cutscene("intro.webm", delay=-1, loops=-1)', False),
    ('renpy.movie_cutscene("intro.webm", None, -1)', False),
])
def test_whether_ren_py_returns_by_itself(code: str,
                                          moves_on: bool) -> None:
    """Ren'Py returns by itself unless the movie loops forever with no
    positive `delay` to end it."""
    (got,) = cutscenes.read(code)
    assert isinstance(got, cutscenes.Cutscene)
    assert got.moves_on is moves_on


def test_a_delay_of_minus_one_waits_for_the_movie_not_a_click() -> None:
    """`delay=-1` takes the same branch as None in Ren'Py's code (`delay
    is None or delay < 0`): the cutscene ends with the movie. Its note
    says so, not that it waits for a click."""
    (got,) = cutscenes.read('renpy.movie_cutscene("intro.webm", '
                            "delay=-1)")
    assert isinstance(got, cutscenes.Cutscene)
    assert got.fields == {}
    (note,) = got.notes
    assert "delay=-1" in note and "click" not in note
    assert "ends with the movie" in note


def test_a_cutscene_before_a_line_moves_on_when_its_movie_ends(
        tmp_path: Path) -> None:
    """A line, the cutscene, a line: the video moves on when its pass
    ends, to the picture from before the movie with the line, as Ren'Py
    returns from the call and says the line over the scene."""
    manifest, ledger = convert(tmp_path, OPENING + cutscene()
                               + '    "A line."\n', clip=True)
    assert kinds(manifest) == [("image", "The yard.", None),
                               ("video", None, "media"),
                               ("image", "A line.", None)]
    item = video(manifest)
    assert "loopCount" not in item and "holdSeconds" not in item
    assert any("moves on when the movie ends" in n
               for n in notes(ledger, item))


def test_loops_move_on_after_the_counted_passes(tmp_path: Path) -> None:
    """`loops=2` plays the movie three times, `loopCount` 3, and moves on
    after the third pass."""
    manifest, _ = convert(tmp_path, OPENING + cutscene(", loops=2")
                          + '    "A line."\n', clip=True)
    item = video(manifest)
    assert (item.get("loopCount"), item.get("moveOn")) == (3, "media")


def test_a_delay_moves_on_after_its_seconds(tmp_path: Path) -> None:
    """`delay=3` ends the cutscene after 3 s whatever the movie does, a
    movie looping forever too: `holdSeconds` 3, the video's media gate,
    with `moveOn: "media"`."""
    for name, args in (("delay", ", delay=3"),
                       ("forever", ", delay=3, loops=-1")):
        manifest, _ = convert(tmp_path / name, OPENING + cutscene(args)
                              + '    "A line."\n', clip=True)
        item = video(manifest)
        assert (item.get("holdSeconds"), item.get("moveOn"),
                item.get("loopCount")) == (3, "media", None)


def test_a_movie_looping_until_a_click_keeps_its_stop(
        tmp_path: Path) -> None:
    """`loops=-1` with no positive `delay`: only a click ends Ren'Py's
    cutscene, so the video stays a stop."""
    manifest, ledger = convert(tmp_path, OPENING + cutscene(", loops=-1")
                               + '    "A line."\n', clip=True)
    assert kinds(manifest) == [("image", "The yard.", None),
                               ("video", None, None),
                               ("image", "A line.", None)]
    assert any("loops until a click" in n
               for n in notes(ledger, video(manifest)))


def test_a_cutscene_before_a_menu(tmp_path: Path) -> None:
    """The cutscene, then a menu: the video moves on, and the menu shows
    over the picture from before the movie at once (docs/plan.md Phase 67
    item 2c), so neither waits for a key."""
    manifest, _ = convert(tmp_path, OPENING + cutscene() + MENU,
                          clip=True)
    assert kinds(manifest)[:3] == [("image", "The yard.", None),
                                   ("video", None, "media"),
                                   ("image", None, 0)]
    assert manifest["branches"][0]["after"] == manifest["items"][2]["id"]


def test_a_cutscene_before_a_bare_pause(tmp_path: Path) -> None:
    """The cutscene, a bare `pause`, a line: Ren'Py stops once, at the
    pause, over the scene shown again. The video moves on to that
    picture, the one stop with no line, and the line is said over it, a
    `text` item (docs/plan.md Phase 67 item 1b)."""
    manifest, ledger = convert(tmp_path, OPENING + cutscene()
                               + '    pause\n    "A line."\n', clip=True)
    assert kinds(manifest) == [("image", "The yard.", None),
                               ("video", None, "media"),
                               ("image", None, None),
                               ("text", "A line.", None)]
    stop = manifest["items"][2]
    assert stop["file"] == manifest["items"][0]["file"]
    assert any("the pause at" in n and "waits for the reader" in n
               for n in notes(ledger, stop))
    # Then a menu: the stop is on the picture, the decision after it.
    manifest, _ = convert(tmp_path / "menu", OPENING + cutscene()
                          + '    pause\n' + MENU, clip=True)
    assert kinds(manifest)[:3] == [("image", "The yard.", None),
                                   ("video", None, "media"),
                                   ("image", None, None)]


def test_a_cutscene_before_a_with(tmp_path: Path) -> None:
    """A bare `with dissolve` after the movie runs to the scene shown
    again, an item moving on after the dissolve; a `show` with a clause
    runs from that scene, its first frame (docs/plan.md Phase 67 item
    2d). The video moves on before each."""
    manifest, _ = convert(tmp_path, OPENING + cutscene()
                          + '    with dissolve\n' + MENU, clip=True)
    assert kinds(manifest)[:3] == [("image", "The yard.", None),
                                   ("video", None, "media"),
                                   ("image", None, 0.5)]
    manifest, _ = convert(tmp_path / "clause", OPENING + cutscene()
                          + '    show hall with dissolve\n'
                          '    "A line."\n', clip=True)
    assert kinds(manifest) == [("image", "The yard.", None),
                               ("video", None, "media"),
                               ("image", None, 0),
                               ("image", "A line.", None)]
