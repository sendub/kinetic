"""Which choice decides a test, wherever the value was set (docs/plan.md
Phase 69 item 5; docs/extracting.md, "Conditions").

kinetic_extract.conditions._followed ties an `if` chain to a menu when
every line that sets its variable stands in that menu's choice blocks.
This module answers for the rest: a value set in a scene the choice jumps
to or calls, at any depth, before the choice's ways meet again, a variable
several menus set in turn, a reset the story runs again. It follows the
script's own statements: every way from the story's start to the test,
through jumps, calls and their returns (a `return` goes back to the call
it came from), and which `$ x = literal` line each way passes last. The
ties that rule gives are held against the same ways
(kinetic_extract.tie_checks).

A chain follows a menu when all of this is proven (Ties.tie):

- every way from the start to the test passes the menu;
- on the ways after each choice there (the menu not passed again), every
  value the variable may have at the test takes one arm; or every such way
  passes one menu that only this choice leads to, whose choices decide the
  arm in the same sense (a path through nested decisions);
- the choices take two arms or more. A value set after the ways meet is
  the same whatever the choice, so it is none's.

A choice no way leads on from to the test (it ends the story) decides
nothing (conditions.NEVER). A test every way reaches with the variable
still its `default`, before any choice that sets it, takes the default's
arm (Ties.reads_default).

Anything it cannot follow leaves the test as it was: a value that is no
literal, a line that sets the variable in a place the program does not
hold, a scene the game's own code or a screen the story never shows may
run at any time, a menu Ren'Py may pass by (each choice used up or on a
condition), a story too large (STEPS_MAX).
"""

from __future__ import annotations

import ast
import re
from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any

from . import conditions
from .conditions import NEVER, UNKNOWN, Assignment, ChoiceTree
from .flow import (_post_dominators, _program, called_after, handed_starts,
                   other_starts)
from .parser import FileParse

# How many steps all the tests' ways may take together before the rest
# are left as they were: a count, so a story reads the same every time.
STEPS_MAX = 30_000_000
# How many menus are tried for one test, and for one choice of a menu.
TRIED_MAX = 16
# Labels Ren'Py runs before the story starts.
_BEFORE_START = ("splashscreen", "before_main_menu", "main_menu")
# Fact bits: what the variable was at the way's first step, its default,
# then one for each line that sets it.
_BEFORE = 1
_START = 2
# A line of a screen that may keep one of its buttons from the reader.
_MAY_HIDE_RE = re.compile(
    r"^(?:if|elif|else|for|showif|use)\b|\bsensitive\b|\bIf\s*\(")


class _TooLarge(Exception):
    """STEPS_MAX is used up."""


@dataclass
class _Sets:
    """The lines that set one variable: ``at``, node -> (its bit, whether
    the line may not run: one inside a block the walk does not read), and
    what each bit gives, (value, source). ``inside``: the nodes with
    such a line or a test of the variable on a way on from them in the
    same call or one it makes; ``leading``: those with a test of it on any
    way on (Ties._leading_to)."""

    at: dict[int, tuple[int, bool]] = field(default_factory=dict)
    gives: list[tuple[Any, str | None]] = field(default_factory=list)
    inside: bytearray = field(default_factory=bytearray)
    leading: bytearray = field(default_factory=bytearray)


@dataclass
class _Way:
    """What a choice leaves for a test: ``facts`` the lines that may have
    set the variable last (_BEFORE: none since the menu), by the choice
    or by the choices of a menu inside it (``inner``)."""

    facts: int
    value: Any = NEVER
    inner: "tuple[Any, list[_Way]] | None" = None


