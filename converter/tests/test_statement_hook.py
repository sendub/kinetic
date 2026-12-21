"""Creator-defined statements through a hook: `kinetic extract
--statement-hook MODULE:FUNC` (docs/plan.md Phase 64 item 12;
docs/extracting.md, "Creator-defined statements: the statement hook").

The game and the hook are synthetic, written in each test's folder: a
phone chat registered as `chat` (`chat anna "..."`), the hook turning
each into a line in its own `phone` box, an `in` bubble for the other
person and an `out` one for the reader, the phone itself a picture shown
as a sprite.

- Lines in a box on both sides, with names; a `show` and a `sound`; a
  `clear` starting the box's next run.
- `BOXES` with bubble files, shipped as media under content paths and
  recorded in the ledger's media section; a box named `nvl` replacing
  the converter's own.
- A `tl/` copy of a statement registered `translatable=True`, in the
  dialogue block Ren'Py makes with the say statement after it,
  translated through the hook.
- Identifiers by Ren'Py's rule, pinned to digests worked out by hand:
  a statement registered `translatable=True` joins the say statement
  after it, hashed by its line as written; `post_execute` ends its
  group, `init=True` makes it a group of its own, a `block="script"`
  statement's say statements get identifiers first; a game's own say
  statement (registered with the empty name) groups its lines, each
  hashed as written, and a `tl/` block translates them line for line.
- A statement the hook declines left reported as without a hook; a hook
  that raises, or returns a bad shape, reported with the statement and
  the run goes on.
- The summary and the ledger's `statementHook` count what it did; the
  ledger records the hook and its file's sha256.
- `--previous` keeps the lines' ids.
- Every converted folder validates `--strict`.
"""

from __future__ import annotations

import hashlib
import json
import textwrap
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

import pytest
from PIL import Image

from kinetic_extract import statement_hooks
from kinetic_extract import translations as tl
from kinetic_extract.cli import main as cli_main
from kinetic_extract.parser import CREATOR_STATEMENT, parse_file
from kinetic_extract.statement_hooks import (Clear, Hide, Line, Pause,
                                             Show, Sound,
                                             StatementHook, Video,
                                             StatementHookError, call,
                                             check_boxes,
                                             load_statement_hook,
                                             split_statement)

from test_frame_dissolves_sounds import ogg
from test_jump_menus import run_kinetic
from test_renpy_translations import ident

STAGE = (320, 180)
BORDER = {"left": 8, "top": 8, "right": 8, "bottom": 8}

SCRIPT = '''\
define a = Character("Anna")
define m = Character("Me")
init python:
    renpy.register_statement("chat", parse=parse_chat, execute=run_chat,
                             translatable=True)
    renpy.register_statement("chat clear", parse=parse_clear,
                             execute=run_clear)
    renpy.register_statement("phone_away", parse=p, execute=e)
label start:
    scene bg
    "The phone buzzes."
    chat anna "See you at eight"
    chat me "On my way"
    chat clear
    chat anna "Running late?"
    chat stranger "Who is this?"
    chat broken "x"
    phone_away
    "She puts the phone away."
    return
'''

HOOK = '''\
"""A synthetic phone chat hook (tests only)."""
import shlex

BOXES = {
    "phone": {
        "x": 200, "y": 20, "width": 100, "height": 140, "size": 9,
        "color": "#111111", "nameColor": "#555555", "history": True,
        "bubbles": {
            "in": {"file": "gui/chat/in.png",
                   "border": {"left": 8, "top": 8, "right": 8,
                              "bottom": 8}},
            "out": {"file": "gui/chat/out.png",
                    "border": {"left": 8, "top": 8, "right": 8,
                               "bottom": 8},
                    "color": "#ffffff"},
        },
    },
}
WHO = {"anna": ("a", "in"), "me": ("m", "out")}


def chat(statement):
    if statement["name"] == "chat clear":
        return [{"kind": "clear", "box": "phone"}]
    if statement["name"] == "phone_away":
        return [{"kind": "hide", "image": "phone", "with": "dissolve"}]
    who, text = shlex.split(statement["text"])
    if who == "broken":
        raise ValueError("cannot read this chat\\nsecond line")
    if who not in WHO:
        return None
    var, side = WHO[who]
    events = [{"kind": "line", "speaker": var, "text": text,
               "box": "phone", "side": side}]
    if statement["language"] is None and text == "See you at eight":
        # The first message: the phone comes up with a ping.
        events[:0] = [{"kind": "show", "image": "phone", "at": "right"},
                      {"kind": "sound", "file": "audio/ping.ogg"}]
    return events
'''


