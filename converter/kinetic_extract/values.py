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
- `_("text")` is the text, `__("text")` the text translated in each
  language.

A value is a plain literal (text, a number, True, False or None, or a
list, tuple or dict of them), a CharacterValue, a Typed (what the reader
types) or a Translated text. Anything else (a function's result, an
object's attribute, a loop, a screen action, a value set somewhere the
flow does not run) is an interpolation.Unknown with the reason, which
the build ledger and `kinetic report` give.
"""

from __future__ import annotations

import ast
import heapq
import re
from dataclasses import dataclass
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
# Ren'Py's labels that run before label start, whose lines may set what
# the story shows though the walk never reads them.
BEFORE_START = frozenset({"splashscreen", "before_main_menu", "main_menu"})
# The calls that make a Character, whose value shows its name.
CHARACTER_CALLS = frozenset({
    "Character", "DynamicCharacter", "ADVCharacter", "NVLCharacter",
    "renpy.character.Character", "renpy.Character"})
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
    """A Character: interpolated, it shows its name, filled in."""

    name: str


class Typed(str):
    """What the reader types: renpy.input with no default (or an empty
    one), which shows nothing the converter knows."""


class Translated(str):
    """`__("text")`: the text translated in the language shown."""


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
    """The expressions of ``text``'s interpolations, read."""
    if not text or "[" not in text:
        return []
    out = []
    for f in interpolation.fields(text):
        node = parse_expr(f.expr.strip().rstrip("="))
        if node is not None:
            out.append(node)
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
        if not isinstance(value, str) \
                or (dynamic and not value.isidentifier()):
            raise _Stop(Unknown("is a Character whose name the converter "
                                "cannot read"))
        return CharacterValue(f"[{value}]" if dynamic else value)
    if isinstance(node.func, ast.Attribute):
        method = node.func.attr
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


def run_code(tree: ast.Module, env: dict[str, Any], get: Get
             ) -> dict[str, Any]:
    """``env`` (the tracked names' values) after the code ``tree`` runs;
    ``get`` reads a name outside it. Assignments and `if` statements run
    (an `if` the values cannot decide runs both ways, their values met),
    and `try` statements (a handler from the values before or after the
    body, met); any other statement makes what it sets unknown."""
    out = dict(env)
    _run(tree.body, out, get)
    return out


