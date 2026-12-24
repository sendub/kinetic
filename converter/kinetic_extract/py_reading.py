"""Reading a game's own Python functions without running them
(docs/plan.md Phase 68 item 15d; docs/extracting.md, "A say statement
that looks lines up in a dictionary" and "Creator-defined statements read
from their definitions").

Two readers use it: kinetic_extract.text_dictionary, which follows the
game's say statement through the function that looks each line up in a
JSON dictionary, and kinetic_extract.statement_reading, which reads what
a `renpy.register_statement` parse function makes of a statement's text.

- ``defs`` finds every function the scripts define (in `init python` and
  `python early` blocks), parsed with Python's own ``ast``; a function
  in Python 2 (``print x``, ``except E, e:``, ``exec "..."``, ``<>``) is
  read after those forms are rewritten to Python 3, line for line.
- ``Interpreter`` runs a function's AST over plain values: strings,
  numbers, tuples, lists and dicts, the `re` module's ``sub``,
  ``search``, ``match`` and ``findall``, the string methods, ``str``,
  ``len``, ``float``, ``int``, ``bool``, `renpy.eval` of a literal and
  the game's own functions, called in turn. Anything else it does not
  know is UNKNOWN: a test on it is taken as false, and calling it gives
  UNKNOWN. No game code runs, nothing is imported, and every call has a
  step budget; a construct it does not read (a `while` loop, a class)
  stops the reading (Unreadable).
- ``Lexer`` stands in for Ren'Py's statement lexer, with the methods a
  parse function calls on it.
"""

from __future__ import annotations

import ast
import re
import warnings
from dataclasses import dataclass, field
from typing import Any, Callable

from .renpy_lexer import _Cursor, _WORD_RE

_DEF_RE = re.compile(r"^([ \t]*)def[ \t]+([A-Za-z_]\w*)[ \t]*\(")
# Python 2 forms read as Python 3, one line for one line.
_PY2_PRINT_RE = re.compile(r"^(\s*)print(?:\s+(?![(=])(.*?)|\s*)$")
_PY2_EXCEPT_RE = re.compile(r"^(\s*except\s+[^,:]+?)\s*,\s*(\w+)\s*:")
_PY2_EXEC_RE = re.compile(r"^(\s*)exec\s+(?!\()(.*)$")
# The step budget of one call (with what it calls), in AST nodes.
STEPS = 20000
# How deep game functions may call each other.
DEPTH = 8


class _Unknown:
    """A value the reading does not know."""

    _one: _Unknown | None = None

    def __new__(cls) -> _Unknown:
        if cls._one is None:
            cls._one = super().__new__(cls)
        return cls._one

    def __repr__(self) -> str:
        return "UNKNOWN"


UNKNOWN = _Unknown()


class Unreadable(Exception):
    """The function does something the interpreter does not read."""


class Raised(Exception):
    """The game's code raises here (a key not in a dict, `renpy.eval` of
    a name): an `except` takes it."""


class _Return(Exception):
    def __init__(self, value: Any) -> None:
        self.value = value


class _Break(Exception):
    """A `break` statement: ends the loop it is in."""


class _Continue(Exception):
    """A `continue` statement: ends this time round the loop."""


@dataclass
class Def:
    """One function the scripts define: its name, parameters, AST, file
    and line."""

    name: str
    params: list[str]
    node: ast.FunctionDef
    rel: str
    line: int
    global_names: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        self.global_names = {n for g in ast.walk(self.node)
                             if isinstance(g, ast.Global) for n in g.names}


def _py3(block: str) -> str:
    """``block``'s Python 2 statements rewritten as Python 3, one line for
    one line."""
    out = []
    for line in block.split("\n"):
        m = _PY2_PRINT_RE.match(line)
        if m and not line.strip().startswith("print("):
            line = f"{m.group(1)}print({m.group(2) or ''})"
        m = _PY2_EXEC_RE.match(line)
        if m:
            line = f"{m.group(1)}exec({m.group(2)})"
        line = _PY2_EXCEPT_RE.sub(r"\1 as \2:", line)
        out.append(line.replace("<>", "!="))
    return "\n".join(out)