def project(tmp_path: Path, script: str = SCRIPT,
            tl: dict[str, str] | None = None) -> Path:
    """A synthetic game: a background, a phone sprite, two bubbles and a
    ping sound, `script` and each tl/ file."""
    game = tmp_path / "proj" / "game"
    for folder in ("images", "gui/chat", "audio"):
        (game / folder).mkdir(parents=True, exist_ok=True)
    Image.new("RGB", STAGE, (40, 60, 80)).save(game / "images" / "bg.png")
    phone = Image.new("RGBA", (90, 160), (0, 0, 0, 0))
    phone.paste((20, 20, 24, 255), (5, 5, 85, 155))
    phone.save(game / "images" / "phone.png")
    Image.new("RGBA", (24, 24), (230, 230, 230, 255)).save(
        game / "gui" / "chat" / "in.png")
    Image.new("RGBA", (24, 24), (30, 120, 250, 255)).save(
        game / "gui" / "chat" / "out.png")
    ogg(game / "audio" / "ping.ogg", 880, 0.3)
    (game / "script.rpy").write_text(script, encoding="utf-8")
    for name, text in (tl or {}).items():
        (game / "tl" / name).mkdir(parents=True)
        (game / "tl" / name / "script.rpy").write_text(text,
                                                       encoding="utf-8")
    return game.parent


def write_hook(tmp_path: Path, source: str = HOOK,
               name: str = "chat_hook.py") -> Path:
    path = tmp_path / name
    path.write_text(source, encoding="utf-8")
    return path


def convert(tmp_path: Path, proj: Path, hook: Path | None,
            *args: str, out_name: str = "out"
            ) -> tuple[Path, dict, dict, str]:
    """Extract ``proj`` with the hook (``FUNC`` `chat`) and validate the
    folder `--strict`, silently: (folder, manifest, ledger, summary)."""
    out = tmp_path / out_name
    argv = [str(proj), str(out), *args]
    if hook is not None:
        argv += ["--statement-hook", f"{hook}:chat"]
    buf = StringIO()
    with redirect_stdout(buf):
        assert cli_main(argv) == 0
    proc = run_kinetic("validate", str(out), "--strict")
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", ""), \
        proc.stdout + proc.stderr
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    return out, manifest, ledger, buf.getvalue()


def lines(manifest: dict) -> list[tuple]:
    """(speaker, text, box, side, boxClear) of each item with a line."""
    return [(i.get("speaker"), i["text"], i.get("box"), i.get("side"),
             i.get("boxClear")) for i in manifest["items"] if i.get("text")]


def hook_of(func, boxes: dict | None = None) -> StatementHook:
    return StatementHook("test:chat", func, "0" * 64, None, boxes or {})


# --------------------------------------------------------------------------
# The hook's contract
# --------------------------------------------------------------------------

def test_split_statement_takes_the_longest_name() -> None:
    names = {"chat", "chat clear"}
    assert split_statement('chat anna "Hi: there"', names) == (
        "chat", 'anna "Hi: there"')
    assert split_statement("chat clear", names) == ("chat clear", "")
    assert split_statement("chat:", names) == ("chat", ":")


def test_the_hook_gets_the_statement_and_its_events_are_read() -> None:
    seen = []

    def func(statement):
        seen.append(statement)
        return [{"kind": "line", "text": "Hi", "speaker": "a",
                 "box": "nvl", "side": "out", "boxClear": True},
                {"kind": "line", "text": "Yo", "name": "Ann Lee"},
                {"kind": "show", "image": "phone happy", "at": "right",
                 "with": "dissolve"},
                {"kind": "show", "file": "images/x.png", "scene": True},
                {"kind": "sound", "file": "audio/a.ogg", "channel": "ui"},
                {"kind": "clear", "box": "text"},
                {"kind": "hide", "image": "phone", "with": "dissolve"},
                {"kind": "hide", "image": "phone"},
                {"kind": "stop", "channel": "music"},
                {"kind": "pause"},
                {"kind": "pause", "seconds": 1.5},
                {"kind": "video", "file": "video/v.webm"}]

    got = call(hook_of(func), "chat", "anna:", ["a 1", "  b"],
               "game/s.rpy", 3, "de")
    assert seen == [{"name": "chat", "text": "anna:", "block": ["a 1",
                                                                "  b"],
                     "file": "game/s.rpy", "line": 3, "language": "de"}]
    assert got == [
        Line("Hi", "a", False, "nvl", "out", True),
        Line("Yo", "Ann Lee", True),
        Show("show phone happy at right with dissolve"),
        Show('scene expression "images/x.png"', scene=True),
        Sound('play ui "audio/a.ogg"'),
        Clear("text"),
        Hide("phone", "dissolve"),
        Hide("phone"),
        Sound("stop music"),
        Pause(),
        Pause(1.5),
        Video("video/v.webm")]
    assert call(hook_of(lambda s: None), "chat", "", [], "f", 1) is None
    assert call(hook_of(lambda s: []), "chat", "", [], "f", 1) == []


