"""The scene model of a free-roam game (docs/plan.md Phase 68 item 8;
docs/extracting.md, "The scene model").

A free-roam game is a set of scenes. A scene is a label, or an arm of a
label's `if` chain, that a hub (a screen the story comes back to), a
dispatcher (a label on a loop whose tests send the story to the scene
for the day, the slot or the step) or a computed label name enters. Each
way into a scene is the run of tests and assignments the game makes on
the way, in order (``Step``): the button's tests and actions, the
dispatcher's arms, the label's own arms, a computed name taking the
scene's label. The scene's effects are the assignments its own lines
make, each always, under a test, or on a reader's pick. Every variable
a way or a scene tests is classed by how the game sets and tests it
(clock, progress, resource, disposition, switch, random, setting,
cosmetic), with the reason in words. Computed label names (`jump
expression`, `call expression`, `renpy.jump` of a joined string) are
resolved over the values their variables can take; condition strings
the game runs through `eval` are read as conditions.

The model reads the parser's events and the walk's helpers and changes
nothing: the layout is the walk's, as before. Later items of the phase
build on it: the simulation by story day plays the ways (item 9), the
decisions follow the switches and dispositions (item 10), random pools
and settings take their values from the classes (items 11 and 12), and
the framework adapters add scenes of their own (item 14). The build
ledger's ``scenes`` holds it (``Model.ledger``) and the summary counts it
(``Model.summary``).
"""

from __future__ import annotations

import ast
import itertools
import re
import textwrap
import warnings
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Iterator

from . import hubs, values
from .conditions import UNKNOWN as COND_UNKNOWN
from .flow import computed_pattern
from .interpolation import Unknown
from .parser import CHAIN_SKIP, Event, FileParse, FlowStep
# Labels Ren'Py runs after a load: what they set repairs old saves.
from .settings import MIGRATION_LABELS

# The variable classes (docs/plan.md Phase 68, "Variable classes").
CLOCK = "clock"
PROGRESS = "progress"
RESOURCE = "resource"
DISPOSITION = "disposition"
SWITCH = "switch"
RANDOM = "random"
SETTING = "setting"
COSMETIC = "cosmetic"
CLASSES = (CLOCK, PROGRESS, RESOURCE, DISPOSITION, SWITCH, RANDOM, SETTING,
           COSMETIC)
# A variable a test reads that the model cannot class, with why.
UNCLASSED = "unclassed"

# Words of a clock variable's name (`day`, `time_of_day`, `slot`).
CLOCK_WORDS = frozenset({
    "day", "days", "daytime", "time", "timeofday", "tod", "slot", "slots",
    "hour", "hours", "minute", "minutes", "week", "weeks", "weekday",
    "weekdays", "wday", "month", "months", "period", "calendar", "dow",
    "dayofweek", "clock", "daypart"})
# Ren'Py's own names a test may read that are no story variable.
_RUNTIME = frozenset({"_return", "_in_replay", "_args", "_kwargs",
                      "_window", "_skipping", "_rollback", "True", "False",
                      "None", "renpy", "store", "config", "len", "str",
                      "int", "float", "bool", "min", "max", "abs", "range",
                      "list", "dict", "set", "tuple", "any", "all",
                      "isinstance", "hasattr", "getattr", "round", "sorted",
                      "_", "__"})
_RANDOM_RE = re.compile(r"\b(?:renpy\.)?random\.(?:choice|randint|random|"
                        r"randrange|sample|shuffle|uniform|choices)\b")
_EVAL_FUNCS = frozenset({"eval", "renpy.eval", "renpy.python.py_eval",
                         "renpy.python.py_eval_bytecode"})

# Bounds: the ways one root may enumerate, how many labels a way may
# pass through, how many values a computed name may try.
PATHS_MAX = 4000
DEPTH_MAX = 8
COMBINATIONS_MAX = 4096
DOMAIN_MAX = 500
# The ledger's caps for a big game: a gate's text, the ways listed per
# scene, the effects listed per scene, the names listed per computed
# name, the examples per form not modelled.
TEXT_MAX = 160
WAYS_LISTED = 3
EFFECTS_LISTED = 8
NAMES_LISTED = 8


# --------------------------------------------------------------------------
# The model
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Step:
    """One step of a way into a scene, in the order the game takes it:
    a ``test`` (``text`` the condition as Python, every `eval` of a
    literal read in), a ``set`` (``var``, ``op`` one of ``=``, ``+=``,
    ``-=``, ``call`` for a method that changes it, ``code`` for code the
    model does not read, and ``value`` the expression) or a ``name``: a
    computed label name (``text`` its expression) that must make the
    label ``value``."""

    kind: str
    text: str
    source: str
    var: str | None = None
    op: str | None = None
    value: str | None = None

    def render(self) -> str:
        if self.kind == "name":
            return f"{self.text} == {self.value!r}"
        return self.text


@dataclass
class Effect:
    """An assignment a scene's own lines make: ``when`` None (always),
    ``if TEST`` (inside an arm of a test) or ``pick DECISION:K`` (in a
    menu choice, the reader's)."""

    var: str | None
    op: str
    value: str
    source: str
    when: str | None = None

    def render(self) -> str:
        text = f"{self.var} {self.op} {self.value}" if self.var \
            else self.value
        return text if self.when is None else f"{text} [{self.when}]"


@dataclass
class Way:
    """One way into a scene: ``by`` the root that offers it (``hub``, a
    screen the story comes back to, or ``dispatcher``), ``at`` that
    screen or label, ``source`` the button or label, ``via`` the labels
    passed on the way, ``steps`` the tests and assignments taken, in
    order; ``call`` when the scene is called and comes back (``after``
    what the caller then sets); ``unread`` why the way's tests are not
    known (a screen whose buttons the model does not read)."""

    by: str
    at: str
    source: str
    steps: list[Step]
    via: tuple[str, ...] = ()
    call: bool = False
    after: list[Step] = field(default_factory=list)
    unread: str | None = None

    def gate(self) -> str:
        tests = [s.render() for s in self.steps if s.kind != "set"]
        return " and ".join(tests) if tests else "True"

    def sets(self) -> list[str]:
        return [s.text for s in self.steps if s.kind == "set"]


@dataclass
class Scene:
    """A scene: ``label`` and the ``source`` its own part starts at (its
    first line, or the statement that leaves for a scene that shows
    nothing), the ways into it, its own ``effects``, its say ``lines``
    and ``menus`` (the reader's decisions inside it) and where it
    ``ends`` (``hub``, back to the hub or dispatcher it came from;
    ``return``; ``label X``; ``computed``)."""

    id: str
    label: str
    source: str
    ways: list[Way] = field(default_factory=list)
    effects: list[Effect] = field(default_factory=list)
    lines: int = 0
    menus: int = 0
    ends: list[str] = field(default_factory=list)


@dataclass
class Variable:
    """A variable a gate, a scene's test or a computed name reads: its
    class (CLASSES or UNCLASSED) and why; a switch's ``scope``, ``local``
    when one label tests it, else ``global``."""

    name: str
    cls: str
    why: str
    scope: str | None = None


@dataclass
class Computed:
    """A computed jump or call: its ``expression``, the labels it can
    make (``resolved``) and how they were found (``by``: ``values``, its
    variables' values tried; ``pattern``, the defined labels its fixed
    text matches; ``none``), and ``why`` it is not resolved by values."""

    source: str
    statement: str
    expression: str | None
    resolved: list[str] = field(default_factory=list)
    by: str = "none"
    why: str | None = None
    call: bool = False
    label: str | None = None


@dataclass
class EvalString:
    """A place the game runs a string through `eval`: the conditions it
    reads (each string the argument can be), or ``why`` not."""

    source: str
    text: str
    conditions: list[str] = field(default_factory=list)
    why: str | None = None


@dataclass
class Dispatcher:
    """A label on a loop whose tests send the story to other labels: its
    tests (as written) and the labels they lead to."""

    label: str
    source: str
    tests: list[str] = field(default_factory=list)
    targets: list[str] = field(default_factory=list)
    computed: bool = False


@dataclass
class Hub:
    """A label on a loop that waits on a screen of buttons: the screen,
    its buttons' count, and ``unread`` why its buttons' tests are not
    read (its literal targets are then followed with no test)."""

    label: str
    source: str
    screen: str
    buttons: int = 0
    unread: str | None = None


