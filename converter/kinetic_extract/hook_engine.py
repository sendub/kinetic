"""The run-time hook engine adapter (docs/plan.md Phase 68 item 15;
docs/extracting.md, "Free-roam games: the run-time hook engine").

Some games run their own engine on top of Ren'Py: rooms full of objects,
one loop that waits for a click and runs the scenes registered on the
clicked object, and scenes that register the next scenes at run time
with literal arguments (`add_hook(OBJECT, LABEL, scene=ROOM, ...)`, and
`autorun_to_object(LABEL, scene=ROOM)` for a scene that plays once the
next time a room is entered). Read as Ren'Py, such a game is one label
start and a loop whose every step is a computed call: the walk sees
almost none of its story. This adapter reads the engine statically
(no game code runs) and writes its world out as Ren'Py the hub stage
already plays by story day (kinetic_extract.hubs, simulation):

- The engine is found by its two registration functions, `add_hook`
  and `autorun_to_object`, both defined in the game's Python. Beside
  them: functions that call `add_hook` with a parameter as its label
  (wrappers that register too), functions whose names say they remove,
  clear or replace hooks, the store the registrations are kept in (the
  global `add_hook` writes into, its key), and clock functions (a
  function setting a variable named for the time of day or the day,
  `scenes.CLOCK_WORDS`, from its argument).
- Each label registered with a literal name becomes a scene unit: a flag
  (`kinetic_hook_LABEL`, `kinetic_auto_LABEL` for an autorun) the
  registering line now sets to 1, the removals set to 0, and a button
  of the world's screen offering the label while its flag is set. An
  autorun, and a hook registered `once=True`, clears its flag when it
  plays.
- A removal reads its literal arguments: a label or a keyword filter
  (`label=GROUP`: every registration whose call gave that keyword value,
  or, without that keyword, whose label is the value), an object (with
  its room) clearing what is registered on it, and nothing at all
  inside a registered scene clearing that scene ("remove the current
  hook").
- A clock function called with literal arguments is read as the
  statements its body runs for them (its `if` tests on the argument
  decided, its other tests kept as Ren'Py `if`s, its `renpy.call` of a
  literal label a `call`), in a label of its own the call now calls.
  Each value the scripts pass it is also a wait button of the world
  (evening comes, the night passes), so the clock can move when no
  scene moves it.
- The hook runner (a label that calls `call expression` on a name read
  from the store) called with a literal object and room runs the scenes
  registered there, in a label of its own (a clock function's day hooks,
  say); those registrations are no buttons. Its other calls, and any
  other `call expression` or `renpy.call` of a name the script does not
  write out (the engine's dispatch into rooms and objects), are passed
  over: the world plays what they would.
- The store loaded from a JSON data file (`STORE = json.loads(renpy.
  file("F").read())`) sets the flags of the hooks and autoruns the file
  holds (and clears the others); a store set to a literal clears them
  all.
- The click loop (a label that waits for an interaction and calls the
  runner or the engine's click handling with values it read, and the
  labels that fall or jump straight into it with no line of their own)
  is the world: each jump into it now jumps to `kinetic_hooks`, a label
  showing the world's screen, whose buttons play the registered scenes
  and the waits. The hub stage plays it by story day (the clock is the
  engine's day and part of the day), and when no scene is left to play
  the story ends there: the end of the build's content.

Every line keeps its number: a rewritten statement stays on its line
(a call of a generated label where it needs more than one statement),
and the generated labels and the screen are one more script,
`game/~hooks.rpy`, which no game file can be named. What the adapter
read and wrote is the build ledger's `adapter` record (``Engine.
record``).

The adapter is picked by detection, the engine's two registration
functions defined in the scripts; the hints file's `adapter` forces it
(`"hooks"`) or refuses it (`"screens"`, `"none"`).
"""

from __future__ import annotations

import ast
import json
import re
import textwrap
from dataclasses import dataclass, field
from typing import Any, Callable

from .renpy_lexer import story_lines

NAME = "hooks"
# The world's label and screen, the flags' prefixes, and the generated
# script's name (no game file can be named so: `~` is no file name Ren'Py
# loads from game/).
WORLD = "kinetic_hooks"
HOOK = "kinetic_hook_"
AUTO = "kinetic_auto_"
SCRIPT = "game/~hooks.rpy"

REGISTER = "add_hook"
AUTORUN = "autorun_to_object"
# Function names that say they remove or replace a registration.
_REMOVE_RE = re.compile(r"^(?:remove|clear|delete|del|drop|unregister)_?"
                        r"hooks?(?:_all)?$", re.I)
_REPLACE_RE = re.compile(r"^(?:replace|swap)_?hooks?$", re.I)
# Keyword arguments that place a registration or a removal, not filter
# it.
_PLACE_KEYS = frozenset({"scene", "room", "recursive"})
_DEF_RE = re.compile(r"^([ \t]*)def[ \t]+([A-Za-z_]\w*)[ \t]*\(")
_LABEL_RE = re.compile(r"^([ \t]*)label[ \t]+(\.?[A-Za-z_][\w.]*)[ \t]*"
                       r"(\(.*\))?[ \t]*:")
_DOLLAR_RE = re.compile(r"^([ \t]*)\$[ \t]*(.*)$")
_CALL_EXPR_RE = re.compile(r"^([ \t]*)call[ \t]+expression[ \t]")
_CALL_RE = re.compile(r"^([ \t]*)call[ \t]+([A-Za-z_][\w.]*)[ \t]*(\(.*\))?"
                      r"(?:[ \t]+from[ \t]+[\w.]+)?[ \t]*$")