def parse_function(block: str) -> ast.FunctionDef | None:
    """The function a `def` block's text defines, read as Python 3, then
    with its Python 2 forms rewritten; None when neither parses."""
    lines = block.split("\n")
    first = lines[0]
    indent = len(first) - len(first.lstrip())
    # A comment written further left than the function is no part of it.
    text = "\n".join(line[indent:] if not line[:indent].strip() else ""
                     for line in lines)
    for attempt in (text, _py3(text)):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                tree = ast.parse(attempt)
        except (SyntaxError, ValueError):
            continue
        node = tree.body[0] if tree.body else None
        if isinstance(node, ast.FunctionDef):
            return node
    return None


def defs(texts: list[tuple[str, str]]) -> dict[str, Def]:
    """Every Python function the scripts define, by name: the last
    definition wins, as when Ren'Py runs the files in order. A class's
    methods are left out."""
    out: dict[str, Def] = {}
    for rel, text in texts:
        if "def " not in text:
            continue
        lines = text.lstrip("﻿").replace("\r\n", "\n").split("\n")
        classes: list[int] = []
        for i, line in enumerate(lines):
            stripped = line.lstrip()
            if not stripped or stripped.startswith("#"):
                continue
            indent = len(line) - len(stripped)
            while classes and indent <= classes[-1]:
                classes.pop()
            if stripped.startswith("class ") and stripped.rstrip()\
                    .endswith(":"):
                classes.append(indent)
                continue
            m = _DEF_RE.match(line)
            if m is None or classes:
                continue
            block = [line]
            for more in lines[i + 1:]:
                if more.strip() and len(more) - len(more.lstrip()) \
                        <= indent and not more.lstrip().startswith("#"):
                    break
                block.append(more)
            node = parse_function("\n".join(block))
            if node is None:
                continue
            params = [a.arg for a in node.args.posonlyargs + node.args.args]
            out[m.group(2)] = Def(m.group(2), params, node, rel, i + 1)
    return out


def call_name(node: ast.AST) -> str | None:
    """A call's function as dotted text (`re.sub`, `renpy.music.play`,
    `t`), else None."""
    if not isinstance(node, ast.Call):
        return None
    return dotted(node.func)


def dotted(node: ast.AST) -> str | None:
    """A name or attribute chain as dotted text, else None."""
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


def literal(text: str) -> Any:
    """``text`` as a Python literal (a number, a string, a tuple of
    them), else UNKNOWN."""
    try:
        return ast.literal_eval(text.strip())
    except (ValueError, SyntaxError, TypeError, MemoryError,
            RecursionError):
        return UNKNOWN


class Lexer:
    """Ren'Py's statement lexer as a parse function sees it, over the
    statement's text after its name (``renpy.lexer.Lexer``)."""

    def __init__(self, text: str) -> None:
        self.cur = _Cursor(text)

    def simple_expression(self, *args: Any, **kwargs: Any) -> str | None:
        return self.cur.simple_expression()

    def rest(self) -> str:
        self.cur.ws()
        out = self.cur.text[self.cur.pos:].strip()
        self.cur.pos = len(self.cur.text)
        return out

    def string(self) -> str | None:
        got = self.cur.string()
        return None if got is None else literal(got)

    def word(self) -> str | None:
        return self.cur.match(_WORD_RE)

    def name(self) -> str | None:
        return self.cur.name()

    def eol(self) -> bool:
        return self.cur.eol()

    def integer(self) -> str | None:
        return self.cur.match(re.compile(r"[+-]?\d+"))

    def float(self) -> str | None:
        return self.cur.match(re.compile(r"[+-]?(\d+\.?\d*|\.\d+)"))

    def keyword(self, word: str) -> str:
        return word if self.cur.keyword(word) else ""

    def expect_eol(self) -> None:
        pass

    def expect_noblock(self, *args: Any) -> None:
        pass

    def require(self, thing: Any, *args: Any) -> Any:
        if callable(thing):
            got = thing()
        else:
            got = self.cur.match(re.compile(re.escape(str(thing))))
        if got is None:
            raise Raised("required")
        return got


_STR_METHODS = frozenset({
    "replace", "strip", "lstrip", "rstrip", "split", "rsplit", "lower",
    "upper", "startswith", "endswith", "join", "find", "rfind", "format",
    "capitalize", "title", "count", "isdigit", "splitlines"})
_RE_FUNCS = {"re.sub", "re.search", "re.match", "re.findall",
             "re.fullmatch"}
