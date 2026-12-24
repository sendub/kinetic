"""The labels a game hands its own code, which jumps to them later
(docs/plan.md Phase 68 item 16e; docs/extracting.md, "Free-roam games:
labels handed to the game's code").

A free-roam game rarely writes `jump bakery_day_2`. It hands the label's
name to its own Python, which keeps it and jumps to it when the player
comes by:

    define bakery_2 = Event("bakery", label="bakery_day_2")
    $ town.add_event("bakery", "bakery_day_2", day="Monday")
    $ places.append(Place("icon.png", "bakery"))   # for p in places:
                                                   #   action Call(p.to)

Nothing in label flow leads to such a label. ``handed`` follows the name
through the code without running it, from each place that jumps (a sink:
`renpy.jump(X)`, `renpy.call(X)`, `Jump(X)`, `Call(X)`, `jump expression
X`) back to the strings that reach ``X``. A name is kept somewhere (a
_Slot): a function's or screen's parameter or local variable, a store
variable, or an attribute; an attribute is told by its name alone,
whatever object holds it, and `x.label`, `x["label"]` and
`x.get("label")` are one attribute. What reaches a slot is what is
assigned to it, added to the list it holds, looped over, returned, or
passed at every call of the function: a constructor, a method, a custom
action class, `Function(f, x)`, a screen shown with arguments. A name
joined from parts (`"map_" + area.name`, `"%s_%s" % (room, thing)`) is
one where the parts' strings make a label the scripts define. A jump kept
as text the code runs later (`'Jump("bakery")'` in a table, given to
`eval`) hands over the label it names. A game that
keeps its rooms or quests in a JSON or `.ini` file hands over the strings
under that key of the file.

So a label counts only when the game's code can name it at a jump, and
only labels the scripts define count. Which of two objects a jump runs,
and when, is not worked out: the walk reads such labels after the story,
each when what registers it has been read (kinetic_extract.flow,
handed_starts).
"""

from __future__ import annotations

import ast
import bisect
import configparser
import json
import re
import warnings
from collections import deque
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any

from . import py_reading

# What jumps: the function or screen action, whose first argument (or
# `label=`) is the label.
_SINKS = frozenset({
    "renpy.jump", "renpy.call", "renpy.call_in_new_context",
    "renpy.jump_out_of_context", "Jump", "Call"})
# Those that come back at the label's `return`.
_CALLS = frozenset({"renpy.call", "renpy.call_in_new_context", "Call"})
# Calls that give a list one of the values passed.
_ADDS = frozenset({"append", "add", "insert", "extend", "setdefault",
                   "appendleft"})
# Screen actions that set a name: how many arguments before the name.
_SETTERS = {"SetVariable": 0, "SetScreenVariable": 0,
            "SetLocalVariable": 0, "SetField": 1, "SetDict": 1}
_ATTR_SETTERS = frozenset({"SetField", "SetDict"})
_SCREEN_SHOWS = frozenset({"Show", "ShowMenu", "ShowTransient",
                           "ToggleScreen"})
_SCREEN_CALLS = frozenset({"renpy.show_screen", "renpy.call_screen"})
# Calls whose value is their first argument's, or an item of it.
_SAME = frozenset({"str", "_", "__", "list", "tuple", "set", "sorted",
                   "reversed", "iter", "next", "enumerate", "choice",
                   "sample", "copy", "deepcopy"})
_SAME_METHODS = frozenset({"pop", "popleft", "values", "items", "keys",
                           "copy"})
_TEXT_METHODS = frozenset({"lower", "upper", "strip", "title",
                           "capitalize"})
# How deep a joined name's parts may be joined names themselves, and how
# many strings one such part may make.
_JOIN_DEPTH = 3
_JOIN_MAX = 2000
_BASES_MAX = 8

_PYTHON_RE = re.compile(
    r"(?:init\s+(?:[+-]?\d+\s+)?)?python\b[^:]*:")
_SCREEN_RE = re.compile(
    r"(?:init\s+(?:[+-]?\d+\s+)?)?screen\s+([A-Za-z_]\w*)\s*(\(.*\))?\s*:")
_LABEL_RE = re.compile(r"label\s+([A-Za-z_][\w.]*|\.[A-Za-z_]\w*)")
_DEFINE_RE = re.compile(
    r"(?:define|default)\s+(?:[+-]?\d+\s+)?([A-Za-z_][\w.]*)\s*\+?="
    r"(?!=)\s*(.+)", re.S)
