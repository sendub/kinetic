"""Creator-defined statements read from their definitions (docs/plan.md
Phase 68 item 15d; docs/extracting.md, "Creator-defined statements read
from their definitions").

A game may register statements of its own for its pictures, waits,
music and sound (`renpy.register_statement("pic", parse=pic_parse,
execute=pic_exec)`, then `pic 1042` through the script). The statement
hook (kinetic_extract.statement_hooks) lets a converting agent say what
each shows; without one, or where it declines, this module reads the
statement's own definition (no game code runs; kinetic_extract.
py_reading) and gives the same events a hook would:

- **Its arguments** come from running its parse function over the
  statement's text with a stand-in for Ren'Py's lexer: the first value
  it returns (or the one value) is the statement's subject, a later one
  its transition when the statement's execute function runs one.
- **What it does** is read from its execute function E, in this order:

  1. A sequence: E itself calls `renpy.pause` or other statements'
     execute functions with literal arguments (a fade to black that
     stops the music, shows a black picture and waits): each of those
     in turn. `renpy.pause()` is a wait for a click; `renpy.pause(N)`
     of a literal, or of the subject when it is a positive number, a
     hold of that many seconds.
  2. A stop: E calls `renpy.music.stop` (or `renpy.sound.stop`) with a
     literal channel and plays nothing.
  3. From E and the game functions it calls (four calls deep, other
     statements' execute functions left out): a **video** when they
     make a `Movie`, its file the subject; a **picture** when they show
     something (`renpy.show_screen`, `renpy.show`, `renpy.scene`,
     `Image`), its file found from the subject through the file names
     they build (a literal prefix and a file extension around one
     value: `"img_" + str(name)`, `"images/" + name + ".jpg"`) and the
     subject itself, in that order, among the game's files (loose or
     archived; a name with no folder or extension matched by a file's
     name without its extension, as a game's own index does), shown as
     the scene's picture with the transition its arguments name (a
     literal code mapped through a literal dict in E, or an expression
     as written); a **sound** when they play one (`renpy.music.play`,
     `renpy.play`, `renpy.sound.play`), its channel the call's literal
     `channel`, its file found the same way, and a literal E compares
     the subject to before it stops the channel (`if name == "stop":`)
     a stop.
  4. Nothing: E only sets variables, hides screens or sets volumes.

  Anything else, or a subject that names no file, stays reported, with
  why.

What it read, per statement name, is the build ledger's
`statementReadings`.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any

from . import py_reading
from .py_reading import (UNKNOWN, Def, Interpreter, Lexer, Raised,
                         Unreadable, call_name, literal)
from .statement_hooks import Event, Pause, Show, Sound, Video

PICTURE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".avif", ".bmp", ".gif",
                ".tga", ".jxl")
VIDEO_EXTS = (".webm", ".mkv", ".mp4", ".ogv", ".avi", ".mov", ".m4v",
              ".mpg", ".mpeg")
SOUND_EXTS = (".ogg", ".opus", ".mp3", ".wav", ".flac", ".m4a", ".oga")
_SHOW_CALLS = frozenset({"renpy.show_screen", "renpy.show", "renpy.scene",
                         "Image", "im.Image", "renpy.display.im.Image"})
_PLAY_CALLS = frozenset({"renpy.music.play", "renpy.play",
                         "renpy.sound.play", "renpy.music.queue"})
_STOP_CALLS = frozenset({"renpy.music.stop", "renpy.sound.stop"})
_TRANSITION_CALLS = frozenset({"renpy.with_statement", "renpy.transition"})
_QUIET_CALLS = frozenset({"renpy.hide_screen", "renpy.music.set_volume",
                          "renpy.sound.set_volume", "renpy.hide",
                          "renpy.restart_interaction"})
_BUILTINS = frozenset({"str", "int", "float", "len", "bool"})
# What a sequence (a statement made of pauses and other statements) may
# call besides those: checks of its arguments and what clears or stops.
_SEQUENCE_CALLS = (frozenset({"renpy.pause", "renpy.scene", "isinstance",
                              "Exception", "renpy.error"})
                   | _QUIET_CALLS | _BUILTINS | _STOP_CALLS
                   | _TRANSITION_CALLS)
_EXT_RE = re.compile(r"\.[A-Za-z0-9]{2,5}$")
_UNREAD = "creator-defined statement: {why}: not converted"
_UNREAD_RE = re.compile(r"creator-defined statement: (.+): not converted\Z",
                        re.S)


class FileIndex:
    """The game's files under game/, loose and archived, found by path
    (any case) or by name without extension (any case)."""

    def __init__(self, paths: list[str]) -> None:
        self.by_path: dict[str, str] = {}
        self.by_stem: dict[str, list[str]] = {}
        for path in sorted(paths):
            self.by_path.setdefault(path.lower(), path)
            stem = PurePosixPath(path).stem.lower()
            self.by_stem.setdefault(stem, []).append(path)

    def find(self, name: str, exts: tuple[str, ...]) -> str | None:
        """The file ``name`` names: a path (with a folder or an
        extension) as written, else a file whose name without extension
        it is, of one of ``exts``."""
        name = name.strip().lstrip("/")
        if not name:
            return None
        if "/" in name or _EXT_RE.search(name):
            got = self.by_path.get(name.lower())
            return got if got and got.lower().endswith(exts) else None
        for path in self.by_stem.get(name.lower(), []):
            if path.lower().endswith(exts):
                return path
        return None


@dataclass
class _Kind:
    """What one statement's definition reads as."""

    kind: str                     # sequence, stop, video, picture, sound,
    # nothing, unread, or absent (no definition to read)
    why: str = ""
    channel: str | None = None
    patterns: list[tuple[str, str]] = field(default_factory=list)
    transitions: dict[str, str] = field(default_factory=dict)
    stop_words: set[str] = field(default_factory=set)
    play: dict[str, Any] = field(default_factory=dict)
    # A sequence's steps: ("pause", seconds | "subject" | None) or
    # ("call", statement name, literal arguments).
    steps: list[tuple[Any, ...]] = field(default_factory=list)
    transition_slot: bool = False


