"""The values a story's text shows (docs/plan.md Phase 60 item 9q;
docs/extracting.md, "Variables in text").

Ren'Py fills `[name]` in a line, a speaker's name, a menu's caption and
choices and an image's file name from the game's variables as it shows
them (kinetic_extract.interpolation). The converter fills a field where
it knows the value at that point, the same on every way the story can
reach it:

- **one value everywhere**: every place the script sets the variable
  (kinetic_extract.parser's assignment scan, every file) sets the same
  value, a literal or one worked out from such values: a `define` or
  `default` never changed, or changed only to that value;
- **the value where it is shown**: every place that sets it is one the
  story's flow runs and the converter reads (a `$` line, a `python:`
  block, a `define` or `default`), so its value at each statement is
  worked out along the walk's program (kinetic_extract.flow._program,
  with those lines in it), as Ren'Py would run it: from `label start`,
  through jumps, calls and their returns, into each choice of a menu and
  each arm of an `if` the values do not rule out; where two ways meet
  with different values the value is unknown there;
- a **Character** shows its name (Ren'Py's ``Character.__str__``), its
  own fields filled in turn;
- **`renpy.input(...)`** gives its `default=`, what a reader who presses
  Enter gets; with none (or an empty one) it is what the reader types,
  which the converter does not know, unless the script then puts a value
  in its place (`if not name: name = "Ann"`, `name.strip() or "Ann"`);
  an `input` bound to the variable on a screen keeps its value, which
  Enter keeps too;
- `_("text")` and `__("text")` are the text, translated in each
  language from its `strings` block (Phase 68 item 4: a field showing a
  `_()` text, as a menu choice's text is), as written where there is no
  translation;
- (item 9q2) a store function the converter can run (Functions) runs
  where the story calls it, and what it sets is known when every mention
  of it is such a call; a dict or list changed by a key worked out has
  that value; an object a class makes (`define c = Person("Ann")`) has
  the attributes its `__init__` gives it when nothing else writes them
  (Objects); an `if` chain the walk does not convert is read as the
  Python it runs (parser._chain_code), an arm holding a jump, a menu or
  a loop leaving what it sets unknown; Ren'Py's own `_in_replay` and
  `main_menu` are as for a reader of a new game (RENPY_NEW_GAME);
- (Phase 61 item 9) `_return` is, on each route of a choice made on a
  screen, the value that route's buttons return (one value, else
  unknown), so a copy of it (`$ x = _return`) is known there; a called
  label's return, a `call screen` the converter does not convert or a
  call it does not follow leaves it unknown (RETURN_UNKNOWN);
- (Phase 64 item 14) an object of a subclass of `ADVCharacter` is a
  Character, and a property gives what it returns (Objects); a call of
  the game's function in an `init python` assignment runs as in a
  `define`; `Character(kind=x)` starts from a Character x;
- (Phase 64 item 14b) a Character says whether it speaks in NVL mode
  (CharacterValue.nvl), an object of a subclass of `NVLCharacter` one;
  a dict made and filled key by key at init (`chars = {}` then
  `chars["a"] = ...`, `chars.update(...)`) has its parts
  (Values._filled_at_init), and `d.update(...)` changes a dict with
  parts worked out wherever it runs;
- (Phase 68 item 3) `getattr(persistent, 'NAME', DEFAULT)` is
  `persistent.NAME` where that is known, DEFAULT where nothing has set
  the field yet on any way there (a first playthrough: _Absent) or the
  script never sets it, else unknown; a field so read with a default is
  followed along the story, never one value everywhere.

A value is a plain literal (text, a number, True, False or None, or a
list, tuple or dict of them), a CharacterValue, a Typed (what the reader
types) or a Translated text. Anything else (a function the converter
does not run, a loop, a screen action, a value set somewhere the flow
does not run) is an interpolation.Unknown with the reason, which the
build ledger and `kinetic report` give.
"""

from __future__ import annotations

import ast
import copy
import heapq
import re
import warnings
from dataclasses import dataclass, field, replace
from typing import Any, Callable

from . import conditions, interpolation
from .interpolation import Unknown

# Why a value is unknown (the ledger's words).
NEVER_SET = "is never set by the script"
DIFFERS = "differs on the ways the story reaches this point"
TYPED = "is what the reader types (renpy.input with no default)"
NOT_REACHED = "is unknown here: the walk does not reach this point from " \
              "label start"
UNSET = "is not set yet on a way the story reaches this point"
OBJECT = "is an attribute of an object the converter does not read"
SKIPPED = ("is set in a block the walk does not read (a jump, a menu or a "
           "loop in an if the walk does not convert)")
# `_return` (Phase 61 item 9): known on each route of a choice made on a
# screen (the value its buttons return), unknown wherever else a screen,
# a called label or a call the walk does not follow may set it.
RETURN = "_return"
HANDED = ("is set as the story runs, before a label the game's code jumps "
          "to")
RETURN_UNKNOWN = conditions.RETURNED + ", which the converter does not " \
    "know here"
# parser._chain_code's mark of a statement it does not read.
CHAIN_SKIP = "__kinetic_skip__"
# Ren'Py's own variables as they are for a reader playing a new game (not
# a replay from a gallery, not at the main menu), when the script never
# sets them (item 9q2): `if _in_replay:` blocks never run.
RENPY_NEW_GAME: dict[str, Any] = {"_in_replay": None, "main_menu": False}
# Ren'Py's labels that run before label start, whose lines may set what
# the story shows though the walk never reads them.
BEFORE_START = frozenset({"splashscreen", "before_main_menu", "main_menu"})
# The calls that make a Character, whose value shows its name.
CHARACTER_CALLS = frozenset({
    "Character", "DynamicCharacter", "ADVCharacter", "NVLCharacter",
    "renpy.character.Character", "renpy.Character"})
# A say statement's speaker that is a name or a dotted name, not an
# expression (`cast["a"]`).
_SPEAKER_NAME_RE = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*")
# Text methods worked out on a known text, keeping a Typed one typed.
_TEXT_METHODS = frozenset({
    "strip", "lstrip", "rstrip", "lower", "upper", "title", "capitalize",
    "casefold", "swapcase", "replace", "format", "zfill", "center",
    "ljust", "rjust", "startswith", "endswith", "isdigit", "isalpha",
    "isalnum", "isspace", "islower", "isupper", "istitle", "find",
    "count", "join", "removeprefix", "removesuffix"})
_SAFE_CALLS: dict[str, Callable[..., Any]] = {
    "str": str, "int": int, "float": float, "len": len, "bool": bool,
    "abs": abs, "min": min, "max": max, "round": round}
# How many steps the values' walk may take before it gives up (a story
# too large to follow: what is set as it runs is unknown).
CALL_VISITS_MAX = 3_000_000


@dataclass(frozen=True)
class CharacterValue:
    """A Character: interpolated, it shows its name, filled in. A
    Character made as the story runs (a class's `self.c = Character(name,
    color=color)`) keeps the colour arguments it was made with, worked
    out, as (keyword, text) pairs (item 9q3): its lines' speaker takes
    them, as a define's does (kinetic_extract.presentation). They play
    no part in comparing values. ``nvl``: whether it speaks in NVL mode
    (docs/plan.md Phase 64 item 14b), its lines in the built-in `nvl`
    box: an `NVLCharacter`, a Character whose `kind=` is one, an object
    of a subclass of `NVLCharacter`, a define parser.nvl_characters
    names. It plays no part in comparing values either."""

    name: str
    colors: tuple[tuple[str, str], ...] = field(default=(), compare=False)
    nvl: bool = field(default=False, compare=False)


class Typed(str):
    """What the reader types: renpy.input with no default (or an empty
    one), which shows nothing the converter knows."""


class Translated(str):
    """`__("text")`, or `_("text")` (docs/plan.md Phase 68 item 4): the
    text translated in the language shown, from its `strings` block; the
    text as written in the main language."""


class _Absent(Unknown):
    """A persistent field with no `default` that nothing has set yet on
    any way the story reaches a point (a first playthrough): unknown as
    any unset name is, but `getattr(persistent, 'NAME', DEFAULT)` gives
    DEFAULT there (docs/plan.md Phase 68 item 3). Met with any other
    value it is a plain Unknown(UNSET) (_meet)."""

    def __init__(self) -> None:
        super().__init__(UNSET)


def same(a: Any, b: Any) -> bool:
    """Whether two values are the same value (`1` is not `True`)."""
    if isinstance(a, Unknown) or isinstance(b, Unknown):
        return isinstance(a, Unknown) and isinstance(b, Unknown)
    return type(a) is type(b) and a == b


def dotted(node: ast.AST) -> str | None:
    """A name or dotted name as written (`store.x` is `x`), else None."""
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return None
    parts.append(node.id)
    parts.reverse()
    if parts[0] == "store" and len(parts) > 1:
        parts = parts[1:]
    return ".".join(parts)


def names_read(node: ast.AST) -> set[str]:
    """The names and dotted names an expression or code reads."""
    out: set[str] = set()

    def visit(n: ast.AST) -> None:
        if isinstance(n, (ast.Attribute, ast.Name)):
            name = dotted(n)
            if name is not None:
                if isinstance(getattr(n, "ctx", None), ast.Load):
                    out.add(name)
                return
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
            # `x.strip()` reads x, not a name `x.strip`.
            visit(n.func.value)
            for a in n.args:
                visit(a)
            for k in n.keywords:
                visit(k.value)
            return
        held = conditions.persistent_field(n)
        if held is not None:
            # `getattr(persistent, 'name', default)` reads the field and
            # its default (docs/plan.md Phase 68 item 3).
            out.add(held)
            for a in n.args[2:]:
                visit(a)
            return
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            for a in n.args:
                visit(a)
            for k in n.keywords:
                visit(k.value)
            return
        for child in ast.iter_child_nodes(n):
            visit(child)

    visit(node)
    return out


def names_set(node: ast.AST) -> set[str]:
    """The names and dotted names code sets (subscripts set their
    container)."""
    out: set[str] = set()
    for n in ast.walk(node):
        target = None
        if isinstance(n, (ast.Name, ast.Attribute, ast.Subscript)) \
                and isinstance(getattr(n, "ctx", None), (ast.Store, ast.Del)):
            target = n
        if target is None:
            continue
        while isinstance(target, ast.Subscript):
            target = target.value
        name = dotted(target)
        if name is not None:
            out.add(name)
    return out


_PARSED: dict[str, ast.AST | None] = {}


def parse_expr(text: str) -> ast.AST | None:
    """``text`` read as a Python expression (cached), else None."""
    if text not in _PARSED:
        try:
            _PARSED[text] = ast.parse(text.strip(), mode="eval").body
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            _PARSED[text] = None
    return _PARSED[text]


def text_fields(text: str | None) -> list[ast.AST]:
    """The expressions of ``text``'s interpolations, read: its `[`
    fields' and the names its `%(name)s` fields show (docs/plan.md Phase
    67 item 9b)."""
    if not text:
        return []
    out: list[ast.AST] = [ast.Name(name, ast.Load()) for name in
                          sorted(interpolation.percent_names(text))]
    if "[" not in text:
        return out
    for f in interpolation.fields(text):
        node = parse_expr(f.expr.strip().rstrip("="))
        if node is not None:
            out.append(node)
    return out


def _defaulted_fields(node: ast.AST) -> set[str]:
    """The persistent fields ``node`` reads with a default
    (`getattr(persistent, 'NAME', DEFAULT)`, docs/plan.md Phase 68 item
    3)."""
    out: set[str] = set()
    for n in ast.walk(node):
        held = conditions.persistent_field(n)
        if held is not None and len(n.args) == 3:
            out.add(held)
    return out


# --------------------------------------------------------------------------
# Working out a value
# --------------------------------------------------------------------------

Get = Callable[[str], Any]


