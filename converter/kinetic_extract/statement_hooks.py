"""The statement hook: ``kinetic extract --statement-hook MODULE:FUNC``
(docs/plan.md Phase 64 item 12; docs/extracting.md, "Creator-defined
statements: the statement hook").

A game defines statements of its own with ``renpy.register_statement``
(a phone chat's ``chat anna "See you at eight"``); the converter cannot
know what one shows, so it reports each. A converting agent describes
them once in a hook module, loaded as a decoder hook is
(kinetic_extract.decoders.load_function): MODULE an importable module
name or a path to a ``.py`` file, FUNC a function in it. It runs
in-process with the converter's trust.

- ``FUNC(statement: dict) -> list | None`` is called for each
  creator-defined statement the parser meets in label flow, and for each
  one in a ``tl/<language>/`` dialogue block. ``statement`` holds
  ``name`` (the registered name the line starts with), ``text`` (the
  rest of the line after the name, as written, a block's ``:``
  included), ``block`` (the lines of its block, their common indent
  removed, comments left out; empty without one), ``file`` and ``line``
  (where it is: ``game/script.rpy``, 12) and ``language`` (None for the
  game's script, the language's BCP 47 tag for a translation).
- It returns None to leave the statement reported as before, or a list
  of events (``[]`` shows nothing, and is not reported):

  - ``{"kind": "line", "text": ..., "speaker": VAR | "name": NAME,
    "box": BOX, "side": "in" | "out", "boxClear": True}``: a line as a
    say statement makes, ``speaker`` a Character variable as a say
    statement names it (a name the converter knows no Character for is
    shown as written) or ``name`` a name as written (``"Ann" "..."``),
    neither for narration; ``box`` a text box (the module's ``BOXES``,
    or the converter's own ``nvl`` and ``text``), ``side`` its bubble,
    ``boxClear`` a new run;
  - ``{"kind": "show", "image": NAME | "file": PATH, "at": EXPR, "with":
    EXPR, "scene": True}``: a picture, as ``show NAME at EXPR with
    EXPR`` (or ``show expression "PATH"``, or ``scene`` with ``scene``)
    shows it, through the converter's own sprite and scene reading;
  - ``{"kind": "hide", "image": TAG, "with": EXPR}``: ``hide TAG with
    EXPR``, which takes a sprite off;
  - ``{"kind": "sound", "file": PATH, "channel": NAME}``: ``play NAME
    "PATH"`` (channel ``sound`` by default);
  - ``{"kind": "clear", "box": BOX}``: the box's next line starts a new
    run, as ``nvl clear`` does for ``nvl`` (and across menus as it
    does), for a statement that empties a phone's screen;
  - ``{"kind": "stop", "channel": NAME}``: ``stop NAME``;
  - ``{"kind": "pause", "seconds": N}``: ``pause N``, or without
    ``seconds`` ``pause``, a wait for a click (docs/plan.md Phase 68 item
    15d);
  - ``{"kind": "video", "file": PATH}``: the video played full screen,
    as a ``movie`` statement plays it.

  A return of another shape, or a hook that raises, is reported with
  the statement (HOOK_FAILED: the problem or the exception on one line)
  and the run goes on.
- The module may define ``BOXES``: text boxes by name in the manifest's
  ``boxes`` shape (docs/content-format.md, "Text boxes"), each bubble's
  ``file`` a path under the game's ``game/`` folder, which the converter
  ships as media (untrimmed: its nine-slice border counts the picture's
  own pixels). A box named ``nvl`` replaces the converter's own, so a
  game whose phone is an NVL screen draws its NVL lines there. A box is
  in the manifest only when a line names it.
- The module may define ``TEXT_TAGS``: the game's custom text tags by
  name, each rewritten to a Kinetic tag, left out with its text kept
  (None) or left out with its text ("drop"), checked when the hook loads
  (kinetic_extract.custom_text_tags). FUNC is still required: a module
  for the table alone gives a FUNC that returns None.

The ledger's ``statementHook`` records the hook as given, the sha256 of
its file, and the statements it turned into items and those left
reported (cli.statement_hook_record).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any

from .custom_text_tags import TextTagsError, check_table
from .decoders import DecoderError, load_function

# The report of a statement the hook failed on (raised, or returned a
# shape not described above): ``why`` names the hook and the problem.
HOOK_FAILED = ("creator-defined statement: statement hook {spec} {why}: "
               "not converted")
# The converter's own boxes (kinetic_extract.text_boxes), which a line may
# name without the module defining them.
BUILT_IN_BOXES = frozenset({"nvl", "text"})

_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
_SPEAKER_RE = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*")
_CHANNEL_RE = re.compile(r"[A-Za-z_]\w*")
_KEYS = {
    "line": {"kind", "text", "speaker", "name", "box", "side", "boxClear"},
    "show": {"kind", "image", "file", "at", "with", "scene"},
    "hide": {"kind", "image", "with"},
    "sound": {"kind", "file", "channel"},
    "clear": {"kind", "box"},
    "pause": {"kind", "seconds"},
    "stop": {"kind", "channel"},
    "video": {"kind", "file"},
}
# A bubble's file in a placeholder shape, so a box is checked against the
# schema's `box` before its pictures are shipped.
_PLACEHOLDER_FILE = "media/bubble.png"


class StatementHookError(RuntimeError):
    """The hook could not be loaded, or its BOXES are not boxes, or its
    TEXT_TAGS not a tag table."""


@dataclass(frozen=True)
class Line:
    """A line the hook returned."""

    text: str
    speaker: str | None = None
    named: bool = False             # ``speaker`` is a name as written
    box: str | None = None
    side: str | None = None
    clear: bool = False


@dataclass(frozen=True)
class Show:
    """A picture shown, as the ``show`` (or ``scene``) statement written
    by ``statement``."""

    statement: str
    scene: bool = False


@dataclass(frozen=True)
class Sound:
    """A sound played, as the ``play`` statement written by
    ``statement``."""

    statement: str


@dataclass(frozen=True)
class Clear:
    """A box whose next line starts a new run."""

    box: str


@dataclass(frozen=True)
class Hide:
    """A sprite taken off, as ``hide`` ``image`` (``with`` its
    transition, None for none)."""

    image: str
    with_: str | None = None


@dataclass(frozen=True)
class Pause:
    """A wait: for a click (``seconds`` None), or a hold of ``seconds``,
    as ``pause`` and ``pause N`` make."""

    seconds: float | None = None


@dataclass(frozen=True)
class Video:
    """A video played full screen, as the ``movie`` statement's file."""

    file: str


