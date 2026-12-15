"""`renpy.movie_cutscene` becomes a video item (docs/plan.md Phase 61
item 14; docs/extracting.md, "Cutscenes").

A call with a literal file plays that movie as a video item where it
stands, shipped as other videos are, with `carries: false`; the picture
on screen before it waits again for the next line. `loops`, `delay` and
`stop_music` map to `loopCount`, `holdSeconds` and a `duck` of 0 on the
video's own sound. A file named by an expression stays reported.
"""

from __future__ import annotations

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

import pytest
from PIL import Image

from helpers import is_content_addressed
from kinetic_extract import cutscenes
from kinetic_extract import rpa as rpa_mod
from kinetic_extract.media_cli import main as media_main
from kinetic_extract.parser import parse_file

from test_jump_menus import check_folder, extract, run_kinetic, texts
from test_route_items import H264, PICTURE, TONE, ffmpeg
from test_rpa import write_rpa

pytestmark = pytest.mark.browser


def clip(tmp_path: Path, rel: str, sound: bool = False) -> Path:
    """A 1 s 64x36 H.264 clip under the project's game/, with a tone
    as its soundtrack when ``sound``."""
    path = tmp_path / "proj" / "game" / rel
    ffmpeg(path, [*PICTURE, *TONE, *H264, "-c:a", "aac", "-shortest"]
           if sound else [*PICTURE, *H264])
    return path


def harbour(tmp_path: Path) -> None:
    game = tmp_path / "proj" / "game" / "images"
    game.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (32, 18), (150, 90, 40)).save(game / "harbour.png")


def tone(tmp_path: Path, rel: str) -> None:
    ffmpeg(tmp_path / "proj" / "game" / rel,
           [*TONE, "-c:a", "libvorbis"])


def shown(manifest: dict, ledger: dict) -> list[tuple[str, str | None,
                                                       str | None]]:
    """Each item's type, the stem of its own source file (None for a
    text item or a generated still) and its line."""
    out = []
    for item in manifest["items"]:
        asset = ledger["items"][item["id"]]["asset"]
        out.append((item["type"],
                    Path(asset.rsplit("!", 1)[-1]).stem if asset else None,
                    item.get("text")))
    return out


def reasons(ledger: dict) -> list[str]:
    return [r["reason"] for r in ledger["report"]]


def validate_strict(out: Path) -> None:
    proc = run_kinetic("validate", str(out), "--strict")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout == "" and proc.stderr == ""


# --------------------------------------------------------------------------
# Reading the calls
# --------------------------------------------------------------------------

@pytest.mark.parametrize("code, file, fields, stop", [
    ('renpy.movie_cutscene("intro.webm")', "intro.webm", {}, True),
    ("renpy.movie_cutscene('intro.webm')", "intro.webm", {}, True),
    ('clicked = renpy.movie_cutscene("intro.webm")', "intro.webm", {},
     True),
    ('renpy.movie_cutscene("intro.webm", 4, 2, False)', "intro.webm",
     {"holdSeconds": 4, "loopCount": 3}, False),
    ('renpy.movie_cutscene(filename="intro.webm", loops=1, delay=2.5, '
     'stop_music=False)', "intro.webm",
     {"loopCount": 2, "holdSeconds": 2.5}, False),
    ('renpy.movie_cutscene("intro.webm", delay=None, loops=0)',
     "intro.webm", {}, True),
])
def test_a_literal_call_is_read(code: str, file: str, fields: dict,
                                stop: bool) -> None:
    (got,) = cutscenes.read(code)
    assert isinstance(got, cutscenes.Cutscene)
    assert (got.file, got.fields, got.stop_music, got.notes) == (
        file, fields, stop, ())


@pytest.mark.parametrize("code", [
    "renpy.movie_cutscene(movie_name)",
    'renpy.movie_cutscene(f"intro_{n}.webm")',
    'renpy.movie_cutscene("intro_" + n + ".webm")',
    'renpy.movie_cutscene("intro_%d.webm" % n)',
    "renpy.movie_cutscene(filename=films[0])",
])
def test_a_computed_name_is_reported(code: str) -> None:
    assert cutscenes.read(code) == [cutscenes.Unread(1, cutscenes.COMPUTED)]


