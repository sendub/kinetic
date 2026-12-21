"""Creator-defined statements read from their definitions (docs/plan.md
Phase 68 item 15d; kinetic_extract.statement_reading, docs/extracting.md,
"Creator-defined statements read from their definitions").

The fixture project's statements (fixtures/text_dictionary) convert to
its pictures, transitions, music, waits and a fade to black, one that
loops stays reported, and the ledger's `statementReadings` counts them.
A synthetic game whose statements are written in another style: a
picture through `Image` with a transition given as an expression, a
sound on the sound channel and the word that stops it, a video through
`Movie`, a hold of the statement's own seconds, one that only sets a
variable, one that shows another picture than it names, one whose
definition is not in the scripts, and the statement hook asked first.
"""

from __future__ import annotations

import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from PIL import Image

from kinetic_extract import media_tools, statement_reading
from kinetic_extract.cli import main as cli_main
from kinetic_extract.parser import CREATOR_STATEMENT
from kinetic_extract.statement_hooks import Pause, Show, Sound, Video
from test_frame_dissolves_sounds import ogg
from test_text_dictionary import FIXTURE, run

SCRIPT = '''\
init python:
    def pic_find(n):
        return "images/pics/pic_" + str(n) + ".jpg"

    def pic_parse(l):
        return (l.simple_expression(), l.rest())

    def pic_exec(o):
        n, t = o
        renpy.scene()
        renpy.show("slide", what=Image(pic_find(n)))
        if t:
            renpy.with_statement(renpy.eval(t))

    renpy.register_statement("pic", parse=pic_parse, execute=pic_exec)

    def fx_parse(l):
        return l.simple_expression()

    def fx_exec(name):
        if name == "off":
            renpy.sound.stop()
            return
        renpy.sound.play("sfx/" + name + ".ogg")

    renpy.register_statement("fx", parse=fx_parse, execute=fx_exec)

    def clip_parse(l):
        return l.string()

    def clip_exec(path):
        renpy.show_screen("clip_screen", Movie(play=path, loop=False))

    renpy.register_statement("clip", parse=clip_parse, execute=clip_exec)

    def hold_parse(l):
        return l.float()

    def hold_exec(seconds):
        renpy.pause(seconds)

    renpy.register_statement("hold", parse=hold_parse, execute=hold_exec)

    def note_parse(l):
        return l.rest()

    def note_exec(o):
        store.noted = o

    renpy.register_statement("note", parse=note_parse, execute=note_exec)

    def glow_parse(l):
        return l.simple_expression()

    def glow_exec(n):
        renpy.show_screen("glow", Image("images/pics/pic_" + str(n)
                                        + "_glow.jpg"))

    renpy.register_statement("glow", parse=glow_parse, execute=glow_exec)
    renpy.register_statement("gone", parse=glow_parse, execute=gone_exec)

    def text_parse(l):
        return l.string()

    def text_exec(body):
        Phone.get().post(body)
        renpy.pause(1.0)

    renpy.register_statement("text", parse=text_parse, execute=text_exec)

label start:
    pic 1 Dissolve(0.4)
    fx bell
    "The bell rings over the square."
    note first visit
    clip "video/square.webm"
    hold 0.5
    pic 2
    fx off
    "The square is quiet again."
    glow 2
    gone 2
    pic 9
    text "See you at the fountain."
    "Nobody is left."
    return
'''


def game(tmp_path: Path) -> Path:
    """The synthetic game: two pictures, a bell and a one-second video."""
    root = tmp_path / "square"
    pics = root / "game" / "images" / "pics"
    pics.mkdir(parents=True)
    for n, colour in ((1, (40, 60, 90)), (2, (90, 70, 40))):
        Image.new("RGB", (64, 36), colour).save(pics / f"pic_{n}.jpg")
    (root / "game" / "sfx").mkdir()
    ogg(root / "game" / "sfx" / "bell.ogg", 660, 0.4)
    (root / "game" / "video").mkdir()
    subprocess.run(
        [*media_tools.ffmpeg_cmd(), "-y", "-loglevel", "error", "-f",
         "lavfi", "-i", "testsrc=size=64x36:rate=10:duration=1", "-c:v",
         "libvpx-vp9", "-b:v", "50k",
         str(root / "game" / "video" / "square.webm")], check=True)
    (root / "game" / "script.rpy").write_text(SCRIPT, encoding="utf-8")
    return root