Event = Line | Show | Hide | Sound | Clear | Pause | Video


@dataclass
class StatementHook:
    """A loaded statement hook."""

    spec: str                       # MODULE:FUNC as given
    func: Callable[[dict[str, Any]], Any]
    sha256: str                     # of the module's source file
    module: Any
    # BOXES as the module gives them (checked), bubble files under game/.
    boxes: dict[str, dict[str, Any]] = field(default_factory=dict)
    # TEXT_TAGS as the module gives it (checked): custom tag -> action.
    text_tags: dict[str, str | None] = field(default_factory=dict)

    def record(self) -> dict[str, str]:
        """The ledger's record of the hook."""
        return {"hook": self.spec, "hookSha256": self.sha256}

    def box_names(self) -> frozenset[str]:
        """The boxes a line may name."""
        return BUILT_IN_BOXES | frozenset(self.boxes)


def load_statement_hook(spec: str) -> StatementHook:
    """Import ``MODULE:FUNC`` and check its module's ``BOXES`` and
    ``TEXT_TAGS``; raises StatementHookError saying why it cannot."""
    try:
        module, func, sha256 = load_function(spec)
    except DecoderError as exc:
        raise StatementHookError(str(exc)) from exc
    boxes = getattr(module, "BOXES", None)
    table = getattr(module, "TEXT_TAGS", None)
    try:
        tags = check_table({} if table is None else table)
    except TextTagsError as exc:
        raise StatementHookError(str(exc)) from exc
    return StatementHook(spec, func, sha256, module,
                         check_boxes({} if boxes is None else boxes), tags)


def _schema_box_validator() -> Any:
    from jsonschema import Draft202012Validator

    from .paths import SCHEMA_FILE
    schema = json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))
    return Draft202012Validator({"$ref": "#/$defs/box",
                                 "$defs": schema["$defs"]})