def test_arguments_the_item_cannot_hold_are_noted() -> None:
    (got,) = cutscenes.read('renpy.movie_cutscene("intro.webm", delay=-1, '
                            "loops=-1, stop_music=quiet, size=(1, 1))")
    assert isinstance(got, cutscenes.Cutscene)
    assert got.fields == {} and got.stop_music
    assert len(got.notes) == 4
    for name in ("loops=-1", "delay=-1", "stop_music=quiet", "size"):
        assert any(name in n and "not carried" in n for n in got.notes), name


def test_calls_inside_python_control_flow_are_reported() -> None:
    code = ('if seen:\n'
            '    renpy.movie_cutscene("intro.webm")\n'
            'x = seen or renpy.movie_cutscene("intro.webm")\n'
            'renpy.movie_cutscene("harbour.webm")\n')
    got = cutscenes.read(code)
    assert got[:2] == [cutscenes.Unread(2, cutscenes.NESTED),
                       cutscenes.Unread(3, cutscenes.NESTED)]
    assert isinstance(got[2], cutscenes.Cutscene)
    assert (got[2].file, got[2].line) == ("harbour.webm", 4)


def test_a_python_2_block_is_read_line_by_line() -> None:
    got = cutscenes.read('print "the harbour"\n'
                         'renpy.movie_cutscene("intro.webm")\n')
    assert [(g.file, g.line) for g in got] == [("intro.webm", 2)]


def test_the_parser_makes_video_events_where_the_calls_stand() -> None:
    parsed = parse_file(
        'label start:\n'
        '    "One."\n'
        '    $ renpy.movie_cutscene("a.webm")\n'
        '    python:\n'
        '        n = 1\n'
        '        # a comment\n'
        '        renpy.movie_cutscene("b.webm",\n'
        '                             loops=1)\n'
        '    $ renpy.movie_cutscene(name)\n'
        '    "Two."\n'
        'init python:\n'
        '    def play_it():\n'
        '        renpy.movie_cutscene("c.webm")\n',
        "game/script.rpy")
    videos = [(e.source, e.asset, e.cutscene.fields)
              for e in parsed.events if e.kind == "video"]
    assert videos == [("game/script.rpy:3", "a.webm", {}),
                      ("game/script.rpy:7", "b.webm", {"loopCount": 2})]
    said = [(r.source, r.reason) for r in parsed.reports
            if "movie_cutscene" in r.reason]
    assert said == [
        ("game/script.rpy:9", cutscenes.COMPUTED),
        ("game/script.rpy:13", cutscenes.SKIPPED.format(opener="init"))]


# --------------------------------------------------------------------------
# Extracted
# --------------------------------------------------------------------------