def evaluate(node: ast.AST | None, get: Get) -> Any:
    """What the expression ``node`` gives with names read by ``get``, an
    Unknown when the converter cannot tell."""
    try:
        return _eval(node, get)
    except _Stop as stop:
        return stop.unknown
    except Exception as exc:  # noqa: BLE001 - Python on the game's values
        return Unknown(f"is worked out by code the converter cannot run "
                       f"({type(exc).__name__})")


class _Stop(Exception):
    def __init__(self, unknown: Unknown) -> None:
        self.unknown = unknown


def _known(value: Any) -> Any:
    if isinstance(value, Unknown):
        raise _Stop(value)
    return value


def _text(value: Any) -> str:
    if isinstance(value, CharacterValue):
        raise _Stop(Unknown("uses a Character as text"))
    return value


def _eval(node: ast.AST | None, get: Get) -> Any:
    if node is None:
        raise _Stop(Unknown("is set from code the converter cannot read"))
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (str, int, float, bool)) \
                or node.value is None:
            return node.value
        raise _Stop(Unknown("is set from a value the converter cannot show"))
    if isinstance(node, (ast.Name, ast.Attribute)):
        name = dotted(node)
        if name is not None:
            return _known(get(name))
        raise _Stop(Unknown(OBJECT))
    if isinstance(node, (ast.List, ast.Tuple)):
        items = [_known(_eval(e, get)) for e in node.elts]
        return items if isinstance(node, ast.List) else tuple(items)
    if isinstance(node, ast.Dict):
        if any(k is None for k in node.keys):
            raise _Stop(Unknown("is a dict the converter cannot read"))
        return {_known(_eval(k, get)): _known(_eval(v, get))
                for k, v in zip(node.keys, node.values)}
    if isinstance(node, ast.JoinedStr):
        out = []
        for part in node.values:
            if isinstance(part, ast.Constant):
                out.append(str(part.value))
            elif isinstance(part, ast.FormattedValue):
                value = _text(_known(_eval(part.value, get)))
                spec = _text(_eval(part.format_spec, get)) \
                    if part.format_spec is not None else ""
                if part.conversion == ord("r"):
                    value = repr(value)
                elif part.conversion == ord("s"):
                    value = str(value)
                out.append(format(value, spec))
        return "".join(out)
    if isinstance(node, ast.BoolOp):
        value = _known(_eval(node.values[0], get))
        for other in node.values[1:]:
            if isinstance(node.op, ast.Or) and value:
                return value
            if isinstance(node.op, ast.And) and not value:
                return value
            value = _known(_eval(other, get))
        return value
    if isinstance(node, ast.UnaryOp):
        value = _known(_eval(node.operand, get))
        if isinstance(node.op, ast.Not):
            return not value
        if isinstance(node.op, ast.USub):
            return -value
        if isinstance(node.op, ast.UAdd):
            return +value
        raise _Stop(Unknown("is set from an operator the converter skips"))
    if isinstance(node, ast.BinOp):
        left = _text(_known(_eval(node.left, get)))
        right = _text(_known(_eval(node.right, get)))
        ops = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b,
               ast.Mult: lambda a, b: a * b, ast.Div: lambda a, b: a / b,
               ast.FloorDiv: lambda a, b: a // b,
               ast.Mod: lambda a, b: a % b}
        op = ops.get(type(node.op))
        if op is None:
            raise _Stop(Unknown("is set from an operator the converter "
                                "skips"))
        if isinstance(node.op, ast.Mult) and any(
                isinstance(v, (str, list, tuple)) for v in (left, right)) \
                and any(isinstance(v, int) and v > 10_000
                        for v in (left, right)):
            raise _Stop(Unknown("is too long a text"))
        got = op(left, right)
        typed = isinstance(left, Typed) or isinstance(right, Typed)
        return Typed(got) if typed and isinstance(got, str) else got
    if isinstance(node, ast.Compare):
        left = _known(_eval(node.left, get))
        for op, comp in zip(node.ops, node.comparators):
            right = _known(_eval(comp, get))
            if not _compare(op, left, right):
                return False
            left = right
        return True
    if isinstance(node, ast.IfExp):
        test = _known(_eval(node.test, get))
        return _eval(node.body if test else node.orelse, get)
    if isinstance(node, ast.Subscript):
        value = _known(_eval(node.value, get))
        index = _known(_eval(node.slice, get))
        if isinstance(value, (str, list, tuple, dict)):
            return value[index]
        raise _Stop(Unknown("is a part of a value the converter cannot read"))
    if isinstance(node, ast.Slice):
        return slice(*(None if part is None else _known(_eval(part, get))
                       for part in (node.lower, node.upper, node.step)))
    if isinstance(node, ast.Call):
        return _call(node, get)
    raise _Stop(Unknown("is set from code the converter cannot read"))


def _compare(op: ast.cmpop, a: Any, b: Any) -> bool:
    if isinstance(op, ast.Eq):
        return a == b
    if isinstance(op, ast.NotEq):
        return a != b
    if isinstance(op, ast.Is):
        return a is b if b is None or a is None else a == b and type(a) \
            is type(b)
    if isinstance(op, ast.IsNot):
        return not _compare(ast.Is(), a, b)
    if isinstance(op, ast.In):
        return a in b
    if isinstance(op, ast.NotIn):
        return a not in b
    if isinstance(op, ast.Lt):
        return a < b
    if isinstance(op, ast.LtE):
        return a <= b
    if isinstance(op, ast.Gt):
        return a > b
    return a >= b


def _call(node: ast.Call, get: Get) -> Any:
    func = dotted(node.func) if isinstance(node.func, (ast.Name,
                                                        ast.Attribute)) \
        else None
    held = conditions.persistent_field(node)
    if held is not None:
        return _persistent(held, node.args[2:], get)
    functions = getattr(get, "functions", None)
    if functions is not None and func is not None and functions.pure(func):
        # The game's own function that sets nothing: what it returns.
        return _known(functions.value(func, node, get))
    if func in ("renpy.input", "renpy.exports.input"):
        default: ast.AST | None = None
        if len(node.args) > 1:
            default = node.args[1]
        for k in node.keywords:
            if k.arg == "default":
                default = k.value
        if default is None:
            return Typed("")
        value = _known(_eval(default, get))
        if isinstance(value, CharacterValue):
            raise _Stop(Unknown("starts the input with a Character"))
        text = str(value)
        return Typed(text) if not text or isinstance(value, Typed) else text
    if func in ("_", "_p", "__", "renpy.translate_string") \
            and len(node.args) == 1 and not node.keywords:
        value = _known(_eval(node.args[0], get))
        if func != "_" and func != "_p" and isinstance(value, str):
            return Translated(value)
        if func == "_" and type(value) is str:
            # A text marked for translation shows its translation in
            # each language where a field shows it (Phase 68 item 4).
            return Translated(value)
        return value
    if func in CHARACTER_CALLS:
        # A Character made as the story runs: its name, read as its
        # define's is (a dynamic one names a variable).
        name = node.args[0] if node.args else next(
            (k.value for k in node.keywords if k.arg == "name"), None)
        dynamic = func == "DynamicCharacter" or any(
            k.arg == "dynamic" and isinstance(k.value, ast.Constant)
            and k.value.value is True for k in node.keywords)
        value = _known(_eval(name, get)) if name is not None else None
        passed = _passed_keywords(node, get)
        kind = _character_kind(node, get)
        if name is None and "name" in passed:
            value = passed["name"]
        elif name is None and kind is not None:
            # No name: the kind's, as Ren'Py copies a kind's properties
            # (`Character(kind=self)`, Phase 64 item 14).
            value = kind.name
        if not isinstance(value, str) \
                or (dynamic and not value.isidentifier()):
            raise _Stop(Unknown("is a Character whose name the converter "
                                "cannot read"))
        colors = dict(kind.colors) if kind is not None else {}
        colors.update(_colour_arguments(node, get))
        return CharacterValue(f"[{value}]" if dynamic else value,
                              tuple(colors.items()),
                              _speaks_nvl(func, node, kind, get))
    if isinstance(node.func, ast.Attribute):
        method = node.func.attr
        if func in ("renpy.random.choice", "random.choice") \
                and len(node.args) == 1 and not node.keywords:
            # A cosmetic random choice takes its first value (docs/plan.md
            # Phase 68 item 11).
            pool = _known(_eval(node.args[0], get))
            if isinstance(pool, (list, tuple)) and pool:
                return pool[0]
        if func is not None and func.split(".", 1)[0] == "renpy":
            raise _Stop(Unknown(f"is set from a call to {func}"))
        holder = _known(_eval(node.func.value, get))
        if isinstance(holder, str) and method in _TEXT_METHODS:
            args = [_known(_eval(a, get)) for a in node.args]
            kwargs = {k.arg: _known(_eval(k.value, get))
                      for k in node.keywords if k.arg is not None}
            if method == "format":
                args = [str(a) if isinstance(a, Typed) else a for a in args]
                if any(isinstance(a, Typed) for a in args):
                    raise _Stop(Unknown(TYPED))
            got = getattr(str, method)(str(holder), *args, **kwargs)
            if isinstance(holder, Typed) and isinstance(got, str):
                return Typed(got)
            return got
        raise _Stop(Unknown(f"is set from a call to {func or method}"))
    if func in _SAFE_CALLS and not node.keywords:
        args = [_known(_eval(a, get)) for a in node.args]
        if any(isinstance(a, CharacterValue) for a in args):
            raise _Stop(Unknown("uses a Character as a value"))
        got = _SAFE_CALLS[func](*args)
        if isinstance(got, str) and any(isinstance(a, Typed) for a in args):
            return Typed(got)
        return got
    raise _Stop(Unknown(f"is set from a call to {func or 'a function'}"))


def _persistent(held: str, default: list[ast.expr], get: Get) -> Any:
    """`getattr(persistent, 'NAME'[, DEFAULT])` (docs/plan.md Phase 68
    item 3): the field ``held``'s value where it is known; DEFAULT where
    nothing has set the field yet on any way the story reaches this point
    (_Absent) or the script never sets it, as on a first playthrough (the
    game's author meant DEFAULT there; Ren'Py's empty persistent field
    is None); else unknown, as `persistent.NAME` is."""
    value = get(held)
    if isinstance(value, Unknown):
        if default and (isinstance(value, _Absent)
                        or value.reason == NEVER_SET):
            return _eval(default[0], get)
        raise _Stop(Unknown(f"is read from {held}, which {value.reason}"))
    return value


# A Character's colour arguments its speaker shows (presentation's
# _COLOR_KEYS).
COLOUR_ARGUMENTS = ("color", "who_color", "what_color")


def _colour_arguments(node: ast.Call, get: Get
                      ) -> tuple[tuple[str, str], ...]:
    """The colour arguments of a Character call worked out to texts
    (item 9q3), those of a `**kwargs` passed on too (Phase 64 item 14);
    one the converter cannot work out is left out, as an unreadable
    colour of a define is."""
    out: dict[str, str] = {}
    for key, value in _passed_keywords(node, get).items():
        if key in COLOUR_ARGUMENTS and type(value) is str:
            out[key] = value
    for k in node.keywords:
        if k.arg not in COLOUR_ARGUMENTS:
            continue
        try:
            value = _known(_eval(k.value, get))
        except _Stop:
            continue
        if type(value) is str:
            out[k.arg] = value
    return tuple(out.items())


def _passed_keywords(node: ast.Call, get: Get) -> dict[str, Any]:
    """The keywords a call passes on from dicts (`**kwargs`, a Character
    subclass's `__init__` passing its own on, Phase 64 item 14), those
    the converter can work out."""
    out: dict[str, Any] = {}
    for k in node.keywords:
        if k.arg is not None:
            continue
        try:
            value = _known(_eval(k.value, get))
        except _Stop:
            continue
        if isinstance(value, dict):
            out.update({key: v for key, v in value.items()
                        if isinstance(key, str)
                        and not isinstance(v, Unknown)})
    return out


