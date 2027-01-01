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

A value an arm of an `if` sets, a counter and a part of a dictionary
(conditions.item_name) are read on the ways too (docs/plan.md Phase 69 item
5b): on them an `if` that sets the variable takes only the arms the values
its own variable has there allow (Ties._arms_from), a counter's line adds
to what was there (_Sets.more), and past a line that may set any part of
the dictionary its parts are not known (_Sets.lost). Such a test may have
one arm on every way (Ties.arms), or follow a chain the reader is asked at
(Ties.asked).

Anything it cannot follow leaves the test as it was: a value that is no
literal, a line that sets the variable in a place the program does not
hold, a scene the game's own code or a screen the story never shows may
run at any time, a menu Ren'Py may pass by (each choice used up or on a
condition), a story too large (STEPS_MAX).
"""

from __future__ import annotations

import ast
import heapq
import re
from collections import deque
from collections.abc import Callable, Collection, Iterable
from dataclasses import dataclass, field
from typing import Any

from . import conditions
from .conditions import NEVER, UNKNOWN, Assignment, ChoiceTree
from .flow import (COPIES, _post_dominators, _program, called_after,
                   handed_starts, other_starts)
from .parser import FileParse

# How many steps all the tests' ways may take together before the rest
# are left as they were: a count, so a story reads the same every time.
STEPS_MAX = 30_000_000
# How many menus are tried for one test, and for one choice of a menu.
TRIED_MAX = 16
# Labels Ren'Py runs before the story starts.
_BEFORE_START = ("splashscreen", "before_main_menu", "main_menu")
# How many steps the ways whose arms the values decide may take besides
# (docs/plan.md Phase 69 item 5b): those of all the ties and as many of the
# tests besides, and one's, a variable left after so many that needed more.
# How many values a counter may have on them and how often one may grow at
# a place, before it is not known, and how many tests may be read to know
# one test's arms.
MORE_STEPS_MAX = 8_000_000
ASK_STEPS_MAX = 300_000
GIVEN_UP = 2
VALUES_MAX = 300
GROWS_MAX = 24
DEEP_MAX = 8
# Fact bits: what the variable was at the way's first step, its default,
# then one for each line that sets it and each value a counter's lines
# make of those.
_BEFORE = 1
_START = 2
# How many steps back from a test on `_return` what gave it is looked for.
LAST_MAX = 400
# A `return _return` leaves it as it was.
KEPT = object()
_TAKES_RETURN_RE = re.compile(
    r"\s*\$?\s*([\w.]+)\s*=\s*\(?_return\)?\s*")
# A line of a screen that may keep one of its buttons from the reader.
_MAY_HIDE_RE = re.compile(
    r"^(?:if|elif|else|for|showif|use)\b|\bsensitive\b|\bIf\s*\(")


class _TooLarge(Exception):
    """STEPS_MAX is used up."""


@dataclass
class _Sets:
    """The lines that set one variable: ``at``, node -> (its bits, whether
    the lines may not run: those in a block the walk does not read), and
    what each bit gives, (value, source). ``inside``: the nodes with
    such a line or a test of the variable on a way on from them in the
    same call or one it makes; ``leading``: those with a test of it on any
    way on (Ties._leading_to). A counter's lines are in ``adds``, node ->
    the number each adds, and ``more`` has the bits that stand for what
    the variable was at the first step and so much more (_BEFORE: 0 more).
    ``lost``: the nodes past a line that may set a dictionary's part to
    anything; ``left_out``: the values of lines no way of the story comes
    to, a gallery's aside. ``clouds``: the nodes that, come to, leave the
    variable anything, where lines that set it in a way the converter does
    not read may have run; a line or a call that does is in ``at``, its
    value UNKNOWN. ``unseen``: why it is so past each call whose label the
    converter does not read (Ties.unseen). ``partly``: whether it has any
    such value, which a variable with none is not asked (_lost_at)."""

    at: dict[int, tuple[int, bool]] = field(default_factory=dict)
    gives: list[tuple[Any, str | None]] = field(default_factory=list)
    inside: bytearray = field(default_factory=bytearray)
    leading: bytearray = field(default_factory=bytearray)
    adds: dict[int, int] = field(default_factory=dict)
    more: dict[int, int] = field(default_factory=lambda: {0: 0})
    lost: bytearray | None = None
    left_out: list[Any] = field(default_factory=list)
    clouds: set[int] = field(default_factory=set)
    unseen: dict[int, str] = field(default_factory=dict)
    partly: bool = False
    _bits: dict[tuple[str, Any], int] = field(default_factory=dict)
    _sums: dict[tuple[int, int], int] = field(default_factory=dict)
    _mores: int = _BEFORE

    def past(self, n: int, facts: int) -> int:
        """The facts after the line at the node ``n``, if it sets it."""
        one = self.at.get(n)
        if one is not None:
            return facts | one[0] if one[1] else one[0]
        return self.plus(facts, self.adds[n]) if n in self.adds else facts

    def through(self, gives: int, brought: int) -> int:
        """The facts past a stretch that gives ``gives``, come to with
        ``brought``, which _BEFORE stands for."""
        if len(self.more) == 1:
            return gives & ~_BEFORE | brought if gives & _BEFORE else gives
        out = gives & ~self._mores
        for bit in _bits(gives & self._mores):
            out |= self.plus(brought, self.more[bit])
        return out

    def plus(self, facts: int, by: int) -> int:
        """``facts`` with every value ``by`` more."""
        if not by:
            return facts
        got = self._sums.get((facts, by))
        if got is None:
            got = 0
            for bit in _bits(facts):
                value = self.gives[bit][0]
                got |= 1 << (
                    self._bit("more", self.more[bit] + by)
                    if bit in self.more else
                    self._bit("value", value + by)
                    if type(value) is int else self._bit("any", None))
            self._sums[facts, by] = got
        return got

    def unknown(self) -> int:
        """The fact that the variable may be anything."""
        return 1 << self._bit("any", None)

    def itself(self) -> int:
        """The same for a call of the label it is in (Ties.unseen)."""
        return 1 << self._bit("itself", None)

    def _bit(self, kind: str, value: Any) -> int:
        if kind == "more" and not value:
            return 0
        if kind != "any" and len(self._bits) >= VALUES_MAX \
                and (kind, value) not in self._bits:
            kind, value = "any", None
        bit = self._bits.get((kind, value))
        if bit is None:
            bit = self._bits[kind, value] = len(self.gives)
            self.gives.append((value if kind == "value" else UNKNOWN, None))
            if kind == "more":
                self.more[bit] = value
                self._mores |= 1 << bit
        return bit


@dataclass(eq=False)
class _From:
    """Where ways start, to ask what each `if` on them reads: the choice
    ``first`` of the menu ``fork``, no way passing ``stops`` again, come to
    on the ways of ``outer``; the story's start with none of them."""

    first: int | None = None
    stops: frozenset[int] = frozenset()
    fork: int = -1
    outer: "_From | None" = None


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
                 start_label: str | None = None,
                 name_sets: conditions.NameSets | None = None) -> None:
        """``name_sets``: where a variable may be set by its name, one of
        which is not known on any way."""
        ops, labels = _program(parses, sets=True, assigns=True)
        self._parses = parses
        self._name_sets = name_sets or conditions.NameSets()
        self._places: Any = None
        self._alone: bytearray | None = None
        self._left = STEPS_MAX
        self._sliced = start_label is not None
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
        # Those of the chains on one variable, and which of the arms
        # written each is.
        self._conds: dict[int, tuple[str, list[Any]]] = {}
        self._arm_ids: dict[int, list[int]] = {}
        self._alts: dict[int, list[int]] = {}
        # The variables a known `return` may give a value (taken_back).
        self._from_return: dict[str, bool] = {}
        # What gave `_return` at a node (last_given).
        self._last: dict[int, frozenset[int] | None] = {}
        # The labels whose `return`s come of a challenge (returned).
        self._challenged: set[int] | None = None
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
        # The end of a `while` block, which may be read again.
        again.update((op.alt_ends[0], n) for n, op in enumerate(ops)
                     if op.kind == "fork"
                     and re.match(r"while\b", op.statement))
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
                        self._arm_ids[n] = list(
                            record.condition.kept or range(len(nexts)))
                        if record.condition.named is None:
                            self._conds[n] = (record.condition.variable,
                                              list(record.condition.tests))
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
        # The lines each such block is written on, by file.
        self._blocks: dict[str, list[tuple[int, int, int]]] = {}
        self._read_sets(parses)
        self._labels = labels
        self._assigned = conditions.with_fields(
            conditions.by_variable([a for _rel, parsed in parses
                                    for a in parsed.assignment_scan]),
            [a for _rel, parsed in parses for a in parsed.attribute_sets])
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
        # What a story begun at a `--label` may have run before it.
        self._earlier = None if start_label is None else self._closure(
            [labels[name] for name in ("start", *(
                name for name, _source in other_starts(parses, labels)))
             if name in labels], (start,))
        # What may run at any time: the scenes the game's code or an
        # unshown screen's button goes to, and the labels before the start.
        loose = [labels[name] for name in _BEFORE_START if name in labels]
        # The last again, those the story comes to as well among them: what
        # they set a persistent field to is kept for the story.
        self._at_launch = self._closure(loose)
        self._sent: list[int] = []
        gallery: frozenset[str] = frozenset().union(
            *(p.gallery_labels for _r, p in parses))
        for _rel, parsed in parses:
            for steps, _uses in parsed.screens.values():
                loose += [labels[step.target] for step in steps
                          if step.target in labels
                          and step.target.split(".")[0] not in gallery]
        if start_label is None and start is not None:
            # The scenes the game's own code goes to.
            self._sent = [labels[one.label]
                          for one in handed_starts(parses, labels)]
            loose += self._sent
            reached = bytearray(self._story)
            for name in called_after(ops, labels, reached):
                loose.append(labels[name])
                self._sent.append(labels[name])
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
        self._gallery = gallery
        # What the values allow (docs/plan.md Phase 69 item 5b): the ways'
        # starts, the arms each `if` may take on the ways from one, those
        # being worked out, what was worked out while one of them was not
        # known yet, and how often that was so.
        self._more_left = {"ties": MORE_STEPS_MAX, "tests": MORE_STEPS_MAX}
        self._too_large: dict[tuple[str, str], int] = {}
        self._start = _From()
        self._froms: dict[tuple[Any, ...], _From] = {}
        self._open: set[tuple[_From | None, str]] = set()
        self._draft: dict[tuple[Any, ...], Any] = {}
        self._cuts = 0
        self._sure: dict[tuple[_From, int], frozenset[int] | None] = {}
        self._parts: dict[str, frozenset[int]] = {}
        self._holder: list[int] | None = None
        self._label_at: list[int] | None = None
        self._to_label: dict[int, list[int]] = {}
        self._place: list[int] | None = None
        self._still: dict[frozenset[int], bytearray] = {}
        # The story's calls of a label the scripts do not hold, of one whose
        # name cannot be told, and of one being read (Ties.unseen); what
        # each label reads (_read_in).
        again = parses[0][1].again if parses else None
        itself = again.itself if again is not None else frozenset()
        calls = [n for n in self._callees if self._story[n]]
        self._missing = [n for n in calls if ops[n].target is not None
                         and ops[n].target not in labels]
        self._untold = [n for n in calls if ops[n].target is None
                        and labels.keys().isdisjoint(
                            [*ops[n].candidates, *ops[n].made])]
        self._passed_over = [n for n in calls if ops[n].source in itself
                             and self._callees[n]]
        self._inner: dict[int, bytearray] = {}
        self._own: dict[int, bool] = {}
        self._past_call: dict[int, bytearray] = {}

    def places(self) -> Any:
        """Where the values any test reads may change
        (kinetic_extract.value_places)."""
        if self._places is None:
            from .value_places import Places
            texts = [head for heads in self._heads.values()
                     for head in heads if head]
            texts += [head for _rel, parsed in self._parses
                      for record in parsed.menus
                      if record.condition is not None
                      for head in record.condition.written]
            self._places = Places(self, self._parses, self._assigned, set(
                re.findall(r"[A-Za-z_]\w*", " ".join(texts))))
        return self._places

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
            self._blocks.setdefault(rel, []).append((
                event.code_line,
                event.code_line + (event.text or "").count("\n"), n))
            for var, line, replayed in _block_sets(event.text or ""):
                source = f"{rel}:{event.code_line + line - 1}"
                if replayed:
                    self._replayed.add((var, source))
                else:
                    self._loose.setdefault(var, []).append((n, source))

    def _closure(self, roots: Iterable[int], stops: Collection[Any] = ()
                 ) -> bytearray:
        """Every node the roots lead to, into calls and past them, no way
        going past one of ``stops``."""
        seen = bytearray(len(self._succ))
        todo = [n for n in roots if n not in stops]
        for n in todo:
            seen[n] = 1
        while todo:
            n = todo.pop()
            for m in (*self._succ[n], *self._callees.get(n, ())):
                if not seen[m] and m not in stops:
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

    def copied(self, node: int) -> bool:
        """Whether a node is in a copy of a label called again
        (kinetic_extract.called_again)."""
        return node < len(self._ops) and self._parses[
            self._ops[node].file][1].relname.endswith(COPIES)

    def by_itself(self) -> bytearray:
        """The nodes the story comes to in no call; not worked out (all 0)
        where no label is copied, as only what a copy leads to is asked."""
        if self._alone is None:
            self._alone = bytearray(len(self._succ))
            todo = list(self._starts) if any(
                parsed.relname.endswith(COPIES)
                for _rel, parsed in self._parses) else []
            while todo:
                n = todo.pop()
                if not self._alone[n]:
                    self._alone[n] = 1
                    todo += self._succ[n]
        return self._alone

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
                        or kind == "goto" and self._ops[n].statement \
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
            before = self._preds[n]
            if n in self._calls_of:
                before = before + self._calls_of[n]
            if past and n and n - 1 in self._callees:
                for entry in self._callees[n - 1]:
                    before = before + self._ends_of(entry)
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

    def _arrive(self, known: _Sets, plain: bool,
                stops: frozenset[int], starts: tuple[tuple[int, int], ...],
                top: bool, var: str = "", frm: _From | None = None
                ) -> dict[int, int]:
        """The facts (bits) that ways from ``starts`` ((node, facts)) bring
        to each fork; a way ends at a node of ``stops``, or where it leads
        to no test of the variable any more. A
        `return` goes back to its own call; one of a call under way at the
        first step, to any call it may be of, or ends the story (``top``).
        Each called label is read once, its facts those it is called with
        (_BEFORE) and those it sets itself. ``plain`` leaves the lines
        that set it out. With ``frm`` a way takes only the arms of an `if`
        that the values allow there (_arms_from, _own_arms)."""
        skip, succ = self._skip, self._succ
        # A call with no line that sets it and no test of it gives back
        # what it is given (nor has it a menu that a chain may follow, as
        # one leads to such a line).
        inside, leading = known.inside, known.leading
        moves = {} if plain else known.at
        adds = {} if plain else known.adds
        clouds = frozenset() if plain else known.clouds
        itself = known.itself() if self._passed_over and known.unseen else 0
        parts = frozenset() if frm is None else self._parting(var, known)
        # A counter's nodes are read by their place in the story, so that a
        # place where ways meet is read once all of them are there.
        order = self._order() if adds else None
        # A context is None (the ways themselves) or a called label.
        facts: dict[int | None, dict[int, int]] = {None: {}}
        gives: dict[int, int] = {}
        users: dict[int, set[tuple[int | None, int]]] = {}
        todo: deque[tuple[int | None, int]] = deque()
        placed: list[tuple[int, int, int]] = []
        grown: dict[tuple[int | None, int], int] = {}

        def put(ctx: int | None, node: int, more: int) -> None:
            node = skip[node]
            if node < 0 or not more or not leading[node]:
                return
            if node in clouds:
                more = known.unknown()
            have = facts[ctx].get(node, 0)
            if have | more == have:
                return
            if adds:
                # A counter a loop raises again and again is not known.
                grown[ctx, node] = grown.get((ctx, node), 0) + 1
                if grown[ctx, node] > GROWS_MAX:
                    more = known.unknown()
                    if have | more == have:
                        return
            facts[ctx][node] = have | more
            if order is None:
                todo.append((ctx, node))
            else:
                heapq.heappush(placed, (order[node], node,
                                        -1 if ctx is None else ctx))

        for node, first in starts:
            put(None, node, first)
        spent = 0
        while todo or placed:
            if order is None:
                ctx, n = todo.popleft()
            else:
                _at, n, called = heapq.heappop(placed)
                ctx = None if called < 0 else called
            spent += 1
            if spent >= 1000:
                self._spend(spent)
                spent = 0
            if n in stops:
                continue
            got = facts[ctx][n]
            if self._is_return[n]:
                if n in moves:
                    got = known.past(n, got)   # what it returns
                if ctx is None:
                    if not top:
                        for call in self._back_to(n):
                            put(None, call + 1, got)
                elif gives.get(ctx, 0) | got != gives.get(ctx, 0):
                    gives[ctx] = gives.get(ctx, 0) | got
                    if order is None:
                        todo.extend(users[ctx])
                    else:
                        for of, call in users[ctx]:
                            heapq.heappush(placed, (
                                order[call], call, -1 if of is None else of))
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
                    back = known.through(gives.get(entry, 0), got)
                    if itself and self._own_name(n, entry):
                        # A name not told is not taken to be that of the
                        # label the call is in.
                        back &= ~itself
                    after |= back
                put(ctx, n + 1, known.past(n, after)
                    if n in moves and after else after)
                continue
            if n in moves or n in adds:
                got = known.past(n, got)
            if frm is not None and n in self._conds:
                own = n in parts and self._conds[n][0] == var
                if own and not plain:
                    for m, some in self._own_arms(
                            n, var, known, got, ctx is None, frm):
                        put(ctx, m, some)
                    continue
                if n in parts:
                    self._spend(spent)
                    spent = 0
                    allowed = self._arms_from(frm, n)
                    if allowed is not None:
                        for k in allowed:
                            put(ctx, self._alts[n][k], got)
                        continue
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
                        more |= known.through(facts[ctx][n], brought[ctx])
                if more != brought[entry]:
                    brought[entry], changed = more, True
        out: dict[int, int] = {}
        for ctx, at in facts.items():
            if brought[ctx]:
                for n, got in at.items():
                    if n in self._record_at:
                        out[n] = out.get(n, 0) \
                            | known.through(got, brought[ctx])
        return out

    def _ways(self, var: str, stops: frozenset[int], first: int | None,
              want: int, sets: bool = True, frm: _From | None = None) -> int:
        """The facts at the fork ``want`` (a test of ``var``, or a menu
        that leads to a line setting it) on the ways (_arrive) from the
        choice ``first`` (_BEFORE: the variable as it was there), or from
        the story's start (None: its default); 0 when none comes there.
        ``sets`` False asks only whether one does. ``frm``, where the
        values allow only some arms of an `if` on them (it has ``stops``
        and ``first``; docs/plan.md Phase 69 item 5b)."""
        known = self._vars[var]
        assert known is not None
        if frm is not None and not self._parting(var, known):
            frm = None   # every arm of an `if` leaves it as it was
        key: tuple[Any, ...] = (
            (var if sets else None, stops, first) if frm is None
            else (var, frm, sets))
        got = self._cache.get(key) if sets or frm is not None else None
        if got is None and key in self._draft:
            got = self._draft[key]
            self._cuts += 1
        if got is None:
            starts = (((first, _BEFORE),) if first is not None else
                      tuple((n, _START) for n in self._starts))
            cuts = self._cuts
            if frm is not None:
                self._open.add((frm, var))
            got = self._arrive(known, not sets, stops, starts,
                               first is None, var, frm)
            self._open.discard((frm, var))
            if self._cuts != cuts:
                self._draft[key] = got
            elif sets or frm is not None:
                self._cache[key] = got
        facts = got.get(want, 0)
        return known.unknown() if facts and sets and known.lost is not None \
            and known.lost[want] else facts

    # -- the arms the values allow (docs/plan.md Phase 69 item 5b) ----------

    def _order(self) -> list[int]:
        """Each node's place in an order that has every way's nodes one
        after another, a loop's way back aside, and a called label's
        before what comes after the call."""
        if self._place is None:
            place = [0] * len(self._succ)
            seen = bytearray(len(self._succ))
            at = len(self._succ)
            for root in [*self._starts, *range(len(self._succ))]:
                if seen[root]:
                    continue
                seen[root] = 1
                todo = [(root, iter((*self._succ[root],
                                     *self._callees.get(root, ()))))]
                while todo:
                    n, nexts = todo[-1]
                    for m in nexts:
                        if not seen[m]:
                            seen[m] = 1
                            todo.append((m, iter((
                                *self._succ[m], *self._callees.get(m, ())))))
                            break
                    else:
                        todo.pop()
                        at -= 1
                        place[n] = at
            self._place = place
        return self._place

    def _holders_of(self, n: int) -> Iterable[int]:
        """The forks one arm or choice of which the node ``n`` is written
        in, the innermost first."""
        if self._holder is None:
            held = [-1] * len(self._ops)
            for fork, op in enumerate(self._ops):
                if op.kind == "fork":
                    for lo, end in zip(op.alts, op.alt_ends):
                        held[lo:end + 1] = [fork] * (end + 1 - lo)
            self._holder = held
        while n < len(self._holder) and self._holder[n] >= 0:
            n = self._holder[n]
            yield n

    def _label_of(self, n: int) -> int:
        """The label the node ``n`` is written in; -1 before any."""
        if self._label_at is None:
            at = -1
            self._label_at = []
            for m, op in enumerate(self._ops):
                at = m if op.kind == "label" else at
                self._label_at.append(at)
                if op.kind in ("jump", "call") and op.target is not None:
                    self._to_label.setdefault(
                        self._labels.get(op.target, -1), []).append(m)
        return self._label_at[n]

    def _parting(self, var: str, known: _Sets) -> frozenset[int]:
        """The chains on one variable an arm of which sets ``var``, or
        goes to a label that does."""
        got = self._parts.get(var)
        if got is None:
            # What a screen's way on sets, at the screen.
            setting = {self._alt_of[n][0] if n in self._alt_of else n
                       for n in (*known.at, *known.adds)}
            there = {to for n in setting if (to := self._label_of(n)) >= 0}
            holding = {fork for n in (*setting, *(
                m for to in there for m in self._to_label.get(to, ())))
                for fork in self._holders_of(n)}
            got = self._parts[var] = frozenset(holding & self._conds.keys())
        return got

    def _own_arms(self, n: int, var: str, known: _Sets, facts: int,
                  outermost: bool, frm: _From) -> list[tuple[int, int]]:
        """Each arm of the chain at ``n``, a test of ``var`` itself, that
        some of ``facts`` take, with those that do. What the variable was
        at the first step is asked for ``outermost`` ways; in a called
        label it is not known."""
        tests, alts = self._conds[n][1], self._alts[n]
        if known.lost is not None and known.lost[n]:
            return [(alt, facts) for alt in alts]
        before = self._before(var, frm) if outermost else 0
        out: dict[int, int] = {}
        for bit in _bits(facts):
            now = 1 << bit
            if bit in known.more:
                now = known.through(now, before) & -bool(before)
            values = [value for value, _s in _given(known, now)]
            arms = range(len(tests)) if not values or any(
                value is UNKNOWN for value in values) \
                else {_arm(tests, value) for value in values}
            for k in arms:
                out[k] = out.get(k, 0) | 1 << bit
        return [(alts[k], some) for k, some in sorted(out.items())]

    def _before(self, var: str, frm: _From) -> int:
        """The facts of ``var`` as the ways of ``frm`` start."""
        if frm.outer is None:
            return 0
        known = self._vars[var]
        assert known is not None
        got = self._ways(var, frm.outer.stops, frm.outer.first, frm.fork,
                         frm=frm.outer)
        return known.through(got, self._before(var, frm.outer)) \
            if frm.outer.outer is not None else got

    def _arms_from(self, frm: _From, n: int) -> frozenset[int] | None:
        """The arms the chain at ``n`` may take on the ways of ``frm``,
        by the values its variable has there; None when they are not
        known, or being worked out."""
        key = (frm, n)
        if key in self._sure:
            return self._sure[key]
        if key in self._draft:
            self._cuts += 1
            return self._draft[key]
        var, tests = self._conds[n]
        if (frm, var) in self._open or len(self._open) >= DEEP_MAX:
            self._cuts += 1
            return None
        known = self._vars[var] if var in self._vars else self._sets_of(
            var, conditions.sets_of(var, self._assigned))
        if known is None or not self._whole(known):
            self._sure[key] = None
            return None
        cuts = self._cuts
        facts = known.through(
            self._ways(var, frm.stops, frm.first, n, frm=frm),
            self._before(var, frm))
        values = [value for value, _s in _given(known, facts)]
        got = None if not values or any(v is UNKNOWN for v in values) \
            else frozenset(_arm(tests, value) for value in values)
        if self._cuts != cuts:
            self._draft[key] = got
        else:
            self._sure[key] = got
        return got

    def _choice(self, outer: _From, fork: int, first: int,
                stops: frozenset[int]) -> _From:
        """The ways from the choice ``first`` of the menu ``fork``, which
        the ways of ``outer`` come to."""
        return self._froms.setdefault(
            (outer, fork, first, stops), _From(first, stops, fork, outer))

    def _more(self, ask: Callable[[], Any], of: str, var: str) -> Any:
        """``ask`` with the steps of ASK_STEPS_MAX, while those of
        MORE_STEPS_MAX last (``of`` the ties or the tests); None when they
        do not do, or did not for GIVEN_UP tests of ``var`` before."""
        if self._too_large.get((of, var), 0) >= GIVEN_UP:
            return None
        most = min(ASK_STEPS_MAX, self._more_left[of])
        left, self._left = self._left, most
        try:
            return ask()
        except _TooLarge:
            self._too_large[of, var] = self._too_large.get((of, var), 0) + 1
            return None
        finally:
            self._more_left[of] -= most - max(self._left, 0)
            self._left = left
            self._draft.clear()
            self._open.clear()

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
        try:
            self._vars[var] = self._read_var(var, sets)
        except _TooLarge:
            del self._vars[var]
            raise
        return self._vars[var]

    def returned(self, n: int) -> Any:
        """What the `return` at ``n`` leaves in `_return`: its literal, None
        where it gives none, KEPT for `return _return`, else UNKNOWN, as it
        is in a label with no challenge (kinetic_extract.challenges.mark)."""
        text = self._ops[n].statement.strip()
        text = text[len("return"):].strip() if text.startswith("return") \
            else ""
        if text in ("_return", "(_return)"):
            return KEPT
        if self._challenged is None:
            self._challenged = {
                self._labels.get(name, -2)
                for name in self._parses[0][1].challenged}
        # A block's steps stand after every label: the outermost `if` or
        # menu that holds it says which it is in.
        outer = [n, *self._holders_of(n)][-1]
        if self._label_of(outer) not in self._challenged:
            return UNKNOWN
        try:
            return conditions.literal_node(
                ast.parse(text, mode="eval").body) if text else None
        except (SyntaxError, ValueError):
            return UNKNOWN

    def _read_returned(self, sets: list[Assignment]) -> _Sets:
        """Where `_return` changes (docs/plan.md Phase 69 item 10): each
        `return`, which gives its literal, a choice made on a screen, its
        button's; past any other `call screen`, a call that is not read and
        a line that sets it, it may be anything."""
        out = _Sets(gives=[(UNKNOWN, None), (UNKNOWN, None)], partly=True)

        def give(n: int, values: Iterable[Any], source: str | None) -> None:
            bits = 0
            for value in values:
                if value is UNKNOWN:
                    bits |= out.unknown()
                    continue
                bits |= 1 << len(out.gives)
                out.gives.append((value, source))
            out.at[n] = (bits, False)

        for n in self._returns:
            value = self.returned(n)
            if value is not KEPT:
                give(n, [value], self._ops[n].source)
        for n, op in enumerate(self._ops):
            record = self._record_at.get(n)
            screen = getattr(record, "screen", None)
            if screen is not None and len(screen.routes) \
                    == len(self._alts[n]):
                for alt, buttons in zip(self._alts[n], screen.routes):
                    if buttons:
                        give(alt, [b.value for b in buttons], op.source)
            elif op.statement.startswith("call screen") \
                    and op.kind in ("fork", "goto"):
                give(self._alts[n][-1] if op.kind == "fork" else n,
                     [UNKNOWN], None)
            elif n in self._callees and not self._callees[n]:
                give(n, [UNKNOWN], None)
        for a in sets:
            for n in (*self._sources.get(a.source, ()),
                      *self._block_at(a.source)):
                give(n, [UNKNOWN], None)
        tests = self._tests.get("_return", ())
        out.inside = self._leading_to([*out.at, *tests], False)
        out.leading = self._leading_to(tests, True)
        return out

    def last_given(self, at: int) -> frozenset[int] | None:
        """The nodes that may have given `_return` its value as the story
        comes to ``at``, looking straight back from it; None when one gives
        what is not known, or there are too many ways."""
        if at in self._last:
            return self._last[at]
        self._last[at] = None
        if not self._parses[0][1].challenged:
            return None
        givers: set[int] = set()
        seen, todo = {at}, [at]
        known = self._sets_of("_return", conditions.sets_of(
            "_return", self._assigned))
        while todo:
            n = todo.pop()
            if len(seen) > LAST_MAX:
                return None
            back = [*self._preds[n], *self._calls_of.get(n, ())]
            if not back or known is None:
                return None
            for p in back:
                if p in self._callees and p not in self._calls_of.get(n, ()):
                    ends = [end for entry in self._callees[p]
                            for end in self._ends_of(entry)]
                    if not ends or self._ops[p].target is None:
                        return None
                    for end in ends:
                        if self.returned(end) is KEPT:
                            if end not in seen:
                                seen.add(end)
                                todo.append(end)
                        else:
                            givers.add(end)
                elif p in known.at:
                    givers.add(p)
                elif p not in seen:
                    seen.add(p)
                    todo.append(p)
        if any(known.gives[bit][0] is UNKNOWN for n in givers
               for bit in _bits(known.at[n][0])):
            return None
        self._last[at] = frozenset(givers)
        return self._last[at]

    def return_known(self, record: Any) -> bool:
        """Whether what `_return` holds at the chain ``record`` is known."""
        at = self._at(record)
        try:
            return at is not None and bool(self.last_given(at))
        except _TooLarge:
            return False

    def taken_back(self, record: Any, var: str) -> bool:
        """Whether a `return` of what is known may give ``var`` its value
        for the chain ``record``: it is `_return`, or a line sets it from
        that."""
        if var == "_return":
            return self.return_known(record)
        if var not in self._from_return:
            self._from_return[var] = False
            try:
                self._from_return[var] = any(
                    self._given_back(a, self._sources.get(a.source, []))
                    for a in conditions.sets_of(var, self._assigned))
            except _TooLarge:
                pass
        return self._from_return[var]

    def _given_back(self, a: Assignment, nodes: list[int]) -> list[Any]:
        """The values the line ``a``, `$ x = _return` at ``nodes``, may take
        from the calls straight before it; none when one is not known."""
        if a.value.strip() != "_return" or a.op != "=":
            return []
        out: list[Any] = []
        for n in nodes:
            ends = [end for entry in self._callees.get(n - 1, ())
                    for end in self._ends_of(entry)]
            if not ends or self._ops[n - 1].target is None:
                return []
            out += [self.returned(end) for end in ends]
        return [] if UNKNOWN in out or KEPT in out else out

    def _taken_back(self, a: Assignment, nodes: list[int]) -> list[int]:
        """The `return`s whose value the line ``a``, `$ x = _return` at
        ``nodes``, gives its variable, each straight before it: every call
        they go back to is followed by such a line; else none."""
        if a.value.strip() != "_return" or a.op != "=":
            return []
        ends: list[int] = []
        for n in nodes:
            entries = self._callees.get(n - 1, ())
            if not entries or self._ops[n - 1].target is None:
                return []
            for entry in entries:
                ends += self._ends_of(entry)
        for end in dict.fromkeys(ends):
            for call in self._back_to(end):
                if not self._story[call] and not self._any_time[call]:
                    continue   # in a scene never called
                after = self._ops[call + 1]
                took = _TAKES_RETURN_RE.fullmatch(
                    after.event.text or "") if after.kind == "set" \
                    and after.event is not None else None
                if took is None or took[1] != a.var:
                    return []
        return list(dict.fromkeys(ends))

    def _read_var(self, var: str, sets: list[Assignment]) -> _Sets | None:
        if self._name_sets.why(var, True) is not None:
            return None
        if var == "_return":
            return self._read_returned(sets)
        out = _Sets(gives=[(UNKNOWN, None), (UNKNOWN, None)])
        item = conditions.is_item(var)
        lost: list[int] = []
        unsure: set[int] = set()
        starts = [a for a in sets if a.op in ("default", "define")]
        if len(starts) > 1:
            return None
        if starts:
            out.gives[1] = (starts[0].literal(), starts[0].source)
        unread: list[str] = []
        for a in sets:
            if a.op in ("default", "define"):
                continue
            strong = self._sources.get(a.source, [])
            weak = self._block_at(a.source) if item else [
                n for n, source in self._loose.get(var, ())
                if source == a.source]
            if a.op in ("parameter", "argument"):
                unread.append(a.source)
                continue
            if not strong and not weak:
                if (var, a.source) in self._replayed:
                    continue
                if not item and a.unread() is not None:
                    unread.append(a.source)
                    continue
                at = self._labels.get(a.scope or "")
                if at is None or self._story[at] or self._any_time[at]:
                    return None
                out.left_out.append(self._left_by(a))
                continue
            nodes = [n for n in strong + weak
                     if self._story[n] or self._any_time[n]]
            if any(self._any_time[n] for n in nodes) or var.startswith(
                    "persistent.") and any(self._at_launch[n] for n in nodes):
                return None
            if not nodes:
                out.left_out += self._given_back(a, strong) \
                    or [self._left_by(a)]
                continue
            back = self._taken_back(a, nodes) if not item and not weak \
                else []
            if back:
                for n in back:
                    value = self.returned(n)
                    known = value is not KEPT and value is not UNKNOWN
                    bit = 1 << len(out.gives) if known else out.unknown()
                    if known:
                        out.gives.append((value, self._ops[n].source))
                    out.at[n] = (out.at.get(n, (0, True))[0] | bit, False)
                continue
            value, by = a.literal(), conditions.raised(a)
            if item and (weak or value is UNKNOWN and by is None
                         or any(n in out.at or n in out.adds
                                for n in nodes)):
                # The dictionary changed as a whole, or handed on.
                lost += nodes
                continue
            if by is not None:
                out.adds.update((n, by) for n in nodes if n in strong)
                unsure.update(n for n in nodes if n not in strong)
                continue
            if value is UNKNOWN:
                bit = out.unknown()
            else:
                bit = 1 << len(out.gives)
                out.gives.append((value, a.source))
            for n in nodes:
                # A block of Python may set it on more lines than one.
                had = 0 if n in strong else out.at.get(n, (0, True))[0]
                out.at[n] = (had | bit, n not in strong)
        if unsure:
            # Raised in a block of Python, any of whose lines may not run.
            out.at.update(dict.fromkeys(unsure, (1 << len(out.gives),
                                                 False)))
            out.gives.append((UNKNOWN, None))
        if self.set_before(var, sets):
            out.gives[1] = (UNKNOWN, None)
        if unread and not self._unread(var, unread, out):
            return None
        if out.adds and out.at.keys() & out.adds.keys():
            return None   # two of its lines on one: their order is not read
        out.unseen = self.unseen(var, sets, {
            *out.at, *out.adds, *out.clouds})
        out.partly = bool(unread or out.unseen) or any(
            a.op not in ("parameter", "argument")
            and a.literal() is UNKNOWN for a in sets)
        for n in out.unseen:
            out.at[n] = (out.itself() if n in self._passed_over
                         else out.unknown(), False)
        ends = [*out.at, *out.adds, *self._tests.get(var, ())]
        out.inside = self._leading_to(ends, False)
        out.leading = self._leading_to(self._tests.get(var, ()), True)
        if lost:
            after = self._after(lost)
            out.lost = after if out.lost is None else bytearray(
                map(max, out.lost, after))
        return out

    def _unread(self, var: str, sources: list[str], out: _Sets) -> bool:
        """Have the ways read where lines the program does not hold (a
        function's, a screen's, a label's parameter) may leave ``var``
        anything (kinetic_extract.value_places); False where that may be at
        any time, or is not found."""
        spots = self.places().of_lines(sources, var)
        if spots is None:
            return False
        if spots.missed:
            # It may have missed a way, or the line gives it its start.
            out.left_out.append(UNKNOWN)
            out.gives[1] = (UNKNOWN, None)
        for n in spots.nodes:
            m = self._skip[n]
            if m == n and not self._is_return[n] and n not in self._alt_of:
                out.adds.pop(n, None)
                out.at[n] = (out.at.get(n, (0, True))[0] | out.unknown(),
                             out.at.get(n, (0, True))[1])
            elif m >= 0:
                out.clouds.add(m)
        if spots.lasting:
            out.lost = self._after(sorted(spots.lasting))
        return True

    # -- calls whose label is not read --------------------------------------

    def unseen(self, var: str, sets: list[Assignment], nodes: set[int]
               ) -> dict[int, str]:
        """The calls of the story past which ``var``, set by ``sets`` at the
        steps ``nodes``, may be anything, each with why (docs/plan.md Phase
        69 item 9b): of a label the scripts do not hold, of one whose name
        cannot be told, and of a label being read, which the walk passes
        over, where that sets it. None of a variable no line sets."""
        out: dict[int, str] = {}
        sets = [a for a in sets if a.op not in ("default", "define")]
        if not sets:
            return out
        for n in self._missing:
            out[n] = (f"{var} may be set by label {self._ops[n].target}, "
                      f"which the scripts do not hold, called at "
                      f"{self._ops[n].source}")
        for n in self._untold:
            out[n] = (f"{var} may be set by the label called at "
                      f"{self._ops[n].source}, whose name is not known")
        for n in self._passed_over:
            if any(self._read_in(entry)[m] for entry in self._callees[n]
                   for m in nodes):
                out[n] = (f"{var} may be set by the call at "
                          f"{self._ops[n].source} of the label it is in")
        return out

    def _read_in(self, entry: int) -> bytearray:
        """The steps the label at ``entry`` leads to, but through a name
        not told."""
        read = self._inner.get(entry)
        if read is None:
            read = self._inner[entry] = self._closure(
                [entry], (len(self._succ) - 1,))
        return read

    def _own_name(self, call: int, entry: int) -> bool:
        """Whether ``entry`` stands for the labels a name not told may be
        of, and the call is in one of them."""
        if entry != len(self._succ) - 1:
            return False
        if call not in self._own:
            self._own[call] = any(
                self._read_in(to)[call] for to in self._succ[entry])
        return self._own[call]

    def unseen_sets(self, var: str) -> bool:
        """Whether a call of the story whose label is not read may set
        ``var``."""
        sets = conditions.sets_of(var, self._assigned)
        return bool((self._missing or self._untold)
                    and self.unseen(var, sets, set()))

    def _left_by(self, a: Assignment) -> Any:
        """The value a line no way of the story comes to sets; NEVER for
        one a gallery replays."""
        return NEVER if (a.scope or "") in self._gallery else a.literal()

    def _block_at(self, source: str) -> list[int]:
        """The block of Python in the story's flow the line is in."""
        rel, _sep, line = source.rpartition(":")
        return [n for first, last, n in self._blocks.get(rel, ())
                if first <= int(line) <= last]

    def _after(self, nodes: list[int]) -> bytearray:
        """The nodes a way comes to past one of ``nodes``, into calls and
        back out of the one it is in."""
        seen = bytearray(len(self._succ))
        todo = [m for n in nodes for m in self._succ[n]]
        spent = 0
        while todo:
            n = todo.pop()
            if seen[n]:
                continue
            seen[n] = 1
            spent += 1
            todo += self._succ[n]
            todo += self._callees.get(n, ())
            if self._is_return[n]:
                todo += [call + 1 for call in self._back_to(n)]
        self._spend(spent)
        return seen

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

    def _at(self, record: Any) -> int | None:
        """The chain ``record``'s node, when the story comes to it and
        nothing else may."""
        at = self._menu_at.get(id(record))
        return None if at is None or not self._story[at] \
            or self._any_time[at] else at

    def reads_default(self, record: Any, var: str, sets: list[Assignment]
                      ) -> bool:
        """Whether every way to the chain ``record`` comes there before
        any line sets ``var``, which has a `default`, and a choice sets it
        elsewhere."""
        at = self._at(record)
        if at is None or not _plain(var, sets):
            return False
        try:
            known = self._sets_of(var, sets)
            return known is not None and known.gives[1][1] is not None \
                and known.gives[1][0] is not UNKNOWN \
                and self._ways(var, frozenset(), None, at) == _START \
                and bool(self._holders(known.at))
        except _TooLarge:
            return False

    def unseen_before(self, record: Any, var: str, sets: list[Assignment]
                      ) -> str | None:
        """Why ``var`` may be anything at the chain ``record`` for a call
        on a way to it whose label is not read (Ties.unseen); else None.
        Where the ways are not followed, or take too many steps, any such
        call that leads to the chain counts."""
        if not (self._missing or self._untold or self._passed_over):
            return None
        at = self._at(record)
        if at is None:
            return None
        try:
            known = self._sets_of(var, sets)
            if known is not None and not (
                    known.unseen and self._ways(
                        var, frozenset(), None, at)
                    & (known.unknown() | known.itself())):
                return None
        except _TooLarge:
            known = None
        calls = known.unseen if known is not None else self.unseen(
            var, sets, {n for a in sets for n in (
                *self._sources.get(a.source, ()),
                *self._block_at(a.source))})
        return next((why for n, why in calls.items()
                     if self._comes(n, at)), None)

    def _comes(self, call: int, at: int) -> bool:
        """Whether a way from past the call leads to ``at``."""
        if call not in self._past_call:
            left, self._left = self._left, MORE_STEPS_MAX
            try:
                self._past_call[call] = self._after([call])
            except _TooLarge:
                self._past_call[call] = bytearray([1]) * len(self._succ)
            finally:
                self._left = left
        return bool(self._past_call[call][at])

    def set_before(self, var: str, sets: list[Assignment]) -> bool:
        """Whether a line that sets ``var`` may have run before the
        `--label` the story begins at: one the game's own start comes to
        first, or no way of the story comes to, a gallery's aside."""
        if self._earlier is None:
            return False
        for a in sets:
            if a.op in ("default", "define") or (a.scope or "") \
                    in self._gallery or (var, a.source) in self._replayed:
                continue
            nodes = self._sources.get(a.source, []) + [
                n for n, source in self._loose.get(var, ())
                if source == a.source]
            at = self._labels.get(a.scope or "")
            if any(self._earlier[n] for n in nodes):
                return True
            if not any(self._story[n] for n in nodes) and (
                    nodes or at is not None and not self._story[at]):
                return True
        return False

    def arm_node(self, record: Any, arm: int) -> int:
        """Where the arm ``arm`` (as written) of the chain ``record``
        opens."""
        fork = self._menu_at[id(record)]
        return self._alts[fork][self._arm_ids[fork].index(arm)]

    def cut_off(self, sets: list[Assignment], records: Iterable[Any],
                without: frozenset[int]) -> bool:
        """Whether the story comes to one of the lines ``sets``, or menus or
        chains ``records``, only by the arms ``without`` (arm_node)."""
        if without not in self._still:
            self._still[without] = self._closure(self._starts, without)
        still = self._still[without]
        nodes = [n for a in sets for n in self._sources.get(a.source, ())]
        nodes += [self._menu_at[id(record)] for record in records
                  if id(record) in self._menu_at]
        return any(self._story[n] and not still[n] for n in nodes)

    def arms(self, record: Any, var: str, sets: list[Assignment],
             arm_of: Callable[[Any], int],
             without: frozenset[int] = frozenset()) -> set[int] | None:
        """The arms of the chain ``record`` that a value ``var`` may have
        there takes, each `if` on the way taking only the arms the values
        allow, none of them ``without`` (arm_node); None when they are not
        known."""
        at = self._at(record)
        if at is None:
            return None

        def ask() -> set[int] | None:
            known = self._sets_of(var, sets)
            if known is None or not self._whole(known) \
                    or not without and self._lost_at(var, known, at):
                return None
            values = [value for value, _s in _given(known, self._ways(
                var, without, None, at, frm=_From(None, without)
                if without else self._start))]
            left_out = [v for v in known.left_out if v is not NEVER]
            if not values or any(v is UNKNOWN for v in values + left_out):
                return None
            taken = {arm_of(value) for value in values}
            # A line on no way the converter finds that would take
            # another arm: it may have missed a way.
            return taken if taken.issuperset(map(arm_of, left_out)) else None

        return self._more(ask, "tests", var)

    def first_arm(self, record: Any, var: str, sets: list[Assignment],
                  arm_of: Callable[[Any], int]) -> int | None:
        """The arm the chain ``record`` takes the first time the story
        comes to it, on every way, when what is read after it brings the
        story back with ``var`` changed; else None (docs/plan.md Phase 69
        item 8)."""
        at = self._at(record)

        def ask() -> int | None:
            known = self._sets_of(var, sets)
            if known is None or not self._whole(known):
                return None
            assert at is not None

            def arms(stops: frozenset[int], frm: _From) -> set[int]:
                return {-1 if value is UNKNOWN else arm_of(value)
                        for value, _s in _given(known, self._ways(
                            var, stops, None, at, frm=frm))}

            first = arms(frozenset({at}), self._past(at))
            return first.pop() if len(first) == 1 and -1 not in first \
                and arms(frozenset(), self._start) != first else None

        return None if at is None else self._more(ask, "tests", var)

    def only_by(self, record: Any, var: str, sets: list[Assignment],
                menu: Any) -> int | None:
        """The one choice of ``menu`` the story comes to the chain
        ``record``, a test of ``var``, from, not passing the menu again;
        None for several."""
        at, fork = self._at(record), self._menu_at.get(id(menu))
        if at is None or fork is None or not self._usable(fork):
            return None
        found: int | None = None
        try:
            if self._sets_of(var, sets) is None:
                return None
            for k, alt in enumerate(self._alts[fork]):
                if self._ways(var, frozenset({fork}), alt, at):
                    if found is not None:
                        return None
                    found = k
        except _TooLarge:
            return None
        return found

    def tie(self, record: Any, var: str, sets: list[Assignment],
            arm_of: Callable[[Any], int]
            ) -> tuple[ChoiceTree, dict[str, Any] | None] | None:
        """The menu whose choices decide the chain ``record``'s arm, as
        conditions._followed gives it: its ChoiceTree and where the value
        the choices that set nothing keep came from; None when none is
        proven."""
        at = self._at(record)
        if at is None:
            return None
        got = None
        if _plain(var, sets):
            try:
                got = self._tie(at, var, sets, arm_of)
            except _TooLarge:
                pass

        def ask() -> tuple[ChoiceTree, dict[str, Any] | None] | None:
            known = self._sets_of(var, sets)
            return None if known is None \
                or not self._by_values(var, sets, known) \
                or self._lost_at(var, known, at) \
                else self._tie(at, var, sets, arm_of, self._start)

        return got or self._more(ask, "ties", var)

    def _lost_at(self, var: str, known: _Sets, at: int) -> bool:
        """Whether a value no line says comes to the fork ``at`` on some
        way: what the values allow is not asked then."""
        return known.partly and any(
            value is UNKNOWN for value, _s in _given(
                known, self._ways(var, frozenset(), None, at)))

    def _by_values(self, var: str, sets: list[Assignment], known: _Sets
                   ) -> bool:
        """Whether what the values allow is asked of ``var``: a counter, a
        dictionary's part, or a variable an arm of an `if` sets."""
        return self._whole(known) and (
            not _plain(var, sets) or bool(self._parting(var, known)))

    def _whole(self, known: _Sets) -> bool:
        """Whether the ways say what a variable may be though the story
        comes to some of its lines on none of them: a scene never called,
        but not one that raises it, nor one before the `--label` the story
        starts at."""
        left = [v for v in known.left_out if v is not NEVER]
        return not left or not (
            self._sliced or known.adds or UNKNOWN in left)

    def _tie(self, at: int, var: str, sets: list[Assignment],
             arm_of: Callable[[Any], int], start: _From | None = None,
             ) -> tuple[ChoiceTree, dict[str, Any] | None] | None:
        """``start``: each `if` on the ways takes only the arms the values
        allow (docs/plan.md Phase 69 item 5b); None, any."""
        known = self._sets_of(var, sets)
        if known is None or not known.at and not known.adds:
            return None

        def arms(facts: int) -> set[int] | None:
            """The arms the values of ``facts`` take; None when one is
            not known."""
            values = [value for value, _s in _given(known, facts)]
            return None if any(value is UNKNOWN for value in values) \
                else {arm_of(value) for value in values}

        facts = self._ways(var, frozenset(), None, at, frm=start)
        if not facts:
            return None
        taken = arms(facts)
        if taken is None or len(taken) < 2:
            return None
        setting = [n for n, (bit, _w) in known.at.items() if bit & facts]
        for fork in self._holders(setting) if start is None \
                else self._deciding(var, [*setting, *known.adds]):
            if fork == at or not self._always(fork, at):
                continue
            before = self._ways(var, frozenset(), None, fork, frm=start)
            ways = self._choices(
                fork, at, var, frozenset({fork}), _BEFORE,
                lambda got: arms(known.through(got, before)), start)
            if ways is None:
                continue
            leaves = list(_leaves(ways))
            if len({arm_of(self._value(known, w.facts, before))
                    for w in leaves}) < 2:
                continue
            return (self._tree(fork, ways, known, before),
                    _start(known, leaves, before))
        return None

    def _deciding(self, var: str, nodes: list[int]) -> list[int]:
        """The menus that may decide which of ``nodes`` the story passes:
        those _holders gives, then those of the lines that set what the
        `if` chains holding them test, and so on."""
        out = self._holders(nodes)
        read, todo = {var}, list(nodes)
        while todo and len(out) < TRIED_MAX:
            more: list[int] = []
            for n in todo:
                for fork in self._holders_of(n):
                    test = self._conds.get(fork, (var,))[0]
                    if test in read:
                        continue
                    read.add(test)
                    known = self._sets_of(test, conditions.sets_of(
                        test, self._assigned))
                    if known is not None:
                        more += [*known.at, *known.adds]
            out += [fork for fork in self._holders(more) if fork not in out]
            todo = more
        return out[:TRIED_MAX]

    def asked(self, record: Any, var: str, sets: list[Assignment],
              arm_of: Callable[[Any], int]) -> tuple[Any, list[Any]] | None:
        """The chain the reader is asked at whose arms decide the chain
        ``record``'s, one of them holding a line that sets ``var``
        (docs/plan.md Phase 69 item 5b): its record, and for each of its
        routes the value it leaves (NEVER: no way leads on from it). None
        when none is proven."""
        at = self._at(record)

        def ask() -> tuple[Any, list[Any]] | None:
            known = self._sets_of(var, sets)
            if known is None or not self._whole(known):
                return None
            given: Iterable[int] = (*known.at, *known.adds)
            if var == "_return":
                given = self.last_given(at) or ()
            for fork in dict.fromkeys(
                    fork for n in given for fork in self._holders_of(n)):
                holder = self._record_at.get(fork)
                if fork == at or fork not in self._arm_ids \
                        or holder.condition.kind not in ("ranges", "words") \
                        or holder.skip_reason is not None \
                        or self._ways(var, frozenset({fork}), None, at,
                                      frm=self._past(fork)):
                    continue
                values = [self._leaves_as(fork, k, at, var, known, arm_of)
                          for k, arm in enumerate(self._arm_ids[fork])
                          if arm in holder.condition.kept]
                if UNKNOWN not in values and len(
                        {arm_of(v) for v in values if v is not NEVER}) > 1:
                    return holder, values
            return None

        return None if at is None else self._more(ask, "tests", var)

    def _past(self, fork: int) -> _From:
        """The ways from the story's start that do not pass ``fork``."""
        return self._froms.setdefault(
            (None, fork), _From(None, frozenset({fork})))

    def _leaves_as(self, fork: int, k: int, at: int, var: str, known: _Sets,
                   arm_of: Callable[[Any], int]) -> Any:
        """A value the arm ``k`` of the chain at ``fork`` leaves for the
        test at ``at``: UNKNOWN when they take more than one arm there,
        NEVER when no way leads on to it."""
        alt, stops = self._alts[fork][k], frozenset({fork})
        frm = self._choice(self._start, fork, alt, stops)
        facts = self._ways(var, stops, alt, at, frm=frm)
        if not facts:
            return NEVER
        values = [value for value, _s in _given(
            known, known.through(facts, self._before(var, frm)))]
        return values[0] if values and UNKNOWN not in values and len(
            {arm_of(v) for v in values}) == 1 else UNKNOWN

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
                 before: int, arms: Callable[[int], set[int] | None],
                 outer: _From | None = None) -> list[_Way] | None:
        """What each choice of the menu at ``fork`` leaves for the test at
        ``at``: its facts, or those of the choices of one menu every way
        on from it passes; None when a choice leaves more than one arm.
        ``before`` the facts at the menu; ``stops`` this menu and those it
        is inside; ``outer`` the ways that come to it, when each `if`
        takes only the arms the values allow."""
        known = self._vars[var]
        assert known is not None
        out: list[_Way] = []
        for alt in self._alts[fork]:
            def ways(want: int, more: frozenset[int] = frozenset(),
                     sets: bool = True) -> int:
                return self._ways(
                    var, stops | more, alt, want, sets,
                    None if outer is None
                    else self._choice(outer, fork, alt, stops | more))

            got = ways(at)
            if not got:
                out.append(_Way(0))
                continue
            facts = known.through(got, before)
            taken = arms(facts)
            if taken is None:
                return None
            if len(taken) == 1:
                out.append(_Way(facts))
                continue
            setting = [n for n, (bit, _w) in known.at.items() if bit & got]
            for inner in self._holders(setting) if outer is None \
                    else self._deciding(var, [*setting, *known.adds]):
                if inner in stops \
                        or not self._only_from(inner, fork, alt, stops, var,
                                               outer) \
                        or ways(at, frozenset({inner}), False):
                    continue
                there = ways(inner)
                inside = self._choices(
                    inner, at, var, stops | {inner},
                    known.through(there, before), arms,
                    None if outer is None
                    else self._choice(outer, fork, alt, stops))
                if inside is not None:
                    out.append(_Way(0, inner=(inner, inside)))
                    break
            else:
                return None
        return out

    def _only_from(self, inner: int, fork: int, alt: int,
                   stops: frozenset[int], var: str, outer: _From | None
                   ) -> bool:
        """Whether the story comes to the menu ``inner`` after the choice
        ``alt`` of ``fork`` alone."""
        return self._always(fork, inner) and not any(
            self._ways(var, stops, other, inner, frm=None if outer is None
                       else self._choice(outer, fork, other, stops))
            for other in self._alts[fork] if other != alt)

    def _value(self, known: _Sets, facts: int, before: int) -> Any:
        return _given(known, known.through(facts, before))[0][0]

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


def _plain(var: str, sets: list[Assignment]) -> bool:
    """Whether a variable is no counter and no part of a dictionary, which
    was read before docs/plan.md Phase 69 item 5b."""
    return not conditions.is_item(var) \
        and all(conditions.raised(a) is None for a in sets)


def _bits(facts: int) -> Iterable[int]:
    while facts:
        low = facts & -facts
        yield low.bit_length() - 1
        facts ^= low


def _arm(tests: list[Any], value: Any) -> int:
    """The arm a value takes: the first whose test holds."""
    return next((k for k, test in enumerate(tests)
                 if test is None or test.holds(value)), len(tests) - 1)


def _given(known: _Sets, facts: int) -> list[tuple[Any, str | None]]:
    """The (value, source) of each bit of ``facts``."""
    return [known.gives[k] for k in _bits(facts)]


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
    if not resets or None in resets or any(
            type(v) is not type(first) or v != first for v, _s in given):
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