class Ties:
    """The ways of one project's story (kinetic_extract.flow's program,
    its `$` lines in it) and the ties proven on them."""

    def __init__(self, parses: list[tuple[str, FileParse]],
                 start_label: str | None = None) -> None:
        ops, labels = _program(parses, sets=True, assigns=True)
        self._left = STEPS_MAX
        self._ops = ops
        count = len(ops)
        literals: set[str] = set().union(*(p.literals for _r, p in parses))
        named = [n for name, n in labels.items() if name in literals]
        # The nodes: the ops, then one for each block of a fork, so that a
        # menu's choice is a node only its pick passes, then one shared
        # step to every label a string of the game names (computed
        # targets go there, as flow.Resets reads them).
        self._succ: list[list[int]] = []
        # The ways of these the converter only supposes: (node, next), a
        # computed target, a screen's buttons (but a `call screen`'s when
        # none stands under a condition), the way past a `call screen`
        # with no `Return` (all it holds may jump), a menu passed by.
        self._supposed: set[tuple[int, int]] = set()
        self._callees: dict[int, list[int]] = {}
        self._menu_at: dict[int, int] = {}
        self._record_at: dict[int, Any] = {}
        # Each variable's `if` chains.
        self._tests: dict[str, list[int]] = {}
        # What each arm of an `if` and each choice of a menu tests, as
        # they are before conditions.prepare drops an arm.
        self._heads: dict[int, list[str | None]] = {}
        self._alts: dict[int, list[int]] = {}
        self._alt_of: dict[int, tuple[int, int]] = {}
        blocks: list[list[int]] = []
        returning = {name for _rel, parsed in parses
                     for name, (_head, block) in parsed.screen_blocks.items()
                     if any("Return(" in text for _n, text, _i in block)}
        open_ = {name for _rel, parsed in parses
                 for name, (_head, block) in parsed.screen_blocks.items()
                 if not any(_MAY_HIDE_RE.search(text)
                            for _n, text, _i in block)}
        # A scene a shown screen's button calls, come back from, leaves
        # the other buttons to press: Kinetic reads those scenes in a row,
        # so a choice in one stands before the tests in the next.
        again = {end: n for n, op in enumerate(ops)
                 if op.kind == "fork" and op.screen
                 for lo, end in zip(op.alts, op.alt_ends)
                 if any(ops[m].kind == "call" for m in range(lo, end))}
        hub = count + sum(len(op.alts) for op in ops if op.kind == "fork")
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
                if op.target is None:
                    self._supposed.update((n, m) for m in nexts)
                if op.kind == "call":
                    self._callees[n] = nexts
                    nexts = [n + 1]
            elif op.kind == "goto":
                nexts = [op.to, *([again[n]] if n in again else [])]
                self._supposed.update((n, m) for m in nexts[1:])
            elif op.kind == "fork":
                nexts = []
                for k, alt in enumerate(op.alts):
                    node = count + len(blocks)
                    blocks.append([alt])
                    self._alt_of[node] = (n, k)
                    nexts.append(node)
                self._alts[n] = list(nexts)
                self._heads[n] = list(op.heads)
                if op.screen and not (
                        op.statement.startswith("call screen")
                        and op.target in open_):
                    # A button's own test is not read here.
                    self._supposed.update((n, m) for m in nexts[:-1])
                if op.menu is not None:
                    record = parses[op.file][1].menus[op.menu]
                    self._menu_at[id(record)] = n
                    self._record_at[n] = record
                    if record.condition is not None:
                        self._tests.setdefault(record.condition.variable,
                                               []).append(n)
                        self._heads[n] = list(record.condition.heads)
                    else:
                        self._heads[n] = list(record.choice_tests)
                    if _passed_by(op, record):
                        nexts.append(n + 1)
                        self._supposed.add((n, n + 1))
            else:
                nexts = []   # a return, a file's end
            if (op.screen or op.kind == "goto") \
                    and op.statement.startswith("call screen") \
                    and op.target not in returning:
                self._supposed.add((n, nexts[-1]))
            self._succ.append([m for m in nexts if 0 <= m <= hub])
        self._succ += blocks + [named]
        self._returns = [n for n, op in enumerate(ops)
                         if op.kind in ("return", "end")]
        self._is_return = bytearray(len(self._succ))
        for n in self._returns:
            self._is_return[n] = 1
        self._sources: dict[str, list[int]] = {}
        # The Python of the blocks the walk does not read, by variable:
        # (node, source).
        self._loose: dict[str, list[tuple[int, str]]] = {}
        self._replayed: set[tuple[str, str]] = set()
        self._read_sets(parses)
        self._labels = labels
        self._assigned = conditions.by_variable(
            [a for _rel, parsed in parses for a in parsed.assignment_scan])
        self._checks: Any = None
        self._preds: list[list[int]] = [[] for _ in self._succ]
        for n, nexts in enumerate(self._succ):
            for m in nexts:
                self._preds[m].append(n)
        self._calls_of: dict[int, list[int]] = {}
        for n, entries in self._callees.items():
            for entry in entries:
                self._calls_of.setdefault(entry, []).append(n)
        self._may_return = self._returning()
        start = labels.get(start_label or "start")
        self._starts = [] if start is None else [start]
        if start_label is None and start is not None:
            self._starts += [labels[name] for name, _source
                             in other_starts(parses, labels)]
        self._story = self._closure(self._starts)
        # What may run at any time: the scenes the game's code or an
        # unshown screen's button goes to, and the labels before the start.
        loose = [labels[name] for name in _BEFORE_START if name in labels]
        gallery: frozenset[str] = frozenset().union(
            *(p.gallery_labels for _r, p in parses))
        for _rel, parsed in parses:
            for steps, _uses in parsed.screens.values():
                loose += [labels[step.target] for step in steps
                          if step.target in labels
                          and step.target.split(".")[0] not in gallery]
        if start_label is None and start is not None:
            loose += [labels[one.label]
                      for one in handed_starts(parses, labels)]
            reached = bytearray(self._story)
            for name in called_after(ops, labels, reached):
                loose.append(labels[name])
                reached[:] = self._closure([*self._starts, *loose])
        self._any_time = self._closure(
            [n for n in dict.fromkeys(loose) if not self._story[n]])
        self._skip = self._straight()
        self._above: list[int] | None = None
        self._vars: dict[str, _Sets | None] = {}
        self._cache: dict[tuple[Any, ...], dict[int, int]] = {}
        self._always_passed: dict[int, int] | None = None
        self._bit = {n: k for k, n in enumerate(
            n for n in self._record_at if self._usable(n))}
        self._ends: dict[int, list[int]] = {}
        self._backs: dict[int, list[int]] = {}

    # -- the program -------------------------------------------------------

    def _read_sets(self, parses: list[tuple[str, FileParse]]) -> None:
        """Where the program runs each line that sets a value."""
        for n, op in enumerate(self._ops):
            if op.kind != "set" or op.event is None:
                continue
            event = op.event
            if not event.code_line:
                self._sources.setdefault(event.source, []).append(n)
                continue
            rel = event.source.rpartition(":")[0]
            for var, line, replayed in _block_sets(event.text or ""):
                source = f"{rel}:{event.code_line + line - 1}"
                if replayed:
                    self._replayed.add((var, source))
                else:
                    self._loose.setdefault(var, []).append((n, source))

    def _closure(self, roots: Iterable[int]) -> bytearray:
        """Every node the roots lead to, into calls and past them."""
        seen = bytearray(len(self._succ))
        todo = list(roots)
        for n in todo:
            seen[n] = 1
        while todo:
            n = todo.pop()
            for m in (*self._succ[n], *self._callees.get(n, ())):
                if not seen[m]:
                    seen[m] = 1
                    todo.append(m)
        return seen

    def _returning(self) -> bytearray:
        """The nodes from which a way comes to a `return` of the same
        call (or a file's end), calls on the way returning."""
        can = bytearray(len(self._succ))
        todo = list(self._returns)
        for n in todo:
            can[n] = 1

        def goes_on(call: int) -> bool:
            entries = self._callees[call]
            return bool(can[call + 1]) and (
                not entries or any(can[e] for e in entries))

        while todo:
            n = todo.pop()
            ready = [m for m in self._preds[n]
                     if m not in self._callees or goes_on(m)]
            ready += [c for c in self._calls_of.get(n, ()) if goes_on(c)]
            for m in ready:
                if not can[m]:
                    can[m] = 1
                    todo.append(m)
        return can

    def _straight(self) -> list[int]:
        """Each node's first node on from it (itself included) that a way
        may do something at: a fork, a call, a `return`, a line that sets
        a value, a menu's choice, a computed jump; -1 for a way that goes
        round for ever."""
        out = [-2] * len(self._succ)
        for first in range(len(self._succ)):
            way: list[int] = []
            n = first
            while out[n] == -2:
                kind = self._ops[n].kind if n < len(self._ops) else ""
                if kind in ("fork", "call", "set") or self._is_return[n] \
                        or n in self._alt_of or len(self._succ[n]) != 1 \
                        or (n, self._succ[n][0]) in self._supposed:
                    out[n] = n
                    break
                out[n] = -1   # met again on this way: a loop
                way.append(n)
                n = self._succ[n][0]
            for m in way:
                out[m] = out[n]
        return out

    def _dominators(self) -> list[int]:
        """Each node's immediate dominator from the story's start (calls
        go into their label and past it), to find the menus whose choice
        holds a line; -1 for none."""
        if self._above is None:
            into: list[list[int]] = [list(p) for p in self._preds]
            for entry, calls in self._calls_of.items():
                into[entry] += calls
            for n in self._starts:
                into[n].append(len(into))
            self._above = _post_dominators(into)
        return self._above

    # -- ways --------------------------------------------------------------

    def _leading_to(self, nodes: Iterable[int], past: bool) -> bytearray:
        """The nodes a way leads on from, into calls and past them, to one
        of ``nodes``: with ``past`` also one that first returns from the
        call it is in."""
        seen = bytearray(len(self._succ))
        todo = list(dict.fromkeys(nodes))
        for n in todo:
            seen[n] = 1
        spent = 0
        while todo:
            n = todo.pop()
            spent += 1
            before = [*self._preds[n], *self._calls_of.get(n, ())]
            if past and n and n - 1 in self._callees:
                for entry in self._callees[n - 1]:
                    before += self._ends_of(entry)
            for m in before:
                if not seen[m]:
                    seen[m] = 1
                    todo.append(m)
        self._spend(spent)
        return seen

    def _ends_of(self, entry: int) -> list[int]:
        """The `return`s a call of ``entry`` may come back by."""
        got = self._ends.get(entry)
        if got is None:
            seen, todo, got = {entry}, [entry], []
            while todo:
                n = todo.pop()
                if self._is_return[n]:
                    got.append(n)
                for m in self._succ[n]:
                    if m not in seen:
                        seen.add(m)
                        todo.append(m)
            self._spend(len(seen))
            self._ends[entry] = got
        return got

    def _back_to(self, n: int) -> list[int]:
        """The calls that the `return` at ``n`` may go back to."""
        got = self._backs.get(n)
        if got is None:
            seen, todo, got = {n}, [n], []
            while todo:
                m = todo.pop()
                got += self._calls_of.get(m, ())
                for p in self._preds[m]:
                    if p not in seen:
                        seen.add(p)
                        todo.append(p)
            self._spend(len(seen))
            got = self._backs[n] = list(dict.fromkeys(got))
        return got

    def _spend(self, steps: int) -> None:
        self._left -= steps
        if self._left < 0:
            raise _TooLarge

    def _arrive(self, known: _Sets, sets: dict[int, tuple[int, bool]],
                stops: frozenset[int], starts: tuple[tuple[int, int], ...],
                top: bool) -> dict[int, int]:
        """The facts (bits) that ways from ``starts`` ((node, facts)) bring
        to each fork; a way ends at a node of ``stops``, or where it leads
        to no test of the variable any more. A
        `return` goes back to its own call; one of a call under way at the
        first step, to any call it may be of, or ends the story (``top``).
        Each called label is read once, its facts those it is called with
        (_BEFORE) and those it sets itself."""
        skip, succ = self._skip, self._succ
        # A call with no line that sets it and no test of it gives back
        # what it is given (nor has it a menu that a chain may follow, as
        # one leads to such a line).
        inside, leading = known.inside, known.leading
        # A context is None (the ways themselves) or a called label.
        facts: dict[int | None, dict[int, int]] = {None: {}}
        gives: dict[int, int] = {}
        users: dict[int, set[tuple[int | None, int]]] = {}
        todo: deque[tuple[int | None, int]] = deque()

        def put(ctx: int | None, node: int, more: int) -> None:
            node = skip[node]
            if node < 0 or not more or not leading[node]:
                return
            have = facts[ctx].get(node, 0)
            if have | more != have:
                facts[ctx][node] = have | more
                todo.append((ctx, node))

        for node, first in starts:
            put(None, node, first)
        spent = 0
        while todo:
            ctx, n = todo.popleft()
            spent += 1
            if spent >= 1000:
                self._spend(spent)
                spent = 0
            if n in stops:
                continue
            got = facts[ctx][n]
            if self._is_return[n]:
                if ctx is None:
                    if not top:
                        for call in self._back_to(n):
                            put(None, call + 1, got)
                elif gives.get(ctx, 0) | got != gives.get(ctx, 0):
                    gives[ctx] = gives.get(ctx, 0) | got
                    todo.extend(users[ctx])
                continue
            if n in self._callees:
                entries = self._callees[n]
                after = got if not entries else 0
                for entry in entries:
                    if not inside[entry]:
                        if self._may_return[entry]:
                            after |= got
                        continue
                    if entry not in facts:
                        facts[entry] = {}
                        users[entry] = set()
                        put(entry, entry, _BEFORE)
                    users[entry].add((ctx, n))
                    after |= _through(gives.get(entry, 0), got)
                put(ctx, n + 1, after)
                continue
            one = sets.get(n)
            if one is not None:
                got = got | one[0] if one[1] else one[0]
            for m in succ[n]:
                put(ctx, m, got)
        self._spend(spent)
        # What each called label was called with, through the calls inside
        # one another.
        brought: dict[int | None, int] = {ctx: 0 for ctx in facts}
        brought[None] = _BEFORE
        changed = True
        while changed:
            changed = False
            for entry, sites in users.items():
                more = brought[entry]
                for ctx, n in sites:
                    if brought[ctx]:
                        more |= _through(facts[ctx][n], brought[ctx])
                if more != brought[entry]:
                    brought[entry], changed = more, True
        out: dict[int, int] = {}
        for ctx, at in facts.items():
            if brought[ctx]:
                for n, got in at.items():
                    if n in self._record_at:
                        out[n] = out.get(n, 0) | _through(got, brought[ctx])
        return out

    def _ways(self, var: str, stops: frozenset[int], first: int | None,
              want: int, sets: bool = True) -> int:
        """The facts at the fork ``want`` (a test of ``var``, or a menu
        that leads to a line setting it) on the ways (_arrive) from the
        choice ``first`` (_BEFORE: the variable as it was there), or from
        the story's start (None: its default); 0 when none comes there.
        ``sets`` False asks only whether one does."""
        key = (var if sets else None, stops, first)
        got = self._cache.get(key) if sets else None
        if got is None:
            known = self._vars[var]
            assert known is not None
            starts = (((first, _BEFORE),) if first is not None else
                      tuple((n, _START) for n in self._starts))
            got = self._arrive(known, known.at if sets else {}, stops,
                               starts, first is None)
            if sets:
                self._cache[key] = got
        return got.get(want, 0)

    def _always(self, fork: int, at: int) -> bool:
        """Whether every way from the start to ``at`` passes ``fork``."""
        if self._always_passed is None:
            self._always_passed = {}   # none, when it is too large
            self._always_passed = self._passed()
        return fork in self._bit \
            and bool(self._always_passed.get(at, 0) >> self._bit[fork] & 1)

    def _passed(self) -> dict[int, int]:
        """The menus every way from the story's start to each fork passes,
        as bits (``_bit``): read as _arrive reads ways, each called label
        once."""
        skip, succ = self._skip, self._succ
        masks: dict[int | None, dict[int, int]] = {None: {}}
        gives: dict[int, int] = {}
        users: dict[int, set[tuple[int | None, int]]] = {}
        todo: deque[tuple[int | None, int]] = deque()

        def put(ctx: int | None, node: int, mask: int) -> None:
            node = skip[node]
            if node < 0:
                return
            have = masks[ctx].get(node)
            if have is None or have & mask != have:
                masks[ctx][node] = mask if have is None else have & mask
                todo.append((ctx, node))

        for n in self._starts:
            put(None, n, 0)
        spent = 0
        while todo:
            ctx, n = todo.popleft()
            spent += 1
            if spent >= 1000:
                self._spend(spent)
                spent = 0
            mask = masks[ctx][n]
            if self._is_return[n]:
                if ctx is not None:
                    have = gives.get(ctx)
                    if have is None or have & mask != have:
                        gives[ctx] = mask if have is None else have & mask
                        todo.extend(users[ctx])
                continue
            if n in self._callees:
                entries = self._callees[n]
                if not entries:
                    put(ctx, n + 1, mask)
                for entry in entries:
                    if entry not in masks:
                        masks[entry] = {}
                        users[entry] = set()
                        put(entry, entry, 0)
                    users[entry].add((ctx, n))
                    if entry in gives:
                        put(ctx, n + 1, mask | gives[entry])
                continue
            if n in self._bit:
                mask |= 1 << self._bit[n]
            for m in succ[n]:
                put(ctx, m, mask)
        self._spend(spent)
        brought: dict[int | None, int] = {None: 0}
        changed = True
        while changed:
            changed = False
            for entry, sites in users.items():
                for ctx, n in sites:
                    if ctx not in brought:
                        continue
                    mask = brought[ctx] | masks[ctx][n]
                    have = brought.get(entry)
                    if have is None or have & mask != have:
                        brought[entry] = mask if have is None \
                            else have & mask
                        changed = True
        out: dict[int, int] = {}
        for ctx, at in masks.items():
            for n, mask in at.items():
                if ctx in brought and n in self._record_at:
                    mask |= brought[ctx]
                    out[n] = out[n] & mask if n in out else mask
        return out

    # -- one variable ------------------------------------------------------

    def _sets_of(self, var: str, sets: list[Assignment]) -> _Sets | None:
        """Where the story sets ``var``, None when the converter cannot
        say: a value that is no literal, a line the program does not hold
        or one that may run at any time. A line no way of the story comes
        to (a scene only a gallery replays) sets nothing."""
        if var in self._vars:
            return self._vars[var]
        self._vars[var] = None
        out = _Sets(gives=[(UNKNOWN, None), (UNKNOWN, None)])
        starts = [a for a in sets if a.op in ("default", "define")]
        if len(starts) > 1:
            return None
        if starts:
            out.gives[1] = (starts[0].literal(), starts[0].source)
            if out.gives[1][0] is UNKNOWN:
                return None
        for a in sets:
            if a.op in ("default", "define"):
                continue
            strong = self._sources.get(a.source, [])
            weak = [n for n, source in self._loose.get(var, ())
                    if source == a.source]
            if not strong and not weak:
                if (var, a.source) in self._replayed:
                    continue
                at = self._labels.get(a.scope or "")
                if at is None or self._story[at] or self._any_time[at]:
                    return None
                continue
            nodes = [n for n in strong + weak
                     if self._story[n] or self._any_time[n]]
            if any(self._any_time[n] for n in nodes):
                return None
            if not nodes:
                continue
            value = a.literal()
            if value is UNKNOWN:
                return None
            bit = 1 << len(out.gives)
            out.gives.append((value, a.source))
            for n in nodes:
                out.at[n] = (bit, n not in strong)
        ends = [*out.at, *self._tests.get(var, ())]
        out.inside = self._leading_to(ends, False)
        out.leading = self._leading_to(self._tests.get(var, ()), True)
        self._vars[var] = out
        return out

    def _holders(self, nodes: Iterable[int]) -> list[int]:
        """The menus one choice of which holds one of ``nodes`` (every way
        to it passes that choice), then those a way back from it meets
        first, the innermost first."""
        above, root = self._dominators(), len(self._succ)
        nodes = list(nodes)
        found: dict[int, int] = {}
        for n in nodes:
            depth, m, chain = 0, n, []
            while 0 <= m < root and depth <= root:
                if m in self._alt_of:
                    chain.append(self._alt_of[m][0])
                m, depth = above[m], depth + 1
            for k, fork in enumerate(chain):
                found[fork] = max(found.get(fork, 0), len(chain) - k)
        out = sorted(found, key=lambda fork: (-found[fork], -fork))
        for n in nodes:
            seen, todo = {n}, [n]
            while todo and len(out) < TRIED_MAX:
                m = todo.pop()
                for p in (*self._preds[m], *self._calls_of.get(m, ())):
                    if p in seen:
                        continue
                    seen.add(p)
                    if p in self._alt_of and self._usable(self._alt_of[p][0]):
                        if self._alt_of[p][0] not in out:
                            out.append(self._alt_of[p][0])
                    else:
                        todo.append(p)
            self._spend(len(seen))
        return [fork for fork in out if self._usable(fork)][:TRIED_MAX]

    def _usable(self, fork: int) -> bool:
        """Whether a chain may follow the menu at ``fork``: a menu's or a
        screen's choice that every way through it picks at."""
        record = self._record_at.get(fork)
        return record is not None and record.condition is None \
            and record.parse_reason is None and record.skip_reason is None \
            and len(record.choices) == len(self._alts[fork]) \
            and len(self._succ[fork]) == len(self._alts[fork])

    # -- a tie -------------------------------------------------------------

    def reads_default(self, record: Any, var: str, sets: list[Assignment]
                      ) -> bool:
        """Whether every way to the chain ``record`` comes there before
        any line sets ``var``, which has a `default`, and a choice sets it
        elsewhere."""
        at = self._menu_at.get(id(record))
        if at is None or not self._story[at] or self._any_time[at]:
            return False
        try:
            known = self._sets_of(var, sets)
            return known is not None and known.gives[1][1] is not None \
                and self._ways(var, frozenset(), None, at) == _START \
                and bool(self._holders(known.at))
        except _TooLarge:
            return False

    def tie(self, record: Any, var: str, sets: list[Assignment],
            arm_of: Callable[[Any], int]
            ) -> tuple[ChoiceTree, dict[str, Any] | None] | None:
        """The menu whose choices decide the chain ``record``'s arm, as
        conditions._followed gives it: its ChoiceTree and where the value
        the choices that set nothing keep came from; None when none is
        proven."""
        at = self._menu_at.get(id(record))
        if at is None or not self._story[at] or self._any_time[at]:
            return None
        try:
            return self._tie(at, var, sets, arm_of)
        except _TooLarge:
            return None

    def _tie(self, at: int, var: str, sets: list[Assignment],
             arm_of: Callable[[Any], int]
             ) -> tuple[ChoiceTree, dict[str, Any] | None] | None:
        known = self._sets_of(var, sets)
        if known is None or not known.at:
            return None

        def arms(facts: int) -> set[int] | None:
            """The arms the values of ``facts`` take; None when one is
            not known."""
            values = [value for value, _s in _given(known, facts)]
            return None if any(value is UNKNOWN for value in values) \
                else {arm_of(value) for value in values}

        facts = self._ways(var, frozenset(), None, at)
        if not facts:
            return None
        taken = arms(facts)
        if taken is None or len(taken) < 2:
            return None
        for fork in self._holders(n for n, (bit, _w) in known.at.items()
                                  if bit & facts):
            if fork == at or not self._always(fork, at):
                continue
            before = self._ways(var, frozenset(), None, fork)
            ways = self._choices(fork, at, var, frozenset({fork}), _BEFORE,
                                 lambda got: arms(_through(got, before)))
            if ways is None:
                continue
            leaves = list(_leaves(ways))
            if len({arm_of(self._value(known, w.facts, before))
                    for w in leaves}) < 2:
                continue
            return (self._tree(fork, ways, known, before),
                    _start(known, leaves, before))
        return None

    def check(self, record: Any, var: str, sets: list[Assignment],
              tree: ChoiceTree) -> tuple[str, set[int], str]:
        """What the story's ways say of the tie ``tree`` that
        conditions._followed gives the chain ``record``
        (kinetic_extract.tie_checks)."""
        if self._checks is None:
            from .tie_checks import TieChecks
            self._checks = TieChecks(self)
        return self._checks.check(record, var, sets, tree)

    def _choices(self, fork: int, at: int, var: str, stops: frozenset[int],
                 before: int, arms: Callable[[int], set[int] | None]
                 ) -> list[_Way] | None:
        """What each choice of the menu at ``fork`` leaves for the test at
        ``at``: its facts, or those of the choices of one menu every way
        on from it passes; None when a choice leaves more than one arm.
        ``before`` the facts at the menu; ``stops`` this menu and those it
        is inside."""
        out: list[_Way] = []
        for k, alt in enumerate(self._alts[fork]):
            got = self._ways(var, stops, alt, at)
            if not got:
                out.append(_Way(0))
                continue
            facts = _through(got, before)
            taken = arms(facts)
            if taken is None:
                return None
            if len(taken) == 1:
                out.append(_Way(facts))
                continue
            known = self._vars[var]
            assert known is not None
            for inner in self._holders(n for n, (bit, _w) in known.at.items()
                                       if bit & got):
                if inner in stops \
                        or not self._only_from(inner, fork, k, stops, var) \
                        or self._ways(var, stops | {inner}, alt, at, False):
                    continue
                there = self._ways(var, stops, alt, inner)
                ways = self._choices(inner, at, var, stops | {inner},
                                     _through(there, before), arms)
                if ways is not None:
                    out.append(_Way(0, inner=(inner, ways)))
                    break
            else:
                return None
        return out

    def _only_from(self, inner: int, fork: int, k: int,
                   stops: frozenset[int], var: str) -> bool:
        """Whether the story comes to the menu ``inner`` after choice ``k``
        of ``fork`` alone."""
        return self._always(fork, inner) \
            and not any(self._ways(var, stops, alt, inner)
                        for j, alt in enumerate(self._alts[fork]) if j != k)

    def _value(self, known: _Sets, facts: int, before: int) -> Any:
        return _given(known, _through(facts, before))[0][0]

    def _tree(self, fork: int, ways: list[_Way], known: _Sets, before: int
              ) -> ChoiceTree:
        values: list[Any] = []
        nested: list[ChoiceTree | None] = []
        for way in ways:
            nested.append(None if way.inner is None else self._tree(
                way.inner[0], way.inner[1], known, before))
            values.append(NEVER if not way.facts else
                          self._value(known, way.facts, before))
        return ChoiceTree(self._record_at[fork], values, nested)