@dataclass
class Model:
    """The scene model of one project (build)."""

    scenes: dict[str, Scene] = field(default_factory=dict)
    hubs: list[Hub] = field(default_factory=list)
    dispatchers: list[Dispatcher] = field(default_factory=list)
    computed: list[Computed] = field(default_factory=list)
    evals: list[EvalString] = field(default_factory=list)
    variables: dict[str, Variable] = field(default_factory=dict)
    # Each form the model does not read, by kind: a count and the first
    # place it was met.
    unmodelled: Counter = field(default_factory=Counter)
    unmodelled_at: dict[str, str] = field(default_factory=dict)

    def note(self, form: str, source: str) -> None:
        self.unmodelled[form] += 1
        self.unmodelled_at.setdefault(form, source)

    def counts(self) -> dict[str, Any]:
        resolved = Counter(c.by for c in self.computed)
        evals_read = sum(1 for e in self.evals if e.why is None)
        return {
            "scenes": len(self.scenes),
            "hubs": len(self.hubs),
            "dispatchers": len(self.dispatchers),
            "ways": sum(len(s.ways) for s in self.scenes.values()),
            "effects": sum(len(s.effects) for s in self.scenes.values())
            + len({st.source for s in self.scenes.values() for w in s.ways
                   for st in w.steps if st.kind == "set"}),
            "computedNames": {"values": resolved.get("values", 0),
                              "pattern": resolved.get("pattern", 0),
                              "none": resolved.get("none", 0)},
            "evalStrings": {"read": evals_read,
                            "notRead": len(self.evals) - evals_read},
            "variables": dict(Counter(v.cls for v in
                                      self.variables.values())),
        }

    def free_roam(self) -> bool:
        """Whether the model found anything free-roam: a scene, a hub, a
        dispatcher, a computed name or an eval string."""
        return bool(self.scenes or self.computed or self.evals
                    or self.dispatchers or self.hubs)

    def empty(self) -> bool:
        return not (self.free_roam() or self.variables or self.unmodelled)

    def ledger(self) -> dict[str, Any]:
        """The build ledger's ``scenes`` (compact: texts cut at
        TEXT_MAX, a scene's first WAYS_LISTED ways and EFFECTS_LISTED
        effects, a computed name's first NAMES_LISTED labels)."""
        out: dict[str, Any] = {"counts": self.counts()}
        if self.hubs:
            out["hubs"] = [_drop_none({
                "label": h.label, "source": h.source, "screen": h.screen,
                "buttons": h.buttons, "unread": h.unread})
                for h in self.hubs]
        if self.dispatchers:
            out["dispatchers"] = [_drop_none({
                "label": d.label, "source": d.source,
                "tests": [_cut(t) for t in d.tests[:WAYS_LISTED]],
                "targets": len(d.targets),
                "computed": d.computed or None}) for d in self.dispatchers]
        if self.scenes:
            out["scenes"] = [self._scene_record(s)
                             for s in self.scenes.values()]
        if self.variables:
            classes: dict[str, dict[str, str]] = {}
            for v in sorted(self.variables.values(), key=lambda v: v.name):
                why = v.why if v.scope is None else f"{v.why} ({v.scope})"
                classes.setdefault(v.cls, {})[v.name] = why
            out["variables"] = {cls: classes[cls] for cls in
                                CLASSES + (UNCLASSED,) if cls in classes}
        if self.computed:
            out["computed"] = [_drop_none({
                "source": c.source, "by": c.by,
                "labels": c.resolved[:NAMES_LISTED] or None,
                "count": len(c.resolved) if len(c.resolved)
                > NAMES_LISTED else None,
                "why": c.why}) for c in self.computed]
        if self.evals:
            out["evalStrings"] = [_drop_none({
                "source": e.source,
                "conditions": [_cut(t) for t in e.conditions[:NAMES_LISTED]]
                or None, "why": e.why}) for e in self.evals]
        if self.unmodelled:
            out["notModelled"] = {
                form: {"count": n, "first": self.unmodelled_at[form]}
                for form, n in sorted(self.unmodelled.items(),
                                      key=lambda kv: (-kv[1], kv[0]))}
        return out

    @staticmethod
    def _scene_record(s: Scene) -> dict[str, Any]:
        ways = []
        for way in s.ways[:WAYS_LISTED]:
            ways.append(_drop_none({
                "by": f"{way.by} {way.at}",
                "via": list(way.via) or None,
                "gate": _cut(way.gate()),
                "sets": [_cut(t) for t in way.sets()] or None,
                "call": way.call or None,
                "then": [_cut(t.text) for t in way.after] or None,
                "unread": way.unread}))
        effects = [_cut(e.render()) for e in s.effects[:EFFECTS_LISTED]]
        return _drop_none({
            "id": s.id, "source": s.source, "lines": s.lines,
            "menus": s.menus or None, "ways": ways,
            "moreWays": len(s.ways) - WAYS_LISTED
            if len(s.ways) > WAYS_LISTED else None,
            "effects": effects or None,
            "moreEffects": len(s.effects) - EFFECTS_LISTED
            if len(s.effects) > EFFECTS_LISTED else None,
            "ends": s.ends or None})

    def summary(self) -> list[str]:
        """The summary's line (none for a project with nothing to
        model)."""
        if not self.free_roam() and not self.unmodelled:
            return []
        c = self.counts()
        names = c["computedNames"]
        parts = [f"scene model: {c['scenes']} scenes ({c['hubs']} hubs, "
                 f"{c['dispatchers']} dispatchers)"]
        if self.computed:
            parts.append(f"computed names {names['values']} resolved, "
                         f"{names['pattern']} by pattern, {names['none']} "
                         "not")
        if self.evals:
            parts.append(f"eval strings {c['evalStrings']['read']} read, "
                         f"{c['evalStrings']['notRead']} not")
        if c["variables"]:
            parts.append("variables " + ", ".join(
                f"{cls} {c['variables'][cls]}" for cls in
                CLASSES + (UNCLASSED,) if cls in c["variables"]))
        return ["; ".join(parts)]


def _count(n: int, noun: str) -> str:
    return f"{n} {noun}" + ("" if n == 1 else "s")


def _cut(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= TEXT_MAX else text[:TEXT_MAX - 1] + "…"


def _drop_none(record: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in record.items() if v is not None}


# --------------------------------------------------------------------------
# Label outlines: what each label does, read from the parser's events
# --------------------------------------------------------------------------

@dataclass
class _Arm:
    test: str | None          # None: an `else`, or the absent one
    body: list["_Node"]
    source: str


@dataclass
class _Node:
    """One statement of a label's outline: ``say`` (a line, or a video:
    the story shows something), ``set`` (``var``, ``op``, ``value``),
    ``jump`` / ``call`` (``target``, or ``expr`` for a computed one),
    ``return``, ``screen`` (``target`` the screen, ``waits`` whether the
    story waits on it), ``chain`` (an `if` chain: ``arms``), ``menu``
    (the reader's choice: ``arms`` each choice's test and block,
    ``decision`` its id) or ``loop`` (a `while` or a block the model
    does not read: the story stops being modelled there)."""

    kind: str
    source: str
    var: str | None = None
    op: str | None = None
    value: str | None = None
    target: str | None = None
    expr: str | None = None
    statement: str = ""
    arms: list[_Arm] = field(default_factory=list)
    decision: str | None = None
    waits: bool = False
    # A `say` node of a chain the walk does not convert: its lines.
    lines: int = 1


_CONTENT = frozenset({"say", "menu", "loop"})


def _set_nodes(code: str, source: str, first_line: int,
               relname: str) -> list[_Node]:
    """The assignments a `$` line or a `python:` block makes, as set
    nodes; code that sets a name otherwise is a ``code`` set."""
    tree = _parse_code(code)
    if tree is None:
        return []
    out: list[_Node] = []

    def where(node: ast.AST) -> str:
        line = getattr(node, "lineno", 1)
        return f"{relname}:{first_line + line - 1}" if first_line \
            else source

    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            name = values.dotted(node.targets[0])
            if name is not None:
                out.append(_Node("set", where(node), name, "=",
                                 ast.unparse(node.value)))
            else:
                for got in values.names_set(node):
                    out.append(_Node("set", where(node), got, "code",
                                     ast.unparse(node)))
        elif isinstance(node, ast.AugAssign):
            name = values.dotted(node.target)
            op = {ast.Add: "+=", ast.Sub: "-="}.get(type(node.op))
            if name is not None:
                out.append(_Node("set", where(node), name, op or "code",
                                 ast.unparse(node.value) if op
                                 else ast.unparse(node)))
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) \
                and isinstance(node.value.func, ast.Attribute) \
                and node.value.func.attr in ("append", "remove", "pop",
                                             "add", "discard", "extend",
                                             "insert", "clear", "update"):
            name = values.dotted(node.value.func.value)
            if name is not None:
                out.append(_Node("set", where(node), name, "call",
                                 ast.unparse(node.value)))
    return out


_PARSED_CODE: dict[str, ast.Module | None] = {}


def _parse_code(code: str) -> ast.Module | None:
    text = code
    if text.lstrip().startswith("$"):
        text = text.lstrip()[1:]
    text = textwrap.dedent(text).strip("\n").rstrip() if "\n" in text \
        else text.strip()
    if text not in _PARSED_CODE:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                _PARSED_CODE[text] = ast.parse(text, mode="exec")
            except (SyntaxError, ValueError, RecursionError, MemoryError):
                _PARSED_CODE[text] = None
    return _PARSED_CODE[text]


def _expression(statement: str) -> str | None:
    """A computed jump's or call's expression (`jump expression X`,
    `call expression X pass (a)`, `$ renpy.jump(X)`), None when none can
    be read."""
    text = re.sub(r"\s+from\s+\w+\s*$", "", statement.strip())
    m = re.match(r"(?:jump|call)\s+expression\s+(.*)$", text)
    if m:
        expr = re.sub(r"\s+pass\s*\(.*\)\s*$", "", m.group(1)).strip()
        return expr if values.parse_expr(expr) is not None else None
    m = re.match(r"\$?\s*(renpy\.\w+)\s*\((.*)\)\s*$", text, re.S)
    if m is None:
        return None
    node = values.parse_expr(f"f({m.group(2)})")
    if not isinstance(node, ast.Call) or not node.args:
        label = next((k.value for k in getattr(node, "keywords", [])
                      if k.arg == "label"), None)
        return ast.unparse(label) if label is not None else None
    return ast.unparse(node.args[0])


