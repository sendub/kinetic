"""ATL frame dissolves and frame sounds (docs/plan.md Phase 61 item 5).

An `image name:` frame list's per-frame `with` becomes the animation's
`frameDissolveSeconds` when it is a dissolve as an item's transition
reads one (`dissolve`, `Dissolve(t)`, a name defined as one); any other
transition is a cut, reported. A dissolve longer than its frame is
shortened to it, reported, except into a held last frame, whose time
grows to the dissolve's. A frame's `function NAME` whose `init python`
body only plays one literal file once on a sound channel
(`renpy.sound.play`, `renpy.play`, `renpy.music.play(...,
channel="sound")`) becomes that frame's `frameSounds` track, shipped as
other one-shots; any other function stays reported as dropped.
"""

from __future__ import annotations

import json
import subprocess
import sys
import textwrap
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from kinetic_extract import media_tools
from kinetic_extract.audio_cues import (AudioFiles, NoFrameSound, frame_sound,
                                       sound_function)
from kinetic_extract.cli import main as cli_main
from kinetic_extract.parser import parse_project
from kinetic_extract.timeline import build_timeline

REPO_ROOT = Path(__file__).resolve().parents[2]
PICTURES = ("p1.png", "p2.png", "p3.png")


def make_game(tmp_path: Path, script: str,
              sounds: tuple[str, ...] = ()) -> Path:
    """game/script.rpy (dedented), three real pictures under images/ and
    stand-in sound files at the given game paths."""
    game = tmp_path / "proj" / "game"
    (game / "images").mkdir(parents=True)
    for k, name in enumerate(PICTURES):
        Image.new("RGB", (32, 18), (60 * k, 90, 200 - 60 * k)).save(
            game / "images" / name)
    (game / "script.rpy").write_text(textwrap.dedent(script),
                                     encoding="utf-8")
    for rel in sounds:
        (game / rel).parent.mkdir(parents=True, exist_ok=True)
        (game / rel).write_bytes(b"stand-in")
    return game


def walk(tmp_path: Path, script: str, sounds: tuple[str, ...] = ()
         ) -> tuple[list[dict[str, Any]], list[tuple[str, str, str]],
                    dict[str, Any]]:
    """The walk's items, its reports (source, statement, reason) and the
    tracks the cues and frames name."""
    game = make_game(tmp_path, script, sounds)
    parses, image_defs, characters, _sources = parse_project(game)
    result = build_timeline(parses, image_defs, characters, game,
                            audio_files=AudioFiles(game))
    reports = [(r.source, r.statement, r.reason)
               for _rel, parsed in parses for r in parsed.reports]
    return [r.item for r in result.items], reports, result.audio_tracks


def animation(items: list[dict[str, Any]]) -> dict[str, Any]:
    (found,) = [i for i in items if i["type"] == "animation"]
    return found


# --- dissolves ----------------------------------------------------------------

def test_dissolves_by_name_call_and_define_become_frame_dissolves(
        tmp_path: Path) -> None:
    items, reports, _tracks = walk(tmp_path, """
        define slow = Dissolve(0.4)
        image glow:
            "p1.png" with dissolve
            pause 1.0
            "p2.png" with Dissolve(0.25)
            pause 1.0
            "p3.png" with slow
            pause 1.0
            repeat
        label start:
            show glow
            "It glows."
        """)
    glow = animation(items)
    assert glow["frameDissolveSeconds"] == [0.5, 0.25, 0.4]
    assert glow["fps"] == 1.0 and "frameSeconds" not in glow
    assert not any("ATL" in reason for _s, _st, reason in reports)


def test_other_frame_transitions_are_cuts_reported(tmp_path: Path) -> None:
    items, reports, _tracks = walk(tmp_path, """
        image glow:
            "p1.png" with fade
            pause 1.0
            "p2.png" with None
            pause 1.0
            "p3.png" with pixellate
            pause 1.0
            repeat
        label start:
            show glow
            "It glows."
            show glow
            "Again."
        """)
    assert all("frameDissolveSeconds" not in i for i in items)
    cuts = [(s, st, r) for s, st, r in reports if "a cut" in r]
    # Once each, however often the image shows; `with None` is no loss.
    assert cuts == [
        ("game/script.rpy:3", '"p1.png" with fade',
         "ATL frame transition `with fade` not converted: a cut (a frame "
         "takes only a dissolve)"),
        ("game/script.rpy:7", '"p3.png" with pixellate',
         "ATL frame transition `with pixellate` not converted: a cut (a "
         "frame takes only a dissolve)")]