def _speaks_nvl(func: str, node: ast.Call, kind: CharacterValue | None,
                get: Get) -> bool:
    """Whether a Character call makes an NVL-mode Character (Phase 64
    item 14b), as Ren'Py's classes do: an `NVLCharacter` is one, an
    `ADVCharacter` is not whatever its `kind=`; `Character(...)` is of
    its kind's class (Ren'Py's default kind `adv` when none), a kind the
    converter knows as a value or one parser.nvl_characters names
    (`kind=nvl`, a nameless NVL define), which Functions.nvl_kinds
    holds."""
    if func == "NVLCharacter":
        return True
    if func == "ADVCharacter":
        return False
    if kind is not None:
        return kind.nvl
    named = next((dotted(k.value) for k in node.keywords
                  if k.arg == "kind"), None)
    functions = getattr(get, "functions", None)
    return named is not None \
        and named in getattr(functions, "nvl_kinds", ())


def _character_kind(node: ast.Call, get: Get) -> CharacterValue | None:
    """A Character call's `kind=` when it is a Character the converter
    knows (`kind=self` in a Character subclass's property, Phase 64 item
    14), whose name and colours the new one starts from; else None."""
    for k in node.keywords:
        if k.arg == "kind":
            try:
                value = _known(_eval(k.value, get))
            except _Stop:
                return None
            return value if isinstance(value, CharacterValue) else None
    return None


def run_code(tree: ast.Module, env: dict[str, Any], get: Get,
             functions: "Functions | None" = None) -> dict[str, Any]:
    """``env`` (the tracked names' values) after the code ``tree`` runs;
    ``get`` reads a name outside it. Assignments and `if` statements run
    (an `if` the values cannot decide runs both ways, their values met),
    and `try` statements (a handler from the values before or after the
    body, met); a call of one of ``functions`` runs its body (item 9q2);
    any other statement makes what it sets unknown."""
    out = dict(env)
    _run(tree.body, out, get, functions)
    return out


class _Reader:
    """A name reader that also carries the game's functions, which a
    field or a value may call (item 9q2)."""

    def __init__(self, get: Get, functions: "Functions | None",
                 depth: int = 0) -> None:
        self.get, self.functions, self.depth = get, functions, depth

    def __call__(self, name: str) -> Any:
        return self.get(name)


def _updated(node: ast.AST, env: dict[str, Any], get: Get
             ) -> tuple[str, Any] | None:
    """What `d.update(...)` (Phase 64 item 14b) makes the dict ``d`` of
    ``env``, its name with it: the parts of one dict argument and of the
    keywords added, an Unknown when any is not known; None for any other
    statement."""
    if not isinstance(node, ast.Call) \
            or not isinstance(node.func, ast.Attribute) \
            or node.func.attr != "update" \
            or not isinstance(node.func.value, (ast.Name, ast.Attribute)):
        return None
    name = dotted(node.func.value)
    if name is None or name not in env or not isinstance(env[name], dict):
        return None
    if len(node.args) > 1 or any(isinstance(a, ast.Starred)
                                 for a in node.args) \
            or any(k.arg is None for k in node.keywords):
        return name, Unknown("is changed in place by a method")
    added: dict[Any, Any] = {}
    for part in node.args:
        value = evaluate(part, get)
        if not isinstance(value, dict):
            return name, Unknown("is changed in place by a method")
        added.update(value)
    added.update({k.arg: evaluate(k.value, get) for k in node.keywords})
    out = env[name]
    for key, value in added.items():
        out = _set_item(out, key, value)
    return name, out


def _set_item(container: Any, key: Any, value: Any) -> Any:
    """A copy of ``container`` with its part ``key`` set to ``value``,
    an Unknown when either is not known (a dict by a key, a list by an
    index it has)."""
    if isinstance(container, Unknown):
        return container
    if isinstance(key, Unknown) or isinstance(value, Unknown):
        return Unknown("is changed by a key or to a value the converter "
                       "does not know")
    try:
        hash(key)
    except TypeError:
        return Unknown("is changed by a key the converter cannot read")
    if isinstance(container, dict):
        return {**container, key: value}
    if isinstance(container, list) and type(key) is int \
            and -len(container) <= key < len(container):
        out = list(container)
        out[key] = value
        return out
    return Unknown("is changed in a part the converter cannot read")


def _run(body: list[ast.stmt], env: dict[str, Any], get: Get,
         functions: "Functions | None" = None, depth: int = 0) -> None:
    def read(name: str) -> Any:
        return env[name] if name in env else get(name)

    reader = _Reader(read, functions, depth)
    for stmt in body:
        if isinstance(stmt, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            value_node = stmt.value
            targets = stmt.targets if isinstance(stmt, ast.Assign) \
                else [stmt.target]
            if value_node is None:
                continue
            if isinstance(stmt, ast.AugAssign):
                value_node = ast.BinOp(stmt.target, stmt.op, stmt.value)
                ast.copy_location(value_node, stmt)
                # The target read as a value.
                value_node.left = _load(stmt.target)
            called = functions.called(value_node) if functions is not None \
                and isinstance(stmt, ast.Assign) else None
            if called is not None:
                value, after = functions.run(called, value_node, env, get,
                                             depth)
                env.update(after)
            else:
                value = evaluate(value_node, reader)
            for target in targets:
                name = dotted(target) if isinstance(
                    target, (ast.Name, ast.Attribute)) else None
                if name is not None:
                    if name in env:
                        env[name] = value
                    continue
                holder = dotted(target.value) if isinstance(
                    target, ast.Subscript) and isinstance(
                    target.value, (ast.Name, ast.Attribute)) else None
                if holder is not None and holder in env:
                    # A part of a dict or list by a key worked out.
                    env[holder] = _set_item(
                        env[holder], evaluate(target.slice, reader), value)
                    continue
                for other in names_set(target):
                    if other in env:
                        env[other] = Unknown(
                            "is set by code the converter cannot read")
        elif isinstance(stmt, ast.If):
            test = evaluate(stmt.test, reader)
            if not isinstance(test, Unknown):
                _arm(stmt.body if test else stmt.orelse, env, get,
                     functions, depth)
                continue
            yes, no = dict(env), dict(env)
            _arm(stmt.body, yes, get, functions, depth)
            _arm(stmt.orelse, no, get, functions, depth)
            for name in env:
                env[name] = yes[name] if same(yes[name], no[name]) \
                    else _shown_alike(yes[name], no[name])
        elif isinstance(stmt, ast.Try):
            # The body may stop at any statement into a handler: a
            # handler starts from the values before or after it, met.
            before = dict(env)
            _run(stmt.body, env, get, functions, depth)
            done = dict(env)
            _run(stmt.orelse, done, get, functions, depth)
            ways = [done]
            for handler in stmt.handlers:
                start = {name: before[name] if same(before[name], env[name])
                         else _shown_alike(before[name], env[name])
                         for name in env}
                _run(handler.body, start, get, functions, depth)
                ways.append(start)
            for name in env:
                met = ways[0][name]
                for other in ways[1:]:
                    if not same(met, other[name]):
                        met = _shown_alike(met, other[name])
                env[name] = met
            _run(stmt.finalbody, env, get, functions, depth)
        elif isinstance(stmt, (ast.Expr, ast.Pass, ast.Global,
                               ast.Nonlocal, ast.Import, ast.ImportFrom)):
            called = functions.called(stmt.value) if functions is not None \
                and isinstance(stmt, ast.Expr) else None
            if called is not None:
                # A call of the game's own function: its body run.
                _value, after = functions.run(called, stmt.value, env, get,
                                              depth)
                env.update(after)
            elif isinstance(stmt, ast.Expr) and (
                    got := _updated(stmt.value, env, reader)) is not None:
                # A dict's `update`, its parts worked out (item 14b).
                env[got[0]] = got[1]
            elif isinstance(stmt, ast.Expr):
                # A method that changes a value in place.
                for n in ast.walk(stmt):
                    if isinstance(n, ast.Call) and isinstance(
                            n.func, ast.Attribute):
                        holder = n.func.value
                        while isinstance(holder, ast.Subscript):
                            holder = holder.value
                        name = dotted(holder) if isinstance(
                            holder, (ast.Name, ast.Attribute)) else None
                        if name in env and not isinstance(env[name], str):
                            env[name] = Unknown(
                                "is changed in place by a method")
        else:
            for name in names_set(stmt):
                if name in env:
                    env[name] = Unknown(
                        "is set in a loop or a block the converter does "
                        "not run")


def _skips(body: list[ast.stmt]) -> bool:
    """Whether an `if` chain's arm (parser._chain_code) holds a statement
    the converter does not read (parser.CHAIN_SKIP)."""
    if not body:
        return False
    got = getattr(body[0], "_kinetic_skips", None)
    if got is None:
        got = any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                  and n.func.id == CHAIN_SKIP
                  for stmt in body for n in ast.walk(stmt))
        body[0]._kinetic_skips = got   # type: ignore[attr-defined]
    return got


def _arm(body: list[ast.stmt], env: dict[str, Any], get: Get,
         functions: "Functions | None", depth: int) -> None:
    """An `if` statement's arm run: one holding a statement the converter
    does not read (a jump, a menu, a loop of a skipped `if` chain) may
    set anything it sets, unknown after it."""
    if not _skips(body):
        _run(body, env, get, functions, depth)
        return
    changed: set[str] = set()
    for stmt in body:
        changed |= names_set(stmt)
        for n in ast.walk(stmt):
            # A method that changes a value in place.
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
                holder = n.func.value
                while isinstance(holder, ast.Subscript):
                    holder = holder.value
                name = dotted(holder) if isinstance(
                    holder, (ast.Name, ast.Attribute)) else None
                if name is not None:
                    changed.add(name)
    for name in changed:
        if name in env:
            env[name] = Unknown(SKIPPED)


def _load(node: ast.AST) -> ast.AST:
    """A copy of a target ``node`` read as a value."""
    if isinstance(node, ast.Name):
        return ast.Name(node.id, ast.Load())
    if isinstance(node, ast.Attribute):
        return ast.Attribute(_load(node.value), node.attr, ast.Load())
    if isinstance(node, ast.Subscript):
        return ast.Subscript(_load(node.value), node.slice, ast.Load())
    return node


def modelled_lines(tree: ast.Module) -> set[int]:
    """The line numbers of the statements run_code runs (assignments,
    `if` and `try` statements, their blocks in turn, and a skipped `if`
    chain's blocks it reads as setting what they set): a variable set on
    any other line is set where the converter does not follow."""
    out: set[int] = set()

    def visit(body: list[ast.stmt]) -> None:
        for stmt in body:
            if isinstance(stmt, ast.While) and isinstance(
                    stmt.test, ast.Call) and isinstance(
                    stmt.test.func, ast.Name) \
                    and stmt.test.func.id == CHAIN_SKIP:
                out.add(stmt.lineno)
                visit(stmt.body)
                continue
            if isinstance(stmt, (ast.Assign, ast.AnnAssign, ast.AugAssign,
                                 ast.Expr, ast.Pass)):
                out.update(range(stmt.lineno,
                                 (stmt.end_lineno or stmt.lineno) + 1))
            elif isinstance(stmt, ast.If):
                out.update(range(stmt.lineno, stmt.test.end_lineno
                                 or stmt.lineno + 1))
                out.add(stmt.lineno)
                visit(stmt.body)
                visit(stmt.orelse)
            elif isinstance(stmt, ast.Try):
                out.add(stmt.lineno)
                visit(stmt.body)
                for handler in stmt.handlers:
                    out.add(handler.lineno)
                    visit(handler.body)
                visit(stmt.orelse)
                visit(stmt.finalbody)

    visit(tree.body)
    return out