def _through(gives: int, brought: int) -> int:
    """The facts past a stretch that gives ``gives``, come to with
    ``brought``: _BEFORE stands for what was brought."""
    return gives & ~_BEFORE | brought if gives & _BEFORE else gives


def _given(known: _Sets, facts: int) -> list[tuple[Any, str | None]]:
    """The (value, source) of each bit of ``facts``."""
    return [one for k, one in enumerate(known.gives) if facts >> k & 1]


def _leaves(ways: list[_Way]) -> Iterable[_Way]:
    for way in ways:
        if way.inner is not None:
            yield from _leaves(way.inner[1])
        elif way.facts:
            yield way


def _start(known: _Sets, leaves: list[_Way], before: int
           ) -> dict[str, Any] | None:
    """conditions.ChainCondition.start: the value a choice that sets
    nothing keeps, when lines of the story before the menu gave it; None
    when no choice keeps one, only the `default` gives it, or the ways
    leave several."""
    if not any(way.facts & _BEFORE for way in leaves):
        return None
    given = _given(known, before)
    resets = [source for _v, source in given[1 if before & _START else 0:]]
    first = given[0][0]
    if not resets or any(type(v) is not type(first) or v != first
                         for v, _s in given):
        return None
    return {"value": first, "resets": resets,
            "default": known.gives[1][1] if before & _START else None}