def test_a_dissolve_longer_than_its_frame_is_shortened(tmp_path: Path) -> None:
    items, reports, _tracks = walk(tmp_path, """
        image blink:
            "p1.png"
            pause 0.5
            "p2.png" with Dissolve(0.8)
            pause 0.2
            repeat
        label start:
            show blink
            "Blink."
        """)
    blink = animation(items)
    assert blink["frameSeconds"] == [0.5, 0.2]
    assert blink["frameDissolveSeconds"] == [0, 0.2]
    assert ("game/script.rpy:5", '"p2.png" with Dissolve(0.8)',
            "ATL frame dissolve 0.8 s is longer than its frame's 0.2 s: "
            "shortened to it") in reports


def test_a_held_last_frame_takes_the_time_of_its_dissolve(
        tmp_path: Path) -> None:
    items, _reports, _tracks = walk(tmp_path, """
        image door:
            "p1.png"
            pause 0.25
            "p2.png" with Dissolve(1.0)
        label start:
            show door
            "It opens."
        """)
    door = animation(items)
    assert door["holdLastFrame"] is True
    assert door["frameSeconds"] == [0.25, 1.0]
    assert door["frameDissolveSeconds"] == [0, 1.0]


# --- sounds -------------------------------------------------------------------

@pytest.mark.parametrize("body, expected", [
    ('renpy.sound.play("click.ogg")', ("click.ogg", "sound")),
    ("renpy.sound.play('click.ogg', channel='audio')", ("click.ogg", "audio")),
    ('renpy.play("click.ogg")', ("click.ogg", "audio")),
    ('renpy.play("click.ogg", channel="sound")', ("click.ogg", "sound")),
    ('renpy.music.play("click.ogg", channel="sound")', ("click.ogg", "sound")),
    ('renpy.music.play("click.ogg", channel="audio", loop=False)',
     ("click.ogg", "audio")),
    ('"""A click."""\n    renpy.sound.play("click.ogg")\n    return None',
     ("click.ogg", "sound")),
    ('renpy.sound.play("click.ogg")\n    return', ("click.ogg", "sound")),
])
def test_a_sound_function_is_read(body: str, expected: tuple[str, str]
                                  ) -> None:
    assert sound_function(f"def click(trans, st, at):\n    {body}\n") \
        == expected


@pytest.mark.parametrize("body", [
    'renpy.music.play("click.ogg")',              # the music channel
    'renpy.music.play("click.ogg", channel="music")',
    'renpy.sound.play("click.ogg", channel="voice")',
    'renpy.sound.play("click.ogg", loop=True)',
    'renpy.sound.play("click.ogg", fadein=0.5)',
    "renpy.sound.play(name)",
    'renpy.sound.play(["a.ogg", "b.ogg"])',
    'renpy.sound.play("click.ogg")\n    return 0.5',  # runs again later
    'renpy.sound.play("click.ogg")\n    renpy.sound.play("clack.ogg")',
    'store.clicks += 1',
    'renpy.sound.queue("click.ogg")',
])
def test_other_functions_are_no_sound(body: str) -> None:
    assert sound_function(f"def click(trans, st, at):\n    {body}\n") is None