_FOR_RE = re.compile(r"for\s+(.+?)\s+in\s+(.+):")
_EXPRESSION_RE = re.compile(
    r"(jump|call)\s+expression\s+(.+?)(?:\s+pass\s*\(.*\))?"
    r"(?:\s+from\s+\w+)?")
_USE_RE = re.compile(
    r"(?:use|call\s+screen|show\s+screen)\s+([A-Za-z_]\w*)\s*(\()")
_CALL_RE = re.compile(
    r"(?<![\w.])(?:[A-Za-z_]\w*\s*\.\s*)*[A-Za-z_]\w*\s*\(")
# A jump the game keeps as text for `eval` or `exec` (`(area, 'Jump("x")')`
# in a table of rooms).
_KEPT_JUMP_RE = re.compile(
    r"""(?<![\w.])(Jump|Call|renpy\.jump|renpy\.call)\s*\(\s*"""
    r"""(["'])([A-Za-z_][\w.]*)\2""")
_RUNS_TEXT_RE = re.compile(r"(?<![\w.])(?:eval|exec)\b|\bpy_(?:eval|exec)\b")
_READS_DATA_RE = re.compile(r"\bjson\.loads?\b|ConfigParser\b")
_WORD_RE = re.compile(r"[A-Za-z_]\w*")
# The data files read.
DATA_SUFFIXES = (".json", ".ini")

_Slot = tuple[str, ...]


@dataclass(frozen=True)
class Handed:
    """One label handed to the game's code: where it is named (a data
    file's name for one named there), the label that line is in (None
    outside labels) and the names its object goes by (the variable it is
    assigned to, its key in the data): a label or another object naming
    one of them brings it on (Turns)."""

    label: str
    source: str
    scope: str | None = None
    names: tuple[str, ...] = ()
    # Whether a jump written in label flow (`jump expression event.label`)
    # may make it, a site the walk reads where it stands, and whether one
    # of the game's functions, classes or screens may.
    in_flow: bool = False
    in_code: bool = True
    # Whether each jump that may make it is a call (`renpy.call(x)`,
    # `Call(x)`, `call expression x`), so that its `return` goes back to
    # the game's code (docs/plan.md Phase 68 item 16g).
    called: bool = False


@dataclass
class HandedLabels:
    """What ``handed`` found: the labels, in the script's order, and what
    each label's Python lines, and each object, mention (``said_in``, by
    label, and by `=NAME` for the object a variable holds)."""

    labels: list[Handed] = field(default_factory=list)
    said_in: dict[str, frozenset[str]] = field(default_factory=dict)


class Turns:
    """The order the handed labels are read in after the story: each
    when what brings it on has been read, first come first read (so
    chains of scenes that each register their next take turns), then
    the first left in the script's order. A label is brought on by the
    label its name is written in, by a label whose Python mentions its
    object (`$ events.add("bakery_2")`), and by an object read before it
    that names its object (`next_event="bakery_2"`)."""

    def __init__(self, found: HandedLabels, labels: Iterable[Handed]
                 ) -> None:
        self.left = list(labels)
        self.queue: deque[Handed] = deque()
        self.by: dict[str, set[str]] = {}
        for holder, said in found.said_in.items():
            for name in said:
                self.by.setdefault(name, set()).add(holder)
        self.told: set[str] = set()   # `=name` of the objects read

    def next(self, read: Callable[[str], bool], rest: bool = False
             ) -> Handed | None:
        """The next label something the walk has read brings on, ``read``
        saying whether it has read a label; with ``rest``, else the first
        left. None when there is none."""
        waiting = []
        for one in self.left:
            if self._on(one, read):
                self.queue.append(one)
            else:
                waiting.append(one)
        self.left = waiting
        if not self.queue and not (rest and self.left):
            return None
        one = self.queue.popleft() if self.queue else self.left.pop(0)
        self.told.update(f"={name}" for name in one.names)
        return one

    def _on(self, one: Handed, read: Callable[[str], bool]) -> bool:
        if one.scope is not None and read(one.scope):
            return True
        own = {f"={name}" for name in one.names}
        return any(holder in self.told if holder.startswith("=")
                   else read(holder)
                   for name in one.names
                   for holder in self.by.get(name, ())
                   if holder not in own)


@dataclass(frozen=True)
class _Where:
    """Where code stands: its file, line and global label, and the names
    of the statement it is in goes by."""

    rel: str
    line: int
    label: str | None = None
    names: tuple[str, ...] = ()
    order: int = 0


