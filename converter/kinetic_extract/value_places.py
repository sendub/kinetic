"""Where in the story a value may change (docs/plan.md Phase 69 item 5e;
docs/extracting.md, "Conditions").

kinetic_extract.choice_values follows the lines it can read; this module
says for any value a test reads, one the converter cannot work out among
them, which steps of the story's program (choice_values.Ties, its nodes)
may leave it another. It reads every line of the scripts, not only the
statements the program holds, and takes a line for a change unless it is
plainly none:

- a line that sets the variable, in label flow or a `python:` block, by an
  action, by its name (`setattr(store, "x", ...)`, `globals()["x"]`), or by
  a name it is handed or puts together;
- a function with such a line: every line that calls it, and so on through
  the functions that call it. One handed on (`Function(f)` in a `$` line, a
  callback, a table) or run by Ren'Py itself (a method of a Ren'Py class,
  `__eq__`) may run at any time;
- a screen with such a line or call, by itself or through `use`: the `call
  screen` that shows it. From a `show screen` on it may be used at any
  time; one Ren'Py shows itself, or shown some other way, at any time;
- a label's own parameters: the label, and the `return`s it may end by;
- a collection's contents and an attribute's, by the lines that change them
  in place, and those that hand them on (`$ bag = jars`), from there on;
- what a value of unknown kind holds, by every line that changes any
  collection in place.

``None`` for a value that may change at any time, or in a place that is not
found.
"""

from __future__ import annotations

import ast
import bisect
import re
from collections.abc import Iterable
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any

from . import conditions
from .conditions import Assignment
from .flow import _STORY_KINDS
from .parser import (_ACTION_SET_RE, _ANY_SET_RE, _GLOBALS_SET_RE,
                     _NAME_SET_RE, FileParse, init_screen, strip_comment)

# A line of the scripts: (the file's place among the parses, its number).
Line = tuple[int, int]

_STRING_RE = re.compile(
    r"""([A-Za-z]{0,2})("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`)""")
_TOKEN_RE = re.compile(r"(?<![\w.])((?:(?:renpy\s*\.\s*)?store\s*\.\s*)?)"
                       r"([A-Za-z_]\w*)|\.\s*([A-Za-z_]\w*)")
_NAME_RE = re.compile(r"(?:store\.)?([A-Za-z_]\w*)")
_SHOWN_RE = re.compile(r"\[([^\[\]]*(?:\[[^\[\]]*\][^\[\]]*)*)\]")
_AUG = r"(?:[-+*/%&|^@]|//|\*\*|<<|>>)?=(?!=)"
_REST = r"\s*(?:\[[^\]]*\]\s*|\.\s*\w+\s*)*"
_SET_AFTER_RE = re.compile(r"\s*(?::=|" + _AUG + r")")
_PAIR_AFTER_RE = re.compile(
    r"\s*,[\w.\s,\[\]\"'*()]*(?<![-+*/%&|^@=!<>])=(?!=)|\s*(?:,[\w.\s,]*)?\)"
    r"\s*=(?!=)")
_SET_BEFORE_RE = re.compile(
    r"\bfor\s+[\w\s,(]*$|\b(?:as|del|import)\s+(?:[\w.\s]*,\s*)*$")
_INSIDE_SET_RE = re.compile(r"\s*(?:\[[^\]]*\]\s*|\.\s*\w+\s*)+" + _AUG)
_CHANGING = (r"(?:append|extend|insert|pop|popitem|remove|clear|update|"
             r"setdefault|sort|reverse|add|discard|difference_update|"
             r"intersection_update|symmetric_difference_update|appendleft|"
             r"popleft|rotate)")
_CHANGED_RE = re.compile(_REST + r"\.\s*" + _CHANGING + r"\s*\(")
# A line that changes some collection in place.
_IN_PLACE_RE = re.compile(
    r"\.\s*" + _CHANGING + r"\s*\(|\]\s*(?:\.\s*\w+\s*)*" + _AUG
    + r"|\bdel\b.*\[|\bshuffle\s*\(|\b\w*(?:Dict|Set)\w*\s*\("
      r"|\]\s*,[^=]*=(?!=)")
_DEF_RE = re.compile(r"(?:async\s+)?def\s+([A-Za-z_]\w*)")
_CLASS_RE = re.compile(r"class\s+([A-Za-z_]\w*)\s*(?:\((.*)\))?\s*:")
_SCREEN_RE = re.compile(r"screen\s+([A-Za-z_]\w*)")
_INIT_RE = re.compile(
    r"(?:init\b|python\s+early\b|transform\b|image\b|layeredimage\b|"
    r"style\b|translate\b|testcase\b|define\b|default\b)")
_BRANCH_RE = re.compile(r"(?:if|elif|else|for|try|except|finally|with)\b"
                        r"|[\"'].*:$")
_SCREEN_STATEMENT_RE = re.compile(
    r"(?:(show|call|hide)\s+screen|(use))\s+([A-Za-z_]\w*)(.*)")
_CALL_SCREEN_RE = re.compile(
    r"""renpy\.call_screen\s*\(\s*(["'])(\w+)\1""")
# What sets a screen's own variables.
_OWN_SET_RE = re.compile(r"(?:default|\$)\s*(\w+)\s*[-+]?=(?!=)\s*(.+)$")
_OWN_ACTION_RE = re.compile(
    r"\b(?:Set|Toggle)(?:Screen|Local)Variable\s*\(")
_OPENS_RE = re.compile(r"(?i)screen|\bshow|menu|overlay")
_CLOSES_RE = re.compile(r"\b(?:hide_screen|get_screen|has_screen|"
                        r"get_screen_variable|set_screen_variable|Hide)\s*\(")
_ANY_SCREEN_RE = re.compile(
    r"\b(?:show_screen|call_screen|Show|ShowMenu|ShowTransient|ToggleScreen)"
    r"\s*\(\s*[^\"'\s)]|\bscreen\s+expression\b|\buse\s+expression\b")
# A function looked up by a name the line does not hold.
_LOOKUP_RE = re.compile(
    r"\bgetattr\s*\([^,]+,\s*[^\"'\s]|\b(?:globals|locals|vars)\s*\([^)]*\)"
    r"\s*\[\s*[^\"'\s]|__dict__|\beval\s*\(|\bexec\b")
_BY_NAME_RE = re.compile(
    r"Variable|Field|setattr|globals|\bvars\b|__dict__|\bexec\b|\beval\b")
_NEW_CONTEXT_RE = re.compile(r"\bcall_(?:in_new_context|replay)\b|"
                             r"\binvoke_in_new_context\b")
# The screens Ren'Py shows by itself, and the labels it runs so.
_OWN_SCREENS = frozenset({
    "say", "choice", "input", "nvl", "nvl_choice", "notify", "main_menu",
    "navigation", "save", "load", "file_slots", "preferences", "game_menu",
    "confirm", "yesno_prompt", "quick_menu", "history", "skip_indicator",
    "ctc", "bubble", "help", "about", "joystick_preferences", "end_replay",
    "director", "accessibility", "text_history"})