def _passed_by(op: Any, record: Any) -> bool:
    """Whether Ren'Py may go past a menu with no pick: each choice used up
    once taken, or none offered as every one has a test."""
    return op.falls_through or (
        record.condition is None and bool(record.choice_tests)
        and all(record.choice_tests))


def _block_sets(code: str) -> list[tuple[str, int, bool]]:
    """The plain variables a block's Python sets: (name, line, whether only
    a gallery's replay runs it)."""
    try:
        lines = [line for line in code.split("\n") if line.strip()]
        lead = min((len(line) - len(line.lstrip()) for line in lines),
                   default=0)
        tree = ast.parse("\n".join(line[lead:]
                                   for line in code.split("\n")))
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return []
    out: list[tuple[str, int, bool]] = []

    def visit(node: ast.AST, replayed: bool) -> None:
        if isinstance(node, (ast.Name, ast.Attribute)) \
                and isinstance(node.ctx, ast.Store):
            name = conditions._variable(node)[0]
            if name is not None:
                out.append((name, node.lineno, replayed))
        if isinstance(node, ast.If):
            for child in node.body:
                visit(child, replayed or conditions.replay_only(node.test))
            for child in node.orelse:
                visit(child, replayed)
            return
        for child in ast.iter_child_nodes(node):
            visit(child, replayed)

    visit(tree, False)
    return out