_JUMP_RE = re.compile(r"^([ \t]*)jump[ \t]+([A-Za-z_][\w.]*)[ \t]*$")
_SAY_RE = re.compile(r"""^[ \t]*(?:[A-Za-z_]\w*[ \t]+)?(?:"|')""")
_INTERACT_RE = re.compile(r"\bui\.interact\s*\(|^\s*call\s+screen\b|"
                          r"\brenpy\.call_screen\s*\(")
_FLOW_END_RE = re.compile(r"^(?:jump|return)\b")
_WORDS = frozenset({"day", "days", "daytime", "time", "timeofday", "tod",
                    "slot", "hour", "week", "weekday", "part", "daypart",
                    "period", "clock"})
_GLUE = frozenset({"of", "the", "current", "cur", "now"})


# --------------------------------------------------------------------------
# What the engine is
# --------------------------------------------------------------------------

@dataclass
class _Def:
    name: str
    params: list[str]
    node: ast.FunctionDef
    rel: str
    line: int
    globals: set[str]


@dataclass
class Reg:
    """One registration site: the label, ``auto`` for an autorun, the
    object and room (None where not literal), the literal keyword
    arguments, and where."""

    label: str
    auto: bool
    obj: str | None
    room: str | None
    kwargs: dict[str, Any]
    source: str

    @property
    def once(self) -> bool:
        return self.auto or self.kwargs.get("once") is True

    def matches(self, key: str, value: Any) -> bool:
        """A removal's keyword filter ``key=value`` holds for it."""
        if key in self.kwargs:
            return self.kwargs[key] == value
        return self.label == value


@dataclass
class Engine:
    """The engine found in a project's scripts (find)."""

    registers: dict[str, int] = field(default_factory=dict)
    removers: set[str] = field(default_factory=set)
    replacers: set[str] = field(default_factory=set)
    clocks: dict[str, _Def] = field(default_factory=dict)
    store: str | None = None
    store_key: str | None = None
    labels: set[str] = field(default_factory=set)
    runners: set[str] = field(default_factory=set)
    loop: set[str] = field(default_factory=set)
    regs: list[Reg] = field(default_factory=list)
    # The ledger's record.
    record: dict[str, Any] = field(default_factory=dict)


def _defs(texts: list[tuple[str, str]]) -> dict[str, _Def]:
    """Every Python function the scripts define at a block's top (an
    `init python` block's, or a class's methods left out), by name: the
    first wins."""
    out: dict[str, _Def] = {}
    for rel, text in texts:
        if "def " not in text:
            continue
        lines = text.lstrip("﻿").replace("\r\n", "\n").split("\n")
        for i, line in enumerate(lines):
            m = _DEF_RE.match(line)
            if m is None or m.group(2) in out:
                continue
            indent = len(m.group(1).expandtabs())
            block = [line]
            for more in lines[i + 1:]:
                if more.strip() and len(more) - len(more.lstrip()) \
                        <= indent and not more.lstrip().startswith("#"):
                    break
                block.append(more)
            try:
                tree = ast.parse(textwrap.dedent("\n".join(block)))
            except (SyntaxError, ValueError):
                continue
            node = tree.body[0] if tree.body else None
            if not isinstance(node, ast.FunctionDef):
                continue
            params = [a.arg for a in node.args.posonlyargs + node.args.args]
            names = {n for g in ast.walk(node) if isinstance(g, ast.Global)
                     for n in g.names}
            out[m.group(2)] = _Def(m.group(2), params, node, rel, i + 1,
                                   names)
    return out


def _call_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Call):
        func = node.func
        if isinstance(func, ast.Name):
            return func.id
        if isinstance(func, ast.Attribute) and isinstance(func.value,
                                                          ast.Name):
            return f"{func.value.id}.{func.attr}"
    return None


def _store_of(d: _Def) -> tuple[str | None, str | None]:
    """The global a registration function writes into and the key under
    it (`STORE["hooks"]`): the commonest subscript root that is no
    parameter or local, with its first literal key."""
    locals_ = set(d.params) | {n.id for n in ast.walk(d.node)
                               if isinstance(n, ast.Name)
                               and isinstance(n.ctx, ast.Store)}
    roots: dict[str, int] = {}
    keys: dict[str, str] = {}
    for n in ast.walk(d.node):
        if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name) \
                and n.value.id not in locals_:
            roots[n.value.id] = roots.get(n.value.id, 0) + 1
            sl = n.slice
            if isinstance(sl, ast.Constant) and isinstance(sl.value, str):
                keys.setdefault(n.value.id, sl.value)
    if not roots:
        return None, None
    root = max(sorted(roots), key=lambda r: roots[r])
    return root, keys.get(root)


def _is_clock(d: _Def) -> bool:
    """A function setting a global named for the day or the part of the
    day from a test on its argument."""
    if not d.params or not d.globals:
        return False
    clock = {g for g in d.globals if _clock_name(g)}
    if not clock:
        return False
    for n in ast.walk(d.node):
        if isinstance(n, (ast.Assign, ast.AugAssign)):
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            if any(isinstance(t, ast.Name) and t.id in clock
                   for t in targets):
                return any(isinstance(x, ast.Name) and x.id in d.params
                           for x in ast.walk(d.node)
                           if isinstance(x, ast.Name)
                           and isinstance(x.ctx, ast.Load))
    return False