def test_a_frame_function_that_plays_a_file_is_its_sound(
        tmp_path: Path) -> None:
    items, reports, tracks = walk(tmp_path, """
        init python:
            def click(trans, st, at):
                renpy.sound.play("sfx/click.ogg")
            def ring(trans, st, at):
                renpy.play("bell.ogg")
            def shake(trans, st, at):
                trans.xoffset = 4
        image tick:
            "p1.png"
            function click
            pause 0.5
            "p2.png"
            pause 0.5
            function ring
            function click
            "p3.png"
            function shake
            function nowhere
            pause 0.5
            repeat
        label start:
            show tick
            "Tick."
        """, sounds=("sfx/click.ogg", "audio/bell.ogg"))
    tick = animation(items)
    assert tick["frameSounds"] == [["click"], None, ["bell", "click"]]
    assert {tid: tracks[tid].asset for tid in tick["frameSounds"][2]} == {
        "bell": "game/audio/bell.ogg", "click": "game/sfx/click.ogg"}
    # A one-shot's track loops as every track off the music channel
    # does (`loop` applies to music and ambience only), so a cue playing
    # the same file shares it (Phase 61 item 16b).
    assert all(tracks[tid].loop for tid in ("bell", "click"))
    dropped = [(s, st, r) for s, st, r in reports if "function" in st]
    assert dropped == [
        ("game/script.rpy:18", "function shake",
         "ATL `function shake` not converted: dropped (it runs "
         "`trans.xoffset = 4`, which is no sound play)"),
        ("game/script.rpy:19", "function nowhere",
         "ATL `function nowhere` not converted: dropped (no `init python` "
         "function of that name)")]


@pytest.mark.parametrize("knock_first", [True, False])
def test_a_frame_sound_shares_its_file_s_one_shot_and_is_not_reported(
        tmp_path: Path, knock_first: bool) -> None:
    """A frame sound on a file a `play sound` also plays is the same
    track, whichever comes first; the `init python` body it came from is
    converted, so it is not reported as skipped audio, while a function
    no frame plays keeps that report (docs/plan.md Phase 61 item 16b)."""
    knock = '            play sound "door.ogg"\n            "Knock."\n'
    lantern = '            show lantern\n            "It glows."\n'
    items, reports, tracks = walk(tmp_path, """
        init python:
            def creak(trans, st, at):
                renpy.sound.play("door.ogg")
            def unused(trans, st, at):
                renpy.sound.play("bell.ogg")
        image lantern:
            "p1.png"
            pause 0.5
            "p2.png"
            function creak
            pause 0.5
            repeat
        label start:
""" + (knock + lantern if knock_first else lantern + knock),
        sounds=("audio/door.ogg", "audio/bell.ogg"))
    assert animation(items)["frameSounds"] == [None, ["door"]]
    # The knock's cue names a track on the file too: the same one.
    assert [t for t, track in tracks.items()
            if track.asset == "game/audio/door.ogg"] == ["door"]
    skipped = [(s, st) for s, st, r in reports
               if r == "audio inside a skipped `init` block: not converted"]
    assert skipped == [("game/script.rpy:6", 'renpy.sound.play("bell.ogg")')]


def test_a_sound_whose_file_is_missing_is_reported(tmp_path: Path) -> None:
    items, reports, _tracks = walk(tmp_path, """
        init python:
            def click(trans, st, at):
                renpy.sound.play("gone.ogg")
        image tick:
            "p1.png"
            function click
            pause 0.5
            "p2.png"
            pause 0.5
            repeat
        label start:
            show tick
            "Tick."
        """)
    assert "frameSounds" not in animation(items)
    assert ("game/script.rpy:7", "function click",
            "ATL `function click`: audio file 'gone.ogg' missing: cue "
            "dropped") in reports


def test_a_still_frame_list_reports_its_sounds(tmp_path: Path) -> None:
    items, reports, _tracks = walk(tmp_path, """
        init python:
            def click(trans, st, at):
                renpy.sound.play("click.ogg")
        image same:
            "p1.png"
            function click
            pause 0.5
            "p1.png"
            pause 0.5
            repeat
        label start:
            show same
            "Same."
        """, sounds=("click.ogg",))
    assert [i["type"] for i in items] == ["image"]
    assert ("game/script.rpy:7", "function click",
            "ATL `function click` not converted: dropped (the frame list "
            "shows as a still)") in reports


# --- the CLI ------------------------------------------------------------------

