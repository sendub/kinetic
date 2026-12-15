"""`renpy.movie_cutscene` calls (docs/plan.md Phase 61 item 14;
docs/extracting.md, "Cutscenes").

Ren'Py's ``renpy.movie_cutscene(filename, delay=None, loops=0,
stop_music=True)`` plays a movie full screen on the ``movie`` channel,
waits for it to end (or for ``delay`` seconds, or a click), stops it,
and goes back to the scene as it was. Read in Ren'Py 8.2.4's
``renpy/exports.py`` (the same in every bundled copy from 7.1 to 8.2):
the file plays ``loops + 1`` times (``loops=-1``: on a loop), and the
call returns, with no wait, when the channel stops (``delay`` None or
below 0, ``soundstopbehavior``) or after ``delay`` seconds (``delay``
above 0, ``pausebehavior``), or at a click. So only a movie on a loop
with no positive ``delay`` waits for the reader (docs/plan.md Phase 67
item 11b). This module is syntax only: it reads the calls in a `$`
line's or a `python:` block's code into a ``Cutscene`` (the file and
the video item fields the arguments map to) or the reason one is not
converted. kinetic_extract.parser makes each a
``video`` event; kinetic_extract.timeline lays it out as a video item
that does not carry on (``carries: false``).

The arguments:

- ``filename``: a string literal (either quote) is the file, found as
  other videos are; any other expression (a variable, an f-string, a
  concatenation) is reported, ``COMPUTED``.
- ``loops`` (extra plays): ``N`` > 0 is ``loopCount`` N + 1; -1 (loop
  until a click) is noted as not carried, and the video plays once.
- ``delay``: a number > 0 is ``holdSeconds`` (the cutscene ends after
  that long); any other is noted, and the cutscene ends with the movie
  (Ren'Py reads -1 as None).
- ``moves_on``: whether Ren'Py returns by itself, true unless ``loops``
  is -1 with no ``delay`` above 0. kinetic_extract.timeline gives the
  item ``moveOn: "media"`` then: it moves on when its counted passes
  end, or after its ``holdSeconds``.
- ``stop_music``: kept on the record; kinetic_extract.audio_ship gives
  the video's own sound ``duck: 0``, so the music is silent while it
  plays.

A literal argument the item cannot hold, or one given by an expression,
is noted on the item's ledger entry; the call still plays.
"""

from __future__ import annotations

import ast
import textwrap
from dataclasses import dataclass, field

__all__ = ["COMPUTED", "Cutscene", "NAME", "NESTED", "SKIPPED", "UNREAD",
           "Unread", "mentions", "read"]

NAME = "renpy.movie_cutscene"
_PARAMS = ("filename", "delay", "loops", "stop_music")

COMPUTED = (f"{NAME} of a file named by an expression: not converted (only "
            "a literal file name plays)")
NESTED = (f"{NAME} inside Python control flow or an expression: not "
          "converted")
UNREAD = f"{NAME} call not understood: not converted"
SKIPPED = f"{NAME} inside a skipped `{{opener}}` block: not converted"


@dataclass(frozen=True)
class Cutscene:
    """One call that plays: its ``file`` as written, the code's line it
    starts on (from 1), the video item's ``fields`` (``loopCount``,
    ``holdSeconds``), the ledger ``notes`` for the arguments not carried,
    ``stop_music``, and ``moves_on``, whether Ren'Py returns by itself
    (False only for a movie on a loop with no positive ``delay``, which
    waits for a click)."""

    file: str
    line: int
    fields: dict[str, float | int] = field(default_factory=dict)
    notes: tuple[str, ...] = ()
    stop_music: bool = True
    moves_on: bool = True


@dataclass(frozen=True)
class Unread:
    """A call that plays nothing: the code's line (from 1) and why."""

    line: int
    reason: str


def mentions(code: str) -> bool:
    """Whether ``code`` may call `renpy.movie_cutscene`."""
    return "movie_cutscene" in code


def read(code: str) -> list[Cutscene | Unread]:
    """The `renpy.movie_cutscene` calls of ``code`` (a `$` line's code,
    or a `python:` block's lines, indented or not), in order. A call is
    read where it stands as a statement of the code's top level, alone
    or as an assignment's value (`x = renpy.movie_cutscene(...)`); one
    anywhere else is ``NESTED``. Empty when the code calls none."""
    if not mentions(code):
        return []
    code = textwrap.dedent(code)
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return _line_by_line(code)
    found: list[Cutscene | Unread] = []
    for stmt in tree.body:
        call = _statement_call(stmt)
        if call is not None:
            found.append(_from_call(call))
            nested = [c for arg in [*call.args, *call.keywords]
                      for c in _calls_in(arg)]
        else:
            nested = list(_calls_in(stmt))
        found.extend(Unread(c.lineno, NESTED) for c in nested)
    return found