def _clock_name(name: str) -> bool:
    """A name made only of clock words (`day`, `day_time`, `week_day`,
    `time_of_day`): `profile_time` or `rest_day` is no clock."""
    if name.lower().replace("_", "") in _WORDS:
        return True
    words = [w.lower() for w in re.findall(r"[A-Za-z][a-z]*", name)]
    return bool(words) and all(w in _WORDS or w in _GLUE for w in words) \
        and any(w in _WORDS for w in words)


def find(texts: list[tuple[str, str]]) -> Engine | None:
    """The engine in ``texts``, None when its two registration functions
    are not both defined."""
    if not any(f"def {REGISTER}" in t for _r, t in texts):
        return None
    defs = _defs(texts)
    if REGISTER not in defs or AUTORUN not in defs:
        return None
    eng = Engine()
    eng.registers[REGISTER] = 1
    eng.store, eng.store_key = _store_of(defs[REGISTER])
    for d in defs.values():
        if d.name in (REGISTER, AUTORUN):
            continue
        if _REMOVE_RE.match(d.name):
            eng.removers.add(d.name)
        elif _REPLACE_RE.match(d.name):
            eng.replacers.add(d.name)
        elif _is_clock(d):
            eng.clocks[d.name] = d
        else:
            for n in ast.walk(d.node):
                if _call_name(n) == REGISTER and len(n.args) > 1 \
                        and isinstance(n.args[1], ast.Name) \
                        and n.args[1].id in d.params:
                    eng.registers[d.name] = d.params.index(n.args[1].id)
                    break
    return eng


# --------------------------------------------------------------------------
# Reading the scripts
# --------------------------------------------------------------------------

@dataclass
class _Line:
    rel: str
    index: int
    indent: str
    text: str
    label: str | None


def _label_lines(texts: list[tuple[str, str]]
                 ) -> tuple[dict[str, list[_Line]], dict[str, list[str]]]:
    """Each script's logical lines with the label each sits under (None
    outside any), and each label's body lines in order, by name."""
    files: dict[str, list[_Line]] = {}
    bodies: dict[str, list[str]] = {}
    for rel, text in texts:
        out: list[_Line] = []
        cur_global: str | None = None
        label: str | None = None
        label_indent = -1
        for i, line in enumerate(story_lines(text)):
            stripped = line.strip()
            if not stripped:
                continue
            indent = line[:len(line) - len(line.lstrip())]
            width = len(indent.expandtabs())
            m = _LABEL_RE.match(line)
            if m is not None:
                name = m.group(2)
                if name.startswith("."):
                    name = f"{cur_global}{name}" if cur_global else name[1:]
                elif "." not in name:
                    cur_global = name
                label, label_indent = name, width
                bodies.setdefault(name, [])
                out.append(_Line(rel, i, indent, stripped, None))
                continue
            if label is not None and width <= label_indent \
                    and not stripped.startswith("label"):
                label = None
            out.append(_Line(rel, i, indent, stripped, label))
            if label is not None:
                bodies[label].append(line)
        files[rel] = out
    return files, bodies


def _literal(node: ast.AST | None) -> Any:
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, (ast.List, ast.Tuple)):
        items = [_literal(e) for e in node.elts]
        return None if any(i is _NOT for i in items) else items
    return _NOT


_NOT = object()


def _statement_call(code: str) -> ast.Call | None:
    """The call a `$` line or a Python line makes, None for anything
    else."""
    try:
        tree = ast.parse(code.strip())
    except (SyntaxError, ValueError):
        return None
    if len(tree.body) == 1 and isinstance(tree.body[0], ast.Expr) \
            and isinstance(tree.body[0].value, ast.Call):
        return tree.body[0].value
    return None


def _kwargs(call: ast.Call) -> dict[str, Any] | None:
    """A call's keyword arguments, None when one is not literal or is
    `**`-spread."""
    out: dict[str, Any] = {}
    for kw in call.keywords:
        if kw.arg is None:
            return None
        value = _literal(kw.value)
        if value is _NOT:
            return None
        out[kw.arg] = value
    return out


def _registration(eng: Engine, call: ast.Call, source: str) -> Reg | None:
    """A registration call with a literal label naming a script label."""
    name = _call_name(call)
    kwargs = _kwargs(call) or {}
    if name == AUTORUN:
        literals = [_literal(a) for a in call.args]
        named = [v for v in literals if isinstance(v, str)
                 and v in eng.labels]
        if not named:
            return None
        # With its room given by keyword the label comes first; given
        # both by place (an older form), the room comes first.
        label = named[0] if "scene" in kwargs or len(literals) < 2 \
            else named[-1]
        room = kwargs.get("scene")
        if room is None:
            room = next((v for v in literals if isinstance(v, str)
                         and v != label), None)
        return Reg(label, True, None, room if isinstance(room, str) else
                   None, kwargs, source)
    at = eng.registers.get(name or "")
    if at is None:
        return None
    args = call.args
    label = _literal(args[at]) if len(args) > at else _literal(
        next((k.value for k in call.keywords if k.arg == "label"), None))
    if not isinstance(label, str) or label not in eng.labels:
        return None
    obj = _literal(args[0]) if name == REGISTER and args else None
    room = kwargs.get("scene")
    if room is None and name == REGISTER and len(args) > 2:
        room = _literal(args[2])
    if name != REGISTER:
        # A wrapper's keywords say where, not which hook it is.
        kwargs = {k: v for k, v in kwargs.items() if k in ("once",)}
    return Reg(label, False, obj if isinstance(obj, str) else None,
               room if isinstance(room, str) else None, kwargs, source)