_OWN_LABELS = frozenset({
    "after_load", "after_warp", "before_load", "quit", "hide_windows",
    "_hide_windows", "main_menu_screen", "_library_main_menu", "confirm_quit",
    "game_menu", "_game_menu", "save_screen", "load_screen",
    "preferences_screen"})
_PLAIN_BASES = frozenset({"object", "store.object", "python_object",
                          "renpy.python.RevertableObject", "RevertableObject",
                          "renpy.store.object", "NoRollback",
                          "renpy.store.NoRollback"})
_COMPARES = frozenset({"__eq__", "__ne__", "__lt__", "__le__", "__gt__",
                       "__ge__", "__cmp__"})
_WEIGHS = frozenset({"__bool__", "__nonzero__", "__len__", "__contains__",
                     "__getitem__"})
_ATTRIBUTES = frozenset({"__getattr__", "__getattribute__", "__setattr__",
                         "__get__"})
# Calls whose value is a number, a text or a truth.
_PLAIN_CALLS = re.compile(
    r"(?:renpy\.random|random)\.(?:randint|random|randrange|uniform|gauss)"
    r"|renpy\.(?:input|has_label|has_image|has_screen|loadable|seen_label|"
    r"seen_image|seen_audio|variant|get_physical_size)"
    r"|(?:int|float|str|len|bool|round|abs|sum|ord|chr|any|all|isinstance|"
    r"hasattr|unicode|repr|divmod)")
_PLAIN_METHODS = frozenset({
    "strip", "lstrip", "rstrip", "lower", "upper", "title", "capitalize",
    "replace", "startswith", "endswith", "count", "format", "join", "find",
    "isdigit", "isalpha", "isalnum", "isspace"})
_FRESH_CALLS = frozenset({"list", "dict", "set", "sorted", "tuple",
                          "frozenset"})
_READING_CALLS = frozenset({"len", "abs", "min", "max", "str", "int", "bool",
                            "float", "round", "sum", "any", "all",
                            "isinstance", "sorted", "repr", "enumerate",
                            "range", "zip"})
_READING_METHODS = frozenset({"get", "keys", "values", "items", "count",
                              "index", "has_key"})
_CONTINUED_MAX = 400
# How a test uses a value: compared with another, or for its truth, its
# length or what it holds.
COMPARED, HELD = "compared", "held"


@dataclass
class Spots:
    """The program's nodes a value may change at (coming to one, it may
    have), and those from which on it may at any time. ``missed``: some line
    that sets it is in a scene no way of the story comes to, or run by none
    (of_lines: a function nothing calls, a line run as the game starts)."""

    nodes: set[int] = field(default_factory=set)
    lasting: set[int] = field(default_factory=set)
    missed: bool = False

    def add(self, other: "Spots") -> None:
        self.missed = self.missed or other.missed
        self.nodes |= other.nodes
        self.lasting |= other.lasting


class _AnyTime(Exception):
    """A value may change at any time, or in a place not found."""


@dataclass(frozen=True)
class _Mention:
    """One use of a name in the scripts' code."""

    at: Line
    # After a dot, on another object than the store.
    dotted: bool
    sets: bool      # the line sets it (`x = 1`, `for x in`, `del x`)
    called: bool    # `x(`
    inside: bool    # the line sets a part of it, or changes it in place
    quoted: bool    # the whole of a string


class _File:
    """The lines of one script: what each is written in."""

    def __init__(self, parsed: FileParse) -> None:
        self.rel = parsed.relname
        self.raw = parsed.lines
        count = len(self.raw) + 1
        # The first line of the statement a line is of, and the line of
        # the block that statement stands in (0: none).
        self.first = list(range(count))
        self.parent = [0] * count

    def text(self, line: int) -> str:
        return init_screen(strip_comment(self.raw[line - 1]).strip()) \
            if 0 < line <= len(self.raw) else ""

    def around(self, line: int) -> list[int]:
        """The lines opening the blocks a statement is in, the innermost
        first."""
        out = []
        line = self.parent[self.first[line]]
        while line:
            out.append(line)
            line = self.parent[line]
        return out


@dataclass(frozen=True)
class _Def:
    """A function of the scripts' Python: its lines, its class's name, and
    whether it may only be called by name."""

    at: Line
    name: str
    cls: str | None
    by_name: bool