@pytest.mark.parametrize("returned, why", [
    ("text", "returned str, not a list of events or None"),
    ([1], "returned event 1 is int, not a dict"),
    ([{"kind": "say"}],
     "kind 'say' is not line, show, hide, sound, stop, video, pause or clear"),
    ([{"kind": "hide"}], "event 1: image must be a non-empty one-line"),
    ([{"kind": "line", "text": "x", "colour": 1}],
     "event 1: unknown key 'colour' for a line"),
    ([{"kind": "line", "text": " "}], "text must be a non-empty text"),
    ([{"kind": "line", "text": "x", "speaker": "a", "name": "A"}],
     "give speaker or name, not both"),
    ([{"kind": "line", "text": "x", "speaker": "Ann Lee"}],
     "is not a Character variable's name"),
    ([{"kind": "line", "text": "x", "box": "tablet"}],
     "no box 'tablet' (BOXES has phone; nvl and text are the converter's"
     " own)"),
    ([{"kind": "line", "text": "x", "box": "phone", "side": "left"}],
     "side must be 'in' or 'out'"),
    ([{"kind": "line", "text": "x", "side": "out"}],
     "side and boxClear need a box"),
    ([{"kind": "show"}], "give image or file, one of them"),
    ([{"kind": "show", "image": "a", "file": "b.png"}],
     "give image or file, one of them"),
    ([{"kind": "show", "file": 'a"b.png'}], "without a double quote"),
    ([{"kind": "sound", "file": "a.ogg", "channel": "1x"}],
     "is not a channel name"),
    ([{"kind": "clear"}], "a clear needs a box"),
    ([{"kind": "pause", "seconds": 0}], "seconds must be a number above 0"),
    ([{"kind": "pause", "seconds": True}],
     "seconds must be a number above 0"),
    ([{"kind": "stop", "channel": "1x"}], "is not a channel name"),
    ([{"kind": "video"}], "event 1: file must be a non-empty one-line"),
])
def test_a_bad_return_says_what_is_wrong(returned, why: str) -> None:
    got = call(hook_of(lambda s: returned, {"phone": {}}), "chat", "", [],
               "f", 1)
    assert isinstance(got, str) and why in got, got


def test_a_raising_hook_is_one_line() -> None:
    def func(statement):
        raise ValueError("first\nsecond")

    assert call(hook_of(func), "chat", "", [], "f", 1) == \
        "raised ValueError: first"


def test_boxes_are_checked_against_the_format() -> None:
    good = {"phone": {"x": 1, "y": 2, "width": 3, "height": 4,
                      "bubbles": {"in": {"file": "gui/in.png",
                                         "border": BORDER}}}}
    assert check_boxes(good) is good
    for boxes, why in [
            ([], "BOXES is list, not a dict of boxes"),
            ({"a b": {}}, "a box name is letters"),
            ({"p": 3}, "BOXES['p'] is int, not a dict"),
            ({"p": {"x": 1, "y": 2, "width": 3}},
             "BOXES['p']: 'height' is a required property"),
            ({"p": {"x": 1, "y": 2, "width": 3, "height": 4,
                    "shade": 2}}, "BOXES['p'].shade: 2 is greater"),
            ({"p": {"x": 1, "y": 2, "width": 3, "height": 4,
                    "bubbles": {"in": {"file": "/abs/in.png",
                                       "border": BORDER}}}},
             "BOXES['p'].bubbles.in.file: '/abs/in.png' is not a path "
             "under the game's game/ folder"),
            ({"p": {"x": 1, "y": 2, "width": 3, "height": 4,
                    "bubbles": {"in": {"file": "../in.png",
                                       "border": BORDER}}}},
             "is not a path under")]:
        with pytest.raises(StatementHookError, match=None) as raised:
            check_boxes(boxes)
        assert why in str(raised.value), str(raised.value)