class Readings:
    """The creator-defined statements of a project, read from their
    definitions (module docstring)."""

    def __init__(self, texts: list[tuple[str, str]], files: FileIndex
                 ) -> None:
        self.files = files
        self.functions = py_reading.defs(texts)
        self.regs = {name: reg for name, reg in
                     py_reading.registrations(texts).items() if name}
        self.executes = {reg.execute for reg in self.regs.values()
                         if reg.execute}
        self.kinds: dict[str, _Kind] = {}
        self.by_execute: dict[str, str] = {}
        for name, reg in self.regs.items():
            if reg.execute:
                self.by_execute.setdefault(reg.execute, name)
        # Per statement name: converted, and reported by why.
        self.record: dict[str, dict[str, Any]] = {}

    # -- reading a definition -------------------------------------------

    def kind(self, name: str) -> _Kind:
        if name not in self.kinds:
            self.kinds[name] = self._read_kind(name)
        return self.kinds[name]

    def _read_kind(self, name: str) -> _Kind:
        reg = self.regs.get(name)
        d = self.functions.get(reg.execute) \
            if reg is not None and reg.execute else None
        if d is None:
            # No definition in the project's scripts to read.
            return _Kind("absent")
        near = py_reading.closure(self.functions, d.name, depth=4,
                                  stop=self.executes)
        nodes = [n for x in near for n in ast.walk(x.node)
                 if isinstance(n, ast.Call)]
        names = [call_name(n) for n in nodes]
        # The game's own lookup functions first, its execute function's
        # fallback last.
        patterns = _patterns(near[1:] + near[:1])
        transition_slot = any(c in _TRANSITION_CALLS for c in names)
        if "Movie" in names:
            return _Kind("video", transition_slot=transition_slot)
        if any(_shows_picture(n) for n in nodes):
            if _renames(d):
                return _Kind("unread", "it builds a picture's name from "
                             "its argument")
            return _Kind("picture", patterns=patterns,
                         transitions=_transition_map(d),
                         transition_slot=transition_slot)
        plays = [n for n in nodes if call_name(n) in _PLAY_CALLS]
        if plays:
            channel = _keyword(plays[0], "channel")
            if channel is None:
                channel = {"renpy.sound.play": "sound", "renpy.play": "sound",
                           "renpy.music.play": "music",
                           "renpy.music.queue": "music"}[
                    call_name(plays[0])]
            if not isinstance(channel, str):
                return _Kind("unread", "it plays on a channel it does not "
                             "name")
            play = {k: _keyword(plays[0], k)
                    for k in ("loop", "fadein", "fadeout")}
            return _Kind("sound", channel=channel, patterns=patterns,
                         stop_words=_stop_words(d), play=play)
        steps = self._sequence(d)
        if steps:
            return _Kind("sequence", steps=steps)
        stops = [n for n in nodes if call_name(n) in _STOP_CALLS]
        if stops:
            channel = _keyword(stops[0], "channel")
            if channel is None:
                channel = "sound" if call_name(stops[0]) \
                    == "renpy.sound.stop" else "music"
            if not isinstance(channel, str):
                return _Kind("unread", "it stops a channel it does not "
                             "name")
            return _Kind("stop", channel=channel)
        if _quiet(near):
            return _Kind("nothing")
        return _Kind("unread", "its execute function does something the "
                     "converter does not read")

    def _sequence(self, d: Def) -> list[tuple[Any, ...]]:
        """E's own pauses and its calls of other statements' execute
        functions with literal arguments, in the order written; [] when it
        makes neither, or when it calls anything else that does more
        than hide or clear (a game's own object that shows a message
        the converter cannot see, say)."""
        steps: list[tuple[Any, ...]] = []
        if any(isinstance(n, (ast.While, ast.For)) for n in ast.walk(d.node)):
            return steps
        calls = sorted((n for n in ast.walk(d.node)
                        if isinstance(n, ast.Call)),
                       key=lambda n: (n.lineno, n.col_offset))
        if not all(self._plain_call(d, call) for call in calls):
            return steps
        params = set(d.params)
        for call in calls:
            name = call_name(call)
            if name == "renpy.pause":
                if not call.args and not call.keywords:
                    steps.append(("pause", None))
                    continue
                arg = call.args[0] if call.args else _keyword_node(
                    call, "delay")
                if isinstance(arg, ast.Constant) and isinstance(
                        arg.value, (int, float)):
                    steps.append(("pause", float(arg.value)))
                elif arg is not None and any(
                        isinstance(x, ast.Name) and x.id in params
                        for x in ast.walk(arg)):
                    steps.append(("pause", "subject"))
                else:
                    steps.append(("pause", None))
            elif name in self.by_execute and name != d.name \
                    and len(call.args) == 1:
                try:
                    value = ast.literal_eval(call.args[0])
                except (ValueError, SyntaxError, TypeError):
                    continue
                steps.append(("call", self.by_execute[name],
                              list(value) if isinstance(value, (tuple, list))
                              else [value]))
        return steps

    def _plain_call(self, d: Def, call: ast.Call) -> bool:
        """Whether a call in the sequence ``d`` is one the converter reads
        (a pause, another statement's execute function), one that only
        hides, clears, stops, sets a volume, checks or converts a value,
        or a function of the game's that does no more (``_quiet``)."""
        name = call_name(call)
        if name is None:
            return False
        if name in _SEQUENCE_CALLS or name in self.by_execute \
                or name.startswith("pygame."):
            return True
        if name == "renpy.show_screen":
            # The game's own screen with nothing of the statement's in it
            # (a skip indicator); one given a value shows that value.
            return all(isinstance(a, ast.Constant) for a in call.args) \
                and all(isinstance(k.value, ast.Constant)
                        for k in call.keywords)
        f = self.functions.get(name)
        if f is None or f.name == d.name:
            return False
        return _quiet(py_reading.closure(self.functions, name, depth=2,
                                         stop=self.executes))

    # -- reading a statement ----------------------------------------------

    def arguments(self, name: str, text: str) -> list[Any] | str:
        """The values the statement's parse function makes of ``text``, or
        why it cannot be read."""
        reg = self.regs.get(name)
        if reg is None or reg.parse is None \
                or reg.parse not in self.functions:
            return "its parse function is not read"
        interp = Interpreter(self.functions)
        try:
            got = interp.call(reg.parse, [Lexer(text)])
        except (Raised, Unreadable) as exc:
            return f"its parse function does not read it ({exc})"
        if isinstance(got, (tuple, list)):
            return list(got)
        return [got]

    def read(self, name: str, text: str) -> list[Event] | str | None:
        """The events the statement ``name`` with ``text`` after its name
        makes, or why it is not read (a report's reason); None when the
        project's scripts hold no definition of it to read."""
        if self.kind(name).kind == "absent":
            return None
        got = self._read(name, text, 0)
        entry = self.record.setdefault(name, {"converted": 0,
                                              "reported": {}})
        if isinstance(got, str):
            reason = _UNREAD.format(why=got)
            entry["reported"][got] = entry["reported"].get(got, 0) + 1
            return reason
        entry["converted"] += 1
        entry["kind"] = self.kind(name).kind
        return got

    def _read(self, name: str, text: str, depth: int,
              given: list[Any] | None = None) -> list[Event] | str:
        kind = self.kind(name)
        if kind.kind == "absent":
            return "its execute function is not in the scripts"
        if kind.kind == "unread":
            return kind.why
        if kind.kind == "nothing":
            return []
        args = given if given is not None else self.arguments(name, text)
        if isinstance(args, str):
            return args
        subject = _subject(args[0]) if args else None
        if kind.kind == "sequence":
            out: list[Event] = []
            for step in kind.steps:
                if step[0] == "pause":
                    if step[1] == "subject":
                        seconds = _number(subject)
                        if seconds is not None and seconds > 0:
                            out.append(Pause(seconds))
                    else:
                        out.append(Pause(step[1]))
                    continue
                if depth >= 3:
                    return "its statements call each other too deep"
                one = self._read(step[1], "", depth + 1, list(step[2]))
                if isinstance(one, str):
                    return f"{step[1]}: {one}"
                out += one
            return out
        if kind.kind == "stop":
            return [Sound(f"stop {kind.channel}")]
        if not isinstance(subject, str) or not subject:
            return "its argument is no name or file it reads"
        if kind.kind == "video":
            path = self.files.find(subject, VIDEO_EXTS)
            if path is None:
                return f"no video file {subject!r}"
            return [Video(path)]
        if kind.kind == "sound":
            if subject in kind.stop_words:
                return [Sound(f"stop {kind.channel}")]
            path = self._file(kind, subject, SOUND_EXTS)
            if path is None:
                return f"no sound file for {subject!r}"
            clauses = ""
            for key in ("fadeout", "fadein"):
                value = kind.play.get(key)
                if isinstance(value, (int, float)) and not isinstance(
                        value, bool):
                    clauses += f" {key} {value}"
            if kind.play.get("loop") is True:
                clauses += " loop"
            elif kind.play.get("loop") is False:
                clauses += " noloop"
            return [Sound(f'play {kind.channel} "{path}"{clauses}')]
        path = self._file(kind, subject, PICTURE_EXTS)
        if path is None:
            return f"no picture file for {subject!r}"
        statement = f'scene expression "{path}"'
        transition = None
        if kind.transition_slot and len(args) > 1:
            code = args[1]
            if isinstance(code, str) and code.strip():
                transition = kind.transitions.get(code, code).strip()
        if transition:
            statement += f" with {transition}"
        return [Show(statement, True)]

    def _file(self, kind: _Kind, subject: str, exts: tuple[str, ...]
              ) -> str | None:
        for prefix, suffix in [*kind.patterns, ("", "")]:
            got = self.files.find(prefix + subject + suffix, exts)
            if got is not None:
                return got
        return None

    def ledger(self) -> dict[str, Any]:
        """The build ledger's `statementReadings`: per statement name
        what its definition reads as, the statements converted and those
        reported, by why."""
        return {name: {"kind": self.kind(name).kind, **entry}
                for name, entry in sorted(self.record.items())}