def _json_regs(eng: Engine, data: Any, source: str) -> list[Reg]:
    """The hooks and autoruns a store loaded from a data file holds:
    under the store's key, rooms to objects to lists of records, each
    naming a script label in one of its values; under any other key of
    rooms to a label (or a record naming one), autoruns."""
    out: list[Reg] = []
    if not isinstance(data, dict):
        return out
    for key, rooms in data.items():
        if not isinstance(rooms, dict):
            continue
        for room, objs in rooms.items():
            if key == eng.store_key and isinstance(objs, dict):
                for obj, hooks in objs.items():
                    for h in hooks if isinstance(hooks, list) else []:
                        if not isinstance(h, dict):
                            continue
                        label = _label_in(eng, h)
                        if label is not None:
                            out.append(Reg(label, False, obj, room, {
                                k: v for k, v in h.items()
                                if isinstance(v, (str, int, bool))},
                                source))
            elif key != eng.store_key:
                label = objs if isinstance(objs, str) and objs in \
                    eng.labels else _label_in(eng, objs) \
                    if isinstance(objs, dict) else None
                if label is not None:
                    out.append(Reg(label, True, None, room, {}, source))
    return out


def _label_in(eng: Engine, record: dict[str, Any]) -> str | None:
    """The script label a store record names (its first value naming
    one, the record's own label key first)."""
    values = sorted(record.items(), key=lambda kv: "label" not in kv[0])
    return next((v for _k, v in values if isinstance(v, str)
                 and v in eng.labels), None)


# --------------------------------------------------------------------------
# The clock functions
# --------------------------------------------------------------------------

class _Clock:
    """A clock function's body for literal arguments, as Ren'Py lines."""

    def __init__(self, d: _Def, args: list[Any], labels: set[str]) -> None:
        self.d = d
        self.bound = dict(zip(d.params, args))
        self.labels = labels

    def _sub(self, node: ast.AST) -> ast.AST:
        bound = self.bound

        class Sub(ast.NodeTransformer):
            def visit_Name(self, n: ast.Name) -> ast.AST:
                if n.id in bound and isinstance(n.ctx, ast.Load):
                    return ast.copy_location(ast.Constant(bound[n.id]), n)
                return n
        return ast.fix_missing_locations(Sub().visit(
            ast.parse(ast.unparse(node), mode="eval").body))

    def _readable(self, node: ast.AST) -> bool:
        """Only the function's globals, its bound parameters and
        builtins read."""
        return all(n.id in self.d.globals or n.id in self.bound
                   or n.id in ("True", "False", "None", "str", "int",
                               "len")
                   for n in ast.walk(node) if isinstance(n, ast.Name))

    def _decide(self, test: ast.AST) -> bool | None:
        """A test on the bound parameters alone, decided; None for one
        that reads a global."""
        if any(isinstance(n, ast.Name) and n.id not in self.bound
               for n in ast.walk(test)):
            return None
        try:
            return bool(eval(compile(ast.Expression(self._sub(test)),
                                     "<clock>", "eval"), {}, {}))
        except Exception:  # noqa: BLE001 - a test we cannot decide
            return None

    def lines(self, body: list[ast.stmt] | None = None,
              indent: str = "    ") -> list[str]:
        out: list[str] = []
        for st in self.d.node.body if body is None else body:
            if isinstance(st, ast.If):
                got = self._decide(st.test)
                if got is True:
                    out += self.lines(st.body, indent)
                    if any(isinstance(s, ast.Return) for s in st.body):
                        break
                elif got is False:
                    out += self.lines(st.orelse, indent)
                elif self._readable(st.test):
                    inner = self.lines(st.body, indent + "    ")
                    other = self.lines(st.orelse, indent + "    ")
                    test = ast.unparse(self._sub(st.test))
                    out.append(f"{indent}if {test}:")
                    out += inner or [f"{indent}    pass"]
                    if other:
                        out.append(f"{indent}else:")
                        out += other
            elif isinstance(st, ast.Return):
                out.append(f"{indent}return")
                break
            elif isinstance(st, (ast.Assign, ast.AugAssign)):
                targets = st.targets if isinstance(st, ast.Assign) \
                    else [st.target]
                if len(targets) == 1 and isinstance(targets[0], ast.Name) \
                        and targets[0].id in self.d.globals \
                        and self._readable(st.value):
                    op = "=" if isinstance(st, ast.Assign) else \
                        _AUG.get(type(st.op), None)
                    if op is not None:
                        out.append(f"{indent}$ {targets[0].id} {op} "
                                   f"{ast.unparse(self._sub(st.value))}")
            elif isinstance(st, ast.Expr) and _call_name(st.value) \
                    == "renpy.call" and st.value.args:
                target = _literal(self._sub(st.value.args[0]))
                if isinstance(target, str) and target in self.labels:
                    out.append(f"{indent}call {target}")
        return out


_AUG = {ast.Add: "+=", ast.Sub: "-="}


# --------------------------------------------------------------------------
# The rewrite
# --------------------------------------------------------------------------

def _slug(label: str) -> str:
    return re.sub(r"\W", "_", label)