def test_loading_records_the_file_hash(tmp_path: Path) -> None:
    path = write_hook(tmp_path)
    hook = load_statement_hook(f"{path}:chat")
    assert hook.record() == {
        "hook": f"{path}:chat",
        "hookSha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    assert set(hook.boxes) == {"phone"}
    assert hook.box_names() == {"phone", "nvl", "text"}


@pytest.mark.parametrize("source, spec, why", [
    (HOOK, "{path}:nothing", "has no function 'nothing'"),
    (HOOK, "{path}", "is not MODULE:FUNC"),
    ("BOXES = 3\ndef chat(s):\n    return None\n", "{path}:chat",
     "BOXES is int, not a dict of boxes"),
    ("raise ImportError('no')\n", "{path}:chat", "cannot import"),
])
def test_a_hook_that_cannot_load_is_a_usage_error(
        tmp_path: Path, source: str, spec: str, why: str) -> None:
    path = write_hook(tmp_path, source)
    err = StringIO()
    with redirect_stderr(err), pytest.raises(SystemExit) as raised:
        cli_main([str(tmp_path), str(tmp_path / "out"), "--statement-hook",
                  spec.format(path=path)])
    assert raised.value.code == 2
    assert why in err.getvalue(), err.getvalue()


# --------------------------------------------------------------------------
# The parser
# --------------------------------------------------------------------------

def test_the_parser_turns_statements_into_events(tmp_path: Path) -> None:
    hook = load_statement_hook(f"{write_hook(tmp_path)}:chat")
    parsed = parse_file(SCRIPT, "game/script.rpy", statement_hook=hook)
    made = [(e.kind, e.source.rsplit(":", 1)[1], e.text, e.speaker,
             e.box, e.side, e.box_clear, e.paragraph, e.name)
            for e in parsed.events if e.kind not in ("label",)]
    assert [m for m in made if m[1] in ("12", "13", "14", "15", "18")] == [
        ("visual", "12", "", None, None, None, False, 0, "phone"),
        ("audio", "12", "", None, None, None, False, 0, None),
        ("dialogue", "12", "See you at eight", "a", "phone", None, False,
         0, None),
        ("dialogue", "13", "On my way", "m", "phone", "out", False, 0,
         None),
        ("nvl-clear", "14", 'chat clear', None, None, None, False, 0,
         "phone"),
        ("dialogue", "15", "Running late?", "a", "phone", None, False, 0,
         None),
        ("interact", "18", "", None, None, None, False, 0, None),
        ("hide", "18", "phone_away", None, None, None, False, 0, "phone"),
        ("with", "18", "", None, None, None, False, 0, "dissolve")]
    assert [(r.source, r.reason) for r in parsed.reports] == [
        ("game/script.rpy:16", CREATOR_STATEMENT),
        ("game/script.rpy:17",
         statement_hooks.failed_reason(
             hook, "raised ValueError: cannot read this chat"))]
    assert [s for s, _c in parsed.hook_converted] == [
        f"game/script.rpy:{n}" for n in (12, 13, 14, 15, 18)]
    # Without a hook, every one is reported, as before.
    plain = parse_file(SCRIPT, "game/script.rpy")
    assert [r.source for r in plain.reports
            if r.reason == CREATOR_STATEMENT] == [
        f"game/script.rpy:{n}" for n in range(12, 19)]


def test_a_block_statement_gets_its_lines(tmp_path: Path) -> None:
    seen = []

    def func(statement):
        seen.append((statement["text"], statement["block"]))
        return [{"kind": "line", "text": line.strip(), "box": "text"}
                for line in statement["block"] if line.strip()]

    parsed = parse_file(
        'init python:\n'
        '    renpy.register_statement("thread", block=True)\n'
        'label start:\n'
        '    thread anna:\n'
        '        "One"  # a comment\n'
        '            two\n'
        '    "After."\n', "game/script.rpy",
        statement_hook=hook_of(func))
    assert seen == [("anna:", ['"One"', '    two'])]
    assert [(e.text, e.paragraph) for e in parsed.events
            if e.kind == "dialogue"] == [('"One"', 0), ("two", 1),
                                          ("After.", 0)]


# --------------------------------------------------------------------------
# Extraction
# --------------------------------------------------------------------------

def test_a_chat_in_a_box_on_both_sides(tmp_path: Path) -> None:
    hook = write_hook(tmp_path)
    out, manifest, ledger, summary = convert(tmp_path, project(tmp_path),
                                             hook)
    assert lines(manifest) == [
        (None, "The phone buzzes.", None, None, None),
        ("Anna", "See you at eight", "phone", None, None),
        ("Me", "On my way", "phone", "out", None),
        ("Anna", "Running late?", "phone", None, True),
        (None, "She puts the phone away.", None, None, None)]
    first = next(i for i in manifest["items"]
                 if i.get("text") == "See you at eight")
    # The phone is a layer of the line's picture, the ping its sound.
    assert len(first["layers"]) == 1
    assert first["audio"]["sfx"][0]["channel"] == "sound"
    # The box, its bubbles shipped as media under content paths.
    box = manifest["boxes"]["phone"]
    assert set(manifest["boxes"]) == {"phone"}
    shipped = {side: box["bubbles"][side]["file"] for side in ("in", "out")}
    for side, path in shipped.items():
        assert path.startswith("media/") and (out / path).is_file()
        source = ledger["media"][path]["source"]
        assert source["path"] == f"game/gui/chat/{side}.png", source
    assert box["bubbles"]["out"]["color"] == "#ffffff"
    assert box["bubbles"]["in"]["border"] == BORDER
    assert {k: v for k, v in box.items() if k != "bubbles"} == {
        "x": 200, "y": 20, "width": 100, "height": 140, "size": 9,
        "color": "#111111", "nameColor": "#555555", "history": True}
    # Untrimmed: each bubble keeps the picture's own size.
    for path in shipped.values():
        assert ledger["media"][path].get("trimBox") is None
    # What the hook did.
    record = ledger["statementHook"]
    assert record == {
        "hook": f"{hook}:chat",
        "hookSha256": hashlib.sha256(hook.read_bytes()).hexdigest(),
        "converted": 5, "lines": 3, "pictures": 2, "sounds": 1,
        "reported": 2, "declined": 1, "failed": 1, "boxes": ["phone"]}
    reports = {r["source"]: r["reason"] for r in ledger["report"]}
    assert reports["game/script.rpy:16"] == CREATOR_STATEMENT
    assert reports["game/script.rpy:17"] == (
        f"creator-defined statement: statement hook {hook}:chat raised "
        "ValueError: cannot read this chat: not converted")
    assert ("statement hook: 5 statements converted (3 lines, 2 pictures, "
            "1 sound); 2 left reported (1 declined, 1 failed)") in summary
    # The phone is taken off before the last line.
    assert "layers" not in manifest["items"][-1]


def test_without_a_hook_nothing_changes(tmp_path: Path) -> None:
    _out, manifest, ledger, summary = convert(tmp_path, project(tmp_path),
                                              None)
    assert lines(manifest) == [
        (None, "The phone buzzes.", None, None, None),
        (None, "She puts the phone away.", None, None, None)]
    assert "boxes" not in manifest and "statementHook" not in ledger
    assert sum(r["reason"] == CREATOR_STATEMENT
               for r in ledger["report"]) == 7
    assert "statement hook" not in summary


def test_a_box_no_kept_line_names_is_left_out(tmp_path: Path) -> None:
    hook = write_hook(tmp_path, HOOK.replace(
        '"box": "phone", "side": side', '"box": None'))
    out, manifest, ledger, _summary = convert(
        tmp_path, project(tmp_path), hook)
    assert "boxes" not in manifest
    assert not any("gui/chat" in str(entry.get("source"))
                   for entry in ledger["media"].values())
    assert ledger["statementHook"]["boxes"] == []


def test_a_missing_bubble_file_stops_the_run(tmp_path: Path) -> None:
    hook = write_hook(tmp_path, HOOK.replace("gui/chat/in.png",
                                             "gui/chat/gone.png"))
    err = StringIO()
    with redirect_stdout(StringIO()), redirect_stderr(err):
        assert cli_main([str(project(tmp_path)), str(tmp_path / "out"),
                         "--statement-hook", f"{hook}:chat"]) == 1
    assert ("BOXES['phone'] bubble 'in' file 'gui/chat/gone.png' is not "
            "under the game's game/ folder") in err.getvalue()


def test_a_box_named_nvl_replaces_the_converters_own(
        tmp_path: Path) -> None:
    script = (
        'define n = Character("Nora", kind=nvl)\n'
        'init python:\n'
        '    renpy.register_statement("text_me", parse=p, execute=e)\n'
        'label start:\n'
        '    scene bg\n'
        '    n "A message comes in."\n'
        '    text_me "Are you there?"\n'
        '    return\n')
    hook = write_hook(tmp_path, textwrap.dedent('''\
        BOXES = {"nvl": {"x": 10, "y": 10, "width": 120, "height": 160,
                         "history": True,
                         "bubbles": {"out": {"file": "gui/chat/out.png",
                                             "border": {"left": 8, "top": 8,
                                                        "right": 8,
                                                        "bottom": 8}}}}}

        def chat(statement):
            return [{"kind": "line", "text": statement["text"].strip('"'),
                     "box": "nvl", "side": "out"}]
        '''))
    _out, manifest, _ledger, _summary = convert(
        tmp_path, project(tmp_path, script), hook)
    assert lines(manifest) == [
        ("Nora", "A message comes in.", "nvl", None, None),
        (None, "Are you there?", "nvl", "out", None)]
    box = manifest["boxes"]["nvl"]
    assert (box["x"], box["width"], box["history"]) == (10, 120, True)
    assert "shade" not in box and set(box["bubbles"]) == {"out"}


# Identifiers by Ren'Py's rule (docs/plan.md Phase 64 item 12b), checked
# in the `renpy/` source of Ren'Py 7.6 and 8.4/8.5: `Restructurer.
# callback` (renpy/translation/__init__.py) puts each statement whose
# `translatable` is set in the group of the say statement after it, any
# other statement closing the group; `create_translate` hashes each
# statement's `get_code()` followed by "\r\n" (MD5, first 8 hex digits,
# after the label and `_`); `UserStatement.get_code()` (renpy/ast.py) is
# `self.line`, the logical line as the lexer gave it (comment gone, the
# spaces before it kept, the block left out), and renpy/statements.py's
# `register` sets `translatable` from the argument, follows the statement
# with a PostUserStatement (not translatable) for `post_execute` or
# `post_label`, wraps it in an Init for `init=True`, and parses a
# `block="script"` block as script, which `UserStatement.restructure`
# restructures before the statement itself is grouped. The digests below
# were worked out by hand from that rule, not by the converter.

def _ids(script: str) -> list[tuple[str, int | None, list[int]]]:
    return [(g.identifier, g.say_line, g.statement_lines)
            for g in tl.source_groups([("game/script.rpy", script)])]


REGISTER = (
    'init python:\n'
    '    renpy.register_statement("chat", parse=p, execute=e{chat})\n'
    '    renpy.register_statement("chat clear", parse=p, execute=e)\n'
    '    renpy.register_statement("ping", parse=p, execute=e,\n'
    '                             translatable=True, init=True)\n'
    '    renpy.register_statement("mood", parse=p, execute=e,\n'
    '                             block="script")\n'
    'define e = Character("Eve")\n'
    'label start:\n')


def test_a_translatable_statement_joins_the_say_after_it() -> None:
    script = REGISTER.format(chat=", translatable=True") + (
        '    chat anna "See you at eight"\n'         # line 10
        '    e "On my way"\n')                       # line 11
    # md5('chat anna "See you at eight"\r\ne "On my way"\r\n')[:8]
    assert _ids(script) == [("start_208017bc", 11, [10])]
    # With `nvl clear` before it: all three in one group.
    script = REGISTER.format(chat=", translatable=True") + (
        '    nvl clear\n'
        '    chat anna "See you at eight"\n'
        '    e "On my way"\n')
    assert _ids(script) == [("start_1ba16d63", 12, [11])]


def test_the_line_is_hashed_as_written_with_its_comment_gone() -> None:
    # `self.line` keeps the spaces before the comment.
    script = REGISTER.format(chat=", translatable=True") + (
        '    chat anna "See you at eight"  # first message\n'
        '    e "On my way"\n')
    # md5('chat anna "See you at eight"  \r\ne "On my way"\r\n')[:8]
    assert _ids(script) == [("start_c5adf821", 11, [10])]


def test_a_statement_not_translatable_closes_the_group() -> None:
    script = REGISTER.format(chat="") + (
        '    voice "v1.ogg"\n'
        '    chat anna "See you at eight"\n'
        '    e "On my way"\n')
    assert _ids(script) == [
        (ident("start", 'voice "v1.ogg"'), None, []),
        ("start_0a55f7fb", 12, [])]           # md5('e "On my way"\r\n')


def test_post_execute_ends_the_statements_group() -> None:
    script = REGISTER.format(chat=", translatable=True,\n"
                                  "                             "
                                  "post_execute=after") + (
        '    voice "v1.ogg"\n'                       # line 11
        '    chat anna "See you at eight"\n'
        '    e "On my way"\n')
    # md5('voice "v1.ogg"\r\nchat anna "See you at eight"\r\n')[:8]
    assert _ids(script) == [("start_b42ba9fa", None, [12]),
                            ("start_0a55f7fb", 13, [])]


def test_init_makes_the_statement_a_group_of_its_own() -> None:
    script = REGISTER.format(chat="") + (
        '    voice "v1.ogg"\n'
        '    ping "Ding"\n'                          # line 11
        '    e "On my way"\n')
    # The Init's own block is restructured first: `ping` alone
    # (md5('ping "Ding"\r\n')), then the voice line the Init closed.
    assert _ids(script) == [
        ("start_eaec160c", None, [11]),
        (ident("start", 'voice "v1.ogg"'), None, []),
        ("start_0a55f7fb", 12, [])]


def test_a_script_blocks_say_statements_get_identifiers_first() -> None:
    script = REGISTER.format(chat="") + (
        '    mood:\n'
        '        e "Inside"\n'                       # line 11
        '    e "Inside"\n')                          # line 12
    # md5('e "Inside"\r\n')[:8]; the second takes the `_1` suffix.
    assert _ids(script) == [("start_127ae86a", 11, []),
                            ("start_127ae86a_1", 12, [])]


SAY_WRAPPER = (
    'init python:\n'
    '    renpy.register_statement("", parse=p, execute=e{flags})\n'
    'define e = Character("Eve")\n'
    'label start:\n')


def test_the_games_own_say_statement_groups_its_lines() -> None:
    # Registered with the empty name, the statement takes every line no
    # statement's keyword starts (Ren'Py's ParseTrie default): each is a
    # UserStatement, translatable here, so say lines join one group,
    # hashed as written (`e   "Spaced."` is not normalised), until
    # another statement.
    script = SAY_WRAPPER.format(flags=", translatable=True") + (
        '    voice "v1.ogg"\n'
        '    e "Hello there."\n'                     # line 6
        '    e   "Spaced."\n'                        # line 7
        '    show eve\n'
        '    W\n'                                    # not a say statement
        '    "Narration."\n')                        # line 10
    groups = tl.source_groups([("game/script.rpy", script)])
    # md5('voice "v1.ogg"\r\ne "Hello there."\r\ne   "Spaced."\r\n')
    # and md5('W\r\n"Narration."\r\n'), first 8 hex digits.
    assert [(g.identifier, g.say_line, g.said_lines) for g in groups] == [
        ("start_893e83ee", 7, [6, 7]), ("start_24b5c086", 10, [10])]
    # Registered without `translatable`, a say line is in no group, and
    # closes the one before it.
    script = SAY_WRAPPER.format(flags="") + (
        '    voice "v1.ogg"\n'
        '    e "Hello there."\n')
    assert _ids(script) == [("start_5842d2d5", None, [])]


def test_a_block_translates_the_games_own_say_lines_one_by_one(
        tmp_path: Path) -> None:
    script = SAY_WRAPPER.format(flags=", translatable=True") + (
        '    scene bg\n'
        '    e "Good morning."\n'
        '    e "Coffee?"\n'
        '    scene bg\n'
        '    "It rains."\n'
        '    "All day."\n'
        '    return\n')
    # md5('e "Good morning."\r\ne "Coffee?"\r\n') and
    # md5('"It rains."\r\n"All day."\r\n'), first 8 hex digits.
    tl_file = (
        'translate german start_3048d65f:\n'
        '    e "Guten Morgen."\n'
        '    e "Kaffee?"\n\n'
        'translate german start_958dc6a0:\n'
        '    "Es regnet den ganzen Tag."\n')
    out = tmp_path / "out"
    with redirect_stdout(StringIO()):
        assert cli_main([str(project(tmp_path, script,
                                     tl={"german": tl_file})),
                         str(out)]) == 0
    # Valid, its untranslated lines warned of.
    assert run_kinetic("validate", str(out)).returncode == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    de = json.loads((out / "lang" / "de.json").read_text("utf-8"))
    texts = {i["text"]: de["items"].get(i["id"], {}).get("text")
             for i in manifest["items"] if i.get("text")}
    assert texts == {"Good morning.": "Guten Morgen.",
                     "Coffee?": "Kaffee?", "It rains.": None,
                     "All day.": None}
    stats = ledger["translations"]["languages"]["de"]
    # The second block has one line for two say statements: not taken.
    assert (stats["matched"], stats["uneven"], stats["unmatched"]) == (
        1, 1, 0)


def test_a_translated_copy_goes_through_the_hook(tmp_path: Path) -> None:
    # `chat` is registered translatable: Ren'Py groups `chat anna` and
    # `chat me` (and the say statement after them, when there is one)
    # into one dialogue block.
    first = ident("start", 'chat anna "See you at eight"',
                  'chat me "On my way"')
    later = ident("start", 'chat anna "Running late?"',
                  'chat stranger "Who is this?"', 'chat broken "x"')
    away = ident("start", '"She puts the phone away."')
    buzz = ident("start", '"The phone buzzes."')
    tl = (
        f'translate german {buzz}:\n'
        '    "Es summt."\n\n'
        f'# game/script.rpy:11\n'
        f'translate german {first}:\n\n'
        '    # chat anna "See you at eight"\n'
        '    # chat me "On my way"\n'
        '    chat anna "Bis um acht"\n'
        '    chat me "Bin unterwegs"\n\n'
        f'translate german {later}:\n'
        '    chat anna "Verspätet?"\n'
        '    chat stranger "Wer ist da?"\n'
        '    chat broken "x"\n\n'
        f'translate german {away}:\n'
        '    "Telefon weg."\n\n'
        'translate german strings:\n'
        '    old "Phone"\n    new "Telefon"\n'
        '    old "Anna"\n    new "Anna"\n'
        '    old "Me"\n    new "Ich"\n')
    script = SCRIPT.replace(
        'define a = Character("Anna")\ndefine m = Character("Me")\n',
        'define config.name = _("Phone")\n'
        'define a = Character(_("Anna"))\ndefine m = Character(_("Me"))\n')
    hook = write_hook(tmp_path)
    out, manifest, ledger, summary = convert(
        tmp_path, project(tmp_path, script, tl={"german": tl}), hook)
    de = json.loads((out / "lang" / "de.json").read_text("utf-8"))
    texts = {i["text"]: de["items"].get(i["id"], {}).get("text")
             for i in manifest["items"] if i.get("text")}
    assert texts == {
        "The phone buzzes.": "Es summt.",
        "See you at eight": "Bis um acht",
        "On my way": "Bin unterwegs",
        "Running late?": "Verspätet?",
        "She puts the phone away.": "Telefon weg."}
    assert ledger["statementHook"]["translations"] == {"de": {
        "statements": 3, "lines": 3, "declined": 1, "failed": 1,
        "mismatched": 0,
        "failures": ["game/tl/german/script.rpy:15: raised ValueError: "
                     "cannot read this chat"]}}
    stats = ledger["translations"]["languages"]["de"]
    assert (stats["matched"], stats["unmatched"]) == (4, 0)
    assert ("statement hook de: 3 statements translated (3 lines), 1 "
            "declined, 1 failed, 0 not matching their base") in summary


def test_previous_keeps_the_lines_ids(tmp_path: Path) -> None:
    hook = write_hook(tmp_path)
    proj = project(tmp_path)
    first, manifest, _ledger, _summary = convert(tmp_path, proj, hook)
    # Hand-rename the chat lines, then convert again with a line added
    # before them: they keep the shipped ids.
    renamed = {}
    for item in manifest["items"]:
        if item.get("box") == "phone":
            renamed[item["text"]] = item["id"] = f"chat-{len(renamed) + 1}"
    (first / "manifest.json").write_text(json.dumps(manifest),
                                         encoding="utf-8")
    script = proj / "game" / "script.rpy"
    script.write_text(script.read_text("utf-8").replace(
        '    "The phone buzzes."\n',
        '    "Evening."\n    "The phone buzzes."\n'), encoding="utf-8")
    _out, again, ledger, _summary = convert(
        tmp_path, proj, hook, "--previous", str(first), out_name="again")
    assert {i["text"]: i["id"] for i in again["items"]
            if i.get("box") == "phone"} == renamed
    assert ledger["previousIds"]["items"]["matched"] == 4


def test_statements_in_a_choice_block_are_converted(tmp_path: Path) -> None:
    script = SCRIPT.replace(
        '    chat broken "x"\n',
        '    menu:\n'
        '        "Answer":\n'
        '            chat me "Who is asking?"\n'
        '        "Ignore it":\n'
        '            "I let it ring."\n'
        '    chat broken "x"\n')
    _out, manifest, _ledger, _summary = convert(
        tmp_path, project(tmp_path, script), write_hook(tmp_path))
    assert ("Me", "Who is asking?", "phone", "out", None) in lines(manifest)
    assert len(manifest["branches"]) == 1
