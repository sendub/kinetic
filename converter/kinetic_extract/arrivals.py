"""The values the story brings to each way into a free-roam world
(docs/plan.md Phase 68 item 9c; docs/extracting.md, "Where the story
comes to the world").

A world (kinetic_extract.hubs: a hub's loop of labels, or a dispatcher's)
the story enters from several places is played once per state its ways
in carry. Before, every value the world reads and changes had to be set
again by a literal `$ x = ...` just before each way in; a way in that
left one as the earlier story set it kept the world as before. Here the
values are worked out along the story, as Ren'Py would run it, up to each
way in:

- from `label start`, the names' `default` or `define` values (none: not
  known);
- through the walk's program (kinetic_extract.flow._program, its `$`
  lines and `python:` blocks in it): a `jump` to its label, a computed
  one to the labels the scene model resolves it to (no other), a `call`
  into its label and back after it (call strings of length one, as
  kinetic_extract.values reads them, for a label's first CALLS_KEPT
  calls; when that walk runs past CALLS_WORK_MAX, every label's
  calls walked together, a `return` bringing back each value any called
  label may set as unknown and the caller's own values of the rest,
  docs/plan.md Phase 68 item 14c), each choice of a
  menu, each arm of an `if` chain its tests do not rule out, each button
  of a screen, those written `Jump ("x")` too, which the walk's program
  leaves to the layouts;
- a `$ x = ...`, `+=` or `-=` the converter can work out sets the value;
  any other code storing a name (a loop, a function's result, an `if`
  chain's arms), and a screen whose buttons set it, leave it unknown;
- where two ways meet with different values, the value is unknown there;
  walked with ``choices`` (docs/plan.md Phase 68 item 10), it is the
  values the ways bring instead (hubs.Choices, at most CHOICES_MAX), so
  a world entered after the reader's pick is played once per value.

A run of lines, labels and `$` lines naming none of the names, with no
other way into it, is passed over in one step, its values those at its
start (item 14c: most of a large story's statements are its lines). A
way in the story's flow never reaches carries no value, nor does any
when the walk runs past WORK_MAX (steps times the names followed). The world's
own labels cannot lead back to its ways in (they are outside its loop),
so what the world does changes nothing here; another world the story
passed through on the way changes what it sets as its labels say, which
the unfolded copy of a world already laid out says exactly.
"""

from __future__ import annotations

import ast
import heapq
import re
from typing import Any

from .hubs import (CHANCE, CHOICES_MAX, UNKNOWN, Choices, HubFail, _parse,
                   _plain, evaluate, head_test, read_screen)

# How much the values' walk may do before it gives up, in steps times
# the names it follows (a step meets every name's value): the largest
# corpus walk, 841 names over a story of 300,000 statements with its
# calls walked together, does 50,000,000 (docs/plan.md Phase 68 item 14c).
WORK_MAX = 160_000_000
# How many calls of one label are walked each on its own, and how much
# that walk may do before the calls are walked together (Arrivals._walk).
CALLS_KEPT = 4
CALLS_WORK_MAX = 4_000_000
_WORD = re.compile(r"[A-Za-z_]\w*")
# The ops that go on to the next one.
_ON = ("emit", "label", "set")


def _same(a: Any, b: Any) -> bool:
    return a is b or (a is not UNKNOWN and b is not UNKNOWN
                      and type(a) is type(b) and a == b)


def _meet(a: dict[str, Any], b: dict[str, Any], choices: bool = False
          ) -> dict[str, Any]:
    """The values two ways agree on, the others unknown (with
    ``choices``, the values either way brings, hubs.Choices, while they
    are few); ``a`` itself when nothing changes."""
    if a is b:
        return a
    out = None
    for k, v in a.items():
        w = b.get(k, UNKNOWN)
        if v is not UNKNOWN and not _same(v, w):
            if out is None:
                out = dict(a)
            out[k] = _either(v, w) if choices else UNKNOWN
    return a if out is None else out


def _either(a: Any, b: Any) -> Any:
    """The values ``a`` or ``b`` may be, hubs.Choices; UNKNOWN for too
    many or an unknown one."""
    if a is UNKNOWN or b is UNKNOWN:
        return UNKNOWN
    got = Choices.of(list(a if isinstance(a, Choices) else (a,))
                     + list(b if isinstance(b, Choices) else (b,)))
    return got if got is not None and len(got) <= CHOICES_MAX else UNKNOWN