def parse_code(text: str) -> ast.Module | None:
    """``text`` read as Python statements (a `$` line without its `$`),
    else None."""
    if text.lstrip().startswith("$"):
        code = text.lstrip()[1:].strip()
    else:
        # A block's lines as written, dedented by the least indent.
        lines = text.split("\n")
        indents = [len(line) - len(line.lstrip(" \t"))
                   for line in lines if line.strip()]
        cut = min(indents) if indents else 0
        code = "\n".join(line[cut:] if line.strip() else ""
                         for line in lines)
    return _parse_quietly(code)


# --------------------------------------------------------------------------
# The game's own functions and classes (item 9q2)
# --------------------------------------------------------------------------

# How deep a function's call of another is followed: deeper, what it
# sets is unknown.
CALL_DEPTH_MAX = 6
_FUNCTION = "is set by a function the converter does not follow"


@dataclass
class Function:
    """A function of the store the converter runs where it is called: a
    `def` at the top level of an `init python` block, with plain
    parameters, whose body is assignments, `if` and `try` statements,
    calls and `global` declarations, a `return` only at its end."""

    name: str
    params: list[str]
    defaults: dict[str, ast.AST]
    body: list[ast.stmt]
    returns: ast.AST | None
    local: set[str]          # its own names: parameters and names it sets
    pure: bool               # sets nothing outside itself
    source: str              # "game/x.rpy:12", its `def` line
    last: int                # its last line's number
    # A Character subclass's `__init__`'s `**kwargs` (Phase 64 item 14):
    # the keywords no parameter takes, as a dict.
    kwarg: str | None = None


_STATEMENTS = (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.If, ast.Try,
               ast.Expr, ast.Pass, ast.Global)


def _plain_body(body: list[ast.stmt]) -> bool:
    for stmt in body:
        if not isinstance(stmt, _STATEMENTS):
            return False
        if isinstance(stmt, ast.If) and not (_plain_body(stmt.body)
                                             and _plain_body(stmt.orelse)):
            return False
        if isinstance(stmt, ast.Try) and not (
                _plain_body(stmt.body) and _plain_body(stmt.orelse)
                and _plain_body(stmt.finalbody)
                and all(_plain_body(h.body) for h in stmt.handlers)):
            return False
    return True


def read_function(node: ast.FunctionDef, source: str, last: int,
                  method: bool = False, kwargs: bool = False
                  ) -> Function | None:
    """``node`` as a Function, None when the converter cannot run it (a
    decorator, `*args`, `**kw` unless ``kwargs``, keyword-only
    parameters, a loop, a `return` before its end, a nested definition,
    a lambda, `yield`)."""
    args = node.args
    if node.decorator_list or args.vararg or (args.kwarg and not kwargs) \
            or args.kwonlyargs or args.posonlyargs:
        return None
    params = [a.arg for a in args.args]
    if method:
        if not params:
            return None
        params = params[1:]
    body = list(node.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(
            body[0].value, ast.Constant) and isinstance(
            body[0].value.value, str):
        body = body[1:]   # its docstring
    returns = None
    if body and isinstance(body[-1], ast.Return):
        returns = body[-1].value
        body = body[:-1]
    if not _plain_body(body):
        return None
    for n in ast.walk(node):
        if isinstance(n, (ast.Lambda, ast.NamedExpr, ast.Yield,
                          ast.YieldFrom, ast.Await, ast.Nonlocal)) \
                or (n is not node and isinstance(
                    n, (ast.FunctionDef, ast.AsyncFunctionDef,
                        ast.ClassDef))):
            return None
    declared = {name for n in ast.walk(node) if isinstance(n, ast.Global)
                for name in n.names}
    stored = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)
              and isinstance(n.ctx, (ast.Store, ast.Del))}
    stored |= {h.name for n in ast.walk(node) if isinstance(n, ast.Try)
               for h in n.handlers if h.name}
    local = (stored - declared) | set(params)
    kwarg = args.kwarg.arg if args.kwarg else None
    if kwarg is not None:
        local.add(kwarg)
    if method:
        local.add(node.args.args[0].arg)
    writes_outside = bool(declared) or any(
        isinstance(n, (ast.Attribute, ast.Subscript))
        and isinstance(n.ctx, (ast.Store, ast.Del)) for n in ast.walk(node))
    # A call made for what it does may change what it reads.
    calls = any(isinstance(n, ast.Expr) for stmt in body
                for n in ast.walk(stmt))
    defaults = dict(zip(reversed([a.arg for a in args.args]),
                        reversed(args.defaults)))
    return Function(node.name, params, defaults, body, returns, local,
                    not writes_outside and not calls, source, last, kwarg)


class Functions:
    """The store's functions the converter runs (Function), by name: a
    name defined once, by a `def` the converter can run, and never set
    as a variable. ``placed`` names those whose every mention in the
    scripts is a call the values' walk runs, so what they set is set
    there alone (Values._placed). ``nvl_kinds`` names the Characters a
    `kind=` makes NVL-mode ones (parser.nvl_characters, given by Values;
    Phase 64 item 14b)."""

    nvl_kinds: frozenset[str] = frozenset()

    def __init__(self, parses: list[tuple[str, Any]],
                 variables: dict[str, Any]) -> None:
        self.table: dict[str, Function] = {}
        self.placed: set[str] = set()
        seen: dict[str, int] = {}
        found: dict[str, Function | None] = {}
        for _rel, parsed in parses:
            for d in getattr(parsed, "py_defs", []):
                if d.kind != "def":
                    continue
                seen[d.name] = seen.get(d.name, 0) + 1
                found[d.name] = None if d.decorated else _function_of(d)
        for name, fn in found.items():
            if fn is not None and seen[name] == 1 and name not in variables \
                    and name not in _SAFE_CALLS:
                self.table[name] = fn
        self.refs: dict[str, int] = dict(getattr(
            parses[0][1], "function_refs", {}) if parses else {})

    def called(self, node: ast.AST | None) -> Function | None:
        """The function a call ``node`` runs, None for any other."""
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            return self.table.get(node.func.id)
        return None

    def pure(self, name: str) -> bool:
        fn = self.table.get(name)
        return fn is not None and fn.pure

    def _bind(self, fn: Function, node: ast.Call, read: Get
              ) -> dict[str, Any] | None:
        if any(isinstance(a, ast.Starred) for a in node.args) or any(
                k.arg is None for k in node.keywords) \
                or len(node.args) > len(fn.params):
            return None
        reader = _Reader(read, self)
        out: dict[str, Any] = {}
        extra: dict[str, Any] = {}
        for name, arg in zip(fn.params, node.args):
            out[name] = evaluate(arg, reader)
        for k in node.keywords:
            if k.arg not in fn.params and fn.kwarg is not None \
                    and k.arg not in extra:
                extra[k.arg] = evaluate(k.value, reader)
                continue
            if k.arg not in fn.params or k.arg in out:
                return None
            out[k.arg] = evaluate(k.value, reader)
        if fn.kwarg is not None:
            out[fn.kwarg] = extra
        for name in fn.params:
            if name not in out:
                if name not in fn.defaults:
                    return None
                out[name] = evaluate(fn.defaults[name], reader)
        return out

    def run(self, fn: Function, node: ast.Call, env: dict[str, Any],
            get: Get, depth: int = 0) -> tuple[Any, dict[str, Any]]:
        """What the call ``node`` of ``fn`` returns, and the values of
        ``env``'s names after it: its body run with its parameters bound,
        its own names apart."""
        def read(name: str) -> Any:
            return env[name] if name in env else get(name)

        bound = self._bind(fn, node, read) if depth < CALL_DEPTH_MAX \
            else None
        if bound is None:
            unknown = Unknown(_FUNCTION + f" ({fn.name})")
            return unknown, {name: unknown for name in env
                             if name not in fn.local}
        inner = dict(env)
        for name in fn.local:
            inner[name] = Unknown(UNSET)
        inner.update(bound)
        _run(fn.body, inner, get, self, depth + 1)
        value = None
        if fn.returns is not None:
            value = evaluate(fn.returns, _Reader(
                lambda name: inner[name] if name in inner else get(name),
                self, depth + 1))
            if isinstance(value, Unknown):
                value = Unknown(f"is set from a call to {fn.name}, whose "
                                f"value {value.reason}")
        return value, {name: inner[name] for name in env
                       if name not in fn.local}

    def value(self, name: str, node: ast.Call, get: Get) -> Any:
        """What a call of the function ``name`` that sets nothing
        returns, read in a field or a value."""
        depth = getattr(get, "depth", 0)
        value, _after = self.run(self.table[name], node, {}, get, depth)
        return value

    @staticmethod
    def sites(tree: ast.Module, table: dict[str, Function]
              ) -> dict[str, int]:
        """The calls of ``table``'s functions code ``tree`` runs, by name:
        a statement of a call, or an assignment of one, where run_code
        runs them."""
        out: dict[str, int] = {}

        def visit(body: list[ast.stmt]) -> None:
            for stmt in body:
                value = stmt.value if isinstance(stmt, (ast.Expr,
                                                        ast.Assign)) \
                    else None
                if isinstance(value, ast.Call) and isinstance(
                        value.func, ast.Name) and value.func.id in table:
                    out[value.func.id] = out.get(value.func.id, 0) + 1
                if isinstance(stmt, ast.If):
                    # Not an arm run_code reads as setting what it sets.
                    for arm in (stmt.body, stmt.orelse):
                        if not _skips(arm):
                            visit(arm)
                elif isinstance(stmt, ast.Try):
                    visit(stmt.body)
                    for handler in stmt.handlers:
                        visit(handler.body)
                    visit(stmt.orelse)
                    visit(stmt.finalbody)

        visit(tree.body)
        return out


@dataclass
class _Class:
    name: str
    init: Function | None
    init_self: str            # its __init__'s first parameter's name
    init_sets: set[str]       # attributes its __init__ sets on itself
    other_sets: set[str]      # attributes its other methods set
    usable: bool
    # Phase 64 item 14: its base classes as written; its `@property`
    # methods (None for one the converter cannot run) with their first
    # parameter's name; whether it is a Character (a subclass of
    # ADVCharacter, through the game's own classes), and for one, whether
    # its `__init__` calls ADVCharacter's (a Character's own name).
    bases: list[str] = field(default_factory=list)
    properties: dict[str, tuple[Function | None, str]] = field(
        default_factory=dict)
    character: bool = False
    init_calls_base: bool = False
    has_init: bool = False    # it defines an `__init__`, read or not
    nvl: bool = False         # a subclass of NVLCharacter (item 14b)


# Ren'Py's namespaces, whose attributes are no object's of a class.
_NAMESPACES = frozenset({"config", "build", "gui", "style", "preferences",
                         "_preferences", "renpy", "persistent", "store",
                         "audio", "achievement", "updater", "layeredimage"})
# Ren'Py's Character classes, which a game's class may subclass (Phase 64
# item 14): its objects are Characters, NVL-mode ones for NVLCharacter's
# (item 14b).
NVL_BASES = frozenset({"NVLCharacter", "renpy.character.NVLCharacter"})
CHARACTER_BASES = frozenset({"ADVCharacter", "renpy.character.ADVCharacter"}
                            ) | NVL_BASES
# The attribute a Character subclass's object holds its own Character in,
# set where its `__init__` calls ADVCharacter's.
_OWN_CHARACTER = "__kinetic_character__"