class _Outlines:
    """Every label's outline, the labels in file order and what falls
    into what."""

    def __init__(self, parses: list[tuple[str, FileParse]],
                 model: Model) -> None:
        self.model = model
        self.labels: dict[str, list[_Node]] = {}
        self.sources: dict[str, str] = {}
        self.falls: dict[str, str | None] = {}
        self.file_of: dict[str, int] = {}
        # Every set node met under a menu choice (the reader's pick).
        self.picked: set[str] = set()
        # Every screen a story statement shows.
        self.shown: set[str] = set()
        # Every computed jump or call node.
        self.computed: list[tuple[str, _Node, str]] = []
        for f, (rel, parsed) in enumerate(parses):
            says = {s.line for s in parsed.say_lines}
            current: str | None = None
            start = 0
            events = parsed.events
            bounds: list[tuple[str, int, int]] = []
            for i, event in enumerate(events):
                if event.kind == "label" and event.name:
                    if current is not None:
                        bounds.append((current, start, i))
                    current, start = event.name, i + 1
                    if current not in self.sources:
                        self.sources[current] = event.source
            if current is not None:
                bounds.append((current, start, len(events)))
            for k, (name, a, b) in enumerate(bounds):
                if name in self.labels:
                    continue
                nodes = self._nodes(events[a:b], parsed, rel, says, name)
                self.labels[name] = nodes
                self.file_of[name] = f
                self.falls[name] = bounds[k + 1][0] \
                    if k + 1 < len(bounds) else None
        # Labels written inside a block (a menu choice, an `if` arm): a
        # jump lands mid-block, which the model does not follow.
        self.inner: dict[str, str] = {}
        for _rel, parsed in parses:
            for event in parsed.events:
                if event.flow is not None:
                    self._inner_labels(event.flow)
        for nodes in self.labels.values():
            for node, around in _walk_nodes(nodes):
                if node.kind == "set" and any(a.startswith("pick ")
                                              for a in around):
                    self.picked.add(node.source)

    def _inner_labels(self, step: FlowStep) -> None:
        todo = [step]
        while todo:
            step = todo.pop()
            if step.kind == "label" and step.target:
                self.inner.setdefault(step.target, step.source)
            for arm in step.alternatives:
                todo += arm
            for body in step.bodies:
                for event in body:
                    if event.kind == "label" and event.name:
                        self.inner.setdefault(event.name, event.source)
                    if event.flow is not None:
                        todo.append(event.flow)

    # -- building ---------------------------------------------------------

    def _nodes(self, events: list[Event], parsed: FileParse, rel: str,
               says: set[int], label: str) -> list[_Node]:
        out: list[_Node] = []
        for i, event in enumerate(events):
            kind = event.kind
            if kind in ("dialogue", "video"):
                out.append(_Node("say", event.source))
            elif kind == "set":
                got = hubs.assignment(event.text)
                if isinstance(got, tuple):
                    out.append(_Node("set", event.source, got[0], got[1],
                                     got[2]))
                else:
                    out += _set_nodes(event.text, event.source, 0, rel)
            elif kind == "assign":
                nxt = events[i + 1] if i + 1 < len(events) else None
                if nxt is not None and nxt.kind == "fork" \
                        and nxt.source == event.source \
                        and nxt.flow is not None \
                        and nxt.flow.alternatives:
                    continue    # the chain's code: the fork reads it
                if event.text.lstrip().startswith("if ") and "\n" \
                        in event.text:
                    # A chain with no jump in it that the walk does not
                    # convert: its code alone.
                    got = self._chain_code(event.text, event.code_line,
                                           FlowStep("fork", event.source),
                                           rel, says, label)
                    if got is not None:
                        out.append(got)
                        continue
                out += _set_nodes(event.text, event.source, event.code_line,
                                  rel)
            elif kind in ("jump", "call", "return") and event.flow:
                out.append(self._flow_node(event.flow, label))
            elif kind == "screen" and event.flow is not None:
                name = event.flow.target
                if name:
                    self.shown.add(name)
                out.append(_Node("screen", event.source, target=name,
                                 statement=event.flow.statement,
                                 waits=hubs._waits(events, i)))
            elif kind == "fork" and event.flow is not None:
                prev = events[i - 1] if i else None
                code = prev.text if prev is not None \
                    and prev.kind == "assign" \
                    and prev.source == event.source else None
                line = prev.code_line if code is not None else 0
                out.append(self._fork(event.flow, parsed, rel, says, label,
                                      code, line))
        return out

    def _flow_node(self, step: FlowStep, label: str) -> _Node:
        if step.kind == "return":
            return _Node("return", step.source, statement=step.statement)
        node = _Node(step.kind, step.source, target=step.target,
                     statement=step.statement)
        if step.target is None:
            node.expr = _expression(step.statement)
            self.computed.append((label, node, step.scope or label))
        return node

    def _fork(self, flow: FlowStep, parsed: FileParse, rel: str,
              says: set[int], label: str, code: str | None,
              line: int) -> _Node:
        if flow.menu is not None:
            record = parsed.menus[flow.menu]
            cond = record.condition
            if cond is not None or flow.pick is not None:
                heads = list((cond or flow.pick).heads)
                arms = []
                for k, body in enumerate(flow.bodies):
                    head = heads[k] if k < len(heads) else ""
                    test = hubs.head_test(head)
                    arms.append(_Arm(None if test in (None, "True")
                                     and not head.strip().startswith(
                                         ("if", "elif")) else test,
                                     self._nodes(body, parsed, rel, says,
                                                 label),
                                     flow.source))
                return _Node("chain", flow.source, arms=arms,
                             statement=flow.statement)
            arms = []
            for k, body in enumerate(flow.bodies):
                test = record.choice_tests[k] \
                    if k < len(record.choice_tests) else None
                arms.append(_Arm(test, self._nodes(body, parsed, rel, says,
                                                   label),
                                 flow.source))
            return _Node("menu", flow.source, arms=arms,
                         decision=record.decision_id,
                         statement=flow.statement)
        if flow.pick is not None:
            heads = list(flow.pick.heads)
            arms = [_Arm(hubs.head_test(heads[k]) if k < len(heads)
                         and heads[k].strip() else None,
                         self._nodes(body, parsed, rel, says, label),
                         flow.source) for k, body in enumerate(flow.bodies)]
            return _Node("chain", flow.source, arms=arms,
                         statement=flow.statement)
        if flow.heads and code is not None:
            got = self._chain_code(code, line, flow, rel, says, label)
            if got is not None:
                return got
            self.model.note("an if chain whose code is not read",
                            flow.source)
        elif flow.heads:
            self.model.note("an if chain whose code is not read",
                            flow.source)
        else:
            self.model.note("a while loop or menu the walk does not read",
                            flow.source)
        return _Node("loop", flow.source, statement=flow.statement,
                     arms=[_Arm(None, [self._flow_node(s, label)
                                       for s in _flat(flow.alternatives)
                                       if s.kind in ("jump", "call",
                                                     "return")],
                                flow.source)])

    def _chain_code(self, code: str, first: int, flow: FlowStep, rel: str,
                    says: set[int], label: str) -> _Node | None:
        """An `if` chain the walk does not convert, from its code
        (parser._chain_code: one line per line, its jumps CHAIN_SKIP), its
        flow steps by line and the file's say lines."""
        tree = _parse_code(code)
        if tree is None or not tree.body \
                or not isinstance(tree.body[0], ast.If):
            return None
        lines = code.split("\n")
        steps = {int(s.source.rsplit(":", 1)[1]): s
                 for s in _flat(flow.alternatives)}

        def at(n: int) -> int:
            return first + n - 1

        def src(n: int) -> str:
            return f"{rel}:{at(n)}"

        def skip_call(node: ast.AST) -> bool:
            return isinstance(node, ast.Call) \
                and isinstance(node.func, ast.Name) \
                and node.func.id == CHAIN_SKIP

        def block(body: list[ast.stmt]) -> list[_Node]:
            out: list[_Node] = []
            for st in body:
                n = st.lineno
                if isinstance(st, ast.If) and isinstance(st.test,
                                                         ast.Constant):
                    out += block(st.body)
                elif isinstance(st, ast.If):
                    out.append(chain(st))
                elif isinstance(st, ast.While) and skip_call(st.test):
                    step = steps.get(at(n))
                    statement = lines[n - 1].strip() if n - 1 < len(lines) \
                        else ""
                    if step is not None and step.kind == "label":
                        out.append(_Node("loop", src(n)))
                        continue
                    arms = [_Arm(None, block(c.body), src(c.lineno))
                            for c in st.body if isinstance(c, ast.If)]
                    kind = "menu" if arms else "loop"
                    out.append(_Node(kind, src(n), arms=arms,
                                     statement=statement,
                                     decision=src(n) if arms else None))
                elif isinstance(st, (ast.While, ast.For)):
                    out.append(_Node("loop", src(n)))
                elif isinstance(st, ast.Expr) and skip_call(st.value):
                    step = steps.get(at(n))
                    if step is None:
                        continue
                    if step.kind == "screen":
                        if step.target:
                            self.shown.add(step.target)
                        out.append(_Node("screen", step.source,
                                         target=step.target,
                                         statement=step.statement,
                                         waits=step.statement.startswith(
                                             "call screen")))
                    elif step.kind in ("jump", "call", "return"):
                        out.append(self._flow_node(step, label))
                elif isinstance(st, ast.Pass):
                    if at(n) in says:
                        out.append(_Node("say", src(n)))
                else:
                    for got in _set_nodes(ast.unparse(st), src(n), 0, rel):
                        got.source = src(n)
                        out.append(got)
            return out

        def else_line(node: ast.If) -> int:
            n = node.orelse[0].lineno - 1
            while n > node.lineno and lines[n - 1].strip() != "else:":
                n -= 1
            return n

        def chain(node: ast.If) -> _Node:
            arms: list[_Arm] = []
            cur: ast.If | None = node
            while cur is not None:
                head = lines[cur.lineno - 1]
                test = hubs.head_test(head) if head.strip().startswith(
                    ("if", "elif")) else None
                if test is None or values.parse_expr(test) is None:
                    test = ast.unparse(cur.test)
                arms.append(_Arm(test, block(cur.body), src(cur.lineno)))
                rest = cur.orelse
                if len(rest) == 1 and isinstance(rest[0], ast.If) \
                        and lines[rest[0].lineno - 1].strip().startswith(
                            "elif"):
                    cur = rest[0]
                    continue
                if rest:
                    arms.append(_Arm(None, block(rest),
                                     src(else_line(cur))))
                else:
                    arms.append(_Arm(None, [], src(cur.lineno)))
                cur = None
            return _Node("chain", src(node.lineno), arms=arms,
                         statement=lines[node.lineno - 1].strip())

        try:
            return chain(tree.body[0])
        except (IndexError, ValueError):
            return None

    # -- reading ----------------------------------------------------------

    def leaves(self, nodes: list[_Node]) -> bool:
        """Whether a block always leaves (ends in a jump or return, or a
        chain or menu every arm of which leaves)."""
        for node in reversed(nodes):
            if node.kind in ("jump", "return"):
                return True
            if node.kind in ("chain", "menu"):
                if node.arms and all(self.leaves(a.body) for a in node.arms) \
                        and not (node.kind == "chain"
                                 and node.arms[-1].test is not None):
                    return True
            return False
        return False