def test_the_fixtures_statements(tmp_path: Path) -> None:
    manifest, ledger, summary = run(tmp_path, str(FIXTURE))
    items = manifest["items"]
    sources = {path: entry["source"]["path"]
               for path, entry in ledger["media"].items()
               if isinstance(entry.get("source"), dict)}
    pictures = [sources.get(i["file"]) for i in items if i.get("file")]
    assert pictures == [
        "game/images/slides/slide_1.png", "game/images/slides/slide_2.png",
        "game/images/slides/black.png", "game/images/slides/slide_3.png"]
    assert [i.get("transition", {}).get("kind") for i in items
            if i.get("file")] == ["fade", "dissolve", "dissolve",
                                  "dissolve"]
    # The music starts with the first picture and stops at the black one.
    assert items[0]["audio"]["music"] == "harbour"
    black = next(i for i in items if sources.get(i.get("file"))
                 == "game/images/slides/black.png")
    assert black["audio"]["music"] is None
    assert black["moveOn"] == 1.5
    record = ledger["statementReadings"]
    assert {name: (e["kind"], e["converted"], e["reported"])
            for name, e in record.items()} == {
        "darken": ("sequence", 1, {}),
        "mood": ("unread", 0, {"its execute function does something "
                              "the converter does not read": 1}),
        "slide": ("picture", 2, {}),
        "slided": ("picture", 1, {}),
        "tune": ("sound", 1, {}),
        "wait": ("sequence", 1, {})}
    assert ("creator-defined statements read from their definitions: 6 "
            "converted (4 pictures, 2 sounds, 2 waits, 0 videos), 1 left "
            "reported") in summary


def test_statements_in_another_style(tmp_path: Path) -> None:
    root = game(tmp_path)
    manifest, ledger, _summary = run(tmp_path, str(root),
                                     "--no-translations")
    items = manifest["items"]
    sources = {path: entry["source"]["path"]
               for path, entry in ledger["media"].items()
               if isinstance(entry.get("source"), dict)}
    first = items[0]
    assert sources[first["file"]] == "game/images/pics/pic_1.jpg"
    assert first["transition"] == {"kind": "dissolve", "seconds": 0.4}
    assert first["audio"]["sfx"] == [{"track": "bell", "channel": "sound"}]
    video = next(i for i in items if i["type"] == "video")
    assert sources[video["file"]] == "game/video/square.webm"
    # Held by `hold 0.5`, a pause of its own seconds.
    assert video["moveOn"] == 0.5
    reports = {r["source"].rsplit(":", 1)[1]: r["reason"]
               for r in ledger["report"]}
    assert reports["81"] == (
        "creator-defined statement: it builds a picture's name from its "
        "argument: not converted")
    assert reports["82"] == CREATOR_STATEMENT
    assert reports["83"] == ("creator-defined statement: no picture file "
                              "for '9': not converted")
    # A message the game's own object shows, then a wait: not a plain
    # wait, so it stays reported.
    assert reports["84"] == (
        "creator-defined statement: its execute function does something "
        "the converter does not read: not converted")
    record = ledger["statementReadings"]
    assert {name: (e["kind"], e["converted"]) for name, e in
            record.items()} == {
        "clip": ("video", 1), "fx": ("sound", 2), "glow": ("unread", 0),
        "hold": ("sequence", 1), "note": ("nothing", 1),
        "pic": ("picture", 2), "text": ("unread", 0)}
    assert record["pic"]["reported"] == {"no picture file for X": 1}


def test_readings_one_by_one(tmp_path: Path) -> None:
    root = game(tmp_path)
    files = statement_reading.scan_files(root / "game", [])
    readings = statement_reading.find([("game/script.rpy", SCRIPT)],
                                      lambda: files)
    assert readings is not None
    assert readings.read("pic", "2 fade") == [
        Show('scene expression "images/pics/pic_2.jpg" with fade', True)]
    assert readings.read("fx", "bell") == [
        Sound('play sound "sfx/bell.ogg"')]
    assert readings.read("fx", "off") == [Sound("stop sound")]
    assert readings.read("clip", '"video/square.webm"') == [
        Video("video/square.webm")]
    assert readings.read("hold", "2.5") == [Pause(2.5)]
    assert readings.read("note", "anything") == []
    assert readings.read("gone", "1") is None
    assert readings.read("fx", "horn") == "creator-defined statement: " \
        "no sound file for 'horn': not converted"
    # A project that registers nothing has nothing to read.
    assert statement_reading.find([("game/a.rpy", 'label start:\n'
                                    '    "Hi."\n')], lambda: files) is None


HOOK = '''\
def hook(statement):
    if statement["name"] == "hold":
        return [{"kind": "pause", "seconds": 3}]
    return None
'''


def test_the_hook_is_asked_first(tmp_path: Path) -> None:
    root = game(tmp_path)
    hook = tmp_path / "square_hook.py"
    hook.write_text(HOOK, encoding="utf-8")
    out, err = StringIO(), StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        assert cli_main([str(root), str(tmp_path / "out"),
                         "--no-translations", "--statement-hook",
                         f"{hook}:hook"]) == 0, err.getvalue()
    ledger = json.loads((tmp_path / "out" / "build-ledger.json").read_text(
        "utf-8"))
    # The hook converted `hold`; it declined the rest, read from their
    # definitions.
    assert ledger["statementHook"]["converted"] == 1
    assert "hold" not in ledger["statementReadings"]
    assert ledger["statementReadings"]["pic"]["converted"] == 2
    manifest = json.loads((tmp_path / "out" / "manifest.json").read_text(
        "utf-8"))
    video = next(i for i in manifest["items"] if i["type"] == "video")
    assert video["moveOn"] == 3