def test_a_cutscene_plays_where_it_stands(tmp_path: Path) -> None:
    """The plan's case: a literal call between two lines is a video item
    that does not carry on, shipped as other videos are; the line after
    it shows the picture from before again. The folder validates
    `--strict`, walks to the end, and `kinetic media` checks the video's
    poster and rebuilds every file from the ledger."""
    source = clip(tmp_path, "movies/intro.mp4")
    out, manifest, ledger = extract(tmp_path, (
        'label start:\n'
        '    scene bg\n'
        '    "The harbour at dawn."\n'
        '    $ renpy.movie_cutscene("movies/intro.mp4")\n'
        '    "The boats come in."\n'
        '    return\n'))
    assert shown(manifest, ledger) == [
        ("image", "bg", "The harbour at dawn."),
        ("video", "intro", None),
        ("image", "bg", "The boats come in.")]
    first, video, after = manifest["items"]
    assert video["carries"] is False
    assert video["moveOn"] == "media"
    assert "loopCount" not in video and "holdSeconds" not in video
    assert is_content_addressed(out, video["file"])
    assert is_content_addressed(out, video["poster"])
    assert ledger["items"][video["id"]]["asset"] == "game/movies/intro.mp4"
    assert ledger["media"][video["file"]]["kind"] == "video"
    assert after["file"] == first["file"]
    assert any("repeats the picture on screen before the "
               "renpy.movie_cutscene" in n
               for n in ledger["items"][after["id"]]["notes"])
    assert not any("movie_cutscene" in r for r in reasons(ledger))
    check_folder(tmp_path, out, manifest)
    with redirect_stdout(StringIO()):
        assert media_main(["posters", str(tmp_path / "proj"),
                           str(out)]) == 0
    with redirect_stdout(StringIO()) as said:
        assert media_main(["rebuild", str(tmp_path / "proj"), str(out),
                           "--out", str(tmp_path / "rebuilt")]) == 0
    assert f"{len(ledger['media'])} matched, 0 failed" in said.getvalue()
    assert (tmp_path / "rebuilt" / video["file"]).read_bytes() == \
        (out / video["file"]).read_bytes()
    assert source.is_file()


def test_keywords_and_stop_music(tmp_path: Path) -> None:
    """`loops` and `delay` are the item's `loopCount` and `holdSeconds`;
    `stop_music` (the default) ducks the music under the video's own
    sound, `stop_music=False` does not, and a silent video notes that it
    cannot."""
    clip(tmp_path, "intro.mp4", sound=True)
    clip(tmp_path, "quiet.mp4")
    tone(tmp_path, "theme.ogg")
    harbour(tmp_path)
    out, manifest, ledger = extract(tmp_path, (
        'label start:\n'
        '    play music "theme.ogg"\n'
        '    scene bg\n'
        '    "One."\n'
        '    $ renpy.movie_cutscene("intro.mp4", loops=2)\n'
        '    "Two."\n'
        '    $ renpy.movie_cutscene(filename="intro.mp4", delay=3, '
        'stop_music=False)\n'
        '    "Three."\n'
        '    scene harbour\n'
        '    "Four."\n'
        '    $ clicked = renpy.movie_cutscene("quiet.mp4")\n'
        '    "Five."\n'
        '    return\n'))
    videos = [i for i in manifest["items"] if i["type"] == "video"]
    assert [(v.get("loopCount"), v.get("holdSeconds"), v["carries"],
             v["moveOn"]) for v in videos] == [
        (3, None, False, "media"), (None, 3, False, "media"),
        (None, None, False, "media")]
    loud, kept, quiet = videos
    assert loud["audio"]["videoSound"]["duck"] == 0
    assert "duck" not in kept["audio"]["videoSound"]
    assert "audio" not in quiet
    assert any("stop_music not carried" in n
               for n in ledger["items"][quiet["id"]]["notes"])
    assert [t for t in shown(manifest, ledger) if t[2] is not None] == [
        ("image", "bg", "One."), ("image", "bg", "Two."),
        ("image", "bg", "Three."), ("image", "harbour", "Four."),
        ("image", "harbour", "Five.")]
    validate_strict(out)


def test_the_python_block_form(tmp_path: Path) -> None:
    clip(tmp_path, "intro.mp4")
    out, manifest, ledger = extract(tmp_path, (
        'label start:\n'
        '    scene bg\n'
        '    "Before."\n'
        '    python:\n'
        '        harbour_seen = True\n'
        '        renpy.movie_cutscene("intro.mp4", loops=1)\n'
        '    "After."\n'
        '    return\n'))
    assert shown(manifest, ledger) == [
        ("image", "bg", "Before."), ("video", "intro", None),
        ("image", "bg", "After.")]
    assert manifest["items"][1]["loopCount"] == 2
    validate_strict(out)