def _flat(alternatives: list[list[FlowStep]]) -> list[FlowStep]:
    out: list[FlowStep] = []
    for steps in alternatives:
        for step in steps:
            out.append(step)
            if step.kind == "fork":
                out += _flat(step.alternatives)
    return out


def _walk_nodes(nodes: list[_Node]) -> Iterator[tuple[_Node, list[str]]]:
    """Every node at any depth, with the arms around it (``if TEST`` or
    ``pick DECISION:K``, outermost first)."""
    todo: list[tuple[list[_Node], list[str]]] = [(nodes, [])]
    while todo:
        block, around = todo.pop()
        for node in block:
            yield node, around
            if node.kind == "chain":
                for arm in node.arms:
                    todo.append((arm.body, around + [
                        f"if {arm.test}" if arm.test else "else"]))
            elif node.kind == "menu":
                for k, arm in enumerate(node.arms):
                    todo.append((arm.body, around + [
                        f"pick {node.decision}:{k}"]))
            elif node.kind == "loop":
                for arm in node.arms:
                    todo.append((arm.body, around + ["loop"]))


# --------------------------------------------------------------------------
# Eval strings
# --------------------------------------------------------------------------

class _Evals:
    """Condition strings run through `eval`: read in where the string is
    a literal, or a variable every assignment of which is one."""

    def __init__(self, model: Model,
                 known: dict[str, list[Any]]) -> None:
        self.model = model
        self.known = known
        self.seen: set[tuple[str, str]] = set()

    def strings_of(self, name: str) -> list[str] | None:
        sets = self.known.get(name, [])
        out: list[str] = []
        for a in sets:
            if a.op not in ("=", "default", "define"):
                return None
            try:
                value = ast.literal_eval(a.value.strip())
            except (ValueError, SyntaxError, TypeError, MemoryError,
                    RecursionError):
                return None
            if value is None and a.op == "default":
                continue
            if not isinstance(value, str):
                return None
            out.append(value)
        return sorted(set(out)) or None

    def read(self, call: ast.Call, source: str) -> list[str] | str:
        """The conditions an `eval` call runs, or why they are not read."""
        if len(call.args) != 1 or call.keywords:
            return "eval with more than one argument"
        arg = call.args[0]
        texts: list[str] | None
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            texts = [arg.value]
        elif isinstance(arg, (ast.Name, ast.Attribute)):
            name = values.dotted(arg)
            root = name.split(".", 1)[0] if name else None
            if name is None or root == "self":
                return "a string an object holds (a framework's: an " \
                       "adapter reads it)"
            texts = self.strings_of(name)
            if texts is None:
                return f"{name} is not set only to strings"
        else:
            return "a string built as the game runs"
        bad = [t for t in texts if values.parse_expr(t) is None]
        if bad:
            return f"a string that is no condition ({_cut(bad[0])})"
        return texts

    def record(self, call: ast.Call, source: str) -> list[str] | str:
        got = self.read(call, source)
        key = (source, ast.unparse(call))
        if key not in self.seen:
            self.seen.add(key)
            self.model.evals.append(EvalString(
                source, key[1], got if isinstance(got, list) else [],
                got if isinstance(got, str) else None))
            if isinstance(got, str):
                self.model.note(f"eval: {_why_kind(got)}", source)
        return got

    def inline(self, text: str, source: str) -> str:
        """``text`` with each `eval` of one known string read in."""
        if "eval" not in text:
            return text
        node = values.parse_expr(text)
        if node is None:
            return text
        changed = False

        class Swap(ast.NodeTransformer):
            def visit_Call(self, call: ast.Call) -> ast.AST:
                self.generic_visit(call)
                func = values.dotted(call.func)
                if func not in _EVAL_FUNCS:
                    return call
                got = outer.record(call, source)
                if isinstance(got, list) and len(got) == 1:
                    nonlocal changed
                    changed = True
                    return values.parse_expr(got[0]) or call
                return call

        outer = self
        new = Swap().visit(node)
        return ast.unparse(new) if changed else text

    def scan(self, code: str, source: str) -> None:
        """Record every `eval` call of a piece of code."""
        if "eval" not in code:
            return
        tree = _parse_code(code)
        if tree is None:
            return
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) \
                    and values.dotted(node.func) in _EVAL_FUNCS:
                self.record(node, source)


# --------------------------------------------------------------------------
# Values a variable can take (computed names)
# --------------------------------------------------------------------------

class _Domains:
    """The values each variable can take, read from its assignments: its
    literals, the members of a list `renpy.random.choice` draws from,
    the range of a `randint`, a counter's steps between its literals and
    the numbers its tests compare it with, another variable's values."""

    def __init__(self, known: dict[str, list[Any]],
                 compared: dict[str, set[Any]]) -> None:
        self.known = known
        self.compared = compared
        self.memo: dict[str, tuple[list[Any] | None, str | None]] = {}

    def of(self, var: str, depth: int = 0) -> tuple[list[Any] | None,
                                                    str | None]:
        if var in self.memo:
            return self.memo[var]
        if depth > 4:
            return None, f"{var} is set from a chain of variables too long"
        self.memo[var] = (None, f"{var} is set from itself")
        got = self._of(var, depth)
        self.memo[var] = got
        return got

    def _of(self, var: str, depth: int) -> tuple[list[Any] | None,
                                                str | None]:
        sets = self.known.get(var)
        if not sets:
            return None, f"{var} is never set by the script"
        found: list[Any] = []
        steps: set[int] = set()
        why: str | None = None
        for a in sets:
            if a.op in ("+=", "-="):
                try:
                    n = ast.literal_eval(a.value.strip())
                except (ValueError, SyntaxError, TypeError, MemoryError,
                        RecursionError):
                    n = None
                if isinstance(n, int) and not isinstance(n, bool):
                    steps.add(n if a.op == "+=" else -n)
                    continue
                why = why or f"{var} {a.unread() or 'is changed by code'}"
                continue
            if a.op not in ("=", "default", "define"):
                why = why or f"{var} {a.unread() or 'is set by code'}"
                continue
            literal = a.literal()
            if literal is not COND_UNKNOWN:
                found.append(literal)
                continue
            node = values.parse_expr(a.value)
            got, sub_why = self.expr(node, depth + 1) if node is not None \
                else (None, None)
            if got is None:
                if node is not None and isinstance(node, (ast.List,
                                                          ast.Tuple)):
                    continue    # a list: not a name's value
                if sub_why and sub_why.startswith(("is ", "starts ")):
                    sub_why = f"{var} {sub_why}"
                why = why or sub_why or f"{var} {a.unread()}"
                continue
            found += got
        if steps:
            ints = [v for v in found if isinstance(v, int)
                    and not isinstance(v, bool)]
            bounds = ints + [v for v in self.compared.get(var, ())
                             if isinstance(v, int)
                             and not isinstance(v, bool)]
            if bounds:
                widest = max(abs(s) for s in steps)
                lo, hi = min(bounds) - widest, max(bounds) + widest
                reach = set(ints)
                todo = list(ints)
                while todo and len(reach) < DOMAIN_MAX:
                    v = todo.pop()
                    for s in steps:
                        w = v + s
                        if lo <= w <= hi and w not in reach:
                            reach.add(w)
                            todo.append(w)
                found += sorted(reach - set(ints))
            elif why is None:
                why = f"{var} is a counter with no number to bound it"
        if why is not None:
            return None, why
        out: list[Any] = []
        for v in found:
            if v not in out:
                out.append(v)
        return out[:DOMAIN_MAX], None

    def expr(self, node: ast.AST | None, depth: int = 0
             ) -> tuple[list[Any] | None, str | None]:
        """The values an expression can give, every combination of its
        names' values tried (a draw from a list gives each member)."""
        if node is None:
            return None, "an expression the converter cannot read"
        if isinstance(node, ast.Call):
            func = values.dotted(node.func) or ""
            if func.endswith("random.choice") and len(node.args) == 1:
                got, why = self.expr(node.args[0], depth)
                if got is None:
                    return None, why
                out = [m for v in got if isinstance(v, (list, tuple))
                       for m in v]
                return (out, None) if out else (None, "a draw from no list")
            if func.endswith("random.randint") and len(node.args) == 2:
                lo, hi = (values.evaluate(a, lambda _n: Unknown("?"))
                          for a in node.args)
                if isinstance(lo, int) and isinstance(hi, int) \
                        and 0 <= hi - lo < DOMAIN_MAX:
                    return list(range(lo, hi + 1)), None
                return None, "a random number in a range not read"
        names = sorted(values.names_read(node))
        if isinstance(node, (ast.List, ast.Tuple)):
            literal = _literal(node)
            if literal is not None:
                return [literal], None
        domains: dict[str, list[Any]] = {}
        for name in names:
            if name in _RUNTIME:
                continue
            got, why = self.of(name, depth)
            if got is None:
                return None, why
            if name in self.known and any(
                    a.op in ("default", "define") and isinstance(
                        values.parse_expr(a.value), (ast.List, ast.Tuple))
                    for a in self.known[name]):
                lists = [_literal(values.parse_expr(a.value))
                         for a in self.known[name]
                         if isinstance(values.parse_expr(a.value),
                                       (ast.List, ast.Tuple))]
                got = [v for v in lists if v is not None] + got
            domains[name] = got
        keys = list(domains)
        total = 1
        for k in keys:
            total *= max(1, len(domains[k]))
            if total > COMBINATIONS_MAX:
                return None, "too many combinations of values to try"
        out: list[Any] = []
        unknown: str | None = None
        for combo in itertools.product(*(domains[k] for k in keys)):
            state = dict(zip(keys, combo))

            def get(name: str, state: dict[str, Any] = state) -> Any:
                return state[name] if name in state \
                    else Unknown(f"{name} is not known")

            value = values.evaluate(node, get)
            if isinstance(value, Unknown):
                unknown = unknown or value.reason
                continue
            if value not in out:
                out.append(value)
        return (out, None) if out else (None, unknown
                                        or "no value worked out")