def reason_why(reason: str) -> str | None:
    """The why of a report this module made (Readings.read), with the
    name or file it names cut to ``X``; None for another report."""
    m = _UNREAD_RE.match(reason)
    if m is None or m.group(1).startswith("statement hook "):
        return None
    return re.sub(r"'[^']*'|\"[^\"]*\"", "X", m.group(1))


def _subject(value: Any) -> Any:
    """A parse function's value as the statement's subject: a string
    literal's value, else the text as written."""
    if isinstance(value, str):
        got = literal(value)
        if isinstance(got, str):
            return got
        if isinstance(got, (int, float)) and not isinstance(got, bool):
            return value.strip()
        return value.strip()
    return value


def _number(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _keyword_node(call: ast.Call, key: str) -> ast.AST | None:
    for k in call.keywords:
        if k.arg == key:
            return k.value
    return None


def _keyword(call: ast.Call, key: str) -> Any:
    node = _keyword_node(call, key)
    if node is None:
        return None
    try:
        return ast.literal_eval(node)
    except (ValueError, SyntaxError, TypeError):
        return UNKNOWN


def _plays(functions: dict[str, Def], name: str) -> bool:
    return any(call_name(n) in _PLAY_CALLS
               for d in py_reading.closure(functions, name, depth=3)
               for n in ast.walk(d.node))


def _patterns(near: list[Def]) -> list[tuple[str, str]]:
    """The file names the functions build around one value: (literal
    prefix, extension or nothing), in the order written."""
    out: list[tuple[str, str]] = []
    for d in near:
        inner = {id(n.left) for n in ast.walk(d.node)
                 if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add)}
        inner |= {id(n.right) for n in ast.walk(d.node)
                  if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add)}
        chains = sorted((n for n in ast.walk(d.node)
                         if isinstance(n, ast.BinOp)
                         and isinstance(n.op, ast.Add)
                         and id(n) not in inner),
                        key=lambda n: (n.lineno, n.col_offset))
        for chain in chains:
            parts = _flatten(chain)
            values = [k for k, p in enumerate(parts)
                      if not (isinstance(p, ast.Constant)
                              and isinstance(p.value, str))]
            if len(values) != 1:
                continue
            prefix = "".join(p.value for p in parts[:values[0]])
            suffix = "".join(p.value for p in parts[values[0] + 1:])
            if any(c in prefix for c in "<>{}[] ") or (
                    suffix and not _EXT_RE.fullmatch(suffix)):
                continue
            if (prefix or suffix) and (prefix, suffix) not in out:
                out.append((prefix, suffix))
    return out