@dataclass(frozen=True)
class _Scope:
    """Whose local names an expression reads: a function's or screen's
    key and those names; ("", empty) for the store."""

    key: str = ""
    local: frozenset[str] = frozenset()

    def slot(self, name: str) -> _Slot:
        return ("local", self.key, name) if name in self.local \
            else ("store", name)


@dataclass
class _Function:
    """A function, method or screen: its key, positional and other
    parameters, `*args` and `**kwargs` names and class."""

    key: str
    positional: list[str]
    keywords: list[str]
    vararg: str | None
    kwarg: str | None
    cls: str | None = None


@dataclass
class _Joined:
    """A name joined from parts, each an expression or fixed text, the
    whole changed by ``change``."""

    parts: list[ast.AST | str]
    scope: _Scope
    change: Callable[[str], str] | None = None


_Flow = tuple[ast.AST, _Scope, _Where]


def handed(texts: list[tuple[str, str]],
           data: Callable[[], Iterable[tuple[str, bytes]]] | None = None
           ) -> HandedLabels:
    """The labels the game hands its code in ``texts`` (each script's
    name and text); ``data`` gives the game's JSON and `.ini` files, read
    only when the scripts read such files and a jump's name comes from a
    key."""
    return _Reader(texts, data).run()


class _Reader:
    def __init__(self, texts: list[tuple[str, str]],
                 data: Callable[[], Iterable[tuple[str, bytes]]] | None
                 ) -> None:
        self.functions: dict[str, list[_Function]] = {}
        self.methods: dict[str, list[_Function]] = {}
        self.bases: dict[str, list[str]] = {}
        self.screens: dict[str, _Function] = {}
        self.screen_names: dict[str, set[str]] = {}
        # Slot -> what reaches it.
        self.flows: dict[_Slot, list[_Flow]] = {}
        # Each jump's target, and whether it is a call.
        self.sinks: list[tuple[_Flow, bool]] = []
        self.modules: list[tuple[ast.Module, str | None, _Where]] = []
        self.said_in: dict[str, set[str]] = {}
        self.data = data if any(_READS_DATA_RE.search(t)
                                for _r, t in texts) else None
        self.keys: dict[str, list[tuple[str, _Where]]] | None = None
        # The labels jumped to by text the code runs, where it runs any.
        self.runs_text = any(_RUNS_TEXT_RE.search(t) for _r, t in texts)
        self.kept: list[tuple[str, _Where, bool]] = []
        self.memo: dict[tuple[int, int], dict[str, _Where]] = {}
        self.names: set[str] = set()   # the labels the scripts define
        self.known: list[str] = []
        self.order = 0
        for rel, text in texts:
            self._read_file(rel, text)
        for tree, screen, _where in self.modules:
            self._define(tree, screen)
        for tree, screen, where in self.modules:
            self._module(tree, screen, where)

    def run(self) -> HandedLabels:
        self.known = sorted(self.names)
        found: dict[str, _Where] = {}
        in_flow: set[str] = set()
        in_code: set[str] = set()
        jumped: set[str] = set()   # by a jump that does not come back
        for (expr, scope, where), calls in self.sinks:
            if isinstance(expr, ast.Constant):
                # A literal target, which label flow follows.
                if not calls:
                    jumped.add(str(expr.value))
                continue
            for name, at in self._strings(expr, scope, where, 0).items():
                if not self._is_label(name):
                    continue
                (in_flow if where.label is not None and not scope.key
                 else in_code).add(name)
                if not calls:
                    jumped.add(name)
                if name not in found or at.order < found[name].order:
                    found[name] = at
        for name, at, calls in self.kept:
            if self._is_label(name):
                found.setdefault(name, at)
                in_code.add(name)
                if not calls:
                    jumped.add(name)
        labels = [Handed(name, f"{at.rel}:{at.line}" if at.line else at.rel,
                         at.label, at.names, name in in_flow, name in in_code,
                         name not in jumped)
                  for name, at in sorted(found.items(),
                                         key=lambda kv: kv[1].order)]
        return HandedLabels(labels, {k: frozenset(v) for k, v
                                     in self.said_in.items()})

    # -- the scripts -------------------------------------------------------

    def _where(self, rel: str, line: int, label: str | None,
               names: tuple[str, ...] = ()) -> _Where:
        self.order += 1
        return _Where(rel, line, label, names, self.order)

    def _add(self, text: str, screen: str | None, rel: str, line: int,
             label: str | None) -> bool:
        tree = _parse(text)
        if tree is None:
            return False
        self.modules.append((tree, screen, _Where(rel, line, label)))
        return True

    def _read_file(self, rel: str, text: str) -> None:
        from .parser import (_dedent, _gather_block, parser_lines,
                             strip_comment)
        lines = parser_lines(text)
        label: str | None = None
        screen: str | None = None
        screen_indent = 0
        n = 0
        while n < len(lines):
            code = strip_comment(lines[n])
            line = code.strip()
            indent = len(code) - len(code.lstrip(" \t"))
            n += 1
            if not line:
                continue
            if screen is not None and indent <= screen_indent:
                screen = None
            head = _SCREEN_RE.fullmatch(line) if screen is None else None
            if head is not None:
                screen, screen_indent = head.group(1), indent
                self._screen(screen, head.group(2))
                continue
            m = _LABEL_RE.match(line)
            if m is not None and line.endswith(":") and screen is None:
                name = m.group(1)
                if name.startswith("."):
                    name = (label or "") + name
                else:
                    label = name.split(".")[0]
                self.names.add(name)
                continue
            where = None if screen is not None else label
            if _PYTHON_RE.fullmatch(line):
                block, end = _gather_block(lines, n, indent)
                if line.startswith("init"):
                    where = None
                body = "\n".join(strip_comment(x) for x in lines[n:end])
                if block and not self._add(_dedent(body), screen, rel, n,
                                           where):
                    self._add_parts(_dedent(body), screen, rel, n, where)
                n = end
                continue
            if line.startswith("$"):
                self._add(line[1:].strip(), screen, rel, n - 1, where)
                continue
            m = _DEFINE_RE.fullmatch(line)
            if m is not None:
                self._add(f"{m.group(1)} = {m.group(2)}", screen, rel,
                          n - 1, where)
                continue
            m = _EXPRESSION_RE.fullmatch(line)
            if m is not None:
                self._add(f"{m.group(1).title()}({m.group(2)})", screen,
                          rel, n - 1, where)
                continue
            if screen is not None:
                m = _FOR_RE.fullmatch(line)
                if m is not None:
                    self._add(f"for {m.group(1)} in {m.group(2)}: pass",
                              screen, rel, n - 1, where)
                    continue
            m = _USE_RE.match(line)
            if m is not None:
                end = _closing(line, m.start(2))
                if end is not None:
                    self._add(f'Show("{m.group(1)}", '
                              + line[m.start(2) + 1:end], screen, rel,
                              n - 1, where)
            # Every call the line writes (a button's action, a test).
            at = 0
            while (m := _CALL_RE.search(line, at)) is not None:
                end = _closing(line, m.end() - 1)
                at = m.end()
                if end is not None and self._add(line[m.start():end],
                                                 screen, rel, n - 1, where):
                    at = end

    def _add_parts(self, body: str, screen: str | None, rel: str,
                   first: int, label: str | None) -> None:
        """A Python block one of whose statements does not parse: the
        others."""
        lines = body.split("\n")
        start = 0
        for k in range(1, len(lines) + 1):
            line = lines[k] if k < len(lines) else "end"
            if not line or line[0].isspace() or re.match(
                    r"(?:else|elif|except|finally)\b|\)|\]|\}", line) \
                    or lines[start].startswith("@") and k == start + 1:
                continue
            self._add("\n".join(lines[start:k]), screen, rel, first + start,
                      label)
            start = k

    def _screen(self, name: str, params: str | None) -> None:
        if name in self.screens:
            return
        tree = _parse(f"def f{params or '()'}: pass")
        node = tree.body[0] if tree is not None else None
        self.screens[name] = _function(node, f"screen {name}") \
            if isinstance(node, ast.FunctionDef) \
            else _Function(f"screen {name}", [], [], None, None)
        self.screen_names[name] = {
            *self.screens[name].positional, *self.screens[name].keywords}

    def _define(self, tree: ast.Module, screen: str | None) -> None:
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                self.functions.setdefault(node.name, []).append(
                    _function(node, node.name))
            elif isinstance(node, ast.ClassDef):
                self.bases[node.name] = [
                    name.rsplit(".", 1)[-1] for b in node.bases
                    if (name := py_reading.dotted(b))]
                for part in node.body:
                    if isinstance(part, ast.FunctionDef):
                        self.methods.setdefault(part.name, []).append(
                            _function(part, f"{node.name}.{part.name}",
                                      node.name))
        if screen is not None:
            self.screen_names[screen] |= {
                n.id for n in ast.walk(tree) if isinstance(n, ast.Name)
                and isinstance(n.ctx, ast.Store)}

    def _module(self, tree: ast.Module, screen: str | None, where: _Where
                ) -> None:
        store = _Scope() if screen is None else _Scope(
            f"screen {screen}", frozenset(self.screen_names[screen]))
        if where.label is not None:
            self.said_in.setdefault(where.label, set()).update(_said(tree))
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                self._body(node, node.name, where)
            elif isinstance(node, ast.ClassDef):
                for part in node.body:
                    if isinstance(part, ast.FunctionDef):
                        self._body(part, f"{node.name}.{part.name}", where)
                    else:
                        self._code(part, store, where, ())
            else:
                names: tuple[str, ...] = ()
                if isinstance(node, ast.Assign):
                    names = tuple(t.id for t in node.targets
                                  if isinstance(t, ast.Name))
                    for name in names:
                        self.said_in.setdefault(f"={name}", set()).update(
                            _said(node.value))
                self._code(node, store, where, names)

    def _body(self, node: ast.FunctionDef, key: str, where: _Where) -> None:
        got = _function(node, key)
        shared = {n for g in ast.walk(node) if isinstance(g, ast.Global)
                  for n in g.names}
        local = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)
                 and isinstance(n.ctx, ast.Store)} - shared
        local |= {*got.positional, *got.keywords}
        local |= {n for n in (got.vararg, got.kwarg) if n}
        local |= {a.arg for a in node.args.args[:1]}   # self
        scope = _Scope(key, frozenset(local))
        for part in node.body:
            self._code(part, scope, where, ())

    # -- what reaches what -------------------------------------------------

    def _code(self, node: ast.AST, scope: _Scope, where: _Where,
              names: tuple[str, ...]) -> None:
        for n in ast.walk(node):
            line = getattr(n, "lineno", None)
            if line is None and not isinstance(n, ast.comprehension):
                continue
            at = self._where(where.rel, where.line + (line or 1),
                             where.label, names)
            if isinstance(n, ast.Assign):
                for target in n.targets:
                    self._assign(target, n.value, scope, at)
            elif isinstance(n, ast.AugAssign):
                self._assign(n.target, n.value, scope, at)
            elif isinstance(n, ast.AnnAssign) and n.value is not None:
                self._assign(n.target, n.value, scope, at)
            elif isinstance(n, (ast.For, ast.comprehension)):
                self._assign(n.target, n.iter, scope, at)
            elif isinstance(n, ast.Dict):
                for key, value in zip(n.keys, n.values):
                    text = _text(key)
                    if text is not None:
                        self._reach(("attr", text), value, scope, at)
            elif isinstance(n, ast.Return) and n.value is not None \
                    and scope.key:
                self._reach(("return", scope.key.rsplit(".", 1)[-1]),
                            n.value, scope, at)
            elif isinstance(n, ast.Call):
                self._call(n, scope, at)
            elif self.runs_text and (text := _text(n)) is not None:
                self.kept += [(m.group(3), at, m.group(1) in _CALLS)
                              for m in _KEPT_JUMP_RE.finditer(text)]

    def _reach(self, slot: _Slot | None, value: ast.AST, scope: _Scope,
               at: _Where) -> None:
        if slot is not None:
            self.flows.setdefault(slot, []).append((value, scope, at))

    def _assign(self, target: ast.AST, value: ast.AST, scope: _Scope,
                at: _Where) -> None:
        if isinstance(target, (ast.Tuple, ast.List)):
            paired = isinstance(value, (ast.Tuple, ast.List)) \
                and len(value.elts) == len(target.elts)
            for k, part in enumerate(target.elts):
                self._assign(part, value.elts[k] if paired else value,
                             scope, at)
            return
        self._reach(self._slot(target, scope), value, scope, at)

    def _slot(self, node: ast.AST, scope: _Scope) -> _Slot | None:
        """Where an expression's value is kept."""
        if isinstance(node, ast.Name):
            return scope.slot(node.id)
        if isinstance(node, ast.Attribute):
            if isinstance(node.value, ast.Name) and node.value.id == "store":
                return ("store", node.attr)
            return ("attr", node.attr)
        if isinstance(node, ast.Subscript):
            key = _text(node.slice)
            return ("attr", key) if key is not None \
                else self._slot(node.value, scope)
        return None

    def _call(self, call: ast.Call, scope: _Scope, at: _Where) -> None:
        name = _called(call.func)
        args = list(call.args)
        keywords = [(k.arg, k.value) for k in call.keywords if k.arg]
        last = name.rsplit(".", 1)[-1]
        if last in ("Function", "partial", "curry") and args:
            name = _called(args.pop(0))
            last = name.rsplit(".", 1)[-1]
        if name in _SINKS:
            target = args[0] if args else dict(keywords).get("label")
            if target is not None:
                self.sinks.append(((target, scope, at), name in _CALLS))
            return
        if last in _SETTERS:
            k = _SETTERS[last]
            key = _text(args[k]) if len(args) > k + 1 else None
            if key is not None:
                slot: _Slot = ("attr", key) if last in _ATTR_SETTERS \
                    else ("store", key) if last == "SetVariable" \
                    else scope.slot(key)
                self._reach(slot, args[k + 1], scope, at)
            return
        if last == "setattr" and len(args) == 3:
            key = _text(args[1])
            if key is not None:
                self._reach(("attr", key), args[2], scope, at)
            return
        if last in _ADDS and args and isinstance(call.func, ast.Attribute):
            self._reach(self._slot(call.func.value, scope), args[-1],
                        scope, at)
        for f in self._callees(name, args, scope):
            for k, arg in enumerate(args):
                if isinstance(arg, ast.Starred):
                    break
                to = f.positional[k] if k < len(f.positional) else f.vararg
                if to is not None:
                    self._reach(("local", f.key, to), arg, scope, at)
            for key, value in keywords:
                if key in f.positional or key in f.keywords:
                    self._reach(("local", f.key, key), value, scope, at)
                elif f.kwarg is not None:
                    # `**fields`, read as `fields["label"]`.
                    self._reach(("attr", key), value, scope, at)

    def _callees(self, name: str, args: list[ast.AST], scope: _Scope
                 ) -> list[_Function]:
        """The functions a call may run; ``args`` loses those that are no
        arguments of it (a screen's name, an explicit `self`)."""
        last = name.rsplit(".", 1)[-1]
        if last in _SCREEN_SHOWS or name in _SCREEN_CALLS:
            screen = _text(args[0]) if args else None
            del args[:1]
            return [self.screens[screen]] if screen in self.screens else []
        if last == "__init__":
            own = scope.key.split(".")[0]
            if args and isinstance(args[0], ast.Name) \
                    and args[0].id == "self":
                del args[:1]
            return [f for base in self.bases.get(own, [])
                    for f in self._constructor(base)]
        if last in self.bases:
            return self._constructor(last)
        if "." in name:
            return self.methods.get(last, []) + (
                self.functions.get(last, [])
                if name.startswith("store.") else [])
        return self.functions.get(last, [])

    def _constructor(self, cls: str) -> list[_Function]:
        todo, seen = [cls], 0
        while todo and seen < _BASES_MAX:
            name = todo.pop(0)
            seen += 1
            found = [f for f in self.methods.get("__init__", [])
                     if f.cls == name]
            if found:
                return found
            todo += self.bases.get(name, [])
        return []

    # -- the strings that reach a jump -------------------------------------

    def _strings(self, expr: ast.AST, scope: _Scope, where: _Where,
                 depth: int) -> dict[str, _Where]:
        """Each string ``expr`` may be, with where it is written; for a
        joined name (``depth`` 0) only the labels it makes."""
        key = (id(expr), depth)
        if key in self.memo:
            return self.memo[key]
        out: dict[str, _Where] = {}
        seen: set[_Slot] = set()
        todo: deque[_Flow] = deque([(expr, scope, where)])
        while todo:
            node, scope, at = todo.popleft()
            for got in self._parts(node, scope):
                if isinstance(got, str):
                    if got not in out or at.order < out[got].order:
                        out[got] = at
                elif isinstance(got, _Joined):
                    if depth < _JOIN_DEPTH:
                        for text, by in self._joined(got, at, depth):
                            out.setdefault(text, by)
                elif got not in seen:
                    seen.add(got)
                    todo.extend(self.flows.get(got, ()))
                    if got[0] == "attr":
                        for text, by in self._data(got[1]):
                            out.setdefault(text, by)
        self.memo[key] = out
        return out

    def _parts(self, node: ast.AST, scope: _Scope
               ) -> Iterator[str | _Slot | _Joined]:
        """What an expression's value may be: a string, what a slot
        holds, a joined name."""
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (str, int)) \
                    and not isinstance(node.value, bool):
                yield str(node.value)
        elif isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            for item in node.elts:
                yield from self._parts(item, scope)
        elif isinstance(node, ast.Dict):
            for item in node.values:
                yield from self._parts(item, scope)
        elif isinstance(node, ast.IfExp):
            yield from self._parts(node.body, scope)
            yield from self._parts(node.orelse, scope)
        elif isinstance(node, ast.BoolOp):
            for item in node.values:
                yield from self._parts(item, scope)
        elif isinstance(node, (ast.ListComp, ast.SetComp,
                               ast.GeneratorExp)):
            yield from self._parts(node.elt, scope)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            yield _Joined(_added(node), scope)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
            filled = _filled(node.left, node.right)
            if filled is not None:
                yield _Joined(filled, scope)
        elif isinstance(node, ast.JoinedStr):
            yield _Joined([part.value if isinstance(part, ast.FormattedValue)
                           else part for part in node.values], scope)
        elif isinstance(node, ast.Call):
            yield from self._call_parts(node, scope)
        else:
            slot = self._slot(node, scope)
            if slot is not None:
                yield slot
            elif isinstance(node, ast.Subscript):
                yield from self._parts(node.value, scope)

    def _call_parts(self, node: ast.Call, scope: _Scope
                    ) -> Iterator[str | _Slot | _Joined]:
        name = _called(node.func)
        last = name.rsplit(".", 1)[-1]
        held = node.func.value if isinstance(node.func, ast.Attribute) \
            else None
        if last == "get" and held is not None and node.args:
            key = _text(node.args[0])
            if key is not None:
                yield ("attr", key)
            else:
                yield from self._parts(held, scope)
            for other in node.args[1:]:
                yield from self._parts(other, scope)
        elif last == "getattr" and len(node.args) > 1:
            key = _text(node.args[1])
            if key is not None:
                yield ("attr", key)
        elif last == "format" and held is not None:
            filled = _formatted(_text(held), node)
            if filled is not None:
                yield _Joined(filled, scope)
        elif last == "replace" and held is not None and len(node.args) == 2:
            old, new = _text(node.args[0]), _text(node.args[1])
            if old and new is not None:
                yield _Joined([held], scope,
                              lambda text: text.replace(old, new))
        elif last in _TEXT_METHODS and held is not None:
            yield _Joined([held], scope,
                          lambda text: getattr(text, last)())
        elif last in _SAME_METHODS and held is not None:
            yield from self._parts(held, scope)
        elif last in _SAME and node.args:
            yield from self._parts(node.args[0], scope)
        elif last in self.functions or last in self.methods:
            yield ("return", last)

    def _joined(self, joined: _Joined, at: _Where, depth: int
                ) -> Iterator[tuple[str, _Where]]:
        """The strings the parts make: at a jump (``depth`` 0) those that
        are labels, found part by part among the names that start so."""
        parts: list[list[tuple[str, _Where | None]]] = []
        for part in joined.parts:
            if isinstance(part, str):
                parts.append([(part, None)])
            elif _text(part) is not None:
                parts.append([(_text(part) or "", None)])
            else:
                parts.append(list(self._strings(part, joined.scope, at,
                                                depth + 1).items()))
        whole = depth == 0 and joined.change is None
        made: list[tuple[str, _Where | None]] = [("", None)]
        for options in parts:
            longer: list[tuple[str, _Where | None]] = []
            for start, by in made:
                for text, where in options:
                    name = start + text
                    if whole and not self._starts_label(name):
                        continue
                    longer.append((name, where if by is None or where
                                   and where.order > by.order else by))
                    if len(longer) > _JOIN_MAX and not whole:
                        return
            made = longer
        for name, by in made:
            yield (joined.change(name) if joined.change else name), by or at

    def _starts_label(self, text: str) -> bool:
        k = bisect.bisect_left(self.known, text)
        return k < len(self.known) and self.known[k].startswith(text)

    def _is_label(self, text: str) -> bool:
        k = bisect.bisect_left(self.known, text)
        return k < len(self.known) and self.known[k] == text

    # -- data files --------------------------------------------------------

    def _data(self, key: str) -> list[tuple[str, _Where]]:
        """The strings under ``key`` in the game's data files."""
        if self.data is None:
            return []
        if self.keys is None:
            self.keys = {}
            for name, raw in self.data():
                self._read_data(name, raw)
        return self.keys.get(key, [])

    def _read_data(self, name: str, raw: bytes) -> None:
        text = raw.decode("utf-8-sig", errors="replace")

        def visit(value: Any, key: str | None, names: tuple[str, ...]
                  ) -> None:
            # An object goes by its key and its `id` or `name`.
            if isinstance(value, dict):
                own = tuple(v for k in ("id", "name")
                            if isinstance(v := value.get(k), str))
                by = ((key,) if key else ()) + own
                for k, item in value.items():
                    visit(item, str(k), by)
            elif isinstance(value, list):
                for item in value:
                    visit(item, key, names)
            elif isinstance(value, str) and key is not None \
                    and self.keys is not None:
                self.keys.setdefault(key, []).append(
                    (value, self._where(name, 0, None, names)))

        if name.lower().endswith(".json"):
            try:
                visit(json.loads(text), None, ())
            except (ValueError, RecursionError):
                pass
            return
        read = configparser.RawConfigParser(strict=False,
                                            allow_no_value=True)
        try:
            read.read_string(text)
        except configparser.Error:
            return
        for section in read.sections():
            for key, value in read.items(section):
                if value:
                    visit(value, key, (section,))