_DOTTED_RE = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*")
_BUILTINS: dict[str, Callable[..., Any]] = {
    "str": str, "len": len, "float": float, "int": int, "bool": bool,
    "unicode": str, "list": list, "tuple": tuple, "max": max, "min": min,
    "abs": abs, "round": round,
}


class Interpreter:
    """Runs the game's functions over plain values (module docstring).

    ``functions`` are the game's functions by name; ``globals_`` the
    module-level values the reading knows (a store variable, the
    dictionary), shared by every call and changed by `global`
    assignments; ``attrs`` dotted names with known values
    (`_preferences.language`); ``hooks`` dotted call names the caller
    answers itself (`renpy.say`, `renpy.get_filename_line`), each given
    the evaluated arguments and keywords; ``identity`` functions read as
    giving back their first argument (the game's `[name]` filling);
    ``limit`` the step budget of one call."""

    def __init__(self, functions: dict[str, Def],
                 globals_: dict[str, Any] | None = None,
                 attrs: dict[str, Any] | None = None,
                 hooks: dict[str, Callable[..., Any]] | None = None,
                 identity: set[str] | None = None,
                 limit: int = STEPS) -> None:
        self.functions = functions
        self.limit = limit
        self.globals = globals_ if globals_ is not None else {}
        self.attrs = attrs or {}
        self.hooks = hooks or {}
        self.identity = identity or set()
        self.steps = 0
        self.depth = 0
        # Each dict subscript that found its key: (the dict, the key).
        self.hits: list[tuple[int, Any]] = []
        # The globals a `global` assignment has changed.
        self.touched: set[str] = set()

    # -- calls ------------------------------------------------------------

    def call(self, name: str, args: list[Any],
             kwargs: dict[str, Any] | None = None) -> Any:
        """Run the game's function ``name`` with ``args``; its return
        value. Raises Unreadable, or Raised for an exception it does not
        catch."""
        self.steps = 0
        return self._call(self.functions[name], args, kwargs or {})

    def run(self, d: Def) -> Any:
        """Run ``d``, a function of the reader's own making, with no
        arguments (call)."""
        self.steps = 0
        return self._call(d, [], {})

    def _call(self, d: Def, args: list[Any], kwargs: dict[str, Any]) -> Any:
        if d.name in self.identity:
            return args[0] if args else UNKNOWN
        if self.depth >= DEPTH:
            raise Unreadable(f"calls nested deeper than {DEPTH}")
        a = d.node.args
        positional = a.posonlyargs + a.args
        local: dict[str, Any] = {}
        defaults = [None] * (len(positional) - len(a.defaults)) \
            + list(a.defaults)
        for k, (param, default) in enumerate(zip(positional, defaults)):
            if k < len(args):
                local[param.arg] = args[k]
            elif param.arg in kwargs:
                local[param.arg] = kwargs[param.arg]
            elif default is not None:
                local[param.arg] = self._literal_default(default)
            else:
                local[param.arg] = UNKNOWN
        if a.vararg is not None:
            local[a.vararg.arg] = tuple(args[len(positional):])
        for param, default in zip(a.kwonlyargs, a.kw_defaults):
            local[param.arg] = kwargs.get(
                param.arg, self._literal_default(default)
                if default is not None else UNKNOWN)
        if a.kwarg is not None:
            local[a.kwarg.arg] = dict(kwargs)
        frame = _Frame(local, d.global_names)
        self.depth += 1
        try:
            self._block(d.node.body, frame)
        except _Return as ret:
            return ret.value
        finally:
            self.depth -= 1
        return None

    @staticmethod
    def _literal_default(node: ast.AST) -> Any:
        try:
            return ast.literal_eval(node)
        except (ValueError, SyntaxError, TypeError):
            return UNKNOWN

    # -- statements -------------------------------------------------------

    def _tick(self) -> None:
        self.steps += 1
        if self.steps > self.limit:
            raise Unreadable("runs too long")

    def _block(self, body: list[ast.stmt], frame: _Frame) -> None:
        for stmt in body:
            self._stmt(stmt, frame)

    def _stmt(self, stmt: ast.stmt, frame: _Frame) -> None:
        self._tick()
        if isinstance(stmt, ast.Assign):
            value = self._expr(stmt.value, frame)
            for target in stmt.targets:
                self._assign(target, value, frame)
        elif isinstance(stmt, ast.AugAssign):
            current = self._expr(_load(stmt.target), frame)
            value = self._binop(stmt.op, current,
                                self._expr(stmt.value, frame))
            self._assign(stmt.target, value, frame)
        elif isinstance(stmt, ast.AnnAssign) and stmt.value is not None:
            self._assign(stmt.target, self._expr(stmt.value, frame), frame)
        elif isinstance(stmt, ast.Expr):
            self._expr(stmt.value, frame)
        elif isinstance(stmt, ast.If):
            test = self._expr(stmt.test, frame)
            self._block(stmt.body if truth(test) else stmt.orelse, frame)
        elif isinstance(stmt, ast.Return):
            raise _Return(None if stmt.value is None
                          else self._expr(stmt.value, frame))
        elif isinstance(stmt, ast.Try):
            try:
                self._block(stmt.body, frame)
            except Raised:
                if not stmt.handlers:
                    raise
                self._block(stmt.handlers[0].body, frame)
            else:
                self._block(stmt.orelse, frame)
            finally:
                self._block(stmt.finalbody, frame)
        elif isinstance(stmt, ast.For):
            seq = self._expr(stmt.iter, frame)
            if not isinstance(seq, (list, tuple, str, dict)):
                raise Unreadable("a loop over a value it does not know")
            for value in list(seq):
                self._assign(stmt.target, value, frame)
                try:
                    self._block(stmt.body, frame)
                except _Continue:
                    continue
                except _Break:
                    break
            else:
                self._block(stmt.orelse, frame)
        elif isinstance(stmt, ast.Break):
            raise _Break
        elif isinstance(stmt, ast.Continue):
            raise _Continue
        elif isinstance(stmt, (ast.Global, ast.Nonlocal, ast.Pass,
                               ast.Import, ast.ImportFrom)):
            pass
        elif isinstance(stmt, ast.Raise):
            raise Raised("raise")
        else:
            raise Unreadable(f"a {type(stmt).__name__} statement")

    def _assign(self, target: ast.AST, value: Any, frame: _Frame) -> None:
        if isinstance(target, ast.Name):
            if target.id in frame.globals:
                self.globals[target.id] = value
                self.touched.add(target.id)
            else:
                frame.local[target.id] = value
        elif isinstance(target, (ast.Tuple, ast.List)):
            if value is UNKNOWN or not isinstance(value, (tuple, list)):
                for elt in target.elts:
                    self._assign(elt, UNKNOWN, frame)
                return
            if len(value) != len(target.elts):
                raise Raised("unpacking")
            for elt, one in zip(target.elts, value):
                self._assign(elt, one, frame)
        # Attribute and item stores change nothing the reading follows.

    # -- expressions ------------------------------------------------------

    def _expr(self, node: ast.AST, frame: _Frame) -> Any:
        self._tick()
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.Name):
            return self._name(node.id, frame)
        if isinstance(node, ast.Attribute):
            text = dotted(node)
            if text is not None and text in self.attrs:
                return self.attrs[text]
            if text is not None and text.split(".", 1)[0] == "persistent":
                return None
            return UNKNOWN
        if isinstance(node, (ast.Tuple, ast.List)):
            values = [self._expr(e, frame) for e in node.elts]
            return tuple(values) if isinstance(node, ast.Tuple) else values
        if isinstance(node, ast.Dict):
            out = {}
            for k, v in zip(node.keys, node.values):
                if k is None:
                    return UNKNOWN
                key = self._expr(k, frame)
                if key is UNKNOWN:
                    return UNKNOWN
                out[key] = self._expr(v, frame)
            return out
        if isinstance(node, ast.JoinedStr):
            parts = []
            for v in node.values:
                got = self._expr(v.value if isinstance(
                    v, ast.FormattedValue) else v, frame)
                if got is UNKNOWN:
                    return UNKNOWN
                parts.append(str(got))
            return "".join(parts)
        if isinstance(node, ast.BinOp):
            return self._binop(node.op, self._expr(node.left, frame),
                               self._expr(node.right, frame))
        if isinstance(node, ast.UnaryOp):
            value = self._expr(node.operand, frame)
            if isinstance(node.op, ast.Not):
                return UNKNOWN if value is UNKNOWN else not truth(value)
            if value is UNKNOWN:
                return UNKNOWN
            try:
                return -value if isinstance(node.op, ast.USub) else +value
            except TypeError as exc:
                raise Raised(str(exc)) from None
        if isinstance(node, ast.BoolOp):
            last: Any = None
            for v in node.values:
                last = self._expr(v, frame)
                if last is UNKNOWN:
                    return UNKNOWN
                if isinstance(node.op, ast.And) and not last:
                    return last
                if isinstance(node.op, ast.Or) and last:
                    return last
            return last
        if isinstance(node, ast.Compare):
            return self._compare(node, frame)
        if isinstance(node, ast.IfExp):
            test = self._expr(node.test, frame)
            return self._expr(node.body if truth(test) else node.orelse,
                              frame)
        if isinstance(node, ast.Subscript):
            return self._subscript(node, frame)
        if isinstance(node, ast.Call):
            return self._call_expr(node, frame)
        return UNKNOWN

    def _name(self, name: str, frame: _Frame) -> Any:
        if name in frame.local and name not in frame.globals:
            return frame.local[name]
        if name in self.globals:
            return self.globals[name]
        if name in ("True", "False", "None"):
            return {"True": True, "False": False, "None": None}[name]
        return UNKNOWN

    def _binop(self, op: ast.operator, left: Any, right: Any) -> Any:
        if left is UNKNOWN or right is UNKNOWN:
            return UNKNOWN
        try:
            if isinstance(op, ast.Add):
                return left + right
            if isinstance(op, ast.Sub):
                return left - right
            if isinstance(op, ast.Mult):
                return left * right
            if isinstance(op, ast.Div):
                return left / right
            if isinstance(op, ast.FloorDiv):
                return left // right
            if isinstance(op, ast.Mod):
                return left % right
        except (TypeError, ValueError, ZeroDivisionError) as exc:
            raise Raised(str(exc)) from None
        return UNKNOWN

    def _compare(self, node: ast.Compare, frame: _Frame) -> Any:
        left = self._expr(node.left, frame)
        for op, comp in zip(node.ops, node.comparators):
            right = self._expr(comp, frame)
            if isinstance(op, (ast.In, ast.NotIn)):
                if right is UNKNOWN or left is UNKNOWN:
                    return UNKNOWN
                try:
                    got = left in right
                except TypeError as exc:
                    raise Raised(str(exc)) from None
                result = got if isinstance(op, ast.In) else not got
            elif isinstance(op, (ast.Is, ast.IsNot)):
                if left is UNKNOWN or right is UNKNOWN:
                    return UNKNOWN
                got = left is right or (left is None and right is None)
                result = got if isinstance(op, ast.Is) else not got
            else:
                if left is UNKNOWN or right is UNKNOWN:
                    return UNKNOWN
                try:
                    result = {ast.Eq: lambda a, b: a == b,
                              ast.NotEq: lambda a, b: a != b,
                              ast.Lt: lambda a, b: a < b,
                              ast.LtE: lambda a, b: a <= b,
                              ast.Gt: lambda a, b: a > b,
                              ast.GtE: lambda a, b: a >= b}[type(op)](
                                  left, right)
                except TypeError:
                    return UNKNOWN
            if not result:
                return False
            left = right
        return True

    def _subscript(self, node: ast.Subscript, frame: _Frame) -> Any:
        value = self._expr(node.value, frame)
        sl = node.slice
        if isinstance(sl, ast.Slice):
            parts = [None if p is None else self._expr(p, frame)
                     for p in (sl.lower, sl.upper, sl.step)]
            if value is UNKNOWN or UNKNOWN in parts:
                return UNKNOWN
            try:
                return value[slice(*parts)]
            except (TypeError, ValueError) as exc:
                raise Raised(str(exc)) from None
        key = self._expr(sl, frame)
        if value is UNKNOWN or key is UNKNOWN:
            return UNKNOWN
        try:
            got = value[key]
        except (KeyError, IndexError, TypeError) as exc:
            raise Raised(f"subscript: {exc}") from None
        if isinstance(value, dict):
            self.hits.append((id(value), key))
        return got

    def _call_expr(self, node: ast.Call, frame: _Frame) -> Any:
        name = dotted(node.func)
        if any(isinstance(a, ast.Starred) for a in node.args) or any(
                k.arg is None for k in node.keywords):
            return UNKNOWN
        if name == "globals" or name == "locals":
            return UNKNOWN
        args = [self._expr(a, frame) for a in node.args]
        kwargs = {k.arg: self._expr(k.value, frame) for k in node.keywords}
        if name is not None and name in self.hooks:
            return self.hooks[name](*args, **kwargs)
        if name is not None and name in self.functions \
                and name not in frame.local:
            return self._call(self.functions[name], args, kwargs)
        if name in ("renpy.eval", "eval"):
            if args and isinstance(args[0], str):
                got = literal(args[0])
                if got is not UNKNOWN:
                    return got
                if _DOTTED_RE.fullmatch(args[0].strip()):
                    # A store variable's value (a Character): known when
                    # the reading holds it, else unknown, as Ren'Py has
                    # it.
                    return self.globals.get(args[0].strip(), UNKNOWN)
            raise Raised("eval of an expression")
        if name in _RE_FUNCS:
            return self._re(name, args, kwargs)
        if name in _BUILTINS:
            if UNKNOWN in args:
                return UNKNOWN
            try:
                return _BUILTINS[name](*args, **kwargs)
            except (TypeError, ValueError, OverflowError) as exc:
                raise Raised(str(exc)) from None
        if isinstance(node.func, ast.Attribute):
            owner = self._expr(node.func.value, frame)
            return self._method(owner, node.func.attr, args, kwargs)
        return UNKNOWN

    def _re(self, name: str, args: list[Any], kwargs: dict[str, Any]
            ) -> Any:
        if UNKNOWN in args or UNKNOWN in kwargs.values() or kwargs:
            return UNKNOWN
        try:
            if name == "re.sub" and len(args) >= 3:
                return re.sub(args[0], args[1], args[2], *args[3:])
            if name == "re.findall" and len(args) >= 2:
                return re.findall(args[0], args[1], *args[2:])
            if name in ("re.search", "re.match", "re.fullmatch") \
                    and len(args) >= 2:
                got = getattr(re, name[3:])(args[0], args[1], *args[2:])
                return True if got is not None else None
        except (re.error, TypeError, IndexError) as exc:
            raise Raised(str(exc)) from None
        return UNKNOWN

    def _method(self, owner: Any, attr: str, args: list[Any],
                kwargs: dict[str, Any]) -> Any:
        if owner is UNKNOWN or UNKNOWN in args:
            return UNKNOWN
        if isinstance(owner, Lexer) and hasattr(owner, attr) \
                and not attr.startswith("_"):
            return getattr(owner, attr)(*args, **kwargs)
        if isinstance(owner, dict) and attr in ("has_key", "get", "keys",
                                                "values", "items"):
            if attr == "has_key":
                return bool(args) and args[0] in owner
            if attr == "get":
                got = owner.get(*args)
                if args and args[0] in owner:
                    self.hits.append((id(owner), args[0]))
                return got
            return list(getattr(owner, attr)())
        if isinstance(owner, str) and attr in _STR_METHODS:
            try:
                return getattr(owner, attr)(*args, **kwargs)
            except (TypeError, ValueError, IndexError, KeyError) as exc:
                raise Raised(str(exc)) from None
        return UNKNOWN