def _read_targets(prog: Any, op: Any,
                  read: dict[tuple[str, str | None], list[tuple[str, str]]]
                  ) -> list[tuple[str, str]]:
    """The labels a shown screen's buttons jump to or call, as the hubs
    read them with the arguments the statement passes; none when they
    cannot be read."""
    from .hubs import read_screen, screen_args
    args = screen_args(op.statement)
    key = (op.target or "", args)
    if key not in read:
        try:
            buttons = read_screen(key[0], prog.blocks, args=args)
        except HubFail:
            buttons = []
        read[key] = [(a.kind, a.target) for b in buttons for a in b.actions
                     if a.kind in ("jump", "call") and a.target]
    return read[key]


class _Program:
    """The walk's program with its `$` lines, once per hub-stage program
    (hubs._Prog, read again after each layout), and each statement's op,
    by its event or (a flow op holds none) its source and statement."""

    def __init__(self, prog: Any) -> None:
        from .flow import _program, _screen_actions
        from .parser import spaced_action
        self.ops, self.labels = _program(prog.parses, sets=True,
                                         assigns=True)
        self.by_event: dict[int, int] = {}
        self.by_statement: dict[tuple[str, str], int] = {}
        for n, op in enumerate(self.ops):
            if op.event is not None:
                self.by_event.setdefault(id(op.event), n)
            if op.statement:
                self.by_statement.setdefault((op.source, op.statement), n)
        self.arrivals: dict[frozenset[str], Arrivals] = {}
        self.choices: dict[frozenset[str], Arrivals] = {}
        # Walks that do not enter a world's labels, by (choices, the
        # labels).
        self.stopped: dict[tuple[bool, frozenset[str]],
                           dict[frozenset[str], Arrivals]] = {}
        # Set when a walk of this program with each call on its own gave
        # up: the next would too (Arrivals._walk).
        self.merge_calls = False
        self._reached: bytearray | None = None
        self._called: list[int] | None = None
        self._gotos: dict[int, list[int]] | None = None
        # The fewest names a walk with the calls together gave up with.
        self.too_many = 1 << 30
        # A shown screen's actions written `Jump ("x")`, which the walk's
        # program leaves to the layouts (flow._program): the story still
        # goes there.
        self.spaced: dict[int, list[tuple[str, int]]] = {}
        screens: dict[str, Any] = {}
        for _rel, parsed in prog.parses:
            for name, flow in parsed.screens.items():
                screens.setdefault(name, flow)
        read: dict[tuple[str, str | None], list[tuple[str, str]]] = {}
        for n, op in enumerate(self.ops):
            if op.statement.startswith(("call screen", "show screen")) \
                    and op.kind in ("fork", "goto"):
                literal = _screen_actions(screens, op.target or "")
                got = [(a.kind, self.labels[a.target]) for a in literal
                       if spaced_action(a) and a.kind in ("jump", "call")
                       and a.target in self.labels]
                # The targets the parser's literal actions miss: a
                # screen's parameters (`Jump(place)`), `If` and `Show`
                # actions (docs/plan.md Phase 68 item 14).
                plain = {a.target for a in literal}
                for kind, target in _read_targets(prog, op, read):
                    if target not in plain and target in self.labels:
                        got.append((kind, self.labels[target]))
                if got:
                    self.spaced[n] = list(dict.fromkeys(got))
        # The names each `$` line's code mentions, and each chain's tests
        # with the names they read, worked out on first use.
        self.words: dict[int, frozenset[str]] = {}
        self.tests: dict[int, list[tuple[str | None, frozenset[str]]]] = {}
        # The ops the story comes to other than from the op before them
        # going on (a label, a block's start or end, the op after a call
        # or a screen): a walk keeps their values, and passes over the
        # others in a run of ops that change nothing it follows
        # (Arrivals._walk).
        self.joins = self._joins()

    def _joins(self) -> bytearray:
        ops = self.ops
        out = bytearray(len(ops) + 1)
        out[0] = 1
        for n, op in enumerate(ops):
            if op.kind not in _ON:
                out[n + 1] = 1
            if op.kind == "label":
                out[n] = 1
            if op.kind == "goto" and 0 <= op.to < len(ops):
                out[op.to] = 1
            for m in op.alts:
                if 0 <= m < len(ops):
                    out[m] = 1
        for m in self.labels.values():
            out[m] = 1
        for n, got in self.spaced.items():
            out[n + 1] = 1
            for _kind, m in got:
                out[m] = 1
        return out

    def called(self, prog: Any) -> list[int]:
        """The ops a called label may come to before it returns: every op
        from a `call`'s target on, its own calls' returns included (more
        than a walk reaches: tests not read)."""
        if self._called is not None:
            return self._called
        ops, labels = self.ops, self.labels
        seen = bytearray(len(ops))

        def targets(op: Any) -> list[int]:
            names = [op.target] if op.target is not None \
                else prog.computed.get(op.source, [])
            return [labels[x] for x in names if x in labels]

        todo = [m for op in ops if op.kind == "call" for m in targets(op)]
        todo += [m for got in self.spaced.values() for kind, m in got
                 if kind == "call"]
        while todo:
            n = todo.pop()
            if not 0 <= n < len(ops) or seen[n]:
                continue
            seen[n] = 1
            op = ops[n]
            if op.kind in _ON:
                todo.append(n + 1)
            elif op.kind in ("jump", "call"):
                todo.extend(targets(op))
                if op.kind == "call":
                    todo.append(n + 1)
            elif op.kind == "goto":
                todo.append(op.to)
            elif op.kind == "fork":
                todo.extend(op.alts)
                if op.falls_through:
                    todo.append(n + 1)
            for kind, m in self.spaced.get(n, ()):
                todo.append(m)
                if kind == "call":
                    todo.append(n + 1)
        self._called = [n for n in range(len(ops)) if seen[n]]
        return self._called

    def plain(self, n: int, names: frozenset[str]) -> bool:
        """Whether op ``n`` goes on to the next op with the values of
        ``names`` unchanged: a line, a label, or a `$` line naming none of
        them."""
        op = self.ops[n]
        if op.kind == "set":
            return not self.code_words(n) & names
        return op.kind in ("emit", "label") \
            and not op.statement.startswith(("call screen", "show screen"))

    def code_words(self, n: int) -> frozenset[str]:
        got = self.words.get(n)
        if got is None:
            op = self.ops[n]
            text = (op.event.text or "") if op.event is not None else ""
            got = self.words[n] = frozenset(_WORD.findall(text))
        return got

    def reached(self, prog: Any) -> bytearray:
        """The ops the story can come to from `label start` by any way the
        walk takes, its tests and returns not read (more than the walk
        reaches): a way in outside them needs no walk."""
        if self._reached is not None:
            return self._reached
        ops, labels = self.ops, self.labels
        seen = bytearray(len(ops))

        def targets(op: Any) -> list[int]:
            names = [op.target] if op.target is not None \
                else prog.computed.get(op.source, [])
            return [labels[x] for x in names if x in labels]

        start = labels.get("start")
        todo = [start] if start is not None else []
        while todo:
            n = todo.pop()
            if not 0 <= n < len(ops) or seen[n]:
                continue
            seen[n] = 1
            op = ops[n]
            if op.kind in ("emit", "label", "set"):
                todo.append(n + 1)
            elif op.kind == "jump":
                todo.extend(targets(op))
            elif op.kind == "call":
                todo.extend(targets(op))
                todo.append(n + 1)
            elif op.kind == "goto":
                todo.append(op.to)
            elif op.kind == "fork":
                todo.extend(op.alts)
            todo.extend(m for _kind, m in self.spaced.get(n, ()))
        self._reached = seen
        return seen

    def entry_ops(self, prog: Any, entry: tuple[str, Any]
                  ) -> tuple[int | None, list[int]]:
        """The op of a way into a world, and for one falling into a label
        the ops that fall into it (none else)."""
        kind, where = entry
        if kind in ("jump", "alt", "comp", "door", "at"):
            event = where.event if kind == "at" else where[1][where[2]]
            n = self.by_event.get(id(event))
            if n is None and event.flow is not None:
                n = self.by_statement.get((event.source,
                                           event.flow.statement))
            return n, []
        f, i = where
        n = self.by_event.get(id(prog.parses[f][1].events[i]))
        if n is None:
            return None, []
        # The statements that fall into the label: the one before it, and
        # the ends of the blocks of a menu or `if` chain just before it.
        preds = list(self.ends_at(n))
        if n > 0 and self.ops[n - 1].kind in ("emit", "label", "set"):
            preds.append(n - 1)
        return n, preds

    def ends_at(self, n: int) -> list[int]:
        """The `goto` ops (a block's end) that go on at op ``n``."""
        if self._gotos is None:
            self._gotos = {}
            for m, op in enumerate(self.ops):
                if op.kind == "goto":
                    self._gotos.setdefault(op.to, []).append(m)
        return self._gotos.get(n, [])

    @staticmethod
    def of(prog: Any) -> "_Program":
        got = getattr(prog, "_arrivals_program", None)
        if got is None:
            got = prog._arrivals_program = _Program(prog)
        return got