# --------------------------------------------------------------------------
# Reading Python
# --------------------------------------------------------------------------


def _parse(text: str) -> ast.Module | None:
    for attempt in (text, None):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                return ast.parse(attempt if attempt is not None
                                 else py_reading._py3(text))
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            continue
    return None


def _function(node: ast.FunctionDef, key: str, cls: str | None = None
              ) -> _Function:
    positional = [a.arg for a in node.args.posonlyargs + node.args.args]
    if "." in key and positional and not any(
            isinstance(d, ast.Name) and d.id == "staticmethod"
            for d in node.decorator_list):
        positional = positional[1:]
    return _Function(key, positional,
                     [a.arg for a in node.args.kwonlyargs],
                     node.args.vararg.arg if node.args.vararg else None,
                     node.args.kwarg.arg if node.args.kwarg else None, cls)


def _called(func: ast.AST) -> str:
    """A called function's dotted name, `?` for what holds a method of
    anything but a name (`rooms[k].add` is `?.add`)."""
    name = py_reading.dotted(func)
    if name is not None:
        return name[len("store."):] if name.startswith("store.renpy.") \
            else name
    return f"?.{func.attr}" if isinstance(func, ast.Attribute) else "?"


def _text(node: ast.AST | None) -> str | None:
    return node.value if isinstance(node, ast.Constant) \
        and isinstance(node.value, str) else None