def _run(body: list[ast.stmt], env: dict[str, Any], get: Get) -> None:
    def read(name: str) -> Any:
        return env[name] if name in env else get(name)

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
            value = evaluate(value_node, read)
            for target in targets:
                name = dotted(target) if isinstance(
                    target, (ast.Name, ast.Attribute)) else None
                if name is not None:
                    if name in env:
                        env[name] = value
                    continue
                for other in names_set(target):
                    if other in env:
                        env[other] = Unknown(
                            "is set by code the converter cannot read")
        elif isinstance(stmt, ast.If):
            test = evaluate(stmt.test, read)
            if not isinstance(test, Unknown):
                _run(stmt.body if test else stmt.orelse, env, get)
                continue
            yes, no = dict(env), dict(env)
            _run(stmt.body, yes, get)
            _run(stmt.orelse, no, get)
            for name in env:
                env[name] = yes[name] if same(yes[name], no[name]) \
                    else _shown_alike(yes[name], no[name])
        elif isinstance(stmt, ast.Try):
            # The body may stop at any statement into a handler: a
            # handler starts from the values before or after it, met.
            before = dict(env)
            _run(stmt.body, env, get)
            done = dict(env)
            _run(stmt.orelse, done, get)
            ways = [done]
            for handler in stmt.handlers:
                start = {name: before[name] if same(before[name], env[name])
                         else _shown_alike(before[name], env[name])
                         for name in env}
                _run(handler.body, start, get)
                ways.append(start)
            for name in env:
                met = ways[0][name]
                for other in ways[1:]:
                    if not same(met, other[name]):
                        met = _shown_alike(met, other[name])
                env[name] = met
            _run(stmt.finalbody, env, get)
        elif isinstance(stmt, (ast.Expr, ast.Pass, ast.Global,
                               ast.Nonlocal, ast.Import, ast.ImportFrom)):
            if isinstance(stmt, ast.Expr):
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
    `if` and `try` statements, their blocks in turn): a variable set on
    any other line is set where the converter does not follow."""
    out: set[int] = set()

    def visit(body: list[ast.stmt]) -> None:
        for stmt in body:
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
    try:
        return ast.parse(code, mode="exec")
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None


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
        return evaluate(node, self.get)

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
            got = self.fill(value.name, translate, depth + 1)
            if got.kept:
                return Unknown(got.kept[0][1])
            return got.text
        if isinstance(value, str):
            return value
        return str(value)

    def fill(self, text: str, translate: Callable[[str], str] | None = None,
             depth: int = 0) -> interpolation.Filled:
        """``text`` with its fields filled from these values."""
        return interpolation.substitute(
            text, self.resolve, translate,
            lambda v, d: self.shown(v, d, translate), depth)


class Values:
    """Every value the story's texts show, worked out once per run
    (docs/plan.md Phase 60 item 9q): ``at(event)`` and ``at_menu(record)``
    give the Scope at a statement and at a menu (its choices and caption);
    ``scope(None)`` a point the walk does not reach from label start.
    ``given`` maps names to values a reader supplies for those the
    converter does not know (`--values`), never in place of a known
    one."""

    def __init__(self, parses: list[tuple[str, Any]],
                 characters: dict[str, str],
                 image_defs: dict[str, tuple[str, Any]] | None = None,
                 start_label: str | None = None,
                 nameless: set[str] | None = None,
                 given: dict[str, Any] | None = None) -> None:
        self.parses = parses
        self.characters = characters
        self.nameless = nameless or set()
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
        wanted = self._wanted(image_defs or {})
        if not wanted:
            return
        self._assignments = self._gather()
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
                else CharacterValue(name)
        return evaluate(node, get)

    def _python_value(self, a: conditions.Assignment, get: Get) -> Any:
        tree = parse_code(a.value)
        if tree is None or len(tree.body) != 1 or not isinstance(
                tree.body[0], ast.Assign) or len(tree.body[0].targets) != 1:
            return Unknown(f"is set in Python code (at {a.source})")
        return evaluate(tree.body[0].value, get)

    def _classify(self, wanted: set[str]) -> None:
        """Each name the texts read (and the names their values read): a
        constant, a tracked name, or unknown with why."""
        todo = list(wanted)
        seen: set[str] = set()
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
        self.names = seen
        # Constants first: every place sets one value, worked out from
        # other constants (a few rounds, for chains of defines).
        for _round in range(4):
            grew = False
            for var in sorted(seen):
                if var in self.constants:
                    continue
                got = self._constant(var)
                if got is not None:
                    self.constants[var] = got
                    grew = True
            if not grew:
                break
        placed = self._placed()
        self._graph()
        unread = self._unreached_labels()
        for var in sorted(seen):
            if var in self.constants:
                continue
            sets = self._sets_of(var)
            if not sets:
                self.why[var] = Unknown(self.reason_for(var))
                continue
            root = var.split(".", 1)[0]
            if "." in var and root not in ("persistent",) \
                    and self._sets_of(root):
                self.why[var] = Unknown(OBJECT + f" ({root})")
                continue
            off = next((a for a in sets
                        if a.op not in ("define", "default")
                        and a.source not in placed
                        and a.scope not in unread), None)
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
            return None
        got: Any = None
        for k, a in enumerate(sets):
            value = self._value_of(a, self._constant_get)
            if isinstance(value, Unknown) or (k and not same(value, got)):
                return None
            got = value
        return got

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
        for n, op in enumerate(ops):
            if op.kind != "set" or op.event is None:
                continue
            event = op.event
            tree = parse_code(event.text) if event.text else None
            self._code[n] = tree
            if tree is None:
                continue
            rel, _sep, line = event.source.rpartition(":")
            if event.code_line:
                for k in modelled_lines(tree):
                    placed.add(f"{rel}:{event.code_line + k - 1}")
            elif modelled_lines(tree):
                placed.add(event.source)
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
                    to = [labels[x] for x in op.candidates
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
                nexts = list(op.alts)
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
        todo = [] if start is None else [start]
        for n in todo:
            seen[n] = 1
        while todo:
            n = todo.pop()
            more = succ[n] + callees.get(n, []) + (
                [n + 1] if n in callees else [])
            for m in more:
                if m < len(seen) and not seen[m]:
                    seen[m] = 1
                    todo.append(m)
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
        state = self._by_call(start, succ, callees, self._initial())
        if state is None:
            for var in self.tracked:
                self.why[var] = Unknown("is set as the story runs, in a "
                                        "story too large to follow")
            self.tracked = set()
            self.note = "too large"
            return
        self._in = state

    def _step(self, n: int, env: dict[str, Any], succ: list[list[int]]
              ) -> tuple[dict[str, Any], list[int]]:
        """The values after op ``n`` and where it goes next (a call's,
        return's or file end's next steps are the caller's)."""
        nexts = succ[n]
        if n >= len(self._ops):
            return env, nexts   # the computed targets' hub
        op = self._ops[n]
        if op.kind == "set":
            tree = self._code.get(n)
            if tree is not None:
                env = self._one(run_code(tree, env, self._outside))
            elif op.event is not None and op.event.name in env:
                env = self._one({**env, op.event.name: Unknown(
                    "is set by a line the converter cannot read")})
        elif op.kind == "fork" and op.menu is not None:
            record = self.parses[op.file][1].menus[op.menu]
            if record.condition is not None:
                nexts = self._arms(op, record, env, self._outside) or nexts
        return env, nexts

    def _one(self, env: dict[str, Any]) -> dict[str, Any]:
        """The one copy of ``env`` (values alike, alike in type): the
        walk then sees an unchanged value by identity."""
        key = tuple((type(v).__name__, v.reason if isinstance(v, Unknown)
                     else v if isinstance(v, (str, int, float, bool,
                                              type(None), CharacterValue))
                     else repr(v)) for v in env.values())
        return self._envs.setdefault(key, env)

    def _by_call(self, start: int, succ: list[list[int]],
                 callees: dict[int, list[int]], init: dict[str, Any]
                 ) -> list[dict[str, Any] | None] | None:
        """The values before each op, every way from ``start`` met, each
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

        push(start, top, self._one(init))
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
                have = returned.get(ctx)
                merged = env if have is None else _meet(have, env)
                if merged is not have:
                    merged = returned[ctx] = self._one(merged)
                    for caller in callers.get(ctx, ()):
                        push(ctx, caller, merged)
                continue
            env, nexts = self._step(n, env, succ)
            for m in nexts:
                push(m, ctx, env)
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
            test = evaluate(parse_expr(m.group(1)), read)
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

        def get(name: str) -> Any:
            return env[name] if name in env else self._outside(name)

        for _round in range(3):
            for var in sorted(self.tracked):
                inits = [a for a in self._sets_of(var)
                         if a.op in ("define", "default")]
                if not inits:
                    continue
                values = [self._value_of(a, get) for a in inits]
                env[var] = values[0] if all(same(values[0], v)
                                            for v in values) \
                    else Unknown("has defaults that differ")
        return env

    # -- answers -----------------------------------------------------------

    def scope(self, env: dict[str, Any] | None) -> Scope:
        return Scope(self, env)

    def at(self, event: Any) -> Scope | None:
        """The values at the statement ``event``, None for an event the
        program does not hold (a walk marker)."""
        n = self._at.get(id(event))
        if n is None:
            return None
        return Scope(self, self._in[n] if n < len(self._in) else None)

    def at_menu(self, record: Any) -> Scope:
        n = self._menus.get(id(record))
        return Scope(self, self._in[n] if n is not None
                     and n < len(self._in) else None)


def _meet(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    """``a`` met with ``b``: a name whose values differ is unknown (``a``
    itself when nothing changes)."""
    out: dict[str, Any] | None = None
    for var, value in b.items():
        have = a.get(var)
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
    name show alike (`[e]` either way), as that text; else unknown."""
    for x, y in ((a, b), (b, a)):
        if isinstance(x, CharacterValue) and type(y) is str \
                and x.name == y and "[" not in y:
            return y
    return Unknown(DIFFERS)