def arrivals(prog: Any, names: set[str], choices: bool = False,
             stop: frozenset[str] = frozenset()) -> "Arrivals":
    """The values of ``names`` along the story of ``prog``, worked out
    once per program and set of names (or one holding them); with
    ``choices``, a value two ways bring differently is the values they
    bring (hubs.Choices). ``stop``: labels the walk does not enter (a
    world's own, which cannot lead back to its ways in: docs/plan.md
    Phase 68 item 15)."""
    program = _Program.of(prog)
    key = frozenset(names)
    walks = program.choices if choices else program.arrivals
    if stop:
        walks = program.stopped.setdefault((choices, stop), {})
    got = walks.get(key)
    if got is None:
        # A walk of more names says the same of these, or more: its
        # `if` tests read more values.
        got = next((walk for have, walk in walks.items()
                    if key <= have and not walk.gave_up), None)
    if got is None:
        got = walks[key] = Arrivals(prog, key, choices, stop)
    return got


class Arrivals:
    """The values of ``names`` at each statement of the program the story
    reaches from `label start` (``at``)."""

    def __init__(self, prog: Any, names: set[str],
                 choices: bool = False,
                 stop: frozenset[str] = frozenset()) -> None:
        self.prog = prog
        self.names = frozenset(names)
        self.choices = choices
        program = _Program.of(prog)
        self.stopped = frozenset(program.labels[x] for x in stop
                                 if x in program.labels and x != "start")
        self.ops = program.ops
        self.labels = program.labels
        self.by_event = program.by_event
        self.by_statement = program.by_statement
        self.program = program
        ops, labels = self.ops, self.labels
        self._screen_sets: dict[str, frozenset[str]] = {}
        self._code: dict[int, Any] = {}
        self.state: list[dict[str, Any] | None] = [None] * len(ops)
        self.gave_up = False
        start = labels.get("start")
        if start is not None and self.names:
            # Each call walked on its own while that ends soon; else all
            # of a label's calls together, as for every later set of
            # names on this program.
            size = max(len(self.names), 8)
            if self.stopped:
                # A walk short of a world: its own, the program's other
                # walks not told by it; the story before a world is
                # short, so each call is walked on its own (a scene's
                # flags set by a label many places call stay known) and
                # its budget does not shrink with the names.
                self._walk(start, len(self.ops), CALLS_WORK_MAX)
                if self.gave_up:
                    self.gave_up = False
                    self._walk(start, 0, WORK_MAX // size)
                return
            if not program.merge_calls:
                self._walk(start, CALLS_KEPT, CALLS_WORK_MAX // size)
                program.merge_calls = self.gave_up
            if program.merge_calls:
                if len(self.names) >= program.too_many:
                    # As many names gave up before: so would this walk.
                    self.gave_up = True
                    return
                self.gave_up = False
                self._walk(start, 0, WORK_MAX // size)
                if self.gave_up:
                    program.too_many = len(self.names)

    # -- the program --------------------------------------------------

    def _succ(self, n: int) -> list[int]:
        op = self.ops[n]
        if op.kind in ("emit", "label", "set"):
            return [n + 1]
        if op.kind == "jump":
            return self._targets(op)
        if op.kind == "goto":
            return [op.to]
        if op.kind == "fork":
            return list(op.alts) + ([n + 1] if op.falls_through else [])
        return []

    def _targets(self, op: Any) -> list[int]:
        """The labels a jump or call goes to: its own, else those the
        scene model resolves its computed name to."""
        names = [op.target] if op.target is not None \
            else self.prog.computed.get(op.source, [])
        return [self.labels[x] for x in dict.fromkeys(names)
                if x in self.labels]

    # -- what a statement does to the values ----------------------------

    def _set(self, n: int, env: dict[str, Any]) -> dict[str, Any]:
        op = self.ops[n]
        text = (op.event.text or "") if op.event is not None else ""
        hit = self.program.code_words(n) & self.names
        if not hit:
            return env
        code = text.strip()
        if code.startswith("$"):
            code = code[1:]
        tree = self._code.get(n)
        if n not in self._code:
            tree = self._code[n] = _parse(code, "exec")
        out = dict(env)
        if tree is None:
            for name in hit:
                out[name] = UNKNOWN
            return out
        for st in tree.body:
            self._statement(st, out)
        return out

    def _statement(self, st: ast.stmt, env: dict[str, Any]) -> None:
        if isinstance(st, ast.Assign) and len(st.targets) == 1 \
                and isinstance(st.targets[0], ast.Name):
            name = st.targets[0].id
            if name in self.names:
                env[name] = self._value(ast.unparse(st.value), env)
            return
        if isinstance(st, ast.AugAssign) and isinstance(st.target, ast.Name):
            name = st.target.id
            if name not in self.names:
                return
            old = env.get(name, UNKNOWN)
            value = self._value(ast.unparse(st.value), env)
            if old is UNKNOWN or value is UNKNOWN \
                    or isinstance(value, Choices) \
                    or not isinstance(st.op, (ast.Add, ast.Sub)):
                env[name] = UNKNOWN
                return
            got: Any = []
            for one in old if isinstance(old, Choices) else (old,):
                try:
                    got.append(one + value if isinstance(st.op, ast.Add)
                               else one - value)
                except TypeError:
                    got = None
                    break
            if got is None or not all(_plain(g) for g in got):
                env[name] = UNKNOWN
            elif isinstance(old, Choices):
                env[name] = Choices.of(got) or UNKNOWN
            else:
                env[name] = got[0]
            return
        for node in ast.walk(st):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store) \
                    and node.id in self.names:
                env[node.id] = UNKNOWN
            elif isinstance(node, (ast.Global, ast.Nonlocal)):
                for name in node.names:
                    if name in self.names:
                        env[name] = UNKNOWN

    @staticmethod
    def _value(expr: str, env: dict[str, Any]) -> Any:
        value = evaluate(expr, _plain_env(env))
        return value if value is not UNKNOWN and _plain(value) else UNKNOWN

    def _screen(self, op: Any) -> frozenset[str]:
        """The names a screen's buttons set (all it could set when the
        converter cannot read it)."""
        name = op.target or ""
        got = self._screen_sets.get(name)
        if got is None:
            try:
                buttons = read_screen(name, self.prog.blocks)
                got = frozenset(a.target for b in buttons for a in b.actions
                                if a.kind == "set") & self.names
            except HubFail:
                got = frozenset(
                    var for var in self.names
                    if any(a.op == "screen"
                           for a in self.prog.sets.get(var, [])))
            self._screen_sets[name] = got
        return got

    def _screen_env(self, op: Any, env: dict[str, Any]) -> dict[str, Any]:
        """``env`` after a shown screen whose buttons may set values."""
        if op.statement.startswith(("call screen", "show screen")):
            sets = self._screen(op)
            if sets:
                return {**env, **{name: UNKNOWN for name in sets}}
        return env

    def _arms(self, n: int, env: dict[str, Any]) -> list[int]:
        """The arms of an `if` chain its tests do not rule out; every
        block of a menu."""
        op = self.ops[n]
        tests = self.program.tests.get(n)
        if tests is None:
            heads: list[str] = []
            if op.menu is not None:
                record = self.prog.parses[op.file][1].menus[op.menu]
                cond = record.condition
                heads = list(cond.heads) if cond is not None else []
            elif op.pick is None and op.heads:
                heads = list(op.heads)
            tests = self.program.tests[n] = [
                (test, frozenset(_WORD.findall(test or "")))
                for test in (head_test(h) for h in heads)]
        if not tests:
            # A menu used up goes on past its statement (docs/plan.md
            # Phase 68 item 16b).
            return list(op.alts) + ([n + 1] if op.falls_through else [])
        out: list[int] = []
        for k, alt in enumerate(op.alts):
            test, words = tests[k] if k < len(tests) else (None, frozenset())
            if test is None or test == "True":
                out.append(alt)
                break
            got = evaluate(test, _plain_env(env)) if words & self.names \
                else UNKNOWN
            if got is UNKNOWN or got is CHANCE:
                # A draw can go either way (docs/plan.md Phase 68 item
                # 11): both are ways on.
                out.append(alt)
                continue
            if got:
                out.append(alt)
                break
        return out

    def _step(self, n: int, env: dict[str, Any]
              ) -> list[tuple[int, dict[str, Any]]]:
        op = self.ops[n]
        if op.kind == "set":
            env = self._set(n, env)
            return [(n + 1, env)]
        env = self._screen_env(op, env)
        if op.kind == "fork":
            return [(m, env) for m in self._arms(n, env)]
        return [(m, env) for m in self._succ(n)]

    # -- the walk -----------------------------------------------------

    def _initial(self) -> dict[str, Any]:
        defaults = self.prog.defaults
        return {name: defaults[name] if name in defaults
                and _plain(defaults[name]) else UNKNOWN
                for name in sorted(self.names)}

    def _walk(self, start: int, kept: int, budget: int) -> None:
        """The values before each op, every way from ``start`` met, each
        label a `call` enters walked once per call (its `return` going
        back after that call alone) for its first ``kept`` calls, the
        rest walked once together (their `return` going back after each
        of them, their values met). Gives up (``gave_up``, no values)
        after ``budget`` steps."""
        top = -1
        many = -2
        at: list[dict[int, dict[str, Any]] | None] = [None] * len(self.ops)
        # Each context's callers (where its `return` goes back to, and in
        # which context), the values it returns with, and the contexts a
        # called label is walked in.
        callers: dict[int, set[tuple[int, int]]] = {}
        returned: dict[int, dict[str, Any]] = {}
        called: dict[int, set[int]] = {}
        todo: list[tuple[int, int]] = []
        queued: set[tuple[int, int]] = set()

        stopped = self.stopped

        def push(m: int, ctx: int, env: dict[str, Any]) -> None:
            if not 0 <= m < len(self.ops) or m in stopped:
                return
            here = at[m]
            if here is None:
                here = at[m] = {}
            have = here.get(ctx)
            if have is env:
                return
            if have is None:
                here[ctx] = env
            else:
                merged = _meet(have, env, self.choices)
                if merged is have:
                    return
                here[ctx] = merged
            if (m, ctx) not in queued:
                queued.add((m, ctx))
                heapq.heappush(todo, (m, ctx))

        # The names any called label may set: a `return` of the calls
        # walked together brings those back, the caller's own values of
        # the rest.
        written: set[str] = set()
        # With every call walked together, a `return` brings back each
        # name any called label may set as unknown, from the start: its
        # values met over every call and caller are seldom one, and a
        # return that changed with each name met anew sent every caller
        # on again, past any budget on a large program.
        settled = kept == 0
        if settled:
            for n in self.program.called(self.prog):
                op = self.ops[n]
                if op.kind == "set":
                    written |= self.program.code_words(n) & self.names
                elif op.statement.startswith(("call screen", "show screen")):
                    written |= self._screen(op)

        def back_from(cont: int, ctx: int, env: dict[str, Any]
                      ) -> dict[str, Any]:
            before = self._screen_env(self.ops[cont - 1],
                                      at[cont - 1][ctx])  # type: ignore[index]
            return {name: env[name] if name in written else value
                    for name, value in before.items()}

        def call(m: int, cont: int, ctx: int, env: dict[str, Any]) -> None:
            contexts = called.setdefault(m, set())
            inner = cont if cont in contexts or len(contexts) < kept \
                else many
            contexts.add(inner)
            back = callers.setdefault(inner, set())
            if inner == many:
                back.add((cont, ctx))
                if many in returned:
                    push(cont, ctx, back_from(cont, ctx, returned[many]))
            elif (cont, ctx) not in back:
                back.add((cont, ctx))
                if inner in returned:
                    push(cont, ctx, returned[inner])
            push(m, inner, env)

        def writes(n: int, op: Any) -> None:
            if settled:
                return
            if op.kind == "set":
                new = self.program.code_words(n) & self.names
            elif op.statement.startswith(("call screen", "show screen")):
                new = self._screen(op)
            else:
                return
            if new - written:
                written.update(new)
                if many in returned:
                    for cont, caller in list(callers.get(many, ())):
                        push(cont, caller,
                             back_from(cont, caller, returned[many]))

        program = self.program
        joins, plain, names = program.joins, program.plain, self.names
        size = len(self.ops)
        push(start, top, self._initial())
        visits = 0
        while todo:
            n, ctx = heapq.heappop(todo)
            queued.discard((n, ctx))
            visits += 1
            if visits > budget:
                self.gave_up = True
                self.state = [None] * len(self.ops)
                return
            env = at[n][ctx]
            op = self.ops[n]
            if op.kind == "call":
                callees = self._targets(op)
                if not callees:
                    push(n + 1, ctx, env)
                for t in callees:
                    call(t, n + 1, ctx, env)
                continue
            if op.kind in ("return", "end"):
                if ctx == top:
                    continue
                have = returned.get(ctx)
                if settled and ctx == many:
                    if have is None:
                        returned[many] = dict.fromkeys(self.names, UNKNOWN)
                        for cont, caller in list(callers.get(many, ())):
                            push(cont, caller, back_from(
                                cont, caller, returned[many]))
                    continue
                merged = env if have is None else _meet(have, env,
                                                        self.choices)
                if merged is not have:
                    returned[ctx] = merged
                    for cont, caller in list(callers.get(ctx, ())):
                        push(cont, caller, merged if ctx != many
                             else back_from(cont, caller, merged))
                continue
            if plain(n, names):
                # A run of ops that change nothing followed, no other way
                # coming into it: its values are those at its start
                # (filled in below), the walk going on at its end.
                m = n + 1
                while m < size and not joins[m] and plain(m, names):
                    m += 1
                push(m, ctx, env)
                continue
            if ctx != top:
                writes(n, op)
            for m, after in self._step(n, env):
                push(m, ctx, after)
            for kind, m in self.program.spaced.get(n, ()):
                after = self._screen_env(op, env)
                if kind == "jump":
                    push(m, ctx, after)
                else:
                    call(m, n + 1, ctx, after)
        for n, here in enumerate(at):
            if not here:
                if n and not joins[n] and self.state[n - 1] is not None \
                        and plain(n - 1, names):
                    # Inside a run passed over: the values at its start.
                    self.state[n] = self.state[n - 1]
                continue
            envs = iter(here.values())
            met = next(envs)
            for other in envs:
                met = _meet(met, other, self.choices)
            self.state[n] = met

    # -- answers ------------------------------------------------------

    def at_op(self, n: int | None) -> dict[str, Any] | None:
        """The values before op ``n``; None where the story never comes."""
        if n is None or self.gave_up:
            return None
        return self.state[n]

    def at_event(self, event: Any) -> dict[str, Any] | None:
        n = self.by_event.get(id(event))
        if n is None and event.flow is not None:
            n = self.by_statement.get((event.source,
                                       event.flow.statement))
        return self.at_op(n)

    def at_entry(self, entry: tuple[str, Any]) -> dict[str, Any] | None:
        """The values a way into a world (hubs._entries, hubs._ways_in)
        carries; None where the story never comes. Falling into a label
        carries the values of the statement before it, not those the
        world's own jumps bring there."""
        if entry[0] == "top":
            return self._initial()
        n, preds = self.program.entry_ops(self.prog, entry)
        if n is None or self.gave_up:
            return None
        if entry[0] != "fall":
            return self.at_op(n)
        met: dict[str, Any] | None = None
        for m in preds:
            env = self.at_op(m)
            if env is None:
                continue
            for k, after in self._step(m, env):
                if k == n:
                    met = after if met is None else _meet(met, after,
                                                          self.choices)
        return met


def _plain_env(env: dict[str, Any]) -> dict[str, Any]:
    """``env`` with each value brought as one of several unknown: a test
    or an expression reads it as any value."""
    if not any(isinstance(v, Choices) for v in env.values()):
        return env
    return {k: UNKNOWN if isinstance(v, Choices) else v
            for k, v in env.items()}


def reaches(prog: Any, entry: tuple[str, Any]) -> bool:
    """Whether the story may come to a way into a world at all (no walk:
    _Program.reached); False means no walk brings it any values."""
    if entry[0] == "top":
        return True
    program = _Program.of(prog)
    seen = program.reached(prog)
    n, preds = program.entry_ops(prog, entry)
    if n is None:
        return False
    if entry[0] != "fall":
        return bool(seen[n])
    return any(seen[m] for m in preds)