def _literal(node: ast.AST | None) -> Any:
    if node is None:
        return None
    try:
        value = ast.literal_eval(node)
    except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
        return None
    return tuple(value) if isinstance(value, list) else value


# --------------------------------------------------------------------------
# Building the model
# --------------------------------------------------------------------------

@dataclass
class _Out:
    """One outcome of a path through a label: ``kind`` content, leave
    (``target``), computed (``node``), call (a computed call, ``node``),
    return, screen (``node``) or fall (``target``, the next label)."""

    kind: str
    label: str
    steps: list[Step]
    known: dict[str, Any]
    frames: list[tuple[list[_Node], int]]
    node: _Node | None = None
    target: str | None = None


@dataclass
class _WayCtx:
    by: str
    at: str
    source: str
    root: str
    call: bool = False
    after: list[Step] = field(default_factory=list)
    unread: str | None = None


class _Builder:
    def __init__(self, parses: list[tuple[str, FileParse]]) -> None:
        self.parses = parses
        self.model = Model()
        self.known: dict[str, list[Any]] = {}
        for _rel, parsed in parses[:1]:
            for var, sets in parsed.known_variables.items():
                self.known[var] = list(sets)
        for _rel, parsed in parses:
            for a in parsed.attribute_sets:
                self.known.setdefault(a.var, []).append(a)
        self.outlines = _Outlines(parses, self.model)
        self.evals = _Evals(self.model, self.known)
        # With the lists the scripts write out and the game's quiet
        # functions (docs/plan.md Phase 68 item 14b).
        self.blocks = hubs.screen_blocks(parses)
        # The labels only a gallery replays (parser.gallery_labels,
        # docs/plan.md Phase 68 item 12).
        self.gallery: frozenset[str] = getattr(self.blocks, "gallery",
                                               frozenset())
        self.screen_steps: dict[str, list[FlowStep]] = {}
        self.screen_uses: dict[str, list[str]] = {}
        for rel, parsed in parses:
            for name, (steps, uses) in parsed.screens.items():
                self.screen_steps.setdefault(name, steps)
                self.screen_uses.setdefault(name, uses)
        self.buttons_memo: dict[str, tuple[list[hubs.Button] | None,
                                           str | None]] = {}
        # Facts: each test's text and where, the numbers each variable is
        # compared with, the variables read in text.
        self.compared: dict[str, set[Any]] = {}
        self.tests: list[tuple[str, str, str, bool]] = []
        self.text_reads: set[str] = set()
        self.resolved: dict[str, Computed] = {}
        self.hub_labels: set[str] = set()
        self.records: list[tuple[str, str, tuple[str, str], Way]] = []
        self.scene_parts: dict[tuple[str, str], dict[str, Any]] = {}

    # -- facts ------------------------------------------------------------

    def gather(self) -> None:
        for _rel, parsed in self.parses:
            for event in parsed.events:
                if event.kind == "dialogue":
                    for node in values.text_fields(event.text):
                        self.text_reads |= values.names_read(node)
                elif event.kind == "assign":
                    self.evals.scan(event.text, event.source)
            for d in parsed.py_defs:
                self.evals.scan(d.text, d.source)
        for label, nodes in self.outlines.labels.items():
            for node, _around in _walk_nodes(nodes):
                if node.kind == "chain":
                    picture = all(not a.body for a in node.arms)
                    for arm in node.arms:
                        if arm.test:
                            arm.test = self.evals.inline(arm.test,
                                                         arm.source)
                            self._test(arm.test, label, arm.source, picture)
                elif node.kind == "menu":
                    for arm in node.arms:
                        if arm.test:
                            arm.test = self.evals.inline(arm.test,
                                                         node.source)
                            self._test(arm.test, label, node.source, False)
                elif node.kind == "set" and node.value:
                    self.evals.scan(node.value, node.source)
        for name in sorted(self.outlines.shown):
            buttons, _why = self.buttons(name)
            for b in buttons or []:
                for test in b.tests + ([b.sensitive] if b.sensitive
                                       else []):
                    self._test(test, f"screen {name}", b.source, False)

    def _test(self, text: str, where: str, source: str,
              picture: bool) -> None:
        self.tests.append((text, where, source, picture))
        node = values.parse_expr(text)
        if node is None:
            return
        for cmp in ast.walk(node):
            if not isinstance(cmp, ast.Compare):
                continue
            parts = [cmp.left] + list(cmp.comparators)
            for a, b in zip(parts, parts[1:]):
                for x, y in ((a, b), (b, a)):
                    name = values.dotted(x) if isinstance(
                        x, (ast.Name, ast.Attribute)) else None
                    lit = _literal(y) if isinstance(y, (ast.Constant,
                                                        ast.UnaryOp)) \
                        else None
                    if name is not None and lit is not None:
                        self.compared.setdefault(name, set()).add(lit)

    # -- screens ----------------------------------------------------------

    def buttons(self, screen: str) -> tuple[list[hubs.Button] | None,
                                            str | None]:
        """A screen's buttons with their tests and actions, or None and
        why they are not read (its literal targets are then used)."""
        if screen not in self.buttons_memo:
            try:
                got: tuple[list[hubs.Button] | None, str | None] = (
                    hubs.read_screen(screen, self.blocks), None)
            except hubs.HubFail as fail:
                got = (None, _fail_kind(str(fail)))
            self.buttons_memo[screen] = got
        return self.buttons_memo[screen]

    def literal_targets(self, screen: str, seen: set[str] | None = None
                        ) -> list[FlowStep]:
        seen = set() if seen is None else seen
        if screen in seen:
            return []
        seen.add(screen)
        out = [s for s in self.screen_steps.get(screen, []) if s.target
               and s.target.split(".")[0] not in self.gallery]
        for used in self.screen_uses.get(screen, []):
            out += self.literal_targets(used, seen)
        return out

    # -- computed names ---------------------------------------------------

    def resolve(self) -> None:
        domains = _Domains(self.known, self.compared)
        defined = set(self.outlines.labels)
        for label, node, scope in self.outlines.computed:
            got = Computed(node.source, node.statement, node.expr,
                           call=node.kind == "call", label=label)
            names: list[str] = []
            if node.expr is not None:
                expr = values.parse_expr(node.expr)
                made, why = domains.expr(expr)
                if made is not None:
                    for value in made:
                        if not isinstance(value, str):
                            continue
                        name = f"{scope}{value}" if value.startswith(".") \
                            and scope else value
                        if name in defined and name not in names:
                            names.append(name)
                    if names:
                        got.by = "values"
                    else:
                        why = "none of the names it makes is a label"
                got.why = why if not names else None
            else:
                got.why = "an expression the converter cannot read"
            if not names:
                pattern = computed_pattern(node.statement)
                if pattern is not None:
                    names = sorted(n for n in defined
                                   if pattern.fullmatch(n))
                    if names:
                        got.by = "pattern"
                if not names:
                    self.model.note(f"computed name not resolved: "
                                    f"{_why_kind(got.why)}", node.source)
            got.resolved = names
            self.resolved[node.source] = got
            self.model.computed.append(got)

    # -- the graph and its loops -------------------------------------------

    def cyclic(self) -> set[str]:
        succ: dict[str, set[str]] = {}
        for label, nodes in self.outlines.labels.items():
            out: set[str] = set()
            for node, _around in _walk_nodes(nodes):
                if node.kind in ("jump", "call"):
                    if node.target:
                        out.add(node.target)
                    elif node.source in self.resolved:
                        out.update(self.resolved[node.source].resolved)
                elif node.kind == "screen" and node.target:
                    out.update(s.target for s in
                               self.literal_targets(node.target))
                    buttons, _why = self.buttons(node.target)
                    out.update(a.target for b in buttons or []
                               for a in b.actions
                               if a.kind in ("jump", "call"))
            if not self.outlines.leaves(nodes) \
                    and self.outlines.falls.get(label):
                out.add(self.outlines.falls[label])
            # A call comes back: the called label leads back to the caller.
            succ[label] = out
        for label, nodes in self.outlines.labels.items():
            for node, _around in _walk_nodes(nodes):
                if node.kind == "call" and node.target in succ:
                    succ[node.target].add(label)
        return _in_cycles(succ)

    # -- paths ------------------------------------------------------------

    def paths(self, frames: list[tuple[list[_Node], int]], label: str,
              steps: list[Step], known: dict[str, Any], hub_ok: bool,
              budget: list[int]) -> Iterator[_Out]:
        """Each way through ``label`` from ``frames`` up to the first
        thing it shows or where it leaves, tests folded on what the way
        has set (a test that holds is dropped, one that fails ends the
        way)."""
        frames = list(frames)
        steps = list(steps)
        known = dict(known)
        while frames:
            nodes, i = frames[-1]
            if i >= len(nodes):
                frames.pop()
                continue
            node = nodes[i]
            frames[-1] = (nodes, i + 1)
            kind = node.kind
            if kind in _CONTENT:
                if hub_ok and len(frames) == 1:
                    k = _prompt_then_screen(nodes, i, self)
                    if k is not None:
                        frames[-1] = (nodes, k)
                        continue
                yield _Out("content", label, steps, known,
                           frames[:-1] + [(nodes, i)], node)
                return
            if kind == "set":
                step = Step("set", f"{node.var} {node.op} {node.value}",
                            node.source, node.var, node.op, node.value)
                steps.append(step)
                _apply(known, step)
                continue
            if kind == "chain" and not self._splits(node, frames):
                # A variant inside the scene (a line on what the reader
                # did): the scene starts here.
                yield _Out("content", label, steps, known,
                           frames[:-1] + [(nodes, i)], node)
                return
            if kind == "chain":
                budget[0] -= 1
                earlier: list[str] = []
                for arm in node.arms:
                    if budget[0] <= 0:
                        self.model.note("too many ways through the labels",
                                        node.source)
                        return
                    tests = [f"not ({t})" for t in earlier]
                    if arm.test:
                        tests.append(arm.test)
                        earlier.append(arm.test)
                    got = _fold(tests, known, arm.source)
                    if got is None:
                        continue
                    yield from self.paths(
                        frames + [(arm.body, 0)], label, steps + got,
                        known, hub_ok, budget)
                return
            if kind == "screen":
                if node.waits and hub_ok:
                    yield _Out("screen", label, steps, known, frames, node)
                    return
                if node.waits:
                    yield _Out("content", label, steps, known,
                               frames[:-1] + [(nodes, i)], node)
                    return
                continue
            if kind == "jump":
                if node.target:
                    yield _Out("leave", label, steps, known, frames, node,
                               node.target)
                else:
                    yield _Out("computed", label, steps, known, frames,
                               node)
                return
            if kind == "call":
                if node.target is None:
                    yield _Out("call", label, steps, known, frames, node)
                    return
                yield _Out("content", label, steps, known,
                           frames[:-1] + [(nodes, i)], node)
                return
            if kind == "return":
                yield _Out("return", label, steps, known, frames, node)
                return
        nxt = self.outlines.falls.get(label)
        yield _Out("fall", label, steps, known, [], None, nxt)

    def _splits(self, node: _Node, frames: list[tuple[list[_Node], int]]
                ) -> bool:
        """Whether a chain met before a scene's first line splits the
        scene (its arms are scenes, or lead to them): an arm leaves,
        calls, shows a screen or sets a value, or no line follows the
        chain, so the arms hold the scene's lines. A chain whose arms
        only show lines that the scene's own lines then follow is a
        variant inside the scene."""
        for arm in node.arms:
            for inner, _around in _walk_nodes(arm.body):
                if inner.kind in ("jump", "call", "return", "set",
                                  "screen"):
                    return True
        for nodes, i in reversed(frames):
            for inner in nodes[i:]:
                if inner.kind in ("say", "menu"):
                    return False
                if inner.kind in ("jump", "return"):
                    return True
            if self.outlines.leaves(nodes[i:]):
                return True
        return True

    # -- roots: hubs and dispatchers ----------------------------------------

    def find_roots(self, cyclic: set[str]) -> tuple[list[str], list[str]]:
        hub_roots: list[str] = []
        for label in self.outlines.labels:
            if label not in cyclic or label.split(".")[0] in self.gallery:
                continue
            budget = [PATHS_MAX]
            for out in self.paths([(self.outlines.labels[label], 0)],
                                  label, [], {}, True, budget):
                if out.kind == "screen" and out.node is not None \
                        and out.node.target \
                        and self._has_buttons(out.node.target):
                    hub_roots.append(label)
                    break
            else:
                self._unread_screen(label)
        self.hub_labels = set(hub_roots)
        dispatchers: list[str] = []
        for label in self.outlines.labels:
            if label not in cyclic or label in self.hub_labels \
                    or label.split(".")[0] in self.gallery:
                continue
            outs = list(self.paths([(self.outlines.labels[label], 0)],
                                   label, [], {}, False, [PATHS_MAX]))
            sends = [o for o in outs if o.kind in ("computed", "call")
                     or o.kind == "leave" and o.target != label
                     and o.target not in self.hub_labels]
            computed = any(o.kind in ("computed", "call") for o in outs)
            if sends and (len(outs) >= 2 or computed):
                dispatchers.append(label)
        return hub_roots, dispatchers

    def _unread_screen(self, label: str) -> None:
        """Note a screen the story waits on in a loop whose buttons lead
        nowhere the model reads (a minigame's, a computed `Return`)."""
        for out in self.paths([(self.outlines.labels[label], 0)], label,
                              [], {}, False, [PATHS_MAX]):
            node = out.node
            if out.kind == "content" and node is not None \
                    and node.kind == "screen" and node.target:
                _buttons, why = self.buttons(node.target)
                self.model.note("a screen on a loop whose buttons are not "
                                f"read: {why or 'no jump, call or return'}",
                                node.source)

    def _has_buttons(self, screen: str) -> bool:
        buttons, _why = self.buttons(screen)
        if buttons is not None:
            return any(a.kind in ("jump", "call", "return")
                       for b in buttons for a in b.actions)
        return bool(self.literal_targets(screen))

    def run_root(self, label: str, by: str) -> None:
        nodes = self.outlines.labels[label]
        source = self.outlines.sources.get(label, "")
        budget = [PATHS_MAX]
        ctx = _WayCtx(by, label, source, label)
        for out in self.paths([(nodes, 0)], label, [], {}, by == "hub",
                              budget):
            if out.kind == "screen" and out.node is not None:
                self.hub_screen(label, out, budget)
            else:
                self.outcome(out, ctx, 0, (label,), budget)

    def hub_screen(self, label: str, out: _Out, budget: list[int]) -> None:
        screen = out.node.target or ""
        buttons, why = self.buttons(screen)
        hub = Hub(label, out.node.source, screen, unread=why)
        if not any(h.label == label and h.screen == screen
                   for h in self.model.hubs):
            self.model.hubs.append(hub)
        if buttons is None:
            self.model.note(f"hub screen buttons not read: {why}",
                            out.node.source)
            targets = self.literal_targets(screen)
            hub.buttons = len(targets)
            for step in targets:
                ctx = _WayCtx("hub", screen, step.source, label,
                              call=step.kind == "call", unread=why)
                self.enter(step.target, out.steps, out.known, ctx, 0,
                           (label,), budget)
            return
        hub.buttons = len(buttons)
        for b in buttons:
            if budget[0] <= 0:
                return
            tests = list(b.tests) + ([b.sensitive] if b.sensitive else [])
            tests = [self.evals.inline(t, b.source) for t in tests]
            got = _fold(tests, out.known, b.source)
            if got is None:
                continue
            steps = out.steps + got
            known = dict(out.known)
            flow = None
            for act in b.actions:
                if act.kind == "set":
                    step = Step("set", f"{act.target} = {act.value}",
                                b.source, act.target, "=", act.value)
                    steps.append(step)
                    _apply(known, step)
                else:
                    flow = act
            ctx = _WayCtx("hub", screen, b.source, label,
                          call=flow is not None and flow.kind == "call")
            if flow is None:
                self.link(label, b.source, ctx, steps, (label,))
                continue
            if flow.kind in ("jump", "call"):
                target = flow.target
                if target in self.hub_labels or target == label:
                    self.link(label, b.source, ctx, steps, (label,))
                    continue
                self.enter(target, steps, known, ctx, 0, (label,), budget)
                continue
            # A Return: the label goes on after the screen with _return.
            step = Step("set", f"_return = {flow.value!r}", b.source,
                        "_return", "=", repr(flow.value))
            known["_return"] = flow.value
            for nxt in self.paths(out.frames, label, steps + [step], known,
                                  False, budget):
                self.outcome(nxt, ctx, 0, (label,), budget)

    def link(self, label: str, source: str, ctx: _WayCtx,
             steps: list[Step], via: tuple[str, ...]) -> None:
        """A way that goes back to a hub: an action when it sets
        something (a clock moved), else nothing."""
        if any(s.kind == "set" and s.var and _story_name(s.var)
               for s in steps):
            self.scene_at(label, source, ctx, steps, [], via, action=True)

    def outcome(self, out: _Out, ctx: _WayCtx, depth: int,
                via: tuple[str, ...], budget: list[int]) -> None:
        kind = out.kind
        if kind == "content":
            self.scene_at(out.label, out.node.source, ctx, out.steps,
                          out.frames, via)
            return
        if kind in ("leave", "fall"):
            target = out.target
            source = out.node.source if out.node is not None \
                else self.outlines.sources.get(out.label, "")
            if target is None:
                self.link(out.label, source, ctx, out.steps, via)
                return
            if target in self.hub_labels or target == ctx.root:
                self.link(out.label, source, ctx, out.steps, via)
                return
            self.enter(target, out.steps, out.known, ctx, depth + 1,
                       via, budget)
            return
        if kind in ("computed", "call"):
            got = self.resolved.get(out.node.source)
            names = got.resolved if got is not None else []
            if kind == "call":
                after = self._after(out.frames)
                ctx = _WayCtx(ctx.by, ctx.at, ctx.source, ctx.root, True,
                              after, ctx.unread)
            for name in names:
                step = Step("name", out.node.expr or out.node.statement,
                            out.node.source, value=name)
                if name in self.hub_labels or name == ctx.root:
                    self.link(out.label, out.node.source, ctx,
                              out.steps + [step], via)
                    continue
                self.enter(name, out.steps + [step], out.known, ctx,
                           depth + 1, via, budget)
            return
        if kind == "return":
            self.link(out.label, out.node.source, ctx, out.steps, via)

    def _after(self, frames: list[tuple[list[_Node], int]]) -> list[Step]:
        out: list[Step] = []
        for nodes, i in reversed(frames):
            for node in nodes[i:]:
                if node.kind == "set":
                    out.append(Step("set", f"{node.var} {node.op} "
                                    f"{node.value}", node.source, node.var,
                                    node.op, node.value))
                elif node.kind in ("jump", "return", "chain", "menu",
                                   "say"):
                    return out
        return out

    def enter(self, label: str | None, steps: list[Step],
              known: dict[str, Any], ctx: _WayCtx, depth: int,
              via: tuple[str, ...], budget: list[int]) -> None:
        if label is None:
            return
        if label not in self.outlines.labels:
            self.model.note("a jump to a label inside a block"
                            if label in self.outlines.inner else
                            "a jump to a label the script does not define",
                            ctx.source)
            return
        if label in via or depth > DEPTH_MAX or budget[0] <= 0:
            return
        for out in self.paths([(self.outlines.labels[label], 0)], label,
                              steps, known, False, budget):
            budget[0] -= 1
            self.outcome(out, ctx, depth, via + (label,), budget)

    def scene_at(self, label: str, source: str, ctx: _WayCtx,
                 steps: list[Step], frames: list[tuple[list[_Node], int]],
                 via: tuple[str, ...], action: bool = False) -> None:
        key = (label, source)
        if key not in self.scene_parts:
            self.scene_parts[key] = self._content(frames, label) \
                if not action else {"effects": [], "lines": 0, "menus": 0,
                                    "ends": ["hub"]}
        way = Way(ctx.by, ctx.at, ctx.source, list(steps),
                  tuple(v for v in via if v != label), ctx.call,
                  list(ctx.after), ctx.unread)
        self.records.append((ctx.root, label, key, way))

    def _content(self, frames: list[tuple[list[_Node], int]],
                 label: str) -> dict[str, Any]:
        """A scene's own part: its effects, lines, menus and ends, from
        the statement it starts at to where it leaves."""
        effects: list[Effect] = []
        lines = menus = 0
        ends: list[str] = []

        def visit(nodes: list[_Node], around: list[str]) -> None:
            nonlocal lines, menus
            for node in nodes:
                if node.kind == "say":
                    lines += node.lines
                elif node.kind == "set":
                    effects.append(Effect(node.var, node.op or "=",
                                          node.value or "", node.source,
                                          around[-1] if around else None))
                elif node.kind == "menu":
                    menus += 1
                    for k, arm in enumerate(node.arms):
                        visit(arm.body, around + [
                            f"pick {node.decision}:{k}"])
                elif node.kind == "chain":
                    for arm in node.arms:
                        visit(arm.body, around + [
                            f"if {arm.test}" if arm.test else "if else"])
                elif node.kind == "loop":
                    for arm in node.arms:
                        visit(arm.body, around + ["loop"])
                elif node.kind in ("jump", "call"):
                    end = (f"label {node.target}" if node.target
                           else "computed")
                    if node.target in self.hub_labels:
                        end = "hub"
                    if node.kind == "jump" and end not in ends:
                        ends.append(end)
                elif node.kind == "return":
                    if "return" not in ends:
                        ends.append("return")
                if node.kind in ("jump", "return"):
                    return

        left = False
        for nodes, i in reversed(frames):
            rest = nodes[i:]
            visit(rest, [])
            if self.outlines.leaves(rest):
                left = True
                break
        if not left:
            nxt = self.outlines.falls.get(label)
            end = f"label {nxt}" if nxt else "end of script"
            if nxt in self.hub_labels:
                end = "hub"
            ends.append(end)
        return {"effects": effects, "lines": lines, "menus": menus,
                "ends": ends}

    # -- assembling ---------------------------------------------------------

    def assemble(self, hub_roots: list[str], dispatchers: list[str]) -> None:
        entered = {label for root, label, _key, way in self.records
                   if label != root}
        entered |= {v for root, _l, _k, way in self.records
                    for v in way.via if v != root}
        kept = [r for r in self.records if r[0] in self.hub_labels
                or r[0] not in entered]
        by_label: dict[str, set[str]] = {}
        for _root, label, key, _way in kept:
            by_label.setdefault(label, set()).add(key[1])
        # Each scene's ways so far, by their text: a scene many ways
        # enter is not searched once per way.
        known: dict[str, set[str]] = {}
        for root, label, key, way in kept:
            sid = label if len(by_label[label]) == 1 \
                else f"{label}:{key[1].rsplit(':', 1)[-1]}"
            scene = self.model.scenes.get(sid)
            if scene is None:
                part = self.scene_parts[key]
                scene = Scene(sid, label, key[1], [], part["effects"],
                              part["lines"], part["menus"], part["ends"])
                self.model.scenes[sid] = scene
            have = known.get(sid)
            if have is None:
                have = known[sid] = {repr(w) for w in scene.ways}
            text = repr(way)
            if text not in have:
                have.add(text)
                scene.ways.append(way)
        roots = {r for r, _l, _k, _w in kept}
        for label in dispatchers:
            if label not in roots and label in entered:
                pass
        self._dispatchers(dispatchers, entered)

    def _dispatchers(self, labels: list[str], entered: set[str]) -> None:
        for label in labels:
            outs = list(self.paths([(self.outlines.labels[label], 0)],
                                   label, [], {}, False, [PATHS_MAX]))
            tests: list[str] = []
            targets: list[str] = []
            computed = False
            for o in outs:
                for s in o.steps:
                    if s.kind == "test" and s.text not in tests:
                        tests.append(s.text)
                if o.kind == "leave" and o.target and o.target != label:
                    if o.target not in targets:
                        targets.append(o.target)
                elif o.kind in ("computed", "call"):
                    computed = True
                    got = self.resolved.get(o.node.source)
                    for n in got.resolved if got else []:
                        if n not in targets:
                            targets.append(n)
            self.model.dispatchers.append(Dispatcher(
                label, self.outlines.sources.get(label, ""), tests,
                targets, computed))

    # -- classes ------------------------------------------------------------

    def classify(self) -> None:
        reads: dict[str, dict[str, Any]] = {}

        def note(name: str, where: str | None, picture: bool,
                 gate: bool) -> None:
            if not _story_name(name):
                return
            r = reads.setdefault(name, {"where": set(), "picture": True,
                                        "gate": False, "kinds": set()})
            if where is not None:
                r["where"].add(where)
            r["picture"] = r["picture"] and picture
            r["gate"] = r["gate"] or gate

        for text, where, _source, picture in self.tests:
            for name in _names(text):
                note(name, where, picture, False)
            for name, kind in _compare_kinds(text).items():
                if name in reads:
                    reads[name]["kinds"].add(kind)
        for scene in self.model.scenes.values():
            for way in scene.ways:
                for s in way.steps:
                    if s.kind in ("test", "name"):
                        for name in _names(s.text):
                            note(name, None, False, True)
        for c in self.model.computed:
            if c.expression:
                for name in _names(c.expression):
                    note(name, c.label or c.source, False, True)
        for name in self.text_reads:
            sets = self.known.get(name, [])
            if any(_RANDOM_RE.search(a.value) for a in sets):
                note(name, "text", True, False)
                reads[name]["text"] = True
        shown = self._shown_closure()
        for name in sorted(reads):
            cls, why, scope = self._class_of(name, reads[name], shown)
            self.model.variables[name] = Variable(name, cls, why, scope)

    def _shown_closure(self) -> set[str]:
        out: set[str] = set()
        todo = list(self.outlines.shown)
        while todo:
            name = todo.pop()
            if name in out:
                continue
            out.add(name)
            todo += self.screen_uses.get(name, [])
        return out

    def _screen_of(self, source: str) -> str | None:
        rel, _, line = source.rpartition(":")
        try:
            n = int(line)
        except ValueError:
            return None
        for name, (_head, block, brel) in self.blocks.items():
            if brel == rel and block and block[0][0] - 1 <= n <= block[-1][0]:
                return name
        return None

    def _class_of(self, name: str, r: dict[str, Any], shown: set[str]
                  ) -> tuple[str, str, str | None]:
        root = name.split(".", 1)[0]
        if root == "persistent":
            return SETTING, "persistent data: a first playthrough's value", \
                None
        if root in ("preferences", "_preferences", "config", "gui",
                    "build"):
            return SETTING, "Ren'Py's settings or the reader's " \
                "preferences", None
        sets = self.known.get(name, [])
        story = [a for a in sets if a.op not in ("default", "define")]
        if not sets:
            return UNCLASSED, "never set by the script", None
        if all(a.op == "define" for a in sets):
            return SETTING, "a constant: only `define` sets it", None
        if not story:
            return SETTING, "never changed after its `default`: an " \
                "edition flag or a constant", None
        if all(a.scope in MIGRATION_LABELS for a in story):
            return SETTING, "changed only after a load (save migration)", \
                None
        if all((a.scope or "") in self.gallery for a in story if a.scope):
            if all(a.scope for a in story):
                return SETTING, "changed only in a gallery replay", None
        screen_sets = [a for a in story if a.op == "screen"]
        if screen_sets and len(screen_sets) == len(story):
            screens = {self._screen_of(a.source) for a in screen_sets}
            if screens and not (screens & shown):
                return SETTING, "set only by a screen the story does not " \
                    "show (an option)", None
        randoms = [a for a in story if _RANDOM_RE.search(a.value)]
        cosmetic = r["picture"] and not r["gate"]
        if randoms:
            draw = _RANDOM_RE.search(randoms[0].value).group(0)
            if cosmetic:
                read = "text" if r.get("text") else "pictures"
                return COSMETIC, f"set by {draw} and read only in {read}", \
                    None
            return RANDOM, f"set by {draw}", None
        if cosmetic:
            return COSMETIC, "tested only to pick pictures", None
        values_set = [a.literal() for a in sets
                      if a.op in ("=", "default", "define")]
        plain = [v for v in values_set if v is not COND_UNKNOWN]
        words = _name_words(name)
        clockish = words & CLOCK_WORDS
        not_flag = any(not isinstance(v, bool) and v is not None
                       for v in plain) or any(a.op in ("+=", "-=")
                                              for a in story)
        if clockish and not_flag:
            return CLOCK, f"named for the clock ({sorted(clockish)[0]})", \
                None
        for a in story:
            if a.op == "=":
                node = values.parse_expr(a.value)
                src = values.dotted(node) if isinstance(
                    node, (ast.Name, ast.Attribute)) else None
                if src is not None and _name_words(src) & CLOCK_WORDS:
                    return CLOCK, f"records the clock ({src}): a cooldown " \
                        "or a delay", None
        steps = [_step_of(a, name) for a in story]
        picked = [a for a in story if a.source in self.outlines.picked]
        unpicked = [a for a in story if a.source not in self.outlines.picked]
        if any(s is not None and s[0] in ("+=", "-=") for s, a in
               zip(steps, story) if a in picked):
            return DISPOSITION, f"moved by the reader's picks " \
                f"({_count(len(picked), 'menu choice')})", None
        on_screen = [a for a in story if a.op == "screen"
                     and self._screen_of(a.source) in shown]
        moved = self._screen_moves(name)
        if on_screen and moved == "moves":
            return DISPOSITION, "moved by the reader's screen buttons", None
        if picked and all(a.literal() is not COND_UNKNOWN for a in picked):
            scope = "local" if len(r["where"]) <= 1 else "global"
            choices = _count(len(picked), "menu choice")
            return SWITCH, f"set by the reader's pick ({choices})", scope
        if on_screen and moved == "sets":
            scope = "local" if len(r["where"]) <= 1 else "global"
            return SWITCH, "set by the reader's screen buttons", scope
        spent = [s for s, a in zip(steps, story)
                 if a in unpicked and s is not None and s[0] == "-="]
        big = [s for s, a in zip(steps, story)
               if a in unpicked and s is not None and s[0] == "+="
               and s[1] != 1]
        if spent or big:
            how = "spent with -=" if spent else \
                f"raised by {big[0][1]} at a time"
            return RESOURCE, how, None
        rises = [s for s in steps if s is not None and s[0] == "+="]
        ints = sorted({v for v in plain if isinstance(v, int)
                       and not isinstance(v, bool)})
        flags = [v for v in plain if isinstance(v, bool)]
        if rises or len(ints) >= 2:
            how = "counts up by 1" if rises else \
                f"set once per step ({', '.join(map(str, ints[:6]))})"
            kinds = sorted(r["kinds"]) or ["truth"]
            return PROGRESS, f"{how}, tested by {' and '.join(kinds)}", None
        if flags and all(isinstance(a.literal(), bool) for a in story):
            return PROGRESS, "a flag the story sets", None
        if any(a.op not in ("=", "+=", "-=") for a in story):
            unread = next((a.unread() for a in story
                           if a.op not in ("=", "+=", "-=")), None)
            return UNCLASSED, f"{unread or 'set by code'}", None
        if plain:
            return PROGRESS, "set to a value the story moves on to", None
        return UNCLASSED, "set from expressions the converter does not " \
            "read", None

    def _screen_moves(self, name: str) -> str | None:
        """How the reader's shown screens' buttons set ``name``:
        ``moves`` (from its own value: a counter), ``sets`` (literals) or
        None."""
        out = None
        for screen in self.outlines.shown:
            buttons, _why = self.buttons(screen)
            for b in buttons or []:
                for act in b.actions:
                    if act.kind == "set" and act.target == name:
                        if name in _names(act.value or ""):
                            return "moves"
                        out = "sets"
        return out

    # -- all ----------------------------------------------------------------

    def build(self) -> Model:
        self.gather()
        self.resolve()
        cyclic = self.cyclic()
        hub_roots, dispatchers = self.find_roots(cyclic)
        for label in hub_roots:
            self.run_root(label, "hub")
        for label in dispatchers:
            self.run_root(label, "dispatcher")
        self.assemble(hub_roots, dispatchers)
        self.classify()
        self._python_navigation()
        return self.model

    def _python_navigation(self) -> None:
        for _rel, parsed in self.parses:
            for event in parsed.events:
                if event.kind == "assign" and "\n" in event.text \
                        and re.search(r"\brenpy\.(?:jump|call)\s*\(",
                                      event.text) \
                        and "if" not in event.text.split("\n", 1)[0]:
                    self.model.note("a jump or call from a python block",
                                    event.source)
            for d in parsed.py_defs:
                if re.search(r"\brenpy\.(?:jump|call)\s*\(", d.text):
                    self.model.note("a jump or call from a Python function",
                                    d.source)
                if re.search(r"\brenpy\.(?:call_screen|show_screen)\s*\(",
                             d.text):
                    self.model.note("a screen shown from Python", d.source)