def _base_init_call(stmt: ast.stmt, me: str, bases: list[str]
                    ) -> ast.Call | None:
    """The Character a statement of a Character subclass's `__init__`
    makes when it calls its base class's (`super().__init__(name,
    **kwargs)`, `super(Cls, self).__init__(...)`, `Base.__init__(self,
    ...)`), as a `Character(...)` call of the same arguments; else
    None."""
    if not isinstance(stmt, ast.Expr) or not isinstance(stmt.value,
                                                        ast.Call):
        return None
    call = stmt.value
    func = call.func
    if not isinstance(func, ast.Attribute) or func.attr != "__init__":
        return None
    args = list(call.args)
    holder = func.value
    if isinstance(holder, ast.Call) and isinstance(holder.func, ast.Name) \
            and holder.func.id == "super":
        pass
    elif dotted(holder) in bases and args and isinstance(
            args[0], ast.Name) and args[0].id == me:
        args = args[1:]
    else:
        return None
    made = ast.Call(ast.Name("Character", ast.Load()), args,
                    list(call.keywords))
    return ast.copy_location(made, call)


class Objects:
    """The attributes of objects a store class makes (item 9q2): `define
    c = Person("Ann")` (or `default`), the class defined once at the top
    level of an `init python` block, with no base class, decorator or
    attribute hooks; `[c.name]` is what its `__init__` sets `self.name`
    to, run with the call's arguments, when nothing else ever writes an
    attribute of that name (its other methods, `c.name = ...`, a
    screen's `SetField`, `setattr`), and no line writes attributes the
    converter cannot name (`setattr` of a computed name, `__dict__`).

    Phase 64 item 14: an `@property` gives what it returns, worked out
    from the object's attributes; and a subclass of `ADVCharacter` or
    (item 14b) `NVLCharacter`, an NVL-mode one, (directly or through the
    game's own such classes) makes a Character,
    named as ADVCharacter names it from the call's arguments, or from
    those its `__init__` passes on to ADVCharacter's, its `name` that
    Character's name (``character``)."""

    def __init__(self, parses: list[tuple[str, Any]], values: "Values"
                 ) -> None:
        self.values = values
        self.classes: dict[str, _Class] = {}
        self.ranges: dict[str, list[tuple[int, int]]] = {}
        self.writes: dict[str, list[tuple[str, str]]] = {}
        self.dynamic = False
        self.based: set[str] = set()
        self._made: dict[str, dict[str, Any] | None] = {}
        self._props: dict[tuple[str, str], Any] = {}
        seen: dict[str, int] = {}
        for _rel, parsed in parses:
            self.dynamic = self.dynamic or bool(
                getattr(parsed, "dynamic_attrs", []))
            for holder, attr, source in getattr(parsed, "attr_writes", []):
                self.writes.setdefault(attr, []).append((holder, source))
            for d in getattr(parsed, "py_defs", []):
                if d.kind != "class":
                    continue
                seen[d.name] = seen.get(d.name, 0) + 1
                rel, _sep, _line = d.source.rpartition(":")
                self.ranges.setdefault(rel, []).append(
                    (d.line, d.line + d.text.count("\n")))
                got = self._read(d)
                if got is not None:
                    self.classes[d.name] = got
        for name, count in seen.items():
            if count != 1:
                self.classes.pop(name, None)
        for name in list(self.classes):
            self._inherit(name, set())

    def _read(self, d: Any) -> _Class | None:
        tree = _parse_quietly(d.text)
        if tree is None or len(tree.body) != 1 \
                or not isinstance(tree.body[0], ast.ClassDef):
            return None
        node = tree.body[0]
        bases = [dotted(b) or "" for b in node.bases]
        self.based.update(bases)
        usable = not d.decorated and not node.decorator_list \
            and not node.keywords and all(b == "object" for b in bases)
        character = len(bases) == 1 and bases[0] in CHARACTER_BASES
        derived = len(bases) == 1 and not character and bases[0] != "object"
        if (character or derived) and not d.decorated \
                and not node.decorator_list and not node.keywords:
            # A Character subclass, or a class of the game's that may be
            # one (_inherit decides).
            usable = True
        init: Function | None = None
        init_self = "self"
        init_sets: set[str] = set()
        other_sets: set[str] = set()
        properties: dict[str, tuple[Function | None, str]] = {}
        calls_base = has_init = False
        for item in node.body:
            if not isinstance(item, ast.FunctionDef):
                continue
            me = item.args.args[0].arg if item.args.args else "self"
            sets = {n.attr for n in ast.walk(item)
                    if isinstance(n, ast.Attribute)
                    and isinstance(n.ctx, (ast.Store, ast.Del))
                    and isinstance(n.value, ast.Name) and n.value.id == me}
            if len(item.decorator_list) == 1 and isinstance(
                    item.decorator_list[0], ast.Name) \
                    and item.decorator_list[0].id == "property" \
                    and not item.name.startswith("__"):
                # What it returns, read where the object's attribute is.
                plain = copy.copy(item)
                plain.decorator_list = []
                last = d.line + (item.end_lineno or 1) - 1
                properties[item.name] = (
                    read_function(plain, d.source, last, method=True), me)
                other_sets |= sets
                continue
            if item.name in ("__getattr__", "__getattribute__",
                             "__setattr__", "__init_subclass__",
                             "__new__") or item.decorator_list:
                usable = False
            if item.name == "__init__":
                has_init = True
                last = d.line + (item.end_lineno or 1) - 1
                kwargs = character or derived
                if kwargs:
                    # Its call of ADVCharacter's `__init__` sets the
                    # object's own Character.
                    body = []
                    for stmt in item.body:
                        made = _base_init_call(stmt, me, bases)
                        if made is not None and not calls_base:
                            calls_base = True
                            stmt = ast.copy_location(ast.Assign(
                                [ast.Attribute(ast.Name(me, ast.Load()),
                                               _OWN_CHARACTER, ast.Store())],
                                made), stmt)
                        body.append(stmt)
                    item = copy.copy(item)
                    item.body = body
                    ast.fix_missing_locations(item)
                    if calls_base:
                        sets.add(_OWN_CHARACTER)
                init = read_function(item, d.source, last, method=True,
                                     kwargs=kwargs)
                init_self, init_sets = me, sets
            else:
                other_sets |= sets
        return _Class(d.name, init, init_self, init_sets, other_sets, usable,
                      bases, properties, character, calls_base, has_init,
                      character and bases[0] in NVL_BASES)

    def _inherit(self, name: str, seen: set[str]) -> _Class | None:
        """``name``'s class with what it inherits from the game's own
        Character subclass it derives from: that class's `__init__` when
        it has none, its properties and the attributes its methods set. A
        class deriving from any other class is not one the converter
        reads."""
        cls = self.classes.get(name)
        if cls is None or cls.character or not cls.bases \
                or cls.bases == ["object"] or len(cls.bases) != 1:
            return cls
        parent = None
        if cls.bases[0] not in seen:
            parent = self._inherit(cls.bases[0], seen | {name})
        if parent is None or not parent.character:
            cls.usable = False
            return cls
        cls.character = True
        cls.nvl = parent.nvl
        cls.usable = cls.usable and parent.usable
        if not cls.has_init:
            cls.init, cls.init_self = parent.init, parent.init_self
            cls.init_sets = set(parent.init_sets)
            cls.init_calls_base = parent.init_calls_base
            cls.has_init = parent.has_init
        cls.properties = {**parent.properties, **cls.properties}
        cls.other_sets = cls.other_sets | parent.other_sets
        return cls

    def _in_class(self, source: str) -> bool:
        rel, _sep, line = source.rpartition(":")
        n = int(line) if line.isdigit() else -1
        return any(lo <= n <= hi for lo, hi in self.ranges.get(rel, ()))

    def character(self, root: str) -> CharacterValue | None:
        """The Character the object ``root`` is, when its class is a
        Character subclass the converter reads (Phase 64 item 14), else
        None."""
        if self.dynamic or "." in root:
            return None
        made = self._made.get(root, 0)
        if made == 0:
            made = self._made[root] = self._make(root)
        if made is None:
            return None
        value = made.get(_OWN_CHARACTER)
        return value if isinstance(value, CharacterValue) else None

    def attribute(self, var: str) -> Any:
        """The value of ``var`` (`c.name`) an object's class gives it,
        None when the converter does not know it."""
        root, _sep, attr = var.partition(".")
        if "." in attr or self.dynamic or not attr:
            return None
        made = self._made.get(root, 0)
        if made == 0:
            made = self._made[root] = self._make(root)
        if made is None:
            return None
        cls = self.classes[made["__class__"]]
        if attr in cls.properties:
            value = self._property(root, made, cls, attr)
        else:
            if attr not in made or attr == _OWN_CHARACTER \
                    or attr in cls.other_sets:
                return None
            for holder, source in self.writes.get(attr, []):
                if holder in ("self", cls.init_self) \
                        and self._in_class(source):
                    continue   # set by a class on its own objects
                if holder.split(".", 1)[0] in _NAMESPACES:
                    continue   # `define config.name = ...`: no object's
                return None
            value = made[attr]
        if value is None or isinstance(value, (Unknown, Typed, list, dict,
                                               tuple)):
            return None
        return value

    def _property(self, root: str, made: dict[str, Any], cls: _Class,
                  attr: str) -> Any:
        """What the property ``attr`` of the object ``root`` returns: its
        body run with the object's attributes (Phase 64 item 14), its
        first parameter the object itself (a Character subclass's own
        Character: `Character(..., kind=self)`)."""
        key = (root, attr)
        if key in self._props:
            return self._props[key]
        self._props[key] = None   # a property reading itself
        fn, me = cls.properties[attr]
        if fn is None or fn.params:
            return None
        functions = self.values.functions or Functions([], {})

        def get(name: str) -> Any:
            if name.startswith(me + "."):
                got = self.attribute(root + name[len(me):])
                return got if got is not None else Unknown(
                    OBJECT + f" ({root})")
            return self.values._constant_get(name)

        env: dict[str, Any] = {name: Unknown(UNSET) for name in fn.local}
        own = made.get(_OWN_CHARACTER)
        env[me] = own if isinstance(own, CharacterValue) \
            else Unknown(OBJECT + f" ({root})")
        _run(fn.body, env, get, functions, 1)
        value = None
        if fn.returns is not None:
            value = evaluate(fn.returns, _Reader(
                lambda name: env[name] if name in env else get(name),
                functions, 1))
        self._props[key] = value
        return value

    def _make(self, root: str) -> dict[str, Any] | None:
        values = self.values
        sets = values._sets_of(root)
        if not sets or any(a.op not in ("define", "default") for a in sets) \
                or len({a.value.strip() for a in sets}) != 1:
            return None
        node = parse_expr(sets[0].value)
        if not isinstance(node, ast.Call) or not isinstance(node.func,
                                                            ast.Name):
            return None
        cls = self.classes.get(node.func.id)
        if cls is None or not cls.usable \
                or (cls.name in self.based and not cls.character):
            return None
        functions = values.functions or Functions([], {})
        out: dict[str, Any] = {"__class__": cls.name}
        if cls.character and not cls.has_init:
            # ADVCharacter's own `__init__`: the call names the Character.
            made = ast.copy_location(ast.Call(
                ast.Name("Character", ast.Load()), list(node.args),
                list(node.keywords)), node)
            out[_OWN_CHARACTER] = evaluate(made, _Reader(
                values._constant_get, functions))
        elif cls.init is None or (cls.character
                                  and not cls.init_calls_base):
            return None
        else:
            env: dict[str, Any] = {f"{cls.init_self}.{a}": Unknown(UNSET)
                                   for a in cls.init_sets}
            _value, after = functions.run(cls.init, node, env,
                                          values._constant_get)
            for a in cls.init_sets:
                out[a] = after.get(f"{cls.init_self}.{a}", Unknown(UNSET))
        own = out.get(_OWN_CHARACTER)
        if cls.character and isinstance(own, CharacterValue):
            # Its class's mode, whatever kind it was made with (item 14b):
            # an object of a subclass of NVLCharacter speaks in NVL mode.
            own = out[_OWN_CHARACTER] = replace(own, nvl=cls.nvl)
        if cls.character and isinstance(own, CharacterValue) \
                and "name" not in out:
            # ADVCharacter's `self.name`.
            out["name"] = own.name
        return out