def _flatten(node: ast.AST) -> list[ast.AST]:
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _flatten(node.left) + _flatten(node.right)
    return [node]


def _derived(d: Def) -> set[str]:
    """E's parameters and the names it sets straight from them (`s =
    s_in[0]`, `name, code = args`)."""
    out = set(d.params)
    for _round in range(3):
        for n in ast.walk(d.node):
            if not isinstance(n, ast.Assign):
                continue
            value = n.value
            while isinstance(value, ast.Subscript):
                value = value.value
            if not (isinstance(value, ast.Name) and value.id in out):
                continue
            for target in n.targets:
                out |= {x.id for x in ast.walk(target)
                        if isinstance(x, ast.Name)}
    return out


def _renames(d: Def) -> bool:
    """Whether E builds a name from its argument with a literal after it
    that is no file extension (`name + "_overlay"`): it shows another
    picture than its argument names."""
    derived = _derived(d)
    for n in ast.walk(d.node):
        if not (isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add)):
            continue
        parts = _flatten(n)
        values = [k for k, p in enumerate(parts)
                  if not (isinstance(p, ast.Constant)
                          and isinstance(p.value, str))]
        if len(values) != 1 or not any(
                isinstance(x, ast.Name) and x.id in derived
                for x in ast.walk(parts[values[0]])):
            continue
        suffix = "".join(p.value for p in parts[values[0] + 1:])
        if suffix and not _EXT_RE.fullmatch(suffix):
            return True
    return False


