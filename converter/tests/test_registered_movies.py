"""Movies a game's own Python registers, and lines whose picture does not
ship (docs/plan.md Phase 68 item 16f; docs/extracting.md, "Movies
registered in Python").

`renpy.image(name, Movie(...))` in a loop over the game's files ships each
as the video it is, as `image name = Movie(...)` does. A picture or movie
that cannot be shipped never takes its line with it: the line is said over
what was shown before, and the summary names the file.
"""

from __future__ import annotations

import json
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

import pytest
from PIL import Image

from kinetic_extract import registered_movies
from kinetic_extract.cli import main as cli_main
from test_pipeline import run_validator
from test_video_policy import _encode

VP9 = ("-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p")

LOOP = '''init python:
    import os
    skipped = ("menu_loop",)
    for fn in renpy.list_files():
        if not fn.startswith("videos/") or not fn.endswith(".webm"):
            continue
        name = os.path.splitext(os.path.basename(fn))[0]
        if name in skipped:
            continue
        if name.endswith("_once"):
            renpy.image(name, Movie(play=fn, loop=False,
                                    keep_last_frame=True))
        else:
            renpy.image(name, Movie(play=fn))
'''


def project(tmp_path: Path, script: str, movies: tuple[str, ...] = ()
            ) -> Path:
    game = tmp_path / "proj" / "game"
    (game / "images").mkdir(parents=True)
    Image.new("RGB", (64, 36), (40, 60, 80)).save(game / "images" / "bg.png")
    (game / "images" / "broken.png").write_bytes(b"\x00" * 64)
    (game / "images" / "broken clip.webm").write_bytes(b"\x00" * 64)
    for rel in movies:
        (game / rel).parent.mkdir(parents=True, exist_ok=True)
        _encode(game / rel, *VP9, audio=False)
    (game / "script.rpy").write_text(script, encoding="utf-8")
    return game.parent


def extract(tmp_path: Path, script: str, movies: tuple[str, ...] = ()
            ) -> tuple[dict, dict, str]:
    """(manifest, ledger, stdout), the folder validated."""
    out, stdout = tmp_path / "out", StringIO()
    root = project(tmp_path, script, movies)
    with redirect_stdout(stdout), redirect_stderr(StringIO()):
        assert cli_main([str(root), str(out)]) == 0
    proc = run_validator(out)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return (json.loads((out / "manifest.json").read_text("utf-8")),
            json.loads((out / "build-ledger.json").read_text("utf-8")),
            stdout.getvalue())


def said(manifest: dict) -> list[tuple]:
    return [(i["type"], i.get("text")) for i in manifest["items"]]


# --- reading the Python ------------------------------------------------------

FILES = ["images/bg.png", "videos/menu_loop.webm", "videos/rain.webm",
         "videos/wave_once.webm"]


def found(script: str) -> dict:
    return registered_movies.find([("game/script.rpy", script)],
                                  lambda: list(FILES))


def test_a_loop_over_the_files_registers_each_movie() -> None:
    assert found(LOOP) == {
        "rain": ("expr", "Movie(play='videos/rain.webm')"),
        "wave_once": ("expr", "Movie(play='videos/wave_once.webm', "
                              "loop=False, keep_last_frame=True)")}


def test_a_function_that_registers_is_read_where_it_is_called() -> None:
    assert found('''init python:
    def add_movie(tag, where):
        renpy.image((tag, "clip"), Movie(play="videos/%s.webm" % where))
init 5 python:
    for tag, where in (("ada", "rain"), ("ben", "wave_once")):
        add_movie(tag, where)
''') == {"ada clip": ("expr", "Movie(play='videos/rain.webm')"),
         "ben clip": ("expr", "Movie(play='videos/wave_once.webm')")}


@pytest.mark.parametrize("script", [
    # A file the reading cannot know, and a picture that is no movie.
    'init python:\n    renpy.image("a", Movie(play=persistent.clip))\n',
    'init python:\n    renpy.image("a", "images/bg.png")\n    m = Movie()\n',
    'init python:\n    while True:\n        renpy.image("a", Movie())\n',
    "init python:\n    renpy.image('a', Movie(\n",
])
def test_what_is_not_worked_out_is_left_out(script: str) -> None:
    assert found(script) == {}