def test_a_computed_name_plays_nothing_and_is_reported(tmp_path: Path
                                                       ) -> None:
    clip(tmp_path, "intro.mp4")
    out, manifest, ledger = extract(tmp_path, (
        'default film = "intro.mp4"\n'
        'label start:\n'
        '    scene bg\n'
        '    "Before."\n'
        '    $ renpy.movie_cutscene(film)\n'
        '    $ renpy.movie_cutscene("in" + "tro.mp4")\n'
        '    python:\n'
        '        renpy.movie_cutscene(f"{film}")\n'
        '    $ renpy.movie_cutscene("missing.webm")\n'
        '    "After."\n'
        '    return\n'))
    assert [i["type"] for i in manifest["items"]] == ["image", "text"]
    said = [(r["source"], r["reason"]) for r in ledger["report"]
            if "cutscene" in r["reason"]]
    assert said == [
        ("game/script.rpy:5", cutscenes.COMPUTED),
        ("game/script.rpy:6", cutscenes.COMPUTED),
        ("game/script.rpy:8", cutscenes.COMPUTED),
        ("game/script.rpy:9", "unresolvedVisual: cutscene video "
                              "'missing.webm' not found: it plays nothing")]
    validate_strict(out)


def test_a_file_found_in_an_archive(tmp_path: Path,
                                    monkeypatch: pytest.MonkeyPatch) -> None:
    """The file is found as other videos are: an `.rpa` member here,
    named in another case."""
    monkeypatch.setenv("KINETIC_EXTRACT_CACHE", str(tmp_path / "x-cache"))
    rpa_mod.reset_cache()
    made = clip(tmp_path, "made/intro.mp4")
    game = tmp_path / "proj" / "game"
    write_rpa(game / "films.rpa", {"movies/Intro.mp4": made.read_bytes()})
    made.unlink()
    try:
        out, manifest, ledger = extract(tmp_path, (
            'label start:\n'
            '    scene bg\n'
            '    "Before."\n'
            '    $ renpy.movie_cutscene("movies/intro.mp4")\n'
            '    "After."\n'
            '    return\n'))
    finally:
        rpa_mod.reset_cache()
    assert texts(manifest) == ["Before.", None, "After."]
    video = manifest["items"][1]
    assert video["type"] == "video" and video["carries"] is False
    assert ledger["items"][video["id"]]["asset"] == \
        "game/films.rpa!movies/Intro.mp4"
    validate_strict(out)


def test_a_cutscene_before_any_picture_and_before_a_menu(tmp_path: Path
                                                         ) -> None:
    """The opening cutscene's next line shows over black, as Ren'Py's
    empty scene; a menu straight after one shows over the picture from
    before the movie, the decision following it; a route ending on a
    cutscene joins on that route's picture (the player passes over the
    video, `carries: false`)."""
    clip(tmp_path, "intro.mp4")
    harbour(tmp_path)
    out, manifest, ledger = extract(tmp_path, (
        'label start:\n'
        '    $ renpy.movie_cutscene("intro.mp4")\n'
        '    "In the dark."\n'
        '    scene bg\n'
        '    "Before."\n'
        '    $ renpy.movie_cutscene("intro.mp4")\n'
        '    menu:\n'
        '        "Walk to the harbour":\n'
        '            scene harbour\n'
        '            "The harbour."\n'
        '            $ renpy.movie_cutscene("intro.mp4")\n'
        '        "Stay":\n'
        '            $ renpy.movie_cutscene("intro.mp4")\n'
        '            "Staying."\n'
        '    "Joined."\n'
        '    return\n'))
    assert shown(manifest, ledger) == [
        ("video", "intro", None), ("image", None, "In the dark."),
        ("image", "bg", "Before."), ("video", "intro", None),
        ("image", "bg", None),
        ("image", "harbour", "The harbour."), ("video", "intro", None),
        ("video", "intro", None), ("image", "bg", "Staying."),
        ("text", None, "Joined.")]
    (branch,) = manifest["branches"]
    assert branch["after"] == manifest["items"][4]["id"]
    assert ledger["items"][manifest["items"][1]["id"]]["decision"] == \
        "generated"
    check_folder(tmp_path, out, manifest)