def ogg(path: Path, hz: int, seconds: float = 0.3) -> None:
    proc = subprocess.run(
        [*media_tools.ffmpeg_cmd(), "-y", "-f", "lavfi", "-i",
         f"sine=frequency={hz}:sample_rate=22050:duration={seconds}",
         "-c:a", "libvorbis", str(path)],
        capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr


def test_cli_ships_frame_sounds_and_dissolves_and_validates(
        tmp_path: Path) -> None:
    game = make_game(tmp_path, """
        init python:
            def click(trans, st, at):
                renpy.sound.play("click.ogg")
        image tick:
            "p1.png"
            function click
            pause 0.5
            "p2.png" with Dissolve(0.25)
            pause 0.5
            repeat
        label start:
            scene p3
            "Before."
            show tick
            "Tick."
            "Tock."
        """)
    ogg(game / "click.ogg", 880)
    out = tmp_path / "out"
    with redirect_stdout(StringIO()):
        assert cli_main([str(game.parent), str(out)]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    (tick,) = [i for i in manifest["items"] if i["type"] == "animation"]
    assert tick["frameDissolveSeconds"] == [0, 0.25]
    assert tick["frameSounds"] == [["click"], None]
    track = manifest["audio"]["tracks"]["click"]
    assert track["file"].startswith("media/") and "loop" not in track
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    assert ledger["audioTracks"]["click"]["asset"] == "game/click.ogg"
    proc = subprocess.run(
        [sys.executable, "-m", "kinetic_extract.kinetic_cli", "validate",
         str(out), "--strict"],
        capture_output=True, text=True, cwd=REPO_ROOT, check=False)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_cli_prefixes_frame_sound_ids_per_episode(tmp_path: Path) -> None:
    script = """
        init python:
            def click(trans, st, at):
                renpy.sound.play("click.ogg")
        image tick:
            "p1.png"
            function click
            pause 0.5
            "p2.png"
            pause 0.5
            repeat
        label start:
            show tick
            "Tick."
        """
    one = make_game(tmp_path / "one", script)
    two = make_game(tmp_path / "two", script)
    ogg(one / "click.ogg", 660)
    ogg(two / "click.ogg", 990)
    out = tmp_path / "out"
    with redirect_stdout(StringIO()):
        assert cli_main([str(one.parent), str(two.parent), str(out)]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    sounds = [i["frameSounds"] for i in manifest["items"]
              if i["type"] == "animation"]
    assert sounds == [[["ep1-click"], None], [["ep2-click"], None]]
    assert sorted(manifest["audio"]["tracks"]) == ["ep1-click", "ep2-click"]


# --- functions given arguments, and animated layers (Phase 65 item 9) ---------

SFX = '''
init python:
    def sfx(trans, st, at, action, channel, file=None, fadein=0.0,
            volume=1.0):
        """Plays or stops a channel from ATL."""
        if action == "stop":
            renpy.music.stop(channel=channel)
        elif action == "play":
            renpy.music.play(filenames=file, channel=channel,
                             fadein=fadein, relative_volume=volume)
        return None
    atl_sfx = renpy.curry(sfx)
    def knock(trans, st, at):
        renpy.sound.play("knock.ogg")
    def nudge(trans, st, at):
        trans.xoffset = 2
'''
SFX_DEFS = {
    "sfx": textwrap.dedent('''\
        def sfx(trans, st, at, action, channel, file=None, fadein=0.0,
                volume=1.0):
            """Plays or stops a channel from ATL."""
            if action == "stop":
                renpy.music.stop(channel=channel)
            elif action == "play":
                renpy.music.play(filenames=file, channel=channel,
                                 fadein=fadein, relative_volume=volume)
            return None
        '''),
    "knock": 'def knock(trans, st, at):\n    renpy.sound.play("knock.ogg")\n',
    "beep": ('def beep(file, trans, st, at):\n'
             '    renpy.play(file)\n'),
    "again": ('def again(trans, st, at):\n'
              '    renpy.sound.play("knock.ogg")\n    return 0\n'),
}
SFX_NAMES = {"atl_sfx": ["renpy.curry(sfx)"],
             "knock_soft": ['renpy.partial(sfx, action="play", '
                            'channel="sound", file="soft.ogg")'],
             "twice": ["renpy.curry(sfx)", "renpy.curry(knock)"]}


@pytest.mark.parametrize("expression, expected", [
    ("knock", ("knock.ogg", "sound", "knock")),
    ("store.knock", ("knock.ogg", "sound", "knock")),
    ('atl_sfx(action="play", channel="sound", file="a.ogg")',
     ("a.ogg", "sound", "sfx")),
    ('renpy.curry(sfx)(action="play", channel="audio", file="b.ogg", '
     'fadein=0, volume=1.0)', ("b.ogg", "audio", "sfx")),
    ('renpy.partial(sfx, action="play", channel="sound", file="c.ogg")',
     ("c.ogg", "sound", "sfx")),
    ('functools.partial(beep, "d.ogg")', ("d.ogg", "audio", "beep")),
    ("knock_soft", ("soft.ogg", "sound", "sfx")),
])
def test_a_function_given_constant_arguments_is_read(
        expression: str, expected: tuple[str, str, str]) -> None:
    got = frame_sound(expression, SFX_DEFS, SFX_NAMES)
    assert (got.file, got.channel, got.function) == expected


@pytest.mark.parametrize("expression, why", [
    ("again", "it returns 0, so Ren'Py calls it again every frame and the "
              "frame list waits on it"),
    ('atl_sfx(action="stop", channel="sound")',
     "it runs `renpy.music.stop(channel=channel)`, which is no sound play"),
    ('atl_sfx(action="play", channel="music", file="m.ogg")',
     "it plays on the 'music' channel, not the sound or audio channel"),
    ('atl_sfx(action="play", channel="sound", file="a.ogg", fadein=2)',
     "it plays with `fadein=2`, which a frame sound does not"),
    ('atl_sfx(action="play", channel="sound", file=choice)',
     "its argument `choice` is not a constant"),
    ("atl_sfx", "`renpy.curry(sfx)` is not given its arguments, so ATL's "
                "call only binds them"),
    ('knock("x")', "it calls `knock` as the image is made and runs what "
                   "that returns, which the converter does not follow"),
    ('Function(renpy.play, "a.ogg")',
     "Ren'Py's `Function` action takes no arguments, so ATL cannot call "
     "it"),
    ("twice", "`twice` is set more than once"),
    ("nowhere", "no `init python` function of that name"),
    ('renpy.partial(sfx, action="play")',
     "its parameter `channel` is not given"),
])
def test_other_function_forms_say_why_they_play_no_sound(
        expression: str, why: str) -> None:
    with pytest.raises(NoFrameSound) as caught:
        frame_sound(expression, SFX_DEFS, SFX_NAMES)
    assert str(caught.value) == why


def convert(tmp_path: Path, script: str,
            sounds: tuple[str, ...] = ()) -> tuple[dict[str, Any],
                                                   dict[str, Any], Path]:
    """Extract a game of ``script`` with a 64x36 `bg` picture and a short
    tone at each of ``sounds``; the manifest, the ledger and the
    folder, which validates with --strict."""
    game = make_game(tmp_path, script)
    Image.new("RGB", (64, 36), (20, 20, 20)).save(game / "images" / "bg.png")
    for k, rel in enumerate(sounds):
        (game / rel).parent.mkdir(parents=True, exist_ok=True)
        ogg(game / rel, 440 + 110 * k)
    out = tmp_path / "out"
    with redirect_stdout(StringIO()):
        assert cli_main([str(game.parent), str(out)]) == 0
    proc = subprocess.run(
        [sys.executable, "-m", "kinetic_extract.kinetic_cli", "validate",
         str(out), "--strict"],
        capture_output=True, text=True, cwd=REPO_ROOT, check=False)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")
    return (json.loads((out / "manifest.json").read_text("utf-8")),
            json.loads((out / "build-ledger.json").read_text("utf-8")), out)


def shipped(manifest: dict[str, Any], out: Path, track: str) -> str:
    """The game file ``track`` plays, checked shipped under media/."""
    file = manifest["audio"]["tracks"][track]["file"]
    assert file.startswith("media/") and (out / file).is_file()
    return file


def test_cli_a_curried_sound_function_is_a_scene_animation_s_frame_sound(
        tmp_path: Path) -> None:
    manifest, ledger, out = convert(tmp_path, SFX + '''
image door:
    "p1.png"
    pause 0.5
    function atl_sfx(action="play", channel="sound", file="sfx/creak.ogg")
    "p2.png"
    pause 0.5
    "p3.png"
    function knock
    pause 0.5
    repeat
label start:
    scene door
    "The door creaks."
''', sounds=("sfx/creak.ogg", "knock.ogg"))
    (door,) = [i for i in manifest["items"] if i["type"] == "animation"]
    assert door["frameSounds"] == [None, ["creak"], ["knock"]]
    assert ledger["audioTracks"]["creak"]["asset"] == "game/sfx/creak.ogg"
    assert shipped(manifest, out, "creak") != shipped(manifest, out, "knock")
    reasons = [r["reason"] for r in ledger["report"]]
    assert not any("function" in r for r in reasons)


def test_cli_a_sound_function_plays_on_an_animated_layer(
        tmp_path: Path) -> None:
    manifest, ledger, out = convert(tmp_path, SFX + '''
image lamp flicker:
    "p1.png"
    function atl_sfx(action="play", channel="sound", file="buzz.ogg")
    pause 0.25
    "p2.png"
    pause 0.25
    repeat
label start:
    scene bg
    "A dark room."
    show lamp flicker at topleft
    "The lamp buzzes."
    "Still buzzing."
''', sounds=("buzz.ogg",))
    shown = {i.get("text"): i for i in manifest["items"]}
    (layer,) = shown["The lamp buzzes."]["layers"]
    assert len(layer["frames"]) == 2
    assert layer["frameSounds"] == [["buzz"], None]
    # The line after it reads on over the same stack.
    assert shown["Still buzzing."]["type"] == "text"
    shipped(manifest, out, "buzz")
    assert ledger["audioTracks"]["buzz"]["asset"] == "game/buzz.ogg"
    notes = " ".join(n for entry in ledger["items"].values()
                     for n in entry.get("notes", []))
    assert "not played on a layer" not in notes


def test_cli_a_function_doing_something_else_is_reported(
        tmp_path: Path) -> None:
    manifest, ledger, _out = convert(tmp_path, SFX + '''
image lamp flicker:
    "p1.png"
    function nudge
    pause 0.25
    "p2.png"
    function atl_sfx(action="stop", channel="sound")
    pause 0.25
    repeat
label start:
    scene bg
    show lamp flicker at topleft
    "The lamp flickers."
''')
    (layer,) = [i for i in manifest["items"]
                if i.get("text") == "The lamp flickers."][0]["layers"]
    assert "frameSounds" not in layer
    dropped = sorted((r["source"], r["reason"]) for r in ledger["report"]
                     if "function" in r["reason"])
    assert dropped == [
        ("game/script.rpy:20", "ATL `function nudge` not converted: "
         "dropped (it runs `trans.xoffset = 2`, which is no sound play)"),
        ("game/script.rpy:23", "ATL `function atl_sfx(action=\"stop\", "
         "channel=\"sound\")` not converted: dropped (it runs "
         "`renpy.music.stop(channel=channel)`, which is no sound play)")]


def test_cli_prefixes_an_animated_layer_s_frame_sound_ids_per_episode(
        tmp_path: Path) -> None:
    script = '''
        init python:
            def buzz(trans, st, at):
                renpy.sound.play("buzz.ogg")
        image lamp:
            "p1.png"
            function buzz
            pause 0.25
            "p2.png"
            pause 0.25
            repeat
        label start:
            scene bg
            show lamp at topleft
            "Buzz."
        '''
    games = [make_game(tmp_path / name, script) for name in ("one", "two")]
    for k, game in enumerate(games):
        Image.new("RGB", (64, 36), (20, 20, 20)).save(
            game / "images" / "bg.png")
        ogg(game / "buzz.ogg", 550 + 220 * k)
    out = tmp_path / "out"
    with redirect_stdout(StringIO()):
        assert cli_main([*(str(g.parent) for g in games), str(out)]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    sounds = [layer["frameSounds"] for i in manifest["items"]
              for layer in i.get("layers", [])]
    assert sounds == [[["ep1-buzz"], None], [["ep2-buzz"], None]]