def _transition_map(d: Def) -> dict[str, str]:
    """A literal dict in E from short codes to transitions: code -> the
    transition as written (of `a if test else b`, `a`)."""
    out: dict[str, str] = {}
    for n in ast.walk(d.node):
        if not isinstance(n, ast.Dict) or not n.keys:
            continue
        if not all(isinstance(k, ast.Constant) and isinstance(k.value, str)
                   for k in n.keys):
            continue
        for k, v in zip(n.keys, n.values):
            if isinstance(v, ast.IfExp):
                v = v.body
            text = ast.unparse(v)
            if isinstance(v, (ast.Name, ast.Attribute, ast.Call)):
                out.setdefault(k.value, text)
    return out


def _stop_words(d: Def) -> set[str]:
    """The literals E compares a value to before it stops a channel
    (`if name == "stop": renpy.music.stop(...)`)."""
    out: set[str] = set()
    for n in ast.walk(d.node):
        if not isinstance(n, ast.If) or not isinstance(n.test, ast.Compare):
            continue
        if not any(call_name(c) in _STOP_CALLS for b in n.body
                   for c in ast.walk(b)):
            continue
        for side in (n.test.left, *n.test.comparators):
            if isinstance(side, ast.Constant) and isinstance(side.value,
                                                             str):
                out.add(side.value)
    return out