def build(parses: list[tuple[str, FileParse]]) -> Model:
    """The scene model of a project (its files' parses, before the hubs
    are laid out)."""
    return _Builder(parses).build()


def build_safely(parses: list[tuple[str, FileParse]]) -> Model:
    """build(), a model that fails recorded as a form not modelled: the
    model only describes the game, so it never stops a conversion."""
    try:
        return build(parses)
    except Exception as exc:  # noqa: BLE001 - a description, never a stop
        model = Model()
        model.note(f"the model could not be built ({type(exc).__name__})",
                   parses[0][0] if parses else "")
        return model


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def _prompt_then_screen(nodes: list[_Node], i: int, b: _Builder
                        ) -> int | None:
    """In a hub label: the index of the screen the story waits on after
    the lines at ``i`` (the hub's own prompt), when only lines, sets and
    pictures come between; else None."""
    for k in range(i, len(nodes)):
        node = nodes[k]
        if node.kind == "screen" and node.waits and node.target \
                and b._has_buttons(node.target):
            return k
        if node.kind not in ("say", "set", "screen"):
            return None
    return None


def _fold(tests: list[str], known: dict[str, Any], source: str
          ) -> list[Step] | None:
    """The test steps of ``tests`` that the way's known values do not
    settle; None when one fails."""
    out: list[Step] = []
    for test in tests:
        got = hubs.evaluate(test, known) if known else hubs.UNKNOWN
        if got is hubs.UNKNOWN:
            out.append(Step("test", test, source))
        elif not got:
            return None
    return out