def _said(tree: ast.AST) -> set[str]:
    """The names and label-like strings a piece of code mentions."""
    out: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Name):
            out.add(n.id)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) \
                and _WORD_RE.fullmatch(n.value):
            out.add(n.value)
    return out


def _closing(text: str, start: int) -> int | None:
    """The index after the bracket closing the one at ``start``."""
    depth, quote, i = 0, "", start
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 1
            elif ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return None


def _added(node: ast.AST) -> list[ast.AST | str]:
    """`a + b + c` as its parts."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _added(node.left) + _added(node.right)
    return [node]


_PERCENT_RE = re.compile(r"%(?:[-#0 +]*\d*(?:\.\d+)?)([sdi%])")
_BRACE_RE = re.compile(r"\{(\w*)\}")


def _filled(left: ast.AST, right: ast.AST) -> list[ast.AST | str] | None:
    """`"a_%s_%d" % (x, n)` as its parts, None when it is none."""
    text = _text(left)
    if text is None:
        return None
    values = list(right.elts) if isinstance(right, ast.Tuple) else [right]
    out: list[ast.AST | str] = []
    at = 0
    for m in _PERCENT_RE.finditer(text):
        out.append(text[at:m.start()])
        at = m.end()
        if m.group(1) == "%":
            out.append("%")
        elif values:
            out.append(values.pop(0))
        else:
            return None
    return None if values else [*out, text[at:]]


def _formatted(text: str | None, call: ast.Call
               ) -> list[ast.AST | str] | None:
    """`"a_{}_{n}".format(x, n=n)` as its parts, None when it is none."""
    if text is None:
        return None
    named = {k.arg: k.value for k in call.keywords if k.arg}
    out: list[ast.AST | str] = []
    at = taken = 0
    for m in _BRACE_RE.finditer(text):
        out.append(text[at:m.start()])
        at = m.end()
        key = m.group(1)
        if not key or key.isdigit():
            k = int(key) if key else taken
            taken += not key
            if k >= len(call.args):
                return None
            out.append(call.args[k])
        elif key in named:
            out.append(named[key])
        else:
            return None
    return [*out, text[at:]]