def _file_of(source: str) -> str:
    return source.rpartition(":")[0]


def _parse_quietly(text: str) -> ast.Module | None:
    """``text`` read as Python statements, None when it is not; Python's
    warnings on the game's code (an escape it does not know) unshown."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            return ast.parse(text, mode="exec")
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            return None


def _line(source: str) -> int:
    line = source.rpartition(":")[2]
    return int(line) if line.isdigit() else -1


def _function_locals(parses: list[tuple[str, Any]]
                     ) -> dict[str, list[tuple[int, int, set[str]]]]:
    """Each file's store functions and methods (FileParse.py_defs): their
    lines and the names that are their own (parameters and names they
    set, not declared `global`)."""
    out: dict[str, list[tuple[int, int, set[str]]]] = {}
    for _r, parsed in parses:
        for d in getattr(parsed, "py_defs", []):
            tree = _parse_quietly(d.text)
            if tree is None:
                continue
            for node in ast.walk(tree):
                if not isinstance(node, ast.FunctionDef):
                    continue
                declared = {name for n in ast.walk(node)
                            if isinstance(n, ast.Global) for name in n.names}
                names = {n.id for n in ast.walk(node)
                         if isinstance(n, ast.Name)
                         and isinstance(n.ctx, ast.Store)}
                names |= {a.arg for a in node.args.args + node.args.kwonlyargs}
                lo = d.line + node.lineno - 1
                hi = d.line + (node.end_lineno or node.lineno) - 1
                out.setdefault(_file_of(d.source), []).append(
                    (lo, hi, names - declared))
    return out


def _function_of(d: Any) -> Function | None:
    tree = _parse_quietly(d.text)
    if tree is None or len(tree.body) != 1 \
            or not isinstance(tree.body[0], ast.FunctionDef):
        return None
    last = d.line + (tree.body[0].end_lineno or 1) - 1
    return read_function(tree.body[0], d.source, last)


# --------------------------------------------------------------------------
# The story's values
# --------------------------------------------------------------------------

class Scope:
    """The values at one point of the story: ``resolve(expr)`` answers a
    field's expression (interpolation.substitute's resolver)."""

    def __init__(self, values: "Values", env: dict[str, Any] | None
                 ) -> None:
        self.values = values
        self.env = env

    def get(self, name: str) -> Any:
        values = self.values
        got = self._get(name)
        if name in values.given and isinstance(got, (Unknown, Typed)):
            # A value the reader gave for one the converter does not know.
            return values.given[name]
        return got

    def _get(self, name: str) -> Any:
        values = self.values
        if name in values.constants:
            return values.constants[name]
        if name in values.tracked:
            if self.env is None:
                return Unknown(NOT_REACHED)
            return self.env.get(name, Unknown(UNSET))
        why = values.why.get(name)
        return why if why is not None else Unknown(values.reason_for(name))

    def resolve(self, expr: str) -> Any:
        node = parse_expr(expr)
        if node is None:
            return Unknown("is no expression the converter reads")
        return evaluate(node, _Reader(self.get, self.values.functions))

    def shown(self, value: Any, depth: int = 0,
              translate: Callable[[str], str] | None = None) -> Any:
        """The text ``value`` shows (a Character its name, filled in), an
        Unknown when the converter cannot tell."""
        if isinstance(value, Unknown):
            return value
        if isinstance(value, Typed):
            return Unknown(TYPED)
        if isinstance(value, Translated):
            return translate(str(value)) if translate is not None \
                else str(value)
        if isinstance(value, CharacterValue):
            if depth >= interpolation.DEPTH_MAX:
                return Unknown("names itself too deep")
            name = value.name
            if isinstance(name, Translated) and translate is not None:
                # `Character(__("Ann"))` (Phase 64 item 14): its name in
                # the language shown.
                name = translate(str(name))
            got = self.fill(name, translate, depth + 1)
            if got.kept:
                return Unknown(got.kept[0][1])
            return got.text
        if isinstance(value, str):
            return value
        return str(value)

    def fill(self, text: str, translate: Callable[[str], str] | None = None,
             depth: int = 0, percent: bool = False) -> interpolation.Filled:
        """``text`` with its fields filled from these values, with
        ``percent`` its `%(name)s` fields first (a line's or a menu's
        text: interpolation.percent_fill)."""
        return interpolation.substitute(
            text, self.resolve, translate,
            lambda v, d: self.shown(v, d, translate), depth, percent)


class Values:
    """Every value the story's texts show, worked out once per run
    (docs/plan.md Phase 60 item 9q): ``at(event)`` and ``at_menu(record)``
    give the Scope at a statement and at a menu (its choices and caption);
    ``scope(None)`` a point the walk does not reach from label start.
    ``given`` maps names to values a reader supplies for those the
    converter does not know (`--values`), never in place of a known
    one. ``nvl`` names the Characters that speak in NVL mode
    (parser.nvl_characters), whose values say so (Phase 64 item
    14b)."""

    def __init__(self, parses: list[tuple[str, Any]],
                 characters: dict[str, str],
                 image_defs: dict[str, tuple[str, Any]] | None = None,
                 start_label: str | None = None,
                 nameless: set[str] | None = None,
                 given: dict[str, Any] | None = None,
                 nvl: set[str] | None = None,
                 names: set[str] | None = None) -> None:
        self.parses = parses
        self.characters = characters
        self.nameless = nameless or set()
        self.nvl = frozenset(nvl or ())
        self.given = given or {}
        self.constants: dict[str, Any] = {}
        self.tracked: set[str] = set()
        self.why: dict[str, Unknown] = {}
        self._at: dict[int, int] = {}
        self._menus: dict[int, int] = {}
        self._in: list[dict[str, Any] | None] = []
        self._envs: dict[tuple[Any, ...], dict[str, Any]] = {}
        self.note: str | None = None
        # Every name a text reads, and those their values read.
        self.names: set[str] = set()
        self._assignments: dict[str, list[conditions.Assignment]] = {}
        self.functions: Functions | None = None
        # Each file's function and class lines (_at_init), when needed;
        # the dicts filled at init the walk tracks, as init leaves them.
        self._code_ranges: dict[str, list[tuple[int, int]]] | None = None
        self._filled: dict[str, dict[Any, Any]] = {}
        # ``names``: those names alone, not the texts' (a timer's
        # variable, kinetic_extract.flow.add_timeouts).
        wanted = set(names) if names is not None \
            else self._wanted(image_defs or {})
        if not wanted:
            return
        self._assignments = self._gather()
        self.functions = Functions(parses, self._assignments)
        self.functions.nvl_kinds = self.nvl
        self._objects = Objects(parses, self)
        for name, value in RENPY_NEW_GAME.items():
            if not self._sets_of(name):
                self.constants[name] = value
        self._start_label = start_label
        self._classify(wanted)
        if self.tracked:
            self._walk(start_label)

    # -- what the texts show ---------------------------------------------

    def _wanted(self, image_defs: dict[str, tuple[str, Any]]) -> set[str]:
        texts: list[str] = []
        speakers: set[str] = set()

        def events(stream: list[Any]) -> None:
            for event in stream:
                if event.kind == "dialogue":
                    texts.append(event.text)
                    if event.speaker_named and event.speaker:
                        texts.append(event.speaker)
                    elif event.speaker:
                        # A speaker variable may hold a text by then.
                        speakers.add(event.speaker)
                elif event.kind == "visual":
                    texts.extend(t for t in (event.name, event.asset) if t)
                flow = event.flow
                if flow is not None:
                    for body in flow.bodies:
                        events(body)
        for _rel, parsed in self.parses:
            events(parsed.events)
            for record in parsed.menus:
                texts.extend(record.choices)
                texts.extend(record.whole_choices)
                texts.extend(t for t in (record.caption, record.prompt,
                                         record.caption_speaker) if t)
        texts.extend(self.characters.values())
        for _tag, value in image_defs.values():
            if isinstance(value, str):
                texts.append(value)
                texts.extend(m.group(1) for m in re.finditer(
                    r'"([^"\n]*\[[^"\n]*)"', value))
            else:
                texts.extend(getattr(value, "refs", []) or [])
                # A layered image's conditions (docs/plan.md Phase 64 item
                # 9), read where its sprite shows.
                texts.extend(f"[{cond}]" for cond in
                             getattr(value, "conditions", []) or [])
                for frame in getattr(value, "frames", []) or []:
                    ref = getattr(frame, "ref", None)
                    if isinstance(ref, str):
                        texts.append(ref)
        out: set[str] = set()
        for text in texts:
            for node in text_fields(text):
                out |= names_read(node)
        # A speaker set only by its Character's define needs no walk.
        out |= {name for name in speakers
                if any(a.op not in ("define", "default")
                       for a in self._all_sets(name))}
        # A dotted speaker no Character define names (`c.c "Hello."`) is
        # what Ren'Py's say statement evaluates (item 9q3): an object's
        # attribute, a Character or a text.
        out |= {name for name in speakers
                if "." in name and name not in self.characters
                and f"character.{name}" not in self.characters
                and name not in self.nameless}
        # A name no Character define names, set otherwise (`define d =
        # Voiced("Dan")`, `ann = person("Ann")`), and an expression
        # (`cast["a"]`): what they hold (Phase 64 item 14).
        for name in speakers:
            if _SPEAKER_NAME_RE.fullmatch(name):
                if "." not in name and name not in self.characters \
                        and f"character.{name}" not in self.characters \
                        and name not in self.nameless \
                        and self._all_sets(name):
                    out.add(name)
                continue
            node = parse_expr(name)
            if node is not None:
                out |= names_read(node)
        return out

    def _all_sets(self, var: str) -> list[conditions.Assignment]:
        if not self.parses:
            return []
        return self.parses[0][1].known_variables.get(var, [])

    def _gather(self) -> dict[str, list[conditions.Assignment]]:
        """Every place the script sets each name: the assignment scan's,
        the dotted names', and a Character's define."""
        out: dict[str, list[conditions.Assignment]] = {}
        if self.parses:
            for var, sets in self.parses[0][1].known_variables.items():
                out[var] = list(sets)
        for _rel, parsed in self.parses:
            for a in parsed.attribute_sets:
                out.setdefault(a.var, []).append(a)
        # A collection's parts set (`$ names["mc"] = "Ann"`) set it too
        # (item 9q2: before, its first value showed after them), but not
        # a function's own collection of that name.
        own = _function_locals(self.parses)
        for var in [v for v in out if v.endswith(conditions.ITEMS)]:
            name = var[:-len(conditions.ITEMS)]
            sets = [a for a in out[var] if not any(
                lo <= _line(a.source) <= hi and name in names
                for lo, hi, names in own.get(_file_of(a.source), ()))]
            if sets:
                out.setdefault(name, []).extend(sets)
        return out

    def _sets_of(self, var: str) -> list[conditions.Assignment]:
        return [a for a in self._assignments.get(var, [])
                if not (a.op == "screen" and a.value == "input")]

    # -- one value, or worked out along the story -------------------------

    def _value_of(self, a: conditions.Assignment, get: Get) -> Any:
        """What one assignment sets, worked out alone, else an Unknown."""
        if a.op in conditions.UNREAD_OPS or a.op == "screen":
            if a.op == "python" and a.value:
                return self._python_value(a, get)
            return Unknown(conditions.UNREAD_OPS.get(
                a.op, "is set by a screen action").format(value=a.value)
                + f" (at {a.source})")
        if a.op not in ("=", "define", "default"):
            return Unknown(f"is changed with {a.op} (at {a.source})")
        node = parse_expr(a.value)
        if isinstance(node, ast.Call) and dotted(node.func) \
                in CHARACTER_CALLS:
            if a.var in self.nameless:
                return Unknown("is a Character with no name")
            name = self.characters.get(a.var)
            return Unknown("is a Character whose name the converter "
                           "cannot read") if name is None \
                else CharacterValue(name, nvl=a.var in self.nvl)
        return evaluate(node, _Reader(get, self.functions))

    def _python_value(self, a: conditions.Assignment, get: Get) -> Any:
        tree = parse_code(a.value)
        if tree is None or len(tree.body) != 1 or not isinstance(
                tree.body[0], ast.Assign) or len(tree.body[0].targets) != 1:
            return Unknown(f"is set in Python code (at {a.source})")
        # The game's own functions run (`ann = person("Ann")`, Phase 64
        # item 14), as in a `define`.
        return evaluate(tree.body[0].value, _Reader(get, self.functions))

    def _classify(self, wanted: set[str]) -> None:
        """Each name the texts read (and the names their values read): a
        constant, a tracked name, or unknown with why."""
        todo = list(wanted)
        seen: set[str] = set()
        # The persistent fields any line reads with a default (Phase 68
        # item 3).
        defaulted: set[str] = set()
        for sets in self._assignments.values():
            for a in sets:
                if "getattr" in a.value:
                    node = parse_code(a.value) if a.op == "python" \
                        else parse_expr(a.value)
                    if node is not None:
                        defaulted |= _defaulted_fields(node)
        for _pass in range(4):
            while todo:
                var = todo.pop()
                if var in seen:
                    continue
                seen.add(var)
                for a in self._sets_of(var):
                    node = parse_code(a.value) if a.op == "python" \
                        else parse_expr(a.value)
                    if node is not None:
                        todo.extend(names_read(node) - seen)
                name = self.characters.get(var)
                for node in text_fields(name):
                    todo.extend(names_read(node) - seen)
            # Constants first: every place sets one value, worked out
            # from other constants (a few rounds, for chains of defines).
            for _round in range(4):
                grew = False
                for var in sorted(seen):
                    if var in self.constants or (
                            var in defaulted and not any(
                                a.op in ("define", "default")
                                for a in self._sets_of(var))):
                        # A persistent field read with a default (Phase
                        # 68 item 3) is the default until it is set:
                        # followed along the story, not one value.
                        continue
                    got = self._constant(var)
                    if got is not None:
                        self.constants[var] = got
                        grew = True
                if not grew:
                    break
            # The names a constant's own fields read (an object's
            # Character, `Character("[mood] Bo")`, item 9q3) are read too.
            for var in sorted(seen):
                value = self.constants.get(var)
                text = value.name if isinstance(value, CharacterValue) \
                    else value if type(value) in (str, Translated) \
                    else None
                for node in text_fields(text):
                    todo.extend(names_read(node) - seen)
            if not todo:
                break
        self.names = seen
        placed = self._placed()
        self._graph()
        unread = self._unreached_labels()
        for var in sorted(seen):
            if var in self.constants:
                continue
            sets = self._sets_of(var)
            if not sets and var != RETURN:
                self.why[var] = Unknown(self.reason_for(var))
                continue
            root = var.split(".", 1)[0]
            if "." in var and root not in ("persistent",) \
                    and self._sets_of(root):
                self.why[var] = Unknown(OBJECT + f" ({root})")
                continue
            # A dict filled at init starts the story so (item 14b): those
            # lines are its define.
            filled = self._filled_at_init(var, sets)
            if filled is not None:
                self._filled[var] = filled
            off = next((a for a in sets
                        if a.op not in ("define", "default")
                        and a.source not in placed
                        and a.scope not in unread
                        and not (filled is not None and self._at_init(a))),
                       None)
            if off is not None:
                reason = (a_unread if (a_unread := off.unread()) else
                          "is set where the story's flow does not run "
                          "or the converter does not read")
                self.why[var] = Unknown(f"{reason} (at {off.source})")
                continue
            self.tracked.add(var)

    def _constant(self, var: str) -> Any:
        sets = self._sets_of(var)
        if not sets:
            # An attribute of an object a class makes (item 9q2).
            return self._objects.attribute(var) if "." in var else None
        if "." not in var:
            # An object of a Character subclass (Phase 64 item 14).
            made = self._objects.character(var)
            if made is not None:
                return made
        if any(a.var.endswith(conditions.ITEMS) for a in sets):
            # A dict filled key by key (Phase 64 item 14b), at init alone.
            return self._filled_at_init(var, sets) \
                if all(self._at_init(a) for a in sets) else None
        got: Any = None
        for k, a in enumerate(sets):
            value = self._value_of(a, self._constant_get)
            if isinstance(value, Unknown) or (k and not same(value, got)):
                return None
            got = value
        return got

    def _filled_at_init(self, var: str,
                        sets: list[conditions.Assignment]) -> Any:
        """The dict ``var`` as init leaves it when the game makes it and
        fills it by key there (Phase 64 item 14b): one `define` or `init
        python` assignment makes it (`chars = {}`), then lines after it at
        init, outside any label, function or class, set its parts
        (`chars["a"] = Character("Ann")`, `$ chars["b"] = ...` in an
        `init:` block, `chars.update({...})`), run in the order they are
        written (the files in the order read); else None. Its other
        ``sets`` are the story's, which the values' walk follows."""
        sets = [a for a in sets if self._at_init(a)]
        base = [a for a in sets if not a.var.endswith(conditions.ITEMS)]
        parts = [a for a in sets if a.var.endswith(conditions.ITEMS)]
        if len(base) != 1 or base[0].op not in ("define", "python") \
                or not parts:
            return None
        files = {rel: k for k, (rel, _p) in enumerate(self.parses)}

        def place(a: conditions.Assignment) -> tuple[int, int]:
            return files.get(_file_of(a.source), -1), _line(a.source)

        if any(place(a) <= place(base[0]) for a in parts):
            return None
        value = self._value_of(base[0], self._constant_get)
        for a in sorted(parts, key=place):
            tree = parse_code(a.value)
            if not isinstance(value, dict) or tree is None \
                    or len(tree.body) != 1:
                return None
            value = run_code(tree, {var: value}, self._constant_get,
                             self.functions)[var]
        return value if isinstance(value, dict) else None

    def _at_init(self, a: conditions.Assignment) -> bool:
        """Whether a line runs once at init: outside any label (its
        scope), function or class."""
        if a.scope is not None:
            return False
        if self._code_ranges is None:
            self._code_ranges = {
                rel: [(lo, hi) for lo, hi, _names in spans]
                for rel, spans in _function_locals(self.parses).items()}
            for rel, spans in self._objects.ranges.items():
                self._code_ranges.setdefault(rel, []).extend(spans)
        line = _line(a.source)
        return not any(lo <= line <= hi for lo, hi in
                       self._code_ranges.get(_file_of(a.source), ()))

    def _constant_get(self, name: str) -> Any:
        if name in self.constants:
            return self.constants[name]
        return Unknown("is not one value")

    def _unreached_labels(self) -> set[str | None]:
        """The labels the program never reaches from label start, whose
        lines cannot change what the story shows: neither a statement
        the walk reads nor one of Ren'Py's labels that run before label
        start (BEFORE_START)."""
        out: set[str | None] = set()
        for name, n in self._labels.items():
            if not self._reached[n] and name not in BEFORE_START \
                    and "." not in name:
                out.add(name)
        return out

    def reason_for(self, name: str) -> str:
        root = name.split(".", 1)[0]
        if root in ("persistent",) and "." in name:
            return NEVER_SET
        if "." in name and self._assignments.get(root):
            return OBJECT + f" ({root})"
        if root in ("renpy", "config", "preferences", "_preferences"):
            return "is Ren'Py's own state"
        return NEVER_SET

    def _placed(self) -> set[str]:
        """The sources of the lines the values' walk runs: `$` lines and
        the statements of `python:` blocks that run_code runs."""
        from .flow import _program
        ops, labels = _program(self.parses, sets=True, assigns=True)
        self._ops, self._labels = ops, labels
        self._code: dict[int, ast.Module | None] = {}
        placed: set[str] = set()
        functions = self.functions
        table = functions.table if functions is not None else {}
        sites: dict[str, int] = {}
        for n, op in enumerate(ops):
            if op.kind != "set" or op.event is None:
                continue
            event = op.event
            tree = parse_code(event.text) if event.text else None
            self._code[n] = tree
            if tree is None:
                continue
            if table:
                for name, count in Functions.sites(tree, table).items():
                    sites[name] = sites.get(name, 0) + count
            rel, _sep, line = event.source.rpartition(":")
            if event.code_line:
                for k in modelled_lines(tree):
                    placed.add(f"{rel}:{event.code_line + k - 1}")
            elif modelled_lines(tree):
                placed.add(event.source)
        # A function every mention of which is a call the walk runs sets
        # what it sets there alone (item 9q2).
        for name, fn in table.items():
            if functions.refs.get(name, 0) == sites.get(name, 0):
                functions.placed.add(name)
                rel, _sep, line = fn.source.rpartition(":")
                placed.update(f"{rel}:{k}"
                              for k in range(int(line), fn.last + 1))
        return placed

    # -- the walk ----------------------------------------------------------

    def _graph(self) -> None:
        """Where each op of the values' program goes next (``_succ``, a
        call's callees in ``_callees``), and the ops reached from label
        start that way, calls going on after themselves too
        (``_reached``)."""
        ops, labels = self._ops, self._labels
        literals: set[str] = set().union(*(p.literals
                                           for _r, p in self.parses))
        named = [n for name, n in labels.items() if name in literals]
        # A computed jump or call goes to its own candidates and, through
        # one shared step (``hub``, past the program's ops), to every
        # label a string of the game names, as Resets reads them.
        hub = len(ops)
        succ: list[list[int]] = []
        callees: dict[int, list[int]] = {}
        for n, op in enumerate(ops):
            if op.kind in ("emit", "label", "set"):
                nexts = [n + 1]
            elif op.kind in ("jump", "call"):
                if op.target is None:
                    to = [labels[x] for x in [*op.candidates, *op.made]
                          if x in labels] + ([hub] if named else [])
                else:
                    to = [labels[op.target]] if op.target in labels else []
                nexts = list(dict.fromkeys(to))
                if op.kind == "call":
                    # A call of no label the walk knows goes on after it,
                    # as the walk does.
                    if nexts:
                        callees[n] = nexts
                    nexts = [] if nexts else [n + 1]
            elif op.kind == "goto":
                nexts = [op.to]
            elif op.kind == "fork":
                # A menu used up goes on past its statement (docs/plan.md
                # Phase 68 item 16b).
                nexts = list(op.alts) + ([n + 1] if op.falls_through
                                         else [])
            else:
                nexts = []
            succ.append([m for m in nexts if 0 <= m <= len(ops)])
            if op.event is not None:
                self._at[id(op.event)] = n
            if op.kind == "fork" and op.menu is not None:
                record = self.parses[op.file][1].menus[op.menu]
                self._menus[id(record)] = n
        succ.append(list(dict.fromkeys(named)))
        self._succ, self._callees = succ, callees
        start = labels.get(self._start_label or "start")
        seen = bytearray(len(succ))
        # Where the story starts: `start`, then each label a screen
        # starts it at that nothing before leads to (docs/plan.md Phase
        # 68 item 16d).
        self._given: set[int] = set()
        roots = [] if start is None else [start]
        if self._start_label is None and start is not None:
            from .flow import handed_starts, other_starts
            roots += [labels[name] for name, _source
                      in other_starts(self.parses, labels)]
            # Then the labels the game's own code is handed and jumps to
            # as the reader comes by (item 16e): what the story changes
            # by then is not known.
            self._given = {labels[one.label] for one
                           in handed_starts(self.parses, labels)} - {
                               *roots}
            roots += sorted(self._given)
        self._starts: list[int] = []

        def start_at(root: int) -> None:
            if seen[root]:
                return
            self._starts.append(root)
            seen[root] = 1
            todo = [root]
            while todo:
                n = todo.pop()
                more = succ[n] + callees.get(n, []) + (
                    [n + 1] if n in callees else [])
                for m in more:
                    if m < len(seen) and not seen[m]:
                        seen[m] = 1
                        todo.append(m)

        for root in roots:
            start_at(root)
        if self._start_label is None and start is not None:
            from .flow import called_after
            for name in called_after(ops, labels, seen):
                self._given.add(labels[name])
                start_at(labels[name])
        self._reached = seen

    def _walk(self, start_label: str | None) -> None:
        ops, labels = self._ops, self._labels
        start = labels.get(start_label or "start")
        if start is None:
            for var in self.tracked:
                self.why[var] = Unknown("is set as the story runs, and "
                                        "there is no label start to "
                                        "follow it from")
            self.tracked = set()
            return
        succ, callees = self._succ, self._callees
        state = self._by_call(self._starts, succ, callees, self._initial())
        if state is None:
            for var in self.tracked:
                self.why[var] = Unknown("is set as the story runs, in a "
                                        "story too large to follow")
            self.tracked = set()
            self.note = "too large"
            return
        self._in = state

    def _step(self, n: int, env: dict[str, Any], succ: list[list[int]]
              ) -> list[tuple[int, dict[str, Any]]]:
        """Where op ``n`` goes next, each with the values there (a call's,
        return's or file end's next steps are the caller's)."""
        nexts = succ[n]
        if n >= len(self._ops):
            return [(m, env) for m in nexts]   # the computed targets' hub
        op = self._ops[n]
        if RETURN in env and _sets_return(op):
            env = self._one({**env, RETURN: Unknown(RETURN_UNKNOWN)})
        if op.kind == "set":
            tree = self._code.get(n)
            if tree is not None:
                env = self._one(run_code(tree, env, self._outside,
                                         self.functions))
            elif op.event is not None and op.event.name in env:
                env = self._one({**env, op.event.name: Unknown(
                    "is set by a line the converter cannot read")})
        elif op.kind == "fork" and op.menu is not None:
            record = self.parses[op.file][1].menus[op.menu]
            if record.condition is not None:
                nexts = self._arms(op, record, env, self._outside) or nexts
            elif record.screen is not None and RETURN in env:
                return [(m, self._returned(env, buttons))
                        for m, buttons in zip(op.alts,
                                              record.screen.routes)]
        return [(m, env) for m in nexts]

    def _returned(self, env: dict[str, Any], buttons: list[Any]
                  ) -> dict[str, Any]:
        """``env`` on a route of a choice made on a screen: `_return` the
        value its buttons return, unknown when they return several."""
        value = buttons[0].value
        if any(not same(b.value, value) for b in buttons):
            value = Unknown(DIFFERS)
        return self._one({**env, RETURN: value})

    def _one(self, env: dict[str, Any]) -> dict[str, Any]:
        """The one copy of ``env`` (values alike, alike in type): the
        walk then sees an unchanged value by identity."""
        key = tuple((type(v).__name__, v.reason if isinstance(v, Unknown)
                     else v if isinstance(v, (str, int, float, bool,
                                              type(None), CharacterValue))
                     else repr(v)) for v in env.values())
        return self._envs.setdefault(key, env)

    def _by_call(self, starts: list[int], succ: list[list[int]],
                 callees: dict[int, list[int]], init: dict[str, Any]
                 ) -> list[dict[str, Any] | None] | None:
        """The values before each op, every way from ``starts`` met, each
        label a `call` enters walked once per call (its `return` going
        back after that call alone: call strings of length one); None
        when that takes more than CALL_VISITS_MAX steps."""
        ops = self._ops
        top = -1
        state: list[dict[int, dict[str, Any]] | None] = [None] * len(succ)
        callers: dict[int, set[int]] = {}
        returned: dict[int, dict[str, Any]] = {}
        # The steps to take, earliest op first (the program's order is
        # mostly the story's), each once however often it changed.
        todo: list[tuple[int, int]] = []
        queued: set[tuple[int, int]] = set()

        def queue(m: int, ctx: int) -> None:
            if (m, ctx) not in queued:
                queued.add((m, ctx))
                heapq.heappush(todo, (m, ctx))

        def push(m: int, ctx: int, env: dict[str, Any]) -> None:
            at = state[m]
            if at is None:
                state[m] = {ctx: env}
                queue(m, ctx)
                return
            have = at.get(ctx)
            if have is None:
                at[ctx] = env
                queue(m, ctx)
            elif have is not env:
                merged = _meet(have, env)
                if merged is not have:
                    at[ctx] = self._one(merged)
                    queue(m, ctx)

        later = self._one({
            var: Unknown(HANDED) if any(
                a.op not in ("define", "default")
                for a in self._sets_of(var)) else value
            for var, value in init.items()}) if self._given else init
        for start in starts:
            push(start, top, later if start in self._given
                 else self._one(init))
        visits = 0
        while todo:
            n, ctx = heapq.heappop(todo)
            queued.discard((n, ctx))
            visits += 1
            if visits > CALL_VISITS_MAX:
                return None
            env = state[n][ctx]
            op = ops[n] if n < len(ops) else None
            if op is None:
                pass
            elif op.kind == "call" and n in callees:
                cont = n + 1
                seen = callers.setdefault(cont, set())
                if ctx not in seen:
                    seen.add(ctx)
                    if cont in returned:
                        push(cont, ctx, returned[cont])
                for t in callees[n]:
                    push(t, cont, env)
                continue
            elif op.kind in ("return", "end"):
                if ctx == top:
                    continue   # the story's end
                if RETURN in env:
                    # What the label returns, which is not followed.
                    env = self._one({**env, RETURN: Unknown(RETURN_UNKNOWN)})
                have = returned.get(ctx)
                merged = env if have is None else _meet(have, env)
                if merged is not have:
                    merged = returned[ctx] = self._one(merged)
                    for caller in callers.get(ctx, ()):
                        push(ctx, caller, merged)
                continue
            for m, after in self._step(n, env, succ):
                push(m, ctx, after)
        out: list[dict[str, Any] | None] = []
        for at in state[:len(ops)]:
            if at is None:
                out.append(None)
                continue
            envs = iter(at.values())
            met = next(envs)
            for other in envs:
                met = _meet(met, other)
            out.append(met)
        return out

    def _arms(self, op: Any, record: Any, env: dict[str, Any],
              get: Get) -> list[int]:
        """The arms of an `if` chain the values do not rule out."""
        heads = record.condition.heads
        out: list[int] = []

        def read(name: str) -> Any:
            return env[name] if name in env else get(name)

        for k, alt in enumerate(op.alts):
            head = heads[k] if k < len(heads) else ""
            m = re.match(r"(?:el)?if\b(.*):\s*$", head.strip())
            if m is None:
                out.append(alt)   # `else:`, or the absent else
                break
            test = evaluate(parse_expr(m.group(1)),
                            _Reader(read, self.functions))
            if isinstance(test, Unknown):
                out.append(alt)
                continue
            if test:
                out.append(alt)
                break
        return out

    def _outside(self, name: str) -> Any:
        if name in self.constants:
            return self.constants[name]
        why = self.why.get(name)
        return why if why is not None else Unknown(self.reason_for(name))

    def _initial(self) -> dict[str, Any]:
        """Each tracked name's value as the story starts: its `define` or
        `default`, worked out (a few rounds, defines reading defines)."""
        env: dict[str, Any] = {var: Unknown(UNSET) for var in self.tracked}
        if RETURN in env and not self._sets_of(RETURN):
            env[RETURN] = Unknown(RETURN_UNKNOWN)

        def get(name: str) -> Any:
            return env[name] if name in env else self._outside(name)

        for _round in range(3):
            for var in sorted(self.tracked):
                if var in self._filled:
                    env[var] = self._filled[var]
                    continue
                inits = [a for a in self._sets_of(var)
                         if a.op in ("define", "default")]
                if not inits:
                    if var.startswith("persistent."):
                        # Empty on a first playthrough (Phase 68 item 3).
                        env[var] = _Absent()
                    continue
                values = [self._value_of(a, get) for a in inits]
                env[var] = values[0] if all(same(values[0], v)
                                            for v in values) \
                    else Unknown("has defaults that differ")
        return env

    # -- answers -----------------------------------------------------------

    def set_at(self, name: str) -> str | None:
        """Where the script first sets ``name`` (an object's root: the
        `define` making it), None when it never does."""
        sets = self._sets_of(name)
        return sets[0].source if sets else None

    def scope(self, env: dict[str, Any] | None) -> Scope:
        return Scope(self, env)

    def at(self, event: Any) -> Scope | None:
        """The values at the statement ``event``, None for an event the
        program does not hold (a walk marker)."""
        n = self._at.get(id(event))
        if n is None:
            return None
        return Scope(self, self._in[n] if n < len(self._in) else None)

    def at_set(self, source: str) -> Scope:
        """The values before the `$` line or `python:` block at
        ``source`` runs (Phase 68 item 3: conditions.prepare)."""
        for n, op in enumerate(getattr(self, "_ops", ())):
            if op.kind == "set" and op.source == source:
                return Scope(self, self._in[n] if n < len(self._in)
                             else None)
        return Scope(self, None)

    def at_statement(self, source: str, statement: str) -> Scope:
        """The values at the flow statement (a `show screen`, say) at
        ``source`` reading ``statement``."""
        for n, op in enumerate(getattr(self, "_ops", ())):
            if op.source == source and op.statement == statement:
                return Scope(self, self._in[n] if n < len(self._in)
                             else None)
        return Scope(self, None)

    def at_menu(self, record: Any) -> Scope:
        n = self._menus.get(id(record))
        return Scope(self, self._in[n] if n is not None
                     and n < len(self._in) else None)


def _sets_return(op: Any) -> bool:
    """Whether op ``op`` sets `_return` to a value the walk does not
    follow: a call of no label the walk knows (a called label's own
    `return` sets it there), or a screen a `call screen` shows that is
    not a choice made on a screen."""
    if op.kind == "call":
        return True
    statement = (op.statement or "").split()
    return op.kind in ("fork", "goto") and op.menu is None \
        and statement[:2] == ["call", "screen"]


def _meet(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    """``a`` met with ``b``: a name whose values differ is unknown (``a``
    itself when nothing changes)."""
    out: dict[str, Any] | None = None
    for var, value in b.items():
        have = a.get(var)
        absent = isinstance(have, _Absent), isinstance(value, _Absent)
        if any(absent):
            # A persistent field unset on one way only (Phase 68 item 3).
            if all(absent) or (absent[1] and isinstance(have, Unknown)):
                continue
            if out is None:
                out = dict(a)
            out[var] = Unknown(UNSET)
            continue
        if isinstance(have, Unknown) or same(have, value):
            continue
        met = value if isinstance(value, Unknown) and value.reason \
            == UNSET else _shown_alike(have, value)
        if same(met, have) and not isinstance(met, Unknown):
            continue
        if out is None:
            out = dict(a)
        out[var] = met
    return out if out is not None else a


def _shown_alike(a: Any, b: Any) -> Any:
    """What two different values meet as: a Character and a text of its
    name show alike (`[e]` either way), as that text, and so do a text
    marked for translation and the same text unmarked; else unknown."""
    for x, y in ((a, b), (b, a)):
        if isinstance(x, CharacterValue) and type(y) in (str, Translated) \
                and x.name == y and "[" not in y:
            return y
        if isinstance(x, Translated) and type(y) is str and x == y:
            # The same text, marked for translation on one way only
            # (Phase 68 item 4): as written, in every language.
            return y
    return Unknown(DIFFERS)