def _apply(known: dict[str, Any], step: Step) -> None:
    """What a set step does to the values a way knows."""
    var = step.var
    if var is None:
        return
    if step.op == "=":
        got = hubs.evaluate(step.value or "", known)
        if got is hubs.UNKNOWN:
            known.pop(var, None)
        else:
            known[var] = got
    elif step.op in ("+=", "-=") and var in known:
        delta = hubs.evaluate(step.value or "", known)
        cur = known[var]
        if isinstance(delta, (int, float)) and isinstance(cur, (int, float)):
            known[var] = cur + delta if step.op == "+=" else cur - delta
        else:
            known.pop(var, None)
    else:
        known.pop(var, None)


def _names(text: str) -> set[str]:
    node = values.parse_expr(text)
    if node is None:
        return set()
    return {n for n in values.names_read(node) if _story_name(n)}


def _story_name(name: str) -> bool:
    root = name.split(".", 1)[0]
    return bool(name) and root not in _RUNTIME and not root.startswith("_") \
        and not name.startswith("renpy.")


def _compare_kinds(text: str) -> dict[str, str]:
    """How a test reads each name: ``equality`` (==, !=, in), ``order``
    (<, >) or ``truth``."""
    node = values.parse_expr(text)
    out: dict[str, str] = {}
    if node is None:
        return out
    for n in ast.walk(node):
        if isinstance(n, ast.Compare):
            parts = [n.left] + list(n.comparators)
            for op, a, b in zip(n.ops, parts, parts[1:]):
                kind = "order" if isinstance(op, (ast.Lt, ast.LtE, ast.Gt,
                                                  ast.GtE)) else "equality"
                for x in (a, b):
                    name = values.dotted(x) if isinstance(
                        x, (ast.Name, ast.Attribute)) else None
                    if name is not None:
                        out[name] = kind
    for name in values.names_read(node):
        out.setdefault(name, "truth")
    return out