def adapt(texts: list[tuple[str, str]], adapter: str | None,
          read: Callable[[str], bytes | None]
          ) -> tuple[list[tuple[str, str]], dict[str, Any] | None]:
    """``texts`` with the hook engine's world written out when the
    engine is found (``adapter`` None) or the hints file forces it
    (``adapter`` "hooks"); ``read`` gives a data file's bytes by its
    path under game/. Returns the texts and the ledger's record (None
    when the adapter does not apply and was not asked for)."""
    if adapter not in (None, NAME):
        if adapter is not None and find(texts) is not None:
            return texts, {"name": adapter, "hookEngine": "found, not "
                           "used: the hints file names another adapter"}
        return texts, None
    eng = find(texts)
    if eng is None:
        if adapter == NAME:
            return texts, {"name": NAME, "hookEngine": f"not found: the "
                           f"scripts define no {REGISTER} and {AUTORUN}"}
        return texts, None
    return _Rewrite(texts, eng, read).run()


class _Rewrite:
    def __init__(self, texts: list[tuple[str, str]], eng: Engine,
                 read: Callable[[str], bytes | None]) -> None:
        self.texts = texts
        self.eng = eng
        self.read = read
        self.files, self.bodies = _label_lines(texts)
        eng.labels = set(self.bodies)
        self.physical = {rel: text.lstrip("﻿").replace(
            "\r\n", "\n").replace("\r", "\n").split("\n")
            for rel, text in texts}
        # Generated labels: name -> body lines.
        self.generated: dict[str, list[str]] = {}
        self.counts: dict[str, int] = {}
        self.unread: list[str] = []
        # Sites to rewrite: (rel, index) -> the new statement.
        self.edits: dict[tuple[str, int], str] = {}

    # -- finding -----------------------------------------------------

    def _runners(self) -> None:
        """Labels that `call expression` a name read from the store: a
        label taking parameters (the object and room run), or one that
        waits for nothing (an interaction marks the click loop)."""
        store = self.eng.store
        takes = {m.group(2) for lines in self.files.values() for ln in lines
                 for m in [_LABEL_RE.match(ln.indent + ln.text)]
                 if m and m.group(3) and m.group(3).strip("() \t")}
        for name, body in self.bodies.items():
            if "." in name:
                continue
            # A label's local labels are its body too.
            text = "\n".join(body + [b for other, more in
                                      self.bodies.items()
                                      if other.startswith(f"{name}.")
                                      for b in more])
            if store and re.search(rf"\b{re.escape(store)}\s*\[", text) \
                    and re.search(r"^\s*call\s+expression\b", text, re.M) \
                    and (name in takes or not any(
                        _INTERACT_RE.search(b) for b in body)):
                self.eng.runners.add(name)

    def _loop(self) -> None:
        """The click loop: labels that wait for an interaction and call
        a runner (or a label calling `call expression`) with values they
        read; then the labels that fall or jump straight into them."""
        eng = self.eng
        dispatch = set(eng.runners) | {
            name for name, body in self.bodies.items()
            if any(_CALL_EXPR_RE.match(b) for b in body)}
        for name, body in self.bodies.items():
            if not any(_INTERACT_RE.search(b) for b in body):
                continue
            for b in body:
                m = _CALL_RE.match(b)
                if m and m.group(2) in dispatch and m.group(3) \
                        and not self._literal_args(m.group(3)):
                    eng.loop.add(name)
                    break
        if not eng.loop:
            return
        order = [(rel, [ln for ln in lines if ln.label is None
                        and _LABEL_RE.match(ln.indent + ln.text)])
                 for rel, lines in self.files.items()]
        changed = True
        while changed:
            changed = False
            for name, body in self.bodies.items():
                if name in eng.loop or any(_SAY_RE.match(b) for b in body):
                    continue
                if self._jumps_only_into(body) \
                        or self._falls_into(name, body, order):
                    eng.loop.add(name)
                    changed = True

    def _jumps_only_into(self, body: list[str]) -> bool:
        jumps = [m.group(2) for b in body
                 for m in [_JUMP_RE.match(b)] if m]
        return bool(jumps) and all(j in self.eng.loop for j in jumps) \
            and not any(b.strip().startswith(("return", "call "))
                        for b in body)

    def _falls_into(self, name: str, body: list[str],
                    order: list[tuple[str, list[_Line]]]) -> bool:
        tops = [b for b in body if b.strip()]
        if not tops:
            return False
        width = min(len(b.expandtabs()) - len(b.expandtabs().lstrip())
                    for b in tops)
        last = [b for b in tops if len(b.expandtabs())
                - len(b.expandtabs().lstrip()) == width][-1].strip()
        if _FLOW_END_RE.match(last):
            return False
        for _rel, heads in order:
            names = []
            for ln in heads:
                m = _LABEL_RE.match(ln.indent + ln.text)
                names.append(m.group(2) if m else "")
            for k, head in enumerate(names[:-1]):
                if head == name or head.endswith(f".{name}"):
                    nxt = names[k + 1]
                    return nxt in self.eng.loop
        return False

    @staticmethod
    def _literal_args(args: str) -> bool:
        call = _statement_call(f"f{args}")
        return call is not None and all(
            isinstance(_literal(a), str) for a in call.args[:2]) \
            and bool(call.args)

    # -- the run -----------------------------------------------------

    def run(self) -> tuple[list[tuple[str, str]], dict[str, Any]]:
        eng = self.eng
        self._runners()
        self._loop()
        self._read_sites()
        self._write_rewrites()
        regs = eng.regs
        hooks = sorted({r.label for r in regs if not r.auto},
                       key=lambda l: self._first[(l, False)])
        autos = sorted({r.label for r in regs if r.auto},
                       key=lambda l: self._first[(l, True)])
        # Registrations a literal runner call fires (a clock's day hooks)
        # are no buttons; the rest are.
        fired_only = {label for label in hooks
                      if all(self._fired(r) for r in regs
                             if r.label == label and not r.auto)}
        quiet = {label for label in set(hooks) | set(autos)
                 if self._quiet(label)}
        world = self._world(hooks, autos, fired_only, quiet)
        texts = [(rel, "\n".join(self.physical[rel]))
                 for rel, _text in self.texts]
        texts.append((SCRIPT, world))
        eng.record = {
            "name": NAME,
            "store": eng.store,
            "registers": sorted(eng.registers),
            "removes": sorted(eng.removers | eng.replacers),
            "clock": sorted(eng.clocks),
            "runners": sorted(eng.runners),
            "loop": sorted(eng.loop),
            "scenes": len(hooks),
            "autoruns": len(autos),
            "buttons": len([l for l in hooks if l not in fired_only
                            and l not in quiet])
            + len([l for l in autos if l not in quiet]),
            "firedByClock": len([l for l in fired_only if l not in quiet]),
            "quiet": len(quiet),
            "rewritten": dict(sorted(self.counts.items())),
        }
        if self.unread:
            eng.record["notRead"] = self.unread[:20]
            eng.record["notReadCount"] = len(self.unread)
        return texts, eng.record

    def _quiet(self, label: str) -> bool:
        """Whether a registered label is the engine's bookkeeping: it and
        the labels it calls or jumps to show no line, menu, picture or
        screen and change no registration, the clock or the store (where
        a character stands, what they wear)."""
        eng = self.eng
        engine = set(eng.registers) | eng.removers | eng.replacers \
            | set(eng.clocks) | {REGISTER, AUTORUN}
        todo, seen = [label], set()
        while todo:
            name = todo.pop()
            if name in seen or name in eng.loop:
                continue
            seen.add(name)
            if name not in self.bodies:
                return False
            body = self.bodies[name] + [
                b for other, more in self.bodies.items()
                if other.startswith(f"{name}.") for b in more]
            for b in body:
                text = b.strip()
                if not text or text.startswith("#"):
                    continue
                if _SAY_RE.match(b) or _INTERACT_RE.search(b) \
                        or _CALL_EXPR_RE.match(b) or text.startswith((
                            "menu", "scene ", "show ", "call screen",
                            "jump expression", "renpy.")):
                    return False
                if eng.store and re.search(rf"\b{re.escape(eng.store)}\b",
                                           text):
                    return False
                if any(re.search(rf"\b{re.escape(f)}\s*\(", text)
                       for f in engine):
                    return False
                m = _CALL_RE.match(b) or _JUMP_RE.match(b)
                if m:
                    if m.group(2) in eng.runners:
                        return False
                    todo.append(m.group(2))
                elif text.startswith(("call ", "jump ")):
                    return False
                elif not text.startswith(("$", "if ", "elif ", "else",
                                          "return", "pass", "label ",
                                          "while ", "python")):
                    # A statement of the game's own (a picture, a
                    # sound): something shows.
                    return False
        return True

    def _count(self, what: str) -> None:
        self.counts[what] = self.counts.get(what, 0) + 1

    def _read_sites(self) -> None:
        """Every registration site (a `$` line, a data file's store), in
        script order."""
        eng = self.eng
        self._first: dict[tuple[str, bool], int] = {}
        self._sites: list[tuple[_Line, ast.Call, str]] = []
        n = 0
        for rel, lines in self.files.items():
            for ln in lines:
                m = _DOLLAR_RE.match(ln.indent + ln.text)
                if m is None:
                    continue
                code = m.group(2)
                source = f"{rel}:{ln.index + 1}"
                if eng.store and re.match(
                        rf"{re.escape(eng.store)}\s*=(?!=)", code):
                    self._sites.append((ln, None, source))
                    for reg in self._store_regs(code, source):
                        eng.regs.append(reg)
                        self._first.setdefault((reg.label, reg.auto), n)
                        n += 1
                    continue
                call = _statement_call(code)
                if call is None:
                    continue
                self._sites.append((ln, call, source))
                reg = _registration(eng, call, source)
                if reg is not None:
                    eng.regs.append(reg)
                    self._first.setdefault((reg.label, reg.auto), n)
                    n += 1
                elif _call_name(call) in eng.replacers:
                    new = [v for v in map(_literal, call.args)
                           if isinstance(v, str) and v in eng.labels]
                    if len(new) >= 2:
                        reg = Reg(new[1], False, _literal(call.args[0])
                                  if isinstance(_literal(call.args[0]), str)
                                  else None, (_kwargs(call) or {}).get(
                                      "scene"), {}, source)
                        eng.regs.append(reg)
                        self._first.setdefault((reg.label, False), n)
                        n += 1

    def _store_regs(self, code: str, source: str) -> list[Reg]:
        """The registrations a data file loaded into the store holds."""
        m = re.search(r"renpy\.file\(\s*(['\"])(.+?)\1\s*\)", code)
        if m is None or "json" not in code:
            return []
        raw = self.read(m.group(2))
        if raw is None:
            self.unread.append(f"{source}: data file {m.group(2)} not found")
            return []
        try:
            data = json.loads(raw.decode("utf-8-sig"))
        except (ValueError, UnicodeDecodeError):
            self.unread.append(f"{source}: data file {m.group(2)} is not "
                               f"JSON")
            return []
        return _json_regs(self.eng, data, source)

    def _fired(self, reg: Reg) -> bool:
        """Whether a literal runner call fires the registration."""
        return (reg.obj, reg.room) in self._fire_sites \
            or (reg.obj, None) in self._fire_sites

    # -- rewriting ---------------------------------------------------

    def _write_rewrites(self) -> None:
        eng = self.eng
        self._fire_sites: set[tuple[str | None, str | None]] = set()
        fire_labels: dict[tuple[Any, Any], str] = {}
        # Runner calls with a literal object (and room), and the click
        # loop's jumps, first: they decide which hooks are buttons.
        for rel, lines in self.files.items():
            for ln in lines:
                if ln.label in eng.runners:
                    continue
                m = _CALL_RE.match(ln.indent + ln.text)
                if m and m.group(2) in eng.runners:
                    call = _statement_call(f"f{m.group(3) or '()'}")
                    args = [_literal(a) for a in (call.args if call else [])]
                    if args and isinstance(args[0], str) and (
                            len(args) < 2 or isinstance(args[1], str)):
                        key = (args[0], args[1] if len(args) > 1 else None)
                        self._fire_sites.add(key)
                        if key not in fire_labels:
                            fire_labels[key] = f"{WORLD}_fire_" \
                                f"{len(fire_labels) + 1}"
                        self._edit(ln, f"call {fire_labels[key]}",
                                   "runner call")
                    else:
                        self._edit(ln, "pass", "runner call passed")
                    continue
                if _CALL_EXPR_RE.match(ln.indent + ln.text):
                    self._edit(ln, "pass", "computed call passed")
                    continue
                jm = _JUMP_RE.match(ln.indent + ln.text)
                if jm and jm.group(2) in eng.loop:
                    self._edit(ln, f"jump {WORLD}", "jump into the loop")
                elif ln.label in eng.loop \
                        and _INTERACT_RE.search(ln.indent + ln.text):
                    # The loop's own wait: the world's screen waits now.
                    self._edit(ln, "pass", "the loop's wait passed")
        self._fire_labels = fire_labels
        offs: dict[tuple[str, ...], str] = {}
        clocks: dict[tuple[str, str], str] = {}
        self._clock_labels = clocks
        for ln, call, source in self._sites:
            if call is None:
                # The store set: from a data file, or cleared.
                regs = [r for r in eng.regs if r.source == source]
                name = f"{WORLD}_store_{len(self.generated) + 1}"
                body = [f"    $ {self._flag(r)} = 0" for r in
                        self._unique(eng.regs)] + \
                    [f"    $ {self._flag(r)} = 1"
                     for r in self._unique(regs)] + ["    return"]
                self.generated[name] = body
                self._edit(ln, f"call {name}", "store set")
                continue
            fname = _call_name(call)
            reg = _registration(eng, call, source)
            if reg is not None:
                self._edit(ln, f"$ {self._flag(reg)} = 1", "registration")
                continue
            if fname == AUTORUN:
                cleared = self._autorun_cleared(call)
                self._set_off(ln, cleared, offs, "autorun cleared")
                continue
            if fname in eng.removers:
                self._set_off(ln, self._removed(call, ln.label), offs,
                              "removal")
                continue
            if fname in eng.replacers:
                labels = [v for v in map(_literal, call.args)
                          if isinstance(v, str) and v in eng.labels]
                if len(labels) >= 2:
                    on = Reg(labels[1], False, None, None, {}, source)
                    off = [r for r in eng.regs if r.label == labels[0]
                           and not r.auto]
                    name = self._off_label(off, offs)
                    lines = [f"    $ {self._flag(on)} = 1"]
                    if name:
                        lines.insert(0, f"    call {name}")
                    gen = f"{WORLD}_replace_{len(self.generated) + 1}"
                    self.generated[gen] = lines + ["    return"]
                    self._edit(ln, f"call {gen}", "replacement")
                continue
            if fname in eng.clocks:
                args = [_literal(a) for a in call.args]
                if any(a is _NOT for a in args) or call.keywords:
                    self.unread.append(f"{source}: clock call with values "
                                       f"not written out")
                    continue
                key = (fname, json.dumps(args))
                if key not in clocks:
                    clocks[key] = f"{WORLD}_clock_{len(clocks) + 1}"
                    self.generated[clocks[key]] = _Clock(
                        eng.clocks[fname], args, eng.labels).lines() \
                        + ["    return"]
                self._edit(ln, f"call {clocks[key]}", "clock call")
                continue
            if fname == "renpy.call" and call.args \
                    and not isinstance(_literal(call.args[0]), str):
                self._edit(ln, "pass", "computed call passed")
            elif fname in (REGISTER, *eng.registers):
                self.unread.append(f"{source}: registration of a label "
                                   f"not written out")

    @staticmethod
    def _unique(regs: list[Reg]) -> list[Reg]:
        seen: set[tuple[str, bool]] = set()
        out = []
        for r in regs:
            if (r.label, r.auto) not in seen:
                seen.add((r.label, r.auto))
                out.append(r)
        return out

    def _autorun_cleared(self, call: ast.Call) -> list[Reg]:
        """An autorun call with no label clears the room's autoruns."""
        kwargs = _kwargs(call) or {}
        room = kwargs.get("scene")
        literals = [_literal(a) for a in call.args]
        if room is None:
            room = next((v for v in literals if isinstance(v, str)), None)
        if not any(v in (False, None) for v in literals) \
                and "scene" not in kwargs:
            return []
        return [r for r in self.eng.regs if r.auto
                and (room is None or r.room == room)]

    def _removed(self, call: ast.Call, here: str | None) -> list[Reg]:
        """The registrations a removal call clears."""
        eng = self.eng
        kwargs = _kwargs(call)
        args = [_literal(a) for a in call.args]
        if kwargs is None or any(a is _NOT for a in args):
            return []
        room = kwargs.get("scene")
        if room == "all":
            room = None
        filters = {k: v for k, v in kwargs.items() if k not in _PLACE_KEYS}
        hooks = [r for r in eng.regs if not r.auto]
        labels = [a for a in args if isinstance(a, str) and a in eng.labels]
        if labels:
            return [r for r in hooks if r.label in labels]
        if filters:
            return [r for r in hooks
                    if all(r.matches(k, v) for k, v in filters.items())]
        objs = [a for a in args if isinstance(a, str)]
        if objs:
            return [r for r in hooks if r.obj == objs[0]
                    and (room is None or r.room in (room, None))]
        if not args and here is not None:
            return [r for r in hooks if r.label == here]
        return []

    def _flag(self, reg: Reg) -> str:
        return (AUTO if reg.auto else HOOK) + _slug(reg.label)

    def _off_label(self, regs: list[Reg],
                   offs: dict[tuple[str, ...], str]) -> str | None:
        flags = tuple(sorted({self._flag(r) for r in regs}))
        if not flags:
            return None
        if flags not in offs:
            offs[flags] = f"{WORLD}_off_{len(offs) + 1}"
            self.generated[offs[flags]] = [f"    $ {f} = 0" for f in flags] \
                + ["    return"]
        return offs[flags]

    def _set_off(self, ln: _Line, regs: list[Reg],
                 offs: dict[tuple[str, ...], str], what: str) -> None:
        flags = sorted({self._flag(r) for r in regs})
        if not flags:
            self._edit(ln, "pass", f"{what} of nothing registered")
        elif len(flags) == 1:
            self._edit(ln, f"$ {flags[0]} = 0", what)
        else:
            self._edit(ln, f"call {self._off_label(regs, offs)}", what)

    def _edit(self, ln: _Line, statement: str, what: str) -> None:
        lines = self.physical[ln.rel]
        old = lines[ln.index]
        lines[ln.index] = f"{ln.indent}{statement}"
        # A statement written over several lines: the rest left blank.
        if old.rstrip().endswith((",", "(", "[", "{", "\\")) \
                or old.count("(") > old.count(")"):
            k = ln.index + 1
            depth = old.count("(") + old.count("[") + old.count("{") \
                - old.count(")") - old.count("]") - old.count("}")
            while depth > 0 and k < len(lines):
                depth += lines[k].count("(") + lines[k].count("[") \
                    + lines[k].count("{") - lines[k].count(")") \
                    - lines[k].count("]") - lines[k].count("}")
                lines[k] = ""
                k += 1
        self._count(what)

    # -- the world ---------------------------------------------------

    def _world(self, hooks: list[str], autos: list[str],
               fired_only: set[str], quiet: set[str]) -> str:
        eng = self.eng
        regs = eng.regs
        once = {(r.label, r.auto) for r in regs if r.once}
        out = ["# The hook engine's world, written by the converter "
               "(kinetic_extract.hook_engine).", ""]
        # An autorun plays as its room is entered, before any click: its
        # buttons come first.
        flags = [(AUTO + _slug(l), l, True) for l in autos] + \
            [(HOOK + _slug(l), l, False) for l in hooks]
        for flag, _label, _auto in flags:
            out.append(f"default {flag} = 0")
        out += ["", f"label {WORLD}:", f"    call screen {WORLD}",
                f"    jump {WORLD}", ""]
        plays: dict[tuple[str, bool], str] = {}
        for n, (flag, label, auto) in enumerate(flags, start=1):
            play = f"{WORLD}_play_{n}"
            plays[(label, auto)] = play
            body = []
            if (label, auto) in once:
                body.append(f"    $ {flag} = 0")
            body += [f"    call {label}", "    return"]
            self.generated[play] = body
        buttons: list[tuple[str, str, str]] = []
        for flag, label, auto in flags:
            if not auto and label in fired_only or label in quiet:
                continue
            go = f"{WORLD}_go_{len(buttons) + 1}"
            self.generated[go] = [f"    call {plays[(label, auto)]}",
                                  f"    jump {WORLD}"]
            buttons.append((flag, label, go))
        for (fname, args), clock in sorted(self._clock_labels.items(),
                                           key=lambda kv: kv[1]):
            go = f"{WORLD}_wait_{len(buttons) + 1}"
            self.generated[go] = [f"    call {clock}", f"    jump {WORLD}"]
            values = ", ".join(map(str, json.loads(args)))
            buttons.append(("", f"{fname} {values}", go))
        for (obj, room), name in self._fire_labels.items():
            body = []
            for flag, label, auto in flags:
                if auto or label in quiet:
                    continue
                if any(r.label == label and not r.auto and r.obj == obj
                       and (room is None or r.room in (room, None))
                       for r in regs):
                    body += [f"    if {flag}:",
                             f"        call {plays[(label, False)]}"]
            self.generated[name] = body + ["    return"]
        out += [f"screen {WORLD}():"]
        for flag, label, go in buttons:
            text = label.replace('"', "'").replace("[", "[[") \
                .replace("{", "{{")
            if flag:
                out += [f"    if {flag}:",
                        f'        textbutton "{text}" action Jump("{go}")']
            else:
                out.append(f'    textbutton "{text}" action Jump("{go}")')
        if not buttons:
            out.append("    pass")
        out.append("")
        for name, body in self.generated.items():
            out += [f"label {name}:", *(body or ["    return"]), ""]
        return "\n".join(out) + "\n"