def test_the_files_are_listed_only_for_a_game_that_registers() -> None:
    def files() -> list[str]:
        raise AssertionError("listed")

    assert registered_movies.find(
        [("game/script.rpy", 'image a = Movie(play="a.webm")\n')],
        files) == {}


# --- shipping them -----------------------------------------------------------

def test_registered_movies_ship_as_videos_with_their_lines(
        tmp_path: Path) -> None:
    manifest, _ledger, stdout = extract(tmp_path, LOOP + '''
label start:
    scene bg
    "We wait."
    scene rain
    "It rains."
    scene wave_once
    "She waves."
    return
''', ("videos/rain.webm", "videos/wave_once.webm"))
    assert said(manifest) == [("image", "We wait."), ("video", "It rains."),
                              ("video", "She waves.")]
    _bg, rain, wave = manifest["items"]
    assert "holdLastFrame" not in rain
    assert wave["holdLastFrame"] is True
    assert "pictures not shipped" not in stdout


def test_a_statement_wins_over_a_registered_movie(tmp_path: Path) -> None:
    manifest, _ledger, _stdout = extract(tmp_path, LOOP + '''
image rain = "images/bg.png"
label start:
    scene rain
    "It rains."
    return
''', ("videos/rain.webm",))
    assert said(manifest) == [("image", "It rains.")]


def test_a_name_only_a_movies_file_answers_ships_as_a_video(
        tmp_path: Path) -> None:
    """The name is worked out at run time: the file index finds it."""
    manifest, _ledger, _stdout = extract(tmp_path, '''
init python:
    for clip in persistent.clips:
        renpy.image(clip, Movie(play=clip))
label start:
    scene bg
    "We wait."
    scene rain
    "It rains."
    return
''', ("images/rain.webm",))
    assert said(manifest) == [("image", "We wait."), ("video", "It rains.")]


# --- a line outlives its picture ---------------------------------------------

@pytest.mark.parametrize("name", ["broken", "broken clip"])
def test_a_line_whose_picture_does_not_ship_stays(
        tmp_path: Path, name: str) -> None:
    manifest, ledger, stdout = extract(tmp_path, '''
define a = Character("Ada")
label start:
    scene bg
    "We wait."
    scene NAME with dissolve
    a "Still here."
    "And here."
    scene NAME
    pause
    scene bg
    "Done."
    return
'''.replace("NAME", name))
    assert said(manifest) == [
        ("image", "We wait."), ("text", "Still here."), ("text", "And here."),
        ("image", "Done.")]
    line = manifest["items"][1]
    assert set(line) == {"id", "type", "text", "speaker"}
    entry = ledger["items"][line["id"]]
    assert entry["decision"] == "skipped" and "file" not in entry
    assert any("its line kept, over the picture before it" in note
               for note in entry["notes"])
    assert ("pictures not shipped: 1, 1 line kept over the picture before, "
            f"1 item with no line left out (game/images/{name}.") in stdout
    assert any("picture not shipped" in r["reason"]
               and "1 line kept" in r["reason"] for r in ledger["report"])


def test_a_first_line_whose_picture_does_not_ship_shows_over_black(
        tmp_path: Path) -> None:
    manifest, _ledger, _stdout = extract(tmp_path, '''
label start:
    scene broken
    "In the dark."
    scene bg
    "Light."
    return
''')
    assert said(manifest) == [("image", "In the dark."), ("image", "Light.")]
    assert manifest["items"][0]["file"].startswith("media/")


def test_a_routes_line_whose_picture_does_not_ship_keeps_the_decision(
        tmp_path: Path) -> None:
    manifest, _ledger, _stdout = extract(tmp_path, '''
label start:
    scene bg
    "Which way?"
    menu:
        "Left":
            scene broken
            "The dark lane."
        "Right":
            "The bright lane."
    "Home."
    return
''')
    decision, = manifest["branches"]
    texts = {i["id"]: i.get("text") for i in manifest["items"]}
    assert [texts[r["start"]] for r in decision["routes"]] == [
        "The dark lane.", "The bright lane."]