@dataclass
class _Frame:
    local: dict[str, Any]
    globals: set[str]


def truth(value: Any) -> bool:
    """A test's value as Ren'Py would take it; UNKNOWN is false."""
    if value is UNKNOWN:
        return False
    try:
        return bool(value)
    except Exception:  # noqa: BLE001 - a value with no truth is false
        return False


def _load(target: ast.AST) -> ast.AST:
    """An assignment target read as a value."""
    node = ast.parse(ast.unparse(target), mode="eval").body
    return node


def module_assignments(texts: list[tuple[str, str]]
                       ) -> dict[str, tuple[str, int, ast.AST]]:
    """Each name a Python block (an `init python` or `python early`
    block, or a `define`) assigns at its top, with the file, line and
    expression of its last assignment there."""
    out: dict[str, tuple[str, int, ast.AST]] = {}
    for rel, text in texts:
        lines = text.lstrip("﻿").replace("\r\n", "\n").split("\n")
        block: int | None = None
        top: int | None = None
        for i, line in enumerate(lines):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            indent = len(line) - len(line.lstrip())
            if block is not None and indent <= block:
                block = top = None
            if re.match(r"(?:init(?:\s+[-+]?\d+)?\s+)?python\b.*:$",
                        stripped):
                block = indent
                continue
            if block is not None and top is None:
                top = indent
            body_top = block is not None and indent == top
            define = re.match(r"(?:define|default)\s+(?:[-+]?\d+\s+)?"
                              r"([A-Za-z_]\w*)\s*=\s*(.+)$", stripped)
            code = None
            if define and block is None:
                code = f"{define.group(1)} = {define.group(2)}"
            elif body_top and "=" in stripped:
                code = stripped
            if code is None:
                continue
            code = _joined(lines, i, code)
            node = _assignment(code)
            if node is not None:
                out[node[0]] = (rel, i + 1, node[1])
    return out