def _quiet(near: list[Def]) -> bool:
    """Whether the functions only set variables, hide screens, set
    volumes or show screens with no picture of the statement's."""
    for d in near:
        for n in ast.walk(d.node):
            if isinstance(n, ast.Call):
                name = call_name(n)
                if name in _QUIET_CALLS or name in ("renpy.show_screen",
                                                    "renpy.get_screen"):
                    continue
                if name is None or "." in name or name in _BUILTINS:
                    return False
            elif isinstance(n, (ast.While, ast.For, ast.With)):
                return False
    return True


def _shows_picture(call: ast.Call) -> bool:
    """Whether ``call`` shows a picture it is given: `renpy.show_screen`
    with a value after the screen's name, `renpy.show` or `Image` of a
    value (not a literal: a screen or an image of the game's own UI)."""
    name = call_name(call)
    if name not in _SHOW_CALLS or name == "renpy.scene":
        return False
    args = call.args[1:] if name == "renpy.show_screen" else call.args
    return any(not isinstance(a, ast.Constant) for a in args)


def scan_files(game_dir: Any, archives: list[Any]) -> FileIndex:
    """The index of every file under ``game_dir`` (loose) and in its
    archives (``rpa.RpaArchive``), by path under game/."""
    paths: list[str] = []
    for path in game_dir.rglob("*"):
        if path.is_file():
            paths.append(path.relative_to(game_dir).as_posix())
    for arc in archives:
        try:
            paths += list(arc.names())
        except Exception:  # noqa: BLE001 - an archive that fails is left
            continue
    return FileIndex(paths)


def find(texts: list[tuple[str, str]],
         files: Callable[[], FileIndex]) -> Readings | None:
    """The project's statements read from their definitions, None when
    it registers none (``files`` gives the file index, made only then)."""
    if not any("register_statement" in t for _r, t in texts):
        return None
    names = {n for n in py_reading.registrations(texts) if n}
    if not names:
        return None
    return Readings(texts, files())