class Places:
    """Where the values of one project change, on the program of ``ties``
    (kinetic_extract.choice_values.Ties)."""

    def __init__(self, ties: Any, parses: list[tuple[str, FileParse]],
                 variables: dict[str, list[Assignment]],
                 names: Iterable[str]) -> None:
        """``names``: the names whose uses are kept, besides the
        functions' and classes'."""
        self._t = ties
        self._parses = [parsed for _rel, parsed in parses]
        self._variables = variables
        self._files = [_File(parsed) for parsed in self._parses]
        self._file_of = {one.rel: f for f, one in enumerate(self._files)}
        self._defs: dict[Line, _Def] = {}
        self._classes: dict[str, list[tuple[Line, list[str]]]] = {}
        self._methods: set[str] = set()
        self._globals: dict[Line, set[str]] = {}
        self._uses: dict[str, list[_Mention]] = {}
        self._screens: dict[str, list[Line]] = {}
        # Each screen's (statement word, line).
        self._opened: dict[str, list[tuple[str, Line]]] = {}
        # The lines that set a variable by a name in a variable, and by one
        # put together or run as code.
        self._handed: list[Line] = []
        self._built: list[Line] = []
        self._new_context: list[Line] = []
        self._dynamic: list[Line] = []
        self._any_screen = self._lookup = self._store_alias = False
        self._names = set(names)
        for f, one in enumerate(self._files):
            self._blocks_of(f, one)
        self._names |= {d.name for d in self._defs.values()}
        self._names |= self._classes.keys()
        for f, one in enumerate(self._files):
            self._read(f, one)
        self._place_ops()
        self._function: dict[str, Spots | None] = {}
        self._screen: dict[str, Spots | None] = {}
        self._gives_back: dict[str, str | None] = {}
        self._of: dict[Any, Spots | None] = {}
        self._after: dict[frozenset[int], bytearray] = {}
        self._in_place: list[Line] | None = None
        self._suspect: bytearray | None = None
        # The scenes the story may go to from anywhere: those a screen that
        # may be open there jumps to, and those it or the game's code
        # calls, whose lines may run at any time if the story goes on where
        # it was, the scene come back from.
        self.jumped, self.called = self._from_anywhere()
        self._jump_time = ties._closure(self.jumped)
        self._any_scene = ties._closure(self.called)
        self._call_time = self._come_back(self.called)

    # -- the lines ---------------------------------------------------------

    def _blocks_of(self, f: int, one: _File) -> None:
        """Each line's statement and block, the functions and classes."""
        stack: list[tuple[int, int]] = []
        first = depth = 0
        until = ""   # inside a string over several lines
        decorated = False
        count = len(one.raw)
        n = 0
        while n < count:
            n += 1
            raw = one.raw[n - 1]
            if until:
                one.first[n] = first
                if until in raw:
                    until = ""
                continue
            text = strip_comment(raw)
            head = text.strip()
            if not head:
                continue
            if depth > 0:
                one.first[n] = first
                depth += _depth(head)
                until = _open_string(head)
                continue
            indent = len(text) - len(text.lstrip(" \t"))
            while stack and stack[-1][0] >= indent:
                stack.pop()
            first = n
            parent = one.parent[n] = stack[-1][1] if stack else 0
            stack.append((indent, n))
            until = _open_string(head)
            depth = _depth(head)
            if depth > 0 and not self._closes(one.raw, n, depth):
                depth = 0
            if head.startswith("@"):
                decorated = True
                continue
            m = _CLASS_RE.match(head)
            if m:
                self._classes.setdefault(m[1], []).append((
                    (f, n), [b.strip() for b in (m[2] or "").split(",")
                             if b.strip()]))
            m = _DEF_RE.match(head)
            if m:
                above = one.text(parent) if parent else ""
                cls = _CLASS_RE.match(above)
                self._defs[f, n] = _Def((f, n), m[1], cls and cls[1],
                                        not decorated and not any(
                    _DEF_RE.match(one.text(p)) for p in one.around(n)))
                if cls:
                    self._methods.add(m[1])
            decorated = False

    @staticmethod
    def _closes(raw: list[str], n: int, depth: int) -> bool:
        """Whether the brackets open after line ``n`` close soon."""
        for line in raw[n:n + _CONTINUED_MAX]:
            depth += _depth(strip_comment(line))
            if depth <= 0:
                return True
        return False

    def _read(self, f: int, one: _File) -> None:
        """The uses of the names in one file, and its screens."""
        names = self._names
        for n in range(1, len(one.raw) + 1):
            raw = one.raw[n - 1]
            if not raw.strip():
                continue
            text = strip_comment(raw)
            head = text.strip()
            at = (f, n)
            if "screen" in head or head.startswith("use"):
                m = _SCREEN_RE.match(init_screen(head))
                if m:
                    self._screens.setdefault(m[1], []).append(at)
                m = _SCREEN_STATEMENT_RE.match(head)
                if m and m[3] != "expression":
                    self._opened.setdefault(m[3], []).append(
                        (m[1] or m[2], at))
            if _ANY_SCREEN_RE.search(head):
                self._any_screen = True
            if _LOOKUP_RE.search(head):
                self._lookup = True
            if "store" in head and re.search(
                    r"\bstore\s+as\b|=\s*(?:renpy\s*\.\s*)?store\s*$", head):
                self._store_alias = True
            if _NEW_CONTEXT_RE.search(head):
                self._new_context.append(at)
            if _BY_NAME_RE.search(head):
                self._named_sets(at, head)
            code = head
            if '"' in head or "'" in head or "`" in head:
                code = _STRING_RE.sub(
                    lambda m: self._string(at, m, head), head)
            if code.startswith("global "):
                inside = next((p for p in one.around(n) if (f, p)
                               in self._defs), None)
                if inside is not None:
                    self._globals.setdefault((f, inside), set()).update(
                        re.findall(r"[A-Za-z_]\w*", code[7:]))
                continue
            for m in _TOKEN_RE.finditer(code):
                name = m[2] or m[3]
                if name in names:
                    self._use(at, name, m[2] is None, code, m.end(),
                              m.start())

    def _string(self, at: Line, m: re.Match[str], line: str) -> str:
        """A string of a line's code: its place holder, its fields read."""
        inner = m[2][1:-1]
        whole = _NAME_RE.fullmatch(inner) or re.fullmatch(
            r"[A-Za-z_][\w.]*\.([A-Za-z_]\w*)", inner)
        if whole is not None:
            if whole[1] in self._names or whole[1] in self._screens \
                    or _OPENS_RE.search(line):
                self._uses.setdefault(whole[1], []).append(
                    _Mention(at, False, False, False, False, True))
            return m[1] + '""'
        shown = _SHOWN_RE.findall(inner) if "[" in inner else []
        if "f" in m[1].lower():
            shown += re.findall(r"\{([^{}]*)\}", inner)
        for part in shown:
            for t in _TOKEN_RE.finditer(part):
                name = t[2] or t[3]
                if name in self._names and re.match(
                        r"\s*\(", part[t.end():]):
                    self._uses.setdefault(name, []).append(
                        _Mention(at, t[2] is None, False, True, False, False))
        return m[1] + '""'

    def _use(self, at: Line, name: str, dotted: bool, code: str, end: int,
             start: int) -> None:
        after = code[end:]
        outside = _depth(code[:start]) <= 0
        sets = bool(
            (outside and _SET_AFTER_RE.match(after)
             or re.match(r"\s*:=", after)
             or _PAIR_AFTER_RE.match(after)
             and (outside or re.match(r"(?:\$\s*)?\(", code)))
            or _SET_BEFORE_RE.search(code[:start]))
        self._uses.setdefault(name, []).append(_Mention(
            at, dotted, sets, bool(re.match(r"\s*\(", after)),
            bool(_INSIDE_SET_RE.match(after) or _CHANGED_RE.match(after)
                 or re.search(r"\bdel\s+$", code[:start])),
            False))

    def _named_sets(self, at: Line, line: str) -> None:
        """Keep a line that sets a variable by a name it is handed, or
        puts together (kinetic_extract.parser's _scan_name_sets), and one
        that sets an attribute so."""
        if _ANY_SET_RE.search(line):
            self._built.append(at)
        for m in (*_NAME_SET_RE.finditer(line),
                  *_GLOBALS_SET_RE.finditer(line)):
            name = m[1].strip().replace("\\", "")
            if re.fullmatch(r"""["'][\w.]*["']""", name):
                continue
            if re.fullmatch(r"[\w.]+", name) and not m[0].endswith("("):
                self._handed.append(at)
            else:
                self._built.append(at)
        if re.search(r"__dict__|\bvars\s*\(|\b(?:setattr|\w+Field\w*)\s*\("
                     r"\s*[^,()]+,\s*[^\"'\s]", line):
            self._dynamic.append(at)

    # -- the program -------------------------------------------------------

    def _place_ops(self) -> None:
        """The program's steps by line, and the runs of steps of each block
        it reads."""
        ops = self._t._ops
        self._by_line: dict[Line, list[int]] = {}
        # Each arm's or choice's head line -> its forks (one may be laid
        # out more than once) and its place there.
        self._heads: dict[Line, list[tuple[int, int]]] = {}
        self._odd: set[int] = set()   # a screen's choice, its arms elsewhere
        ends = [n for n, op in enumerate(ops) if op.kind == "end"]
        # Each file's steps, as the first and the one past the last.
        self._runs: dict[int, tuple[int, int]] = {}
        lo = 0
        for n in ends:
            f = self._file(self._parses[ops[n].file].relname)
            if f is not None:
                self._runs[f] = (lo, n)
            lo = n + 1
        self._line_of = [0] * len(ops)
        for n, op in enumerate(ops):
            if not op.source:
                continue
            at = self.line(op.source)
            if at is None:
                continue
            if op.file >= 0 and self._parses[op.file] is self._parses[at[0]]:
                self._line_of[n] = at[1]
            self._by_line.setdefault(at, []).append(n)
            if op.menu is None:
                continue
            record = self._parses[op.file].menus[op.menu]
            if record.screen is not None:
                self._odd.add(n)
                continue
            sources = record.condition.sources \
                if record.condition is not None else record.choice_sources
            for k, source in enumerate(sources[:len(op.alts)]):
                head = self.line(source)
                if head is not None:
                    self._heads.setdefault(head, []).append((n, k))

    def _file(self, rel: str) -> int | None:
        return self._file_of.get(rel)

    def line(self, source: str) -> Line | None:
        rel, _sep, line = source.rpartition(":")
        f = self._file(rel)
        return None if f is None or not line.isdigit() else (f, int(line))

    def _flow(self, at: Line) -> Spots:
        """The nodes a line of label flow runs at, or before."""
        f, line = at
        one = self._files[f]
        line = one.first[line] if line < len(one.first) else line
        got = self._by_line.get((f, line)) or self._t._block_at(
            f"{one.rel}:{line}")
        heads = self._heads.get((f, line))
        if heads:
            return self._reached({fork for fork, _k in heads})
        if got:
            return self._reached(set(got))
        nodes: set[int] = set()
        ops = self._t._ops
        runs = [self._runs[f]] if f in self._runs else []
        for above in one.around(line):
            heads = self._heads.get((f, above))
            if heads:
                runs = [(ops[n].alts[k], ops[n].alt_ends[k])
                        for n, k in heads]
                break
            on = self._by_line.get((f, above), [])
            block = self._t._block_at(f"{one.rel}:{above}")
            if block:
                return self._reached(set(block))
            if not on and _BRANCH_RE.match(one.text(above)):
                raise _AnyTime
            nodes.update(on)
        if not runs:
            raise _AnyTime
        for lo, hi in runs:
            nodes |= self._beside(lo, hi, f, line)
        return self._reached(nodes)

    def _beside(self, lo: int, hi: int, f: int, line: int) -> set[int]:
        """Where a line no step is made of runs, of a block's steps ``lo``
        to ``hi``: before the first written after it, else as the block
        ends; the same beside each copy of those steps."""
        lines = self._line_of
        after = self._next(lo, hi, line)
        before = max((n for n in range(max(lo, after - 8), after)
                      if lines[n]), default=None)
        if before in self._odd:
            raise _AnyTime
        out = {after}
        if after != hi:
            out.update(self._by_line[f, lines[after]])
        elif before is not None:
            for n in self._by_line[f, lines[before]]:
                out.update(self._t._succ[n])
        return out

    def _next(self, lo: int, hi: int, line: int) -> int:
        if not hasattr(self, "_sorted"):
            self._sorted: dict[tuple[int, int],
                               tuple[list[int], list[int]]] = {}
        got = self._sorted.get((lo, hi))
        if got is None:
            pairs = sorted((self._line_of[n], n) for n in range(lo, hi)
                           if self._line_of[n])
            got = self._sorted[lo, hi] = ([a for a, _n in pairs],
                                          [n for _a, n in pairs])
        k = bisect.bisect_right(got[0], line)
        return got[1][k] if k < len(got[1]) else hi

    def _reached(self, nodes: set[int]) -> Spots:
        """Those of ``nodes`` the story comes to; _AnyTime when one may run
        at any time, or in a scene the story is not seen to come to whose
        label the game's code names, or Ren'Py runs."""
        t = self._t
        if any(self._call_time[n] for n in nodes):
            raise _AnyTime
        out = {n for n in nodes if t._story[n] or self._jump_time[n]
               or self._any_scene[n]}
        if out != nodes:
            if self._suspect is None:
                literals: set[str] = set().union(
                    *(p.literals for p in self._parses))
                called = [t._labels[step.target] for p in self._parses
                          for steps, _uses in p.screens.values()
                          for step in steps if step.target in t._labels]
                self._suspect = t._closure(dict.fromkeys(
                    n for n in (*called, *(
                        n for name, n in t._labels.items()
                        if name in literals or name in _OWN_LABELS))
                    if not t._story[n]))
            if any(self._suspect[n] and (
                    (at := t._label_of(n)) < 0
                    or (t._ops[at].event is None or t._ops[at].event.name
                        not in t._gallery)) for n in nodes - out):
                raise _AnyTime
        return Spots(out, missed=out != nodes)

    def _from_anywhere(self) -> tuple[list[int], list[int]]:
        """The first steps of the scenes ``jumped`` and ``called`` hold."""
        t = self._t
        jumped: list[int] = []
        called: list[int] = list(t._sent)
        for parsed in self._parses:
            for name, (steps, _uses) in parsed.screens.items():
                if self._only_called(name, set()):
                    continue   # its scenes are in the story's own ways
                for step in steps:
                    at = t._labels.get(step.target or "")
                    if at is not None and (step.target or "").split(".")[
                            0] not in t._gallery:
                        (jumped if step.kind == "jump" else called).append(at)
        return list(dict.fromkeys(jumped)), list(dict.fromkeys(called))

    def _come_back(self, roots: list[int]) -> bytearray:
        """The steps a way from ``roots`` passes that then comes to its
        `return`."""
        t = self._t
        seen = bytearray(len(t._succ))
        todo = [n for n in roots if t._may_return[n]]
        while todo:
            n = todo.pop()
            if not seen[n]:
                seen[n] = 1
                todo += [m for m in (*t._succ[n], *t._callees.get(n, ()))
                         if t._may_return[m]]
        return seen

    def _only_called(self, name: str, seen: set[str]) -> bool:
        """Whether a screen is shown by `call screen` alone, by itself or
        in others."""
        if name in seen:
            return True
        seen.add(name)
        if name in _OWN_SCREENS or self._any_screen or any(
                use.quoted and _OPENS_RE.search(text := self._files[
                    use.at[0]].text(use.at[1]))
                and not _CLOSES_RE.search(text)
                and not re.search(r"\bcall_screen\s*\(", text)
                for use in self._uses.get(name, ())):
            return False
        for word, (f, line) in self._opened.get(name, ()):
            if word == "show":
                return False
            if word == "use":
                one = self._files[f]
                holder = next((m[1] for p in one.around(line)
                               if (m := _SCREEN_RE.match(one.text(p)))), None)
                if holder is None or not self._only_called(holder, seen):
                    return False
        return True

    # -- where a line runs ---------------------------------------------------

    def _runs_at(self, use: _Mention, call: bool, seen: set[Any]) -> Spots:
        """Where the line of ``use`` runs; with ``call`` it holds a
        function's name, which it calls, or may hand on."""
        f, line = use.at
        one = self._files[f]
        line = one.first[line]
        around = one.around(line)
        text = one.text(line)
        handed = call and (not use.called or "lambda" in text)
        for above in (line, *around):
            made = self._defs.get((f, above))
            if made is not None and above != line:
                if handed:
                    raise _AnyTime
                return self._def_runs(made, seen)
            opener = one.text(above)
            if above != line or opener.endswith(":"):
                m = _SCREEN_RE.match(opener)
                if m:
                    return self._screen_runs(m[1], seen)
        if any(_CLASS_RE.match(one.text(p)) or _INIT_RE.match(one.text(p))
               for p in (line, *around)):
            # Run once, before the story: nothing of it stays, unless it
            # hands a function on.
            if handed:
                raise _AnyTime
            return Spots()
        if handed:
            raise _AnyTime
        return self._flow((f, line))

    def _def_runs(self, made: _Def, seen: set[Any]) -> Spots:
        """Where the function runs: at each line that calls it."""
        if not made.by_name:
            raise _AnyTime
        names = [made.name]
        if made.cls is not None:
            if not self._plain_class(made.cls):
                raise _AnyTime
            if made.name in ("__init__", "__new__"):
                names = self._class_names(made.cls)
            elif made.name.startswith("__"):
                raise _AnyTime
        out = Spots()
        for name in names:
            out.add(self._memo(self._function, name, seen,
                               lambda: self._calls(name, seen)))
        return out

    def _memo(self, memo: dict[str, Spots | None], name: str, seen: set[Any],
              ask: Any) -> Spots:
        """``ask``, kept unless it was cut short by one being asked."""
        if name in memo:
            got = memo[name]
            if got is None:
                raise _AnyTime
            return got
        key = (id(memo), name)
        if key in seen:
            return Spots()   # asked further out, where its lines count
        outermost = not seen
        seen.add(key)
        try:
            got = ask()
        except _AnyTime:
            memo[name] = None
            raise
        if outermost:
            memo[name] = got
        return got

    def _calls(self, name: str, seen: set[Any]) -> Spots:
        out = Spots()
        for use in self._uses.get(name, ()):
            text = self._files[use.at[0]].text(use.at[1])
            m = _DEF_RE.match(text) or _CLASS_RE.match(text)
            if m and m[1] == name:
                continue
            if use.quoted:
                if self._lookup or "getattr" in text:
                    raise _AnyTime
                continue
            if use.sets and not use.called:
                continue   # another value under the name
            out.add(self._runs_at(use, True, seen))
        return out

    def _class_names(self, cls: str) -> list[str]:
        """The class and those made from it."""
        out = [cls]
        for name in out:
            out += [other for other, made in self._classes.items()
                    if other not in out and any(name in bases
                                                for _at, bases in made)]
        return out

    def _plain_class(self, cls: str, depth: int = 0) -> bool:
        """Whether Ren'Py runs none of a class's methods itself: it and all
        it is made from are the game's own."""
        made = self._classes.get(cls)
        return bool(made) and depth < 20 and all(
            base in _PLAIN_BASES or self._plain_class(base, depth + 1)
            for _at, bases in made or () for base in bases)

    def _screen_runs(self, name: str, seen: set[Any]) -> Spots:
        return self._memo(self._screen, name, seen,
                          lambda: self._shows(name, seen))

    def _shows(self, name: str, seen: set[Any]) -> Spots:
        """Where a screen may be used: from each `show screen` on, at each
        `call screen`, and where a screen that uses it is."""
        if name in _OWN_SCREENS:
            raise _AnyTime
        out = Spots()
        for word, (f, line) in self._opened.get(name, ()):
            if word == "hide":
                continue
            if word == "use":
                holder = next((m for p in self._files[f].around(line)
                               if (m := _SCREEN_RE.match(
                                   self._files[f].text(p)))), None)
                if holder is None:
                    raise _AnyTime
                out.add(self._screen_runs(holder[1], seen))
                continue
            got = self._flow((f, line))
            if word == "call":
                out.nodes |= got.nodes
            else:
                out.nodes |= got.nodes
                out.lasting |= got.nodes
        for use in self._uses.get(name, ()):
            if not use.quoted:
                continue
            text = self._files[use.at[0]].text(use.at[1])
            if self._any_screen:
                raise _AnyTime
            if not _OPENS_RE.search(text) or _CLOSES_RE.search(text):
                continue
            got = self._runs_at(use, False, seen)
            out.nodes |= got.nodes
            if re.search(r"\bshow_screen\s*\(", text):
                out.lasting |= got.nodes
            elif not re.search(r"\bcall_screen\s*\(", text):
                raise _AnyTime
        return out

    # -- a value -------------------------------------------------------------

    def ask(self, key: Any, ask: Any) -> Spots | None:
        if key not in self._of:
            try:
                self._of[key] = ask()
            except (_AnyTime, RecursionError):
                self._of[key] = None
        return self._of[key]

    def of_term(self, term: str, use: str) -> Spots | None:
        """Where the value a test names ``term`` (`dice`, `helper.oil`,
        `len(jars)`, `flags['met']`), read as ``use``, may change."""
        return self.ask((term, use), lambda: self._term(term, use))

    def of_lines(self, sources: Iterable[str], var: str | None = None
                 ) -> Spots | None:
        """Where the lines ``sources`` run; those of a label's parameter
        ``var`` among them where the label starts and ends."""
        sources = tuple(sources)

        def ask() -> Spots:
            out = Spots()
            for source in sources:
                at = self.line(source)
                if at is None:
                    raise _AnyTime
                if source in given:
                    continue
                got = self._runs_at(
                    _Mention(at, False, True, False, False, False), False,
                    set())
                out.add(got)
                out.missed = out.missed or not (got.nodes or got.lasting)
            for label in labels:
                self._parameter(label, out)
            return out

        given = {a.source for a in self._variables.get(var or "", ())
                 if a.op in ("parameter", "argument")}
        labels = [] if given.isdisjoint(sources) else [
            label for parsed in self._parses
            for label, params in parsed.label_params.items()
            if any(p.name == var for p in params)]
        return self.ask(("lines", sources, *labels), ask)

    def _term(self, term: str, use: str) -> Spots:
        try:
            node = ast.parse(term, mode="eval").body
        except (SyntaxError, ValueError):
            raise _AnyTime from None
        out = Spots()
        if conditions.is_item(term):
            base = conditions._item_parts(node)
            if base is not None and conditions.is_dict(
                    base[0], self._variables):
                self._item(term, base[0], use, out)
                self._unseen([term], out)
                return out
        self._expression(node, use, out)
        self._unseen({name for part in ast.walk(node)
                      if isinstance(part, (ast.Name, ast.Attribute))
                      and (name := conditions._variable(part)[0])}, out)
        return out

    def _unseen(self, names: Iterable[str], out: Spots) -> None:
        """The calls whose label is not read, past which one of ``names``
        may be anything (choice_values.Ties.unseen)."""
        nodes = out.nodes | out.lasting
        for name in names:
            for n in self._t.unseen(name, conditions.sets_of(
                    name, self._variables), nodes):
                # After it too: a question in a label that calls itself is
                # not asked again at the call inside.
                out.nodes |= {n, n + 1}

    def _expression(self, node: ast.AST, use: str, out: Spots) -> None:
        if isinstance(node, ast.Constant):
            return
        if isinstance(node, ast.Name):
            self._variable(node.id, use, out)
        elif isinstance(node, ast.Attribute):
            name = conditions._variable(node)[0]
            if name is not None:
                self._variable(name, use, out)
            else:
                self._attribute(node, use, out)
        elif isinstance(node, (ast.BinOp, ast.UnaryOp)):
            for part in ast.iter_child_nodes(node):
                if isinstance(part, ast.expr):
                    self._expression(part, COMPARED, out)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                and node.func.id in conditions._PURE:
            for part in node.args:
                self._expression(part, HELD if node.func.id == "len"
                                 else COMPARED, out)
        elif isinstance(node, ast.Subscript):
            base: ast.AST = node
            while isinstance(base, ast.Subscript):
                base = base.value
            if not isinstance(base, (ast.Name, ast.Attribute)):
                raise _AnyTime
            self._expression(base, HELD, out)
            part: ast.AST = node
            while isinstance(part, ast.Subscript):
                self._expression(part.slice, COMPARED, out)
                part = part.value
            self._any_change(out)
        else:
            raise _AnyTime

    def _lines_of(self, uses: Iterable[_Mention], out: Spots) -> None:
        for use in uses:
            out.add(self._runs_at(use, False, set()))

    def _by_name(self, name: str, out: Spots) -> None:
        """The lines that set the variable by its name."""
        quoted = [use for use in self._uses.get(name, ()) if use.quoted]
        self._lines_of([use for use in quoted if _BY_NAME_RE.search(
            self._files[use.at[0]].text(use.at[1]))], out)
        self._lines_of([_Mention(at, False, True, False, False, False)
                        for at in (*self._built,
                                   *(self._handed if self._t._name_sets.
                                     is_handed(name) else ()))],
                       out)

    def _settings(self, name: str) -> list[_Mention]:
        """The lines that set the variable, but one that sets a function's
        own of the same name, and its `default`."""
        out = []
        for use in self._uses.get(name, ()):
            if not use.sets or use.dotted and not (
                    self._store_alias and not use.quoted):
                continue
            f, line = use.at
            one = self._files[f]
            text = one.text(one.first[line])
            if re.match(r"(?:default|define)\b", text):
                continue
            inside = next((p for p in one.around(line)
                           if (f, p) in self._defs), None)
            if inside is not None and not use.dotted \
                    and name not in self._globals.get((f, inside), ()) \
                    and not re.search(r"\bstore\s*\.\s*" + name, text):
                continue
            out.append(use)
        return out

    def _variable(self, name: str, use: str, out: Spots) -> None:
        if name == "_return":
            self._returned(use, out)
            return
        if name not in self._variables:
            raise _AnyTime
        sets = [a for a in self._variables.get(name, ())
                if a.op not in ("default", "define")]
        settings = self._settings(name)
        self._lines_of(settings, out)
        self._by_name(name, out)
        known = {use.at for use in settings}
        for a in sets:
            at = self.line(a.source)
            if at is None:
                raise _AnyTime
            if at not in known and a.op != "parameter":
                out.add(self._runs_at(
                    _Mention(at, False, True, False, False, False), False,
                    set()))
        for parsed in self._parses:
            for label, params in parsed.label_params.items():
                if any(p.name == name for p in params):
                    self._parameter(label, out)
        kinds = [self._kind(a) for a in self._variables.get(name, ())]
        if len(known - {self.line(a.source) for a in sets}):
            kinds.append(None)   # a line only this module finds
        self._contents(name, kinds, use, out)

    def _contents(self, name: str, kinds: list[str | None], use: str,
                  out: Spots) -> None:
        """What may change in the value itself, by the ``kinds`` (_kind) of
        what sets it."""
        if all(kind == "plain" for kind in kinds):
            return
        if use == COMPARED:
            if self._methods & _COMPARES:
                raise _AnyTime
            return
        if self._methods & _WEIGHS:
            raise _AnyTime
        if None in kinds:
            self._any_change(out)
            return
        # A collection the scripts make for it: by its own name, and from
        # where another has it on.
        for one in self._uses.get(name, ()):
            if one.quoted or one.dotted or one.sets or self._only_reads(one):
                continue
            got = self._runs_at(one, False, set())
            text = self._files[one.at[0]].text(one.at[1])
            out.nodes |= got.nodes
            out.lasting |= got.lasting
            if not one.inside:
                f, line = one.at
                if self._in_code(f, line) or _INIT_RE.match(text):
                    raise _AnyTime
                out.lasting |= got.nodes

    def _in_code(self, f: int, line: int) -> bool:
        """Whether a line is a function's, a screen's or run at init."""
        one = self._files[f]
        return any((f, p) in self._defs or _SCREEN_RE.match(one.text(p))
                   or _CLASS_RE.match(one.text(p))
                   or _INIT_RE.match(one.text(p)) for p in one.around(line))

    def _only_reads(self, use: _Mention) -> bool:
        """Whether a line only looks at the collection: a test, a loop
        over it."""
        f, line = use.at
        text = self._files[f].text(self._files[f].first[line])
        m = re.match(r"(?:if|elif|while|showif)\s+(.*):$", text) \
            or re.match(r"[\"'].*[\"']\s*(?:\(.*\)\s*)?if\s+(.*):$", text)
        if m is None:
            return bool(re.match(r"for\s+[\w\s,()]+\s+in\s+[\w.]+\s*:$",
                                 text))
        try:
            tree = ast.parse(m[1].strip(), mode="eval")
        except (SyntaxError, ValueError, RecursionError):
            return False
        return all(
            not isinstance(node, (ast.Call, ast.Lambda, ast.NamedExpr))
            or isinstance(node, ast.Call) and (
                isinstance(node.func, ast.Name)
                and node.func.id in _READING_CALLS
                or isinstance(node.func, ast.Attribute)
                and node.func.attr in _READING_METHODS)
            for node in ast.walk(tree))

    def _any_change(self, out: Spots) -> None:
        """Every line that changes some collection in place."""
        if self._in_place is None:
            self._in_place = []
            for f, one in enumerate(self._files):
                for n, raw in enumerate(one.raw, 1):
                    if ("]" in raw or "(" in raw) and _IN_PLACE_RE.search(
                            _STRING_RE.sub('""', strip_comment(raw))):
                        self._in_place.append((f, n))
        got = self.ask("in place", self._change_places)
        if got is None:
            raise _AnyTime
        out.add(got)

    def _change_places(self) -> Spots:
        out = Spots()
        self._lines_of([_Mention(at, False, True, False, True, False)
                        for at in self._in_place or ()], out)
        return out

    def _item(self, name: str, base: str, use: str, out: Spots) -> None:
        """A part of a dictionary written out (conditions.item_name)."""
        self._lines_of(self._settings(base), out)
        self._by_name(base, out)
        kinds: list[str | None] = []
        for a in conditions.sets_of(name, self._variables):
            kinds.append(self._kind(a))
            if a.op in ("default", "define"):
                continue
            at = self.line(a.source)
            if at is None:
                raise _AnyTime
            got = self._runs_at(
                _Mention(at, False, True, False, True, False), False, set())
            out.add(got)
            if a.op == "held":
                if self._in_code(*at):
                    raise _AnyTime
                out.lasting |= got.nodes
        if any(kind != "plain" for kind in kinds) and use != COMPARED:
            self._any_change(out)
        elif any(kind != "plain" for kind in kinds) \
                and self._methods & _COMPARES:
            raise _AnyTime

    def _attribute(self, node: ast.Attribute, use: str, out: Spots) -> None:
        """An attribute of an object the scripts make of a class of their
        own, or a persistent field."""
        if not isinstance(node.value, ast.Name) \
                or node.attr in self._methods \
                or self._methods & _ATTRIBUTES:
            raise _AnyTime
        holder, name = node.value.id, node.attr
        kept = holder == "persistent"
        if holder not in self._variables and not kept:
            raise _AnyTime
        for a in () if kept else self._variables.get(holder, ()):
            text = a.value.strip()
            if a.op == "python":
                text = text.partition("=")[2].strip()
            m = re.match(r"([A-Za-z_]\w*)\s*\(", text)
            if a.op not in ("default", "define", "=", "python") \
                    or m is None or not self._plain_class(m[1]):
                raise _AnyTime
        if not kept:
            self._variable(holder, COMPARED, out)
        self._lines_of([one for one in self._uses.get(name, ())
                        if one.sets and one.dotted or one.quoted
                        and _BY_NAME_RE.search(self._files[one.at[0]].text(
                            one.at[1]))], out)
        self._lines_of([_Mention(at, False, True, False, False, False)
                        for at in self._dynamic], out)
        if use != COMPARED:
            if self._methods & _WEIGHS:
                raise _AnyTime
            self._any_change(out)
        elif self._methods & _COMPARES:
            raise _AnyTime

    def _parameter(self, label: str, out: Spots) -> None:
        """A label's parameter is the call's own: set as the label starts,
        the caller's again as it returns."""
        at = self._t._labels.get(label)
        if at is not None and (self._t._story[at] or self._t._any_time[at]):
            out.add(self._reached({at}))
            out.nodes.update(self._t._ends_of(at))

    def _returned(self, use: str, out: Spots) -> None:
        """`_return`: a `return` but `return _return`, a call that is not
        read, any screen called."""
        from .choice_values import KEPT
        t = self._t
        computed = len(t._succ) - 1
        out.nodes.update(n for n, entries in t._callees.items()
                         if not entries or computed in entries)
        out.nodes.update(n for n in t._returns if t.returned(n) is not KEPT)
        self._lines_of(self._settings("_return"), out)
        self._by_name("_return", out)
        for uses in self._opened.values():
            for word, at in uses:
                if word == "call":
                    out.add(self._flow(at))
        self._lines_of([_Mention(at, False, True, False, False, False)
                        for at in self._new_context], out)
        self._contents("_return", [None], use, out)

    # -- the kind of a value -------------------------------------------------

    def _kind(self, a: Assignment) -> str | None:
        """What a line sets a variable to: "plain", a value nothing can
        change (a number, a text, a truth), "fresh", a collection made for
        it, or None."""
        text = a.value.strip()
        if a.op in ("+=", "-="):
            return "plain" if conditions.literal_node(
                _parsed(text)) is not conditions.UNKNOWN else None
        if a.op == "screen":
            at = self.line(a.source)
            line = "" if at is None else self._files[at[0]].text(at[1])
            if a.value == "input":
                return "plain"
            for m in _ACTION_SET_RE.finditer(line):
                if m[3] != a.var:
                    continue
                if m[0].startswith("Toggle"):
                    return "plain"
                rest = re.match(r"\s*,\s*([^,()\[\]{}]*)[,)]",
                                line[m.end():])
                if rest is None or self._plain_value(
                        _parsed(rest[1]), 0) != "plain":
                    return None
            return "plain" if line else None
        if a.op == "python":
            m = re.match(r"(?:store\s*\.\s*)?" + re.escape(a.var)
                         + r"\s*([-+])?=(?!=)\s*(.*)$", text)
            if m is None:
                return None
            text = m[2]
            if m[1]:
                return "plain" if conditions.literal_node(
                    _parsed(text)) is not conditions.UNKNOWN else None
        elif a.op not in ("=", "default", "define"):
            return None
        if text == "_return":
            from .choice_values import _TooLarge
            try:
                return self._answered(a.source)
            except _TooLarge:
                return None
        m = _CALL_SCREEN_RE.match(text)
        if m is not None:
            return self._screen_gives(m[2])
        return self._plain_value(_parsed(text), 0)

    def _answered(self, source: str) -> str | None:
        """_kind of what `_return` holds at the line ``source``: what the
        screens and the labels called straight before it give (docs/plan.md
        Phase 69 item 10)."""
        from .choice_values import KEPT, LAST_MAX
        t, at = self._t, self.line(source)
        todo = list(self._by_line.get(at, ())) if at is not None else []
        if not todo:
            return None
        put = Spots()
        alone = False   # set at any time: nothing may run between
        for ask in (
                lambda: self._lines_of([*self._settings("_return"), *(
                    _Mention(one, False, True, False, False, False)
                    for one in self._new_context)], put),
                lambda: self._by_name("_return", put)):
            try:
                ask()
            except _AnyTime:
                alone = True
        seen = set(todo)
        while todo:
            n = todo.pop()
            entered = t._calls_of.get(n, ())
            back = [*t._preds[n], *entered]
            if not back or len(seen) > LAST_MAX:
                return None
            for p in back:
                op = t._ops[p] if p < len(t._ops) else None
                if p in put.nodes or p in put.lasting:
                    return None
                if op is not None and p in t._callees and p not in entered:
                    if op.target is None or not t._callees[p]:
                        return None
                    for end in (end for entry in t._callees[p]
                                for end in t._ends_of(entry)):
                        if t.returned(end) is KEPT:
                            if end not in seen:
                                seen.add(end)
                                todo.append(end)
                            continue
                        value = t._ops[end].statement.strip()[6:].strip()
                        if value and self._plain_value(
                                _parsed(value), 0) != "plain":
                            return None
                    continue
                if op is not None and op.statement.startswith("call screen"):
                    m = _SCREEN_STATEMENT_RE.match(op.statement)
                    if m is None or self._screen_gives(m[3]) != "plain":
                        return None
                    continue
                if alone and op is not None and (
                        op.kind == "fork" or op.kind == "set"
                        and "(" in (op.event.text or "")
                        or op.kind == "emit"
                        and op.event.kind in _STORY_KINDS):
                    return None
                if p not in seen:
                    seen.add(p)
                    todo.append(p)
        return "plain"

    def _screen_gives(self, name: str) -> str | None:
        """_kind of what a screen gives back when it is called."""
        if name not in self._gives_back:
            self._gives_back[name] = None   # a screen that uses itself
            self._gives_back[name] = self._read_screen(name)
        return self._gives_back[name]

    def _read_screen(self, name: str) -> str | None:
        from .challenges import given
        made = self._screens.get(name, ())
        if len(made) != 1:
            return None
        f, head = made[0]
        one = self._files[f]
        gives: list[ast.AST | None] = []
        # What it sets its own variables to; its parameters may be anything.
        own: dict[str, list[ast.AST | None]] = {
            word: [None] for word in re.findall(
                r"\w+", one.text(head).partition("(")[2])}
        for n in range(head + 1, len(one.raw) + 1):
            if n > head + 1 and one.first[n] == n and one.text(n) \
                    and head not in one.around(n):
                break
            text = one.text(n)
            m = _SCREEN_STATEMENT_RE.match(text)
            if m is not None and m[2]:
                if self._screen_gives(m[3]) != "plain":
                    return None
                continue
            gives += given(text)
            m = _OWN_SET_RE.match(text)
            if m is not None:
                own.setdefault(m[1], []).append(_parsed(m[2]))
            elif text.startswith("for "):
                for word in re.findall(r"\w+", text.partition(" in ")[0]):
                    own.setdefault(word, []).append(None)
            for args in given(text, _OWN_ACTION_RE):
                parts = args.elts if isinstance(args, ast.Tuple) else [args]
                if not isinstance(parts[0], ast.Constant):
                    return None
                own.setdefault(str(parts[0].value), []).append(
                    parts[1] if len(parts) == 2 else ast.Constant(True)
                    if len(parts) == 1 else None)
            if not self._gives_nothing(text):
                return None
        return self._all_plain(gives, own)

    def _gives_nothing(self, text: str) -> bool:
        """Whether no function or class of the scripts a screen's line
        names may end the screen with a value of its own."""
        words = set(re.findall(r"[A-Za-z_]\w*", _STRING_RE.sub("", text)))
        if "end_interaction" in words or "ui" in words:
            return False
        if words & self._classes.keys():
            return False
        for word in words:
            if any(_parsed_call(a.value) in self._classes
                   for a in self._variables.get(word, ())):
                return False
        return all(self._gives(d.name, 0) == "plain"
                   for d in self._defs.values()
                   if d.cls is None and d.name in words)

    def _all_plain(self, values: list[ast.AST | None],
                   own: dict[str, list[ast.AST | None]]) -> str | None:
        """_kind of ``values``, ``own`` what the names of their own are
        set to."""
        fixed = {name for name, sets in own.items() if None not in sets}

        def plain(node: ast.AST | None) -> bool:
            return node is not None and self._plain_value(
                _Own(own.keys(), fixed).visit(deepcopy(node)), 0) == "plain"

        while True:
            left = {name for name in fixed if all(map(plain, own[name]))}
            if left == fixed:
                break
            fixed = left
        return "plain" if all(map(plain, values)) else None

    def _plain_value(self, node: ast.AST | None, depth: int) -> str | None:
        """_kind of an expression."""
        if node is None or depth > 6:
            return None

        def plain(part: ast.AST) -> bool:
            return self._plain_value(part, depth + 1) == "plain"

        if isinstance(node, (ast.Constant, ast.JoinedStr, ast.Compare)):
            return "plain"
        if isinstance(node, ast.UnaryOp):
            return "plain" if isinstance(node.op, ast.Not) \
                or plain(node.operand) else None
        if isinstance(node, ast.BoolOp):
            return "plain" if all(map(plain, node.values)) else None
        if isinstance(node, ast.IfExp):
            return "plain" if plain(node.body) and plain(node.orelse) \
                else None
        if isinstance(node, ast.BinOp):
            left, right = plain(node.left), plain(node.right)
            number = any(isinstance(side, ast.Constant)
                         and isinstance(side.value, (int, float))
                         for side in (node.left, node.right))
            return "plain" if left and right or number and not isinstance(
                node.op, ast.Mult) else None
        if isinstance(node, (ast.List, ast.Dict, ast.Set, ast.ListComp,
                             ast.DictComp, ast.SetComp)):
            return "fresh"
        if isinstance(node, ast.Tuple):
            return "plain" if all(map(plain, node.elts)) else None
        if isinstance(node, ast.Name):
            sets = self._variables.get(node.id)
            if not sets or depth > 3:
                return None
            return "plain" if all(
                self._kind(a) == "plain" if a.op != "=" else
                plain(_parsed(a.value) or node) for a in sets) else None
        if isinstance(node, ast.Call):
            func = conditions._dotted(node.func) or ""
            if func in self._classes:
                return None
            if func in _FRESH_CALLS:
                return "fresh"
            if any(d.name == func and d.cls is None
                   for d in self._defs.values()):
                return self._gives(func, depth)
            if _PLAIN_CALLS.fullmatch(func) or isinstance(
                    node.func, ast.Attribute) \
                    and node.func.attr in _PLAIN_METHODS:
                return "plain"
            if func in ("renpy.random.choice", "random.choice") \
                    and len(node.args) == 1 and isinstance(
                        node.args[0], (ast.List, ast.Tuple)) \
                    and all(map(plain, node.args[0].elts)):
                return "plain"
        return None

    def _gives(self, func: str, depth: int) -> str | None:
        """_kind of what one function of the scripts returns."""
        made = [d for d in self._defs.values() if d.name == func]
        if len(made) != 1 or not made[0].by_name:
            return None
        f, line = made[0].at
        one = self._files[f]
        lines = [strip_comment(raw) for raw in one.raw[line - 1:]]
        lead = len(lines[0]) - len(lines[0].lstrip())
        body = [lines[0][lead:]]
        for text in lines[1:]:
            if text.strip() and len(text) - len(text.lstrip()) <= lead:
                break
            body.append(text[lead:])
        try:
            tree = ast.parse("\n".join(body))
        except (SyntaxError, ValueError, RecursionError):
            return None
        if any(isinstance(n, (ast.Yield, ast.YieldFrom))
               for n in ast.walk(tree)):
            return None
        own = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)
               and isinstance(n.ctx, ast.Store)} | {
                   n.arg for n in ast.walk(tree) if isinstance(n, ast.arg)}
        return "plain" if all(
            n.value is None or not any(
                isinstance(m, ast.Name) and m.id in own
                for m in ast.walk(n.value)
                if not isinstance(n.value, ast.Compare))
            and self._plain_value(n.value, depth + 1) == "plain"
            for n in ast.walk(tree) if isinstance(n, ast.Return)) else None

    # -- for the ways ---------------------------------------------------------

    def after(self, nodes: set[int]) -> bytearray:
        """The nodes a way comes to from one of ``nodes`` on."""
        key = frozenset(nodes)
        if key not in self._after:
            self._after[key] = self._t._after(sorted(nodes))
        return self._after[key]


class _Own(ast.NodeTransformer):
    """A screen's own names in an expression: a number where all that sets
    one is plain, else a name nothing sets."""

    def __init__(self, own: Iterable[str], fixed: set[str]) -> None:
        self._own, self._fixed = own, fixed

    def visit_Name(self, node: ast.Name) -> ast.AST:
        if node.id not in self._own:
            return node
        return ast.Constant(0) if node.id in self._fixed \
            else ast.Name("", ast.Load())


def _parsed_call(text: str) -> str:
    """The name an expression calls, if it is a call."""
    node = _parsed(text)
    return conditions._dotted(node.func) or "" \
        if isinstance(node, ast.Call) else ""


def _parsed(text: str) -> ast.AST | None:
    try:
        return ast.parse(text.strip(), mode="eval").body
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None


def _depth(text: str) -> int:
    if '"' in text or "'" in text:
        text = _STRING_RE.sub("", text)
    return sum(text.count(c) for c in "([{") \
        - sum(text.count(c) for c in ")]}")


def _open_string(text: str) -> str:
    """The triple quote a line leaves open."""
    for quote in ('"""', "'''"):
        if text.count(quote) % 2:
            return quote
    return ""