def _line_by_line(code: str) -> list[Cutscene | Unread]:
    """``read`` for code Python 3 cannot parse whole (a Python 2 block):
    each top-level line that mentions the call, on its own."""
    found: list[Cutscene | Unread] = []
    for n, line in enumerate(code.splitlines(), 1):
        if not mentions(line):
            continue
        if line[:1].isspace():
            found.append(Unread(n, NESTED))
            continue
        try:
            ast.parse(line)
        except SyntaxError:
            found.append(Unread(n, UNREAD))
            continue
        found.extend(
            Cutscene(got.file, n, got.fields, got.notes, got.stop_music,
                     got.moves_on)
            if isinstance(got, Cutscene) else Unread(n, got.reason)
            for got in read(line))
    return found


def _is_cutscene(node: ast.AST) -> bool:
    return isinstance(node, ast.Call) and _dotted(node.func) == NAME


def _statement_call(stmt: ast.stmt) -> ast.Call | None:
    """The call a top-level statement makes alone, or assigns."""
    value = stmt.value if isinstance(
        stmt, (ast.Expr, ast.Assign, ast.AnnAssign)) else None
    return value if value is not None and _is_cutscene(value) else None


def _calls_in(node: ast.AST) -> list[ast.Call]:
    return [n for n in ast.walk(node) if _is_cutscene(n)]


def _dotted(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        inner = _dotted(node.value)
        return f"{inner}.{node.attr}" if inner else ""
    return ""


def _from_call(call: ast.Call) -> Cutscene | Unread:
    if len(call.args) > len(_PARAMS) or any(
            isinstance(a, ast.Starred) for a in call.args) or any(
            kw.arg is None for kw in call.keywords):
        return Unread(call.lineno, UNREAD)
    args: dict[str, ast.expr] = dict(zip(_PARAMS, call.args))
    notes: list[str] = []
    for kw in call.keywords:
        if kw.arg in args or kw.arg not in _PARAMS:
            notes.append(f"argument `{kw.arg}` not carried: "
                         f"{NAME} takes no such argument")
            continue
        args[kw.arg] = kw.value
    file = _literal(args.get("filename"))
    if not isinstance(file, str) or not file:
        return Unread(call.lineno, COMPUTED)
    fields: dict[str, float | int] = {}
    loops = _literal(args.get("loops"), 0)
    if type(loops) is int and loops > 0:
        fields["loopCount"] = loops + 1
    elif loops != 0:
        notes.append(_not_carried("loops", args["loops"], loops, (
            "loops until a click; the video plays once" if loops == -1
            else "the video plays once")))
    delay = _literal(args.get("delay"))
    if isinstance(delay, (int, float)) and not isinstance(delay, bool) \
            and delay > 0:
        fields["holdSeconds"] = delay
    elif delay is not None:
        notes.append(_not_carried("delay", args["delay"], delay, (
            "Ren'Py reads a delay below 0 as None; the cutscene ends with "
            "the movie" if isinstance(delay, (int, float))
            and not isinstance(delay, bool) and delay < 0
            else "the cutscene ends with the movie")))
    stop = _literal(args.get("stop_music"), True)
    if not isinstance(stop, bool):
        notes.append(_not_carried("stop_music", args["stop_music"], stop,
                                  "read as True, Ren'Py's default"))
        stop = True
    # Ren'Py waits for a click only on a movie on a loop that no
    # positive `delay` ends (docs/plan.md Phase 67 item 11b).
    moves_on = loops != -1 or "holdSeconds" in fields
    return Cutscene(file, call.lineno, fields, tuple(notes), stop,
                    moves_on)


_EXPRESSION = object()


def _literal(node: ast.expr | None, default: object = None) -> object:
    """A literal argument's value, ``default`` when it is absent, and a
    marker for one given by an expression."""
    if node is None:
        return default
    try:
        return ast.literal_eval(node)
    except (ValueError, SyntaxError, TypeError):
        return _EXPRESSION


def _not_carried(name: str, node: ast.expr, value: object,
                 why: str) -> str:
    written = ast.unparse(node)
    if value is _EXPRESSION:
        return (f"{NAME} argument `{name}={written}` not carried: given by "
                f"an expression; {why.split('; ')[-1]}")
    return f"{NAME} argument `{name}={written}` not carried: {why}"