def _relative_file(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip() or "\\" in value:
        return False
    path = PurePosixPath(value)
    return not path.is_absolute() and ".." not in path.parts


def check_boxes(boxes: Any) -> dict[str, dict[str, Any]]:
    """``boxes`` (a module's BOXES) when each is a box of the manifest's
    shape, each bubble file a path under game/; else StatementHookError
    naming the first problem."""
    if not isinstance(boxes, dict):
        raise StatementHookError(
            f"BOXES is {type(boxes).__name__}, not a dict of boxes")
    validator = None
    for name, box in boxes.items():
        where = f"BOXES[{name!r}]"
        if not isinstance(name, str) or not _ID_RE.fullmatch(name):
            raise StatementHookError(
                f"{where}: a box name is letters, digits, - and _, at "
                "most 64")
        if not isinstance(box, dict):
            raise StatementHookError(
                f"{where} is {type(box).__name__}, not a dict")
        probe = json.loads(json.dumps(box))
        bubbles = probe.get("bubbles")
        for side, bubble in (bubbles.items()
                             if isinstance(bubbles, dict) else ()):
            if isinstance(bubble, dict) and "file" in bubble:
                if not _relative_file(bubble["file"]):
                    raise StatementHookError(
                        f"{where}.bubbles.{side}.file: "
                        f"{bubble['file']!r} is not a path under the "
                        "game's game/ folder")
                bubble["file"] = _PLACEHOLDER_FILE
        validator = validator or _schema_box_validator()
        errors = sorted(validator.iter_errors(probe),
                        key=lambda e: list(e.absolute_path))
        if errors:
            path = "".join(f".{p}" if isinstance(p, str) else f"[{p}]"
                           for p in errors[0].absolute_path)
            raise StatementHookError(f"{where}{path}: {errors[0].message}")
    return boxes


def bubble_files(boxes: dict[str, dict[str, Any]]
                 ) -> list[tuple[str, str, str]]:
    """``(box, side, file)`` for each bubble of ``boxes``."""
    out = []
    for name, box in boxes.items():
        bubbles = box.get("bubbles") or {}
        for side in ("in", "out"):
            if isinstance(bubbles.get(side), dict):
                out.append((name, side, bubbles[side]["file"]))
    return out


def manifest_boxes(boxes: dict[str, dict[str, Any]],
                   shipped: dict[tuple[str, str], str | None]
                   ) -> dict[str, dict[str, Any]]:
    """``boxes`` as the manifest holds them: each bubble's file its
    shipped path (``shipped[(box, side)]``); a bubble whose picture did
    not ship is left out, its side drawn bare."""
    out: dict[str, dict[str, Any]] = {}
    for name, box in boxes.items():
        made = json.loads(json.dumps(box))
        bubbles = made.get("bubbles")
        if isinstance(bubbles, dict):
            for side in list(bubbles):
                path = shipped.get((name, side))
                if path is None:
                    del bubbles[side]
                else:
                    bubbles[side]["file"] = path
            if not bubbles:
                del made["bubbles"]
        out[name] = made
    return out


def split_statement(line: str, names: set[str]) -> tuple[str, str]:
    """``(name, rest)`` of a creator-defined statement's line: the longest
    registered name its words start with, and the rest of the line after
    it as written."""
    words = line.replace(":", " ").split()
    found = max((n for n in names
                 if words[:len(n.split())] == n.split()),
                key=lambda n: len(n.split()), default=words[0])
    rest = line
    for word in found.split():
        rest = rest.lstrip()[len(word):]
    return found, rest.strip()


def _one_line(text: str) -> str:
    lines = [part.strip() for part in str(text).splitlines() if part.strip()]
    return lines[0] if lines else ""


def _quoted(path: str) -> str:
    return '"' + path + '"'


def _box(at: str, box: Any, boxes: frozenset[str]) -> str | None:
    """An event's ``box``: None, or one of ``boxes``; else ValueError."""
    if box is not None and box not in boxes:
        raise ValueError(f"{at}: no box {box!r} (BOXES has "
                         + (", ".join(sorted(boxes - BUILT_IN_BOXES))
                            or "none") + "; nvl and text are the "
                         "converter's own)")
    return box


def _check(k: int, event: Any, boxes: frozenset[str]) -> Event | str:
    """Event ``k`` (from 1) of a return, read, or why it is not one."""
    at = f"event {k}"
    if not isinstance(event, dict):
        return f"{at} is {type(event).__name__}, not a dict"
    kind = event.get("kind")
    if kind not in _KEYS:
        return (f"{at}: kind {kind!r} is not line, show, hide, sound, "
                "stop, video, pause or clear")
    unknown = sorted(set(event) - _KEYS[kind], key=str)
    if unknown:
        return f"{at}: unknown key {unknown[0]!r} for a {kind}"

    def text_field(key: str, required: bool = False) -> str | None:
        value = event.get(key)
        if value is None and not required:
            return None
        if not isinstance(value, str) or not value.strip() \
                or "\n" in value or (key != "text" and '"' in value):
            raise ValueError(f"{at}: {key} must be a non-empty one-line "
                             "text" + ("" if key == "text" else
                                       " without a double quote"))
        return value

    try:
        if kind == "line":
            text = event.get("text")
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"{at}: text must be a non-empty text")
            if "speaker" in event and "name" in event:
                raise ValueError(f"{at}: give speaker or name, not both")
            speaker = event.get("speaker")
            if speaker is not None and (not isinstance(speaker, str)
                                        or not _SPEAKER_RE.fullmatch(
                                            speaker)):
                raise ValueError(f"{at}: speaker {speaker!r} is not a "
                                 "Character variable's name")
            name = event.get("name")
            if name is not None and (not isinstance(name, str)
                                     or "\n" in name):
                raise ValueError(f"{at}: name must be a one-line text")
            box = _box(at, event.get("box"), boxes)
            side = event.get("side")
            if side is not None and side not in ("in", "out"):
                raise ValueError(f"{at}: side must be 'in' or 'out'")
            clear = event.get("boxClear", False)
            if not isinstance(clear, bool):
                raise ValueError(f"{at}: boxClear must be true or false")
            if box is None and (side is not None or clear):
                raise ValueError(f"{at}: side and boxClear need a box")
            return Line(text, name if name is not None else speaker,
                        name is not None, box, side, clear)
        if kind == "show":
            if ("image" in event) == ("file" in event):
                raise ValueError(f"{at}: give image or file, one of them")
            scene = event.get("scene", False)
            if not isinstance(scene, bool):
                raise ValueError(f"{at}: scene must be true or false")
            image = text_field("image")
            rest = image if image is not None \
                else "expression " + _quoted(text_field("file", True))
            at_expr = text_field("at")
            if at_expr is not None:
                rest += f" at {at_expr}"
            with_expr = text_field("with")
            if with_expr is not None:
                rest += f" with {with_expr}"
            return Show(("scene " if scene else "show ") + rest, scene)
        if kind == "hide":
            return Hide(text_field("image", True), text_field("with"))
        if kind == "clear":
            box = _box(at, event.get("box"), boxes)
            if box is None:
                raise ValueError(f"{at}: a clear needs a box")
            return Clear(box)
        if kind == "pause":
            seconds = event.get("seconds")
            if seconds is not None and (
                    isinstance(seconds, bool)
                    or not isinstance(seconds, (int, float))
                    or not seconds > 0):
                raise ValueError(f"{at}: seconds must be a number above 0")
            return Pause(None if seconds is None else float(seconds))
        if kind == "video":
            return Video(text_field("file", True))
        channel = event.get("channel", "sound")
        if not isinstance(channel, str) or not _CHANNEL_RE.fullmatch(channel):
            raise ValueError(f"{at}: channel {channel!r} is not a channel "
                             "name")
        if kind == "stop":
            return Sound(f"stop {channel}")
        return Sound(f"play {channel} {_quoted(text_field('file', True))}")
    except ValueError as exc:
        return str(exc)


def call(hook: StatementHook, name: str, text: str, block: list[str],
         file: str, line: int, language: str | None = None
         ) -> list[Event] | str | None:
    """Ask ``hook`` what a statement shows: its events, None when it
    declines (the statement stays reported), or why it failed (one line:
    the exception it raised, or the first problem with its return)."""
    try:
        got = hook.func({"name": name, "text": text, "block": list(block),
                         "file": file, "line": line,
                         "language": language})
    except Exception as exc:  # noqa: BLE001 - reported, the run goes on
        why = _one_line(exc)
        return f"raised {type(exc).__name__}" + (f": {why}" if why else "")
    if got is None:
        return None
    if not isinstance(got, (list, tuple)):
        return f"returned {type(got).__name__}, not a list of events or None"
    events: list[Event] = []
    boxes = hook.box_names()
    for k, event in enumerate(got, start=1):
        read = _check(k, event, boxes)
        if isinstance(read, str):
            return f"returned {read}"
        events.append(read)
    return events


def failed_reason(hook: StatementHook, why: str) -> str:
    """The report of a statement the hook failed on."""
    return HOOK_FAILED.format(spec=hook.spec, why=why)