# The most lines one bracketed expression is read over.
_JOIN_MAX = 200


def _joined(lines: list[str], i: int, code: str) -> str:
    """``code`` (from line ``i``) with the lines its open brackets run
    onto, at most _JOIN_MAX."""
    depth = _open_brackets(code)
    parts = [code]
    j = i
    while depth > 0 and j + 1 < len(lines) and j - i < _JOIN_MAX:
        j += 1
        more = lines[j].strip()
        parts.append(more)
        depth += _open_brackets(more)
    return " ".join(parts)


def _open_brackets(code: str) -> int:
    """How many brackets ``code`` leaves open (strings skipped)."""
    depth, quote, i = 0, "", 0
    while i < len(code):
        ch = code[i]
        if quote:
            if ch == "\\":
                i += 1
            elif ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch == "#":
            break
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        i += 1
    return depth


def _assignment(code: str) -> tuple[str, ast.AST] | None:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(code.rstrip("\\").strip())
    except (SyntaxError, ValueError):
        return None
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.Assign):
        return None
    stmt = tree.body[0]
    if len(stmt.targets) != 1 or not isinstance(stmt.targets[0], ast.Name):
        return None
    return stmt.targets[0].id, stmt.value


@dataclass
class Registration:
    """A `renpy.register_statement` call: the statement's name (``""``
    for the say statement), its parse and execute functions as named
    (None when not a plain name), and where it stands."""

    name: str
    parse: str | None
    execute: str | None
    rel: str
    line: int