def _step_of(a: Any, name: str) -> tuple[str, Any] | None:
    """An assignment as a step of the variable: (``+=`` or ``-=``, the
    literal amount), `x = x + 1` read as `+= 1`; None for anything
    else."""
    if a.op in ("+=", "-="):
        try:
            n = ast.literal_eval(a.value.strip())
        except (ValueError, SyntaxError, TypeError, MemoryError,
                RecursionError):
            n = None
        return a.op, n
    if a.op == "=":
        node = values.parse_expr(a.value)
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add,
                                                                ast.Sub)) \
                and values.dotted(node.left) == name:
            n = _literal(node.right)
            return ("+=" if isinstance(node.op, ast.Add) else "-="), n
    return None


_WORD_RE = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])")


def _name_words(name: str) -> set[str]:
    last = name.rsplit(".", 1)[-1]
    out = {w.lower() for w in _WORD_RE.findall(last)}
    out.add(last.lower().replace("_", ""))
    return out


def _fail_kind(text: str) -> str:
    """A hub reading's failure, without its place and names."""
    text = re.sub(r"^(?:(?:button at|screen) )?(?:\S+ )*?\S+\.rpyc?:\d+:? ",
                  "", text)
    text = re.sub(r"^(?:button at|screen) \S+:? ", "", text)
    text = re.sub(r"\s*\(.*\)\s*$", "", text)
    text = re.sub(r" at \S+$", "", text)
    text = re.sub(r"screen \S+ is not read", "a screen it uses is not read",
                  text)
    return text.strip()


def _why_kind(why: str | None) -> str:
    """A reason without the names in it, to count forms by."""
    if why is None:
        return "no reason"
    why = re.sub(r"^\S+ ", "its variable ", why) \
        if re.match(r"^[\w.]+ (?:is|starts) ", why) else why
    why = re.sub(r"(label|call to|call) [\w.]+", r"\1 NAME", why)
    return re.sub(r"\s*\(.*\)$", "", why)


def _in_cycles(succ: dict[str, set[str]]) -> set[str]:
    """The labels on a loop (a strongly connected component of more than
    one label, or a label leading to itself), Tarjan's walk without
    recursion."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on: set[str] = set()
    stack: list[str] = []
    out: set[str] = set()
    counter = 0
    for start in succ:
        if start in index:
            continue
        work = [(start, iter(sorted(succ.get(start, ()))))]
        index[start] = low[start] = counter
        counter += 1
        stack.append(start)
        on.add(start)
        while work:
            v, it = work[-1]
            advanced = False
            for w in it:
                if w not in succ:
                    continue
                if w not in index:
                    index[w] = low[w] = counter
                    counter += 1
                    stack.append(w)
                    on.add(w)
                    work.append((w, iter(sorted(succ.get(w, ())))))
                    advanced = True
                    break
                if w in on:
                    low[v] = min(low[v], index[w])
            if advanced:
                continue
            work.pop()
            if work:
                u = work[-1][0]
                low[u] = min(low[u], low[v])
            if low[v] == index[v]:
                comp: list[str] = []
                while True:
                    w = stack.pop()
                    on.discard(w)
                    comp.append(w)
                    if w == v:
                        break
                if len(comp) > 1 or v in succ.get(v, ()):
                    out.update(comp)
    return out