_REGISTER_RE = re.compile(r"\bregister_statement\s*\(")


def registrations(texts: list[tuple[str, str]]) -> dict[str, Registration]:
    """The statements the scripts register, by name; the last call of a
    name wins, as in Ren'Py."""
    out: dict[str, Registration] = {}
    for rel, text in texts:
        if "register_statement" not in text:
            continue
        lines = text.lstrip("﻿").replace("\r\n", "\n").split("\n")
        for i, line in enumerate(lines):
            m = _REGISTER_RE.search(line)
            if m is None or line.lstrip().startswith("#"):
                continue
            code = _joined(lines, i, line[m.start():])
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    call = ast.parse("renpy." + code[:_call_end(code)],
                                     mode="eval").body
            except (SyntaxError, ValueError):
                continue
            if not isinstance(call, ast.Call):
                continue
            args = list(call.args)
            keywords = {k.arg: k.value for k in call.keywords if k.arg}
            name_node = args[0] if args else keywords.get("name")
            if not (isinstance(name_node, ast.Constant)
                    and isinstance(name_node.value, str)):
                continue

            def named(key: str) -> str | None:
                node = keywords.get(key)
                return dotted(node) if node is not None else None
            out[name_node.value] = Registration(
                name_node.value, named("parse"), named("execute"), rel,
                i + 1)
    return out


def _call_end(code: str) -> int:
    """The index just past the call's closing bracket in ``code``."""
    depth, quote, i = 0, "", 0
    while i < len(code):
        ch = code[i]
        if quote:
            if ch == "\\":
                i += 1
            elif ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return len(code)


def calls_in(node: ast.AST) -> list[str]:
    """The dotted names ``node`` calls, in order."""
    return [n for c in ast.walk(node) if (n := call_name(c)) is not None]


def closure(functions: dict[str, Def], start: str, depth: int = 4,
            stop: set[str] | frozenset[str] = frozenset()) -> list[Def]:
    """``start`` and the game functions it calls, in turn, ``depth``
    calls deep, leaving out those in ``stop``."""
    seen: dict[str, Def] = {}
    todo = [(start, 0)]
    while todo:
        name, level = todo.pop(0)
        if name in seen or name not in functions:
            continue
        if name in stop and name != start:
            continue
        seen[name] = functions[name]
        if level < depth:
            todo += [(n, level + 1) for n in calls_in(functions[name].node)
                     if n in functions]
    return list(seen.values())
