"""Labels called from several places, read at each call (docs/plan.md Phase
69 item 9; docs/extracting.md, "Labels called again").

Ren'Py plays a called label at every call of it. The walk (kinetic_extract.
flow) reads each statement once, so before the story is walked ``expand``
writes a copy of the label for each later call and has the call go to it. A
copy is story like any other: its menus and tests are decisions of their own,
its arguments that call's, its values and pictures those the story has there.

A copy lies in a file of its own beside the script (``COPIES`` after its
name), on lines of its own, so each statement of it has a place no other has.
``Copies`` tells what was written there: ``restore`` gives the timeline's
items, and ``merge`` the records and reports, the script's own places back.

What is copied is all a call plays before it returns: the label, the labels
it falls into or jumps to that come to a `return`, and, each a call of its
own, the labels it calls. A scene that never returns is no part of a call: a
jump there stays one, and a call of it is read as a jump.
"""

from __future__ import annotations

import bisect
import copy
import dataclasses
import hashlib
import heapq
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any

from . import challenges, conditions
from .flow import (COPIES, NOT_WALKED, READ_ALREADY, _CHANGES,
                   _STORY_KINDS, _Op, _post_dominators, _program,
                   _successors, entry_label, handed_starts, other_starts,
                   screen_calls)
from .parser import Event, FileParse, FlowStep, MenuRecord, call_arguments

_NAME_RE = re.compile(r"[\w.]+" + COPIES + r"(?:same)?\d+")
# A call whose label shows at most this many items is always read again;
# longer ones while the story grows by no more than ``GROWTH`` of itself, or
# ``GROWTH_MIN`` items, the shortest first. The short ones have a limit too,
# as labels that call each other can be read any number of times: as many
# copies, and as many items in them, as the story has items (or
# ``GROWTH_MIN``).
# A label counts as its items or, where that is more, as its statements and
# tests over ``WORK``: every copy of them is walked, weighed and laid out too.
# One that shows a picture or a sound at most is not copied at all with more
# than ``SHORT`` of those.
SHORT = 20
GROWTH = 10
GROWTH_MIN = 400
WORK = 4
# A call that jumps on into a scene the story comes to by itself plays that
# scene too when all of it shows no more than this.
WHOLE = 100

# The actions after which a screen's button leaves the story where it is, or
# goes where the walk sees it go (`Jump`, `Call`).
_KNOWN_ACTIONS = frozenset({
    "AddToSet", "Call", "CycleVariable", "DisableAllInputValues",
    "Hide", "HideInterface", "Jump", "MouseMove", "Notify", "NullAction",
    "OpenURL", "Pause", "PauseAudio", "Play", "Preference", "Queue",
    "QueueEvent", "RemoveFromSet", "SelectedIf",
    "SensitiveIf", "SetDict", "SetField", "SetLocalVariable", "SetMixer",
    "SetMute", "SetScreenVariable", "SetVariable", "Show", "ShowMenu",
    "ShowTransient", "Stop", "ToggleDict", "ToggleField",
    "ToggleLocalVariable", "ToggleMute", "ToggleScreen",
    "ToggleScreenVariable", "ToggleSetMembership", "ToggleVariable", "With"})
_ACTION_RE = re.compile(r"\b(?:action|clicked|dragged|changed)\b(.*)")
_STRING_RE = re.compile(r"\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'")
_USE_RE = re.compile(r"use\s+(\w+)")

# Why a call reads nothing again (the ledger's `walk.callsNotRepeated`).
NOTHING = "the label shows nothing"
UNDER_WAY = "the label is already being read: it calls itself"
TOO_LONG = "reading it again would make the story more than a tenth longer"
CODE = "the label is mostly code, and shows a picture or a sound at most"
COMPUTED = "the label goes on to a place computed when the game runs"
SCREEN = "a screen's button calls it"


@dataclass
class _Region:
    """What a call of the label ``name`` plays: its segments (a file, the
    first and past-the-last of its events), the labels they hold, how many
    items they show themselves, whether they show or change nothing,
    whether they hold a computed jump, how many statements and tests they
    hold, and whether they or what they call say a line or ask something."""

    name: str
    segments: list[tuple[int, int, int]]
    labels: set[str]
    items: int
    quiet: bool
    computed: bool
    # The ops that show or change something.
    shows: frozenset[int]
    work: int
    says: bool

    @property
    def size(self) -> int:
        """What a copy counts as."""
        return max(self.items, self.work // WORK)


@dataclass
class _Copy:
    """One label's copy for one call."""

    region: _Region
    key: str                     # the call, the same from run to run
    names: dict[str, str]        # each label's name in the copy
    above: "_Copy | None"
    # The labels of the scripts being read at the outermost copy's call.
    under: frozenset[str] = frozenset()
    depth: int = 1               # how many copies in

    def under_way(self, name: str) -> "_Copy | None":
        """The copy of ``name`` being read when this one is, if any."""
        one: _Copy | None = self
        while one is not None:
            if one.region.name == name:
                return one
            one = one.above
        return None


@dataclass
class Copies:
    """The copies made for one project."""

    files: dict[str, FileParse] = field(default_factory=dict)
    # Per copies' file: each line's own (file, line), and its copy's key.
    places: dict[str, list[tuple[str, int, str]]] = field(
        default_factory=dict)
    # A label's first call -> its key, by the label.
    first: dict[str, str] = field(default_factory=dict)
    # Each copy's key -> the label it is of.
    labels: dict[str, str] = field(default_factory=dict)
    # Each copied label -> its name in the script.
    names: dict[str, str] = field(default_factory=dict)
    # A call not read again (its source) -> why, and the items it would show
    # where that is why.
    left: dict[str, tuple[str, int | None]] = field(default_factory=dict)
    # A label with a call left out so -> the items. Where the story comes to
    # that call first, the label is read there and not at another.
    long: dict[str, int] = field(default_factory=dict)
    # The calls (their sources) of labels that never return, read as jumps.
    gone: set[str] = field(default_factory=set)
    # Each call passed over as its label is being read (UNDER_WAY), by its
    # source in the copy it stands in, of a label that shows something.
    itself: set[str] = field(default_factory=set)

    _place_re: tuple[int, re.Pattern[str]] | None = None

    def why(self, source: str, label: str) -> tuple[str, int | None]:
        """Why the call at ``source`` of ``label`` is not read again, and the
        items it would show where that is why."""
        if source not in self.left and label in self.long:
            return TOO_LONG, self.long[label]
        return self.left.get(source, (READ_ALREADY, None))

    def written(self, text: str) -> str:
        """``text`` with each place and label in a copy as the script has
        it."""
        if COPIES not in text or not self.names:
            return text

        def place(m: re.Match[str]) -> str:
            lines = self.places.get(m[1])
            if lines is None or not 0 < int(m[2]) <= len(lines):
                return m[0]
            rel, line, _key = lines[int(m[2]) - 1]
            return f"{rel}:{line}"
        if not self.places:
            return _NAME_RE.sub(lambda m: self.names.get(m[0], m[0]), text)
        if self._place_re is None or self._place_re[0] != len(self.files):
            self._place_re = len(self.files), re.compile("(" + "|".join(
                re.escape(rel) for rel in sorted(
                    self.places, key=len, reverse=True)) + r"):(\d+)")
        return _NAME_RE.sub(lambda m: self.names.get(m[0], m[0]),
                            self._place_re[1].sub(place, text))

    def key_of(self, source: str) -> str | None:
        """The key of the copy a source lies in, None outside them."""
        rel, _sep, line = source.rpartition(":")
        lines = self.places.get(rel)
        return lines[int(line) - 1][2] if lines else None


def _names_in(statement: str) -> str | None:
    """The name a `call x from name` gives its place, unique in a game."""
    m = re.search(r"\bfrom\s+([A-Za-z_]\w*)\s*$", statement)
    return m[1] if m else None


def _calls(events: Iterable[Any]) -> Iterable[FlowStep]:
    """Each `call` and `jump` statement of literal labels under ``events``
    (events or steps), in the order they are written."""
    for one in events:
        step = one.flow if isinstance(one, Event) else one
        if step is None:
            continue
        if step.kind in ("call", "jump") and step.target is not None:
            yield step
        for body in step.bodies or step.alternatives:
            yield from _calls(body)


def _nested_labels(events: Iterable[Any]) -> Iterable[str]:
    for one in events:
        if isinstance(one, Event) and one.kind == "label" and one.name:
            yield one.name
        step = one.flow if isinstance(one, Event) else one
        if step is None:
            continue
        if step.kind == "label" and step.target:
            yield step.target
        for body in step.bodies or step.alternatives:
            yield from _nested_labels(body)


class _Story:
    """The program of the scripts as the copies are planned on."""

    def __init__(self, parses: list[tuple[str, FileParse]],
                 roots: Callable[[list[_Op], dict[str, int]],
                                 tuple[list[int], ...]]) -> None:
        self.parses = parses
        self.ops, self.labels = _program(parses, sets=True, assigns=True)
        ops, labels = self.ops, self.labels
        count = len(ops)
        self.succ = _successors(ops, labels, {})
        self.returns = self._returning()
        for n, op in enumerate(ops):
            if op.kind == "call" and op.target in labels \
                    and not self.returns[labels[op.target]]:
                self.succ[n] = []
        # The ops something else than a call goes on to.
        self.jumped = {m for nexts in self.succ for m in nexts}
        self.roots = self._starts(*roots(ops, labels))
        self.main = self._main()
        # Each file's top-level labels: (event index, op, name).
        self.tops: list[list[tuple[int, int, str]]] = []
        at = 0
        for _rel, parsed in parses:
            found = []
            for k, event in enumerate(parsed.events):
                if event.kind == "label":
                    found.append((k, at, event.name or ""))
                at += 1
            at += 1   # the file's end
            self.tops.append(found)
        self.top_at = {op: (f, k) for f, found in enumerate(self.tops)
                       for k, (_i, op, _name) in enumerate(found)}
        # The blocks of the forks, none inside another (_program).
        self._blocks = sorted(
            (lo, hi, m) for m, op in enumerate(self.ops) if op.kind == "fork"
            for lo, hi in zip(op.alts, op.alt_ends))
        self.regions: dict[tuple[Any, ...], _Region | None] = {}
        self.tested: dict[str, tuple[list[Any], set[str]]] = {}

    def _may_leave(self, name: str, seen: set[str]) -> bool:
        """Whether a button of the screen ``name``, or of one it uses, may
        go on in the story in a way the walk does not see: a `Return`, an
        action of the game's own."""
        if name in seen:
            return False
        seen.add(name)
        block = next((parsed.screen_blocks[name][1] for _rel, parsed
                      in self.parses if name in parsed.screen_blocks), None)
        if block is None:
            return True
        for _n, text, _indent in block:
            text = _STRING_RE.sub('""', text)
            for said in _ACTION_RE.findall(text):
                called = re.findall(r"([\w.]+)\s*\(", said)
                if not _KNOWN_ACTIONS.issuperset(called) or not called \
                        and "NullAction" not in said and "None" not in said:
                    return True
            used = _USE_RE.match(text.strip())
            if used and self._may_leave(used[1], seen):
                return True
        return False

    def _returning(self) -> bytearray:
        """The ops from which a way comes to a `return` (or a file's end)
        of the same call, a call of a label that comes to none going no
        further (one that only calls itself for ever is none of those). A
        screen whose button may leave (_may_leave) may come to one."""
        ops, count = self.ops, len(self.ops)
        preds: list[list[int]] = [[] for _ in range(count)]
        ends = []
        leaves: dict[str, bool] = {}
        for n, op in enumerate(ops):
            if op.kind in ("return", "end") or (
                    op.kind == "jump" and op.target not in self.labels):
                ends.append(n)
                continue
            if op.step is not None and op.step.kind == "screen":
                name = op.step.target or ""
                if name not in leaves:
                    leaves[name] = self._may_leave(name, set())
                if leaves[name]:
                    ends.append(n)
            for m in self.succ[n]:
                if m < count:
                    preds[m].append(n)
        gone: set[int] = set()
        while True:
            can = bytearray(count + 1)
            todo = list(ends)
            for n in todo:
                can[n] = 1
            while todo:
                for p in preds[todo.pop()]:
                    if not can[p] and p not in gone:
                        can[p] = 1
                        todo.append(p)
            more = {n for n, op in enumerate(ops)
                    if op.kind == "call" and op.target in self.labels
                    and not can[self.labels[op.target]]}
            if more <= gone:
                return can
            gone |= more

    def _starts(self, starts: list[int], named: list[int],
                others: list[int]) -> list[int]:
        """What the story is read from: ``starts``; those of ``named``, where
        a computed jump or call may go, that no way leads to from them; and
        those of ``others``, read after the story, from which a line is said
        that nothing before them says."""
        ops = self.ops
        seen = bytearray(len(ops) + 1)

        def read(n: int) -> bool:
            """Reads on from op ``n``; whether a line is said."""
            todo, said = [n], False
            while todo:
                m = todo.pop()
                if m >= len(ops) or seen[m]:
                    continue
                seen[m] = 1
                op = ops[m]
                said = said or op.event is not None \
                    and op.event.kind == "dialogue"
                todo += self.succ[m]
                if op.kind == "call" and op.target in self.labels:
                    todo.append(self.labels[op.target])
            return said

        for n in starts:
            read(n)
        named = [n for n in named if not seen[n]]
        for n in named:
            read(n)
        return list(dict.fromkeys(
            starts + named + [n for n in others if not seen[n] and read(n)]))

    def _main(self) -> bytearray:
        """The ops the story comes to by itself, in no call."""
        seen = bytearray(len(self.ops) + 1)
        todo = list(self.roots)
        for n in todo:
            seen[n] = 1
        while todo:
            for m in self.succ[todo.pop()]:
                if m < len(self.ops) and not seen[m]:
                    seen[m] = 1
                    todo.append(m)
        return seen

    def sites(self) -> tuple[list[tuple[int, frozenset[str]]],
                             dict[str, int], int]:
        """The calls to read from a copy, each with the labels then being
        read; the first call of each other label; and how many items the
        story shows; in the order the walk takes (kinetic_extract.flow.
        follow_labels). A call needs a copy when the story reads some of
        what it plays elsewhere: before it, in the scene the call is in, or
        outside every call."""
        ops, labels = self.ops, self.labels
        exit_ = len(ops)
        ipdom = _post_dominators(self.succ)
        seen = bytearray(exit_ + 1)
        later: list[tuple[int, frozenset[str]]] = []
        first: dict[str, int] = {}
        items = 0
        none: frozenset[int] = frozenset()
        # The calls whose story goes on to what was not read before (no way
        # back to a menu), in order.
        self.order: list[int] = []
        for root in self.roots:
            tasks: list[tuple[int, frozenset[int], frozenset[str]]] = [
                (root, none, frozenset())]
            while tasks:
                n, stops, under = tasks.pop()
                while n < exit_ and n not in stops and not seen[n]:
                    seen[n] = 1
                    op = ops[n]
                    if op.kind == "emit" and op.event is not None:
                        items += op.event.kind in _STORY_KINDS
                    if op.kind == "call" and op.target in labels:
                        if not seen[self.goes_on(n)]:
                            self.order.append(n)
                        to = labels[op.target]
                        if self._label_of(n) == op.target:
                            under = under | {op.target}
                        region = self.region(op.target,
                                             op.statement)
                        if seen[to] or region is not None and (
                                any(seen[m] or self.main[m]
                                    for m in region.shows)
                                or any(not region.shows.isdisjoint(
                                    self._shows(x)) for x in under)):
                            later.append((n, under))
                        else:
                            first[op.target] = n
                            if self.succ[n]:
                                tasks.append((n + 1, stops, under))
                            n, stops = to, none
                            under = under | {op.target}
                            continue
                    if op.kind == "fork":
                        join = ipdom[n]
                        inner = stops
                        if 0 <= join < exit_:
                            tasks.append((join, stops, under))
                            inner = stops | {join}
                        tasks += [(alt, inner, under)
                                  for alt in reversed(op.alts)]
                        break
                    nexts = self.succ[n]
                    if not nexts:
                        break
                    n = nexts[0]
        return later, first, items

    def _label_of(self, n: int) -> str | None:
        """The label whose own statements hold op ``n``."""
        at = self._holder(n)
        return self.tops[at[0]][at[1]][2] if at is not None else None

    def goes_on(self, n: int) -> int:
        """Where the call op ``n`` goes on: the first statement after it
        that shows, sets or decides something."""
        n += 1
        passed: set[int] = set()
        while n < len(self.ops) and n not in passed:
            passed.add(n)
            op = self.ops[n]
            if op.kind == "goto":
                n = op.to
            elif op.kind == "label" or op.kind == "emit" \
                    and op.event is not None \
                    and op.event.kind not in _STORY_KINDS \
                    and op.event.kind not in _CHANGES:
                n += 1
            elif op.kind == "jump" and op.target in self.labels:
                n = self.labels[op.target]
            else:
                break
        return n

    def alike(self) -> list[list[int]]:
        """The calls of a scene longer than SHORT, with the same arguments,
        that go on to the same place: each the routes of one decision (or of
        several) that go through one scene, first the call it stands at. That
        one is in no arm of an `if`, as no value may take the arm."""
        later, first, _items = self.sites()
        calls = {**{n: under for n, under in later},
                 **{n: frozenset() for n in first.values()}}
        found: dict[tuple[Any, ...], list[int]] = {}
        for n in self.order:
            op = self.ops[n]
            if n not in calls or op.step is None or op.screen_alt \
                    or op.target in calls[n]:
                continue
            region = self.region(op.target or "", op.statement)
            if region is None or region.size <= SHORT or region.computed \
                    or not self.returns[self.labels[op.target or ""]]:
                continue
            found.setdefault((op.target, call_arguments(op.statement),
                              self.goes_on(n)), []).append(n)
        out = []
        for group in found.values():
            at = next((n for n in group if not self._tested(n)), None)
            if at is not None and len(group) > 1:
                out.append([at] + [n for n in group if n != at])
        return out

    def _tested(self, n: int) -> bool:
        """Whether op ``n`` is in an arm of an `if`."""
        while (fork := self._fork_of(n)) is not None:
            op = self.ops[fork]
            if op.menu is not None and self.parses[op.file][1].menus[
                    op.menu].condition is not None:
                return True
            n = fork
        return False

    def _shows(self, name: str) -> frozenset[int]:
        region = self.region(name)
        return region.shows if region is not None else frozenset()

    def region(self, name: str, statement: str = "") -> _Region | None:
        """What a call of ``name``, written ``statement``, plays: its label,
        of a test on a parameter only the arm the call's argument takes."""
        values = self._values(name, statement)
        at = (name, tuple(sorted((k, repr(v)) for k, v in values.items())))
        if at not in self.regions:
            self.regions[at] = None   # a label under way shows no more
            self.regions[at] = self._region(name, values, False) \
                or self._region(name, values, True)
        return self.regions[at]

    def _values(self, name: str, statement: str) -> dict[str, Any]:
        """The parameters of ``name`` its own tests are on whose values the
        call gives, and which nothing in the label sets: a jump back to it
        would give them their defaults."""
        if name not in self.tested:
            params: list[Any] = []
            tested: set[str] = set()
            changed: set[str] = set()
            for _rel, parsed in self.parses:
                params = params or parsed.label_params.get(name, [])
                changed |= {a.var for a in parsed.assignment_scan
                            if a.scope == name and a.op not in (
                                "parameter", "argument")}
            if params and self.labels[name] not in self.jumped:
                tested = {menu.condition.variable for _rel, parsed
                          in self.parses for menu in parsed.menus
                          if menu.condition is not None
                          and menu.condition.label == name}
            self.tested[name] = params, tested - changed
        params, tested = self.tested[name]
        if not tested:
            return {}
        return {k: v for k, v in conditions.call_values(
            call_arguments(statement), params).items()
            if k in tested and v is not conditions.UNKNOWN}

    def _region(self, name: str, values: dict[str, Any], cut: bool
                ) -> _Region | None:
        """The region, a scene the story comes to by itself no part of it
        with ``cut``; None when it shows more than WHOLE without."""
        ops, labels, start = self.ops, self.labels, self.labels[name]
        exit_ = len(ops)
        seen = {start}
        todo = [start]
        tops: set[tuple[int, int]] = set()
        items = work = 0
        loud = computed = says = False
        shows: set[int] = set()
        while todo:
            n = todo.pop()
            op = ops[n]
            if n in self.top_at:
                tops.add(self.top_at[n])
            work += op.kind not in ("label", "goto", "end")
            if op.kind == "emit" and op.event is not None:
                items += op.event.kind in _STORY_KINDS
                says = says or op.event.kind in ("dialogue", "video")
                if op.event.kind in _STORY_KINDS \
                        or op.event.kind in _CHANGES:
                    shows.add(n)
                if not cut and items > WHOLE:
                    return None
            elif op.step is not None and op.step.handed is not None:
                loud = True   # its call says where it goes
            elif op.kind == "jump" and op.target is None:
                computed = True
            elif op.kind == "call" and op.target in labels:
                inner = self.region(op.target, op.statement)
                loud = loud or inner is not None and not inner.quiet \
                    or not self.succ[n]
                says = says or inner is not None and inner.says \
                    or not self.succ[n]
            nexts = self.succ[n]
            if op.kind == "fork" and op.screen:
                # What a kept screen's buttons lead to is read once, in a
                # row: a room or a map, and not what the call plays.
                nexts = op.alts[-1:]
            elif op.kind == "fork" and op.menu is not None:
                test = self.parses[op.file][1].menus[op.menu].condition
                if test is None:
                    shows.add(n)
                    says = True
                elif test.challenge:
                    loud = True   # played again, with an outcome of its own
                elif test.label == name and test.variable in values \
                        and test.loop is None:
                    nexts = [op.alts[test.arm_of(values[test.variable])]]
            for m in nexts:
                if m >= exit_ or m in seen:
                    continue
                if ops[m].kind == "label" and m != start and (
                        not self.returns[m] or cut and self.main[m]):
                    loud = True
                    continue
                seen.add(m)
                todo.append(m)
        # The segment of each op a jump into a block leads to.
        for n in seen:
            if ops[n].kind == "label" and n not in self.top_at:
                at = self._holder(n)
                if at is not None:
                    tops.add(at)
        segments = []
        held: set[str] = set()
        for f, k in sorted(tops):
            found = self.tops[f]
            events = self.parses[f][1].events
            lo = found[k][0]
            hi = found[k + 1][0] if k + 1 < len(found) else len(events)
            segments.append((f, lo, hi))
            held.update(_nested_labels(events[lo:hi]))
        held = {x for x in held if x in labels}
        return _Region(name, segments, held, items, not (loud or shows),
                       computed, frozenset(shows), work, says or items > 1)

    def _holder(self, n: int) -> tuple[int, int] | None:
        """The top-level label whose events hold op ``n``, in a block."""
        while n not in self.top_at:
            fork = self._fork_of(n)
            if fork is None:
                break
            n = fork
        f = self.ops[n].file
        k = bisect.bisect_right([op for _i, op, _x in self.tops[f]], n) - 1
        return (f, k) if k >= 0 else None

    def _fork_of(self, n: int) -> int | None:
        """The fork one of whose blocks holds op ``n``."""
        k = bisect.bisect_right(self._blocks, (n, len(self.ops), 0)) - 1
        if k < 0 or not self._blocks[k][0] <= n <= self._blocks[k][1]:
            return None
        return self._blocks[k][2]


class _Writer:
    """Writes a region's copy into its files' copies' files."""

    def __init__(self, parses: list[tuple[str, FileParse]],
                 copies: Copies) -> None:
        self.parses = parses
        self.copies = copies
        self.by_rel = {parsed.relname: parsed for _rel, parsed in parses}
        self.shown = {parsed.relname: rel for rel, parsed in parses}
        self.sets: dict[str, dict[int, list[Any]]] = {}
        # Each script's labels by line, for its arguments and calls.
        self.used = {name for _rel, parsed in parses
                     for name in _nested_labels(parsed.events)}

    def name(self, name: str) -> str:
        n = 2
        while f"{name}{COPIES}{n}" in self.used:
            n += 1
        self.used.add(f"{name}{COPIES}{n}")
        return f"{name}{COPIES}{n}"

    def file(self, relname: str) -> FileParse:
        """The copies' file of a script."""
        rel = relname + COPIES
        into = self.copies.files.get(rel)
        if into is None:
            of = self.by_rel[relname]
            into = copy.copy(of)
            fresh = FileParse(rel)
            for f in dataclasses.fields(FileParse):
                if f.name not in ("known_variables", "chain_variables",
                                  "settled", "gallery_labels", "handed",
                                  "gallery", "replaced_labels",
                                  "function_refs", "creator_statements"):
                    setattr(into, f.name, getattr(fresh, f.name))
            into.timeouts_read = into.chance_settled = True
            self.copies.files[rel] = into
            self.copies.places[rel] = []
            self.parses.append((self.shown[relname] + COPIES, into))
        return into

    def write(self, one: _Copy) -> list[Event]:
        """The events of the copy ``one``."""
        out: list[Event] = []
        for f, lo, hi in one.region.segments:
            of = self.parses[f][1]
            into = self.file(of.relname)
            events = of.events[lo:hi]
            shift = _Lines(self, of, into, one, self._span(of, lo, hi))
            made = [shift.copy(event) for event in events]
            last = made[-1]
            if last.kind not in ("jump", "return"):
                goes = of.events[hi].name if hi < len(of.events) else None
                step = FlowStep(
                    "jump" if goes else "return", last.source,
                    f"jump {goes}" if goes else "return",
                    one.names.get(goes, goes) if goes else None)
                made.append(Event(step.kind, last.source,
                                  text=step.statement, flow=step))
            into.events += made
            shift.facts()
            out += made
        return out

    @staticmethod
    def _span(of: FileParse, lo: int, hi: int) -> tuple[int, int]:
        """The lines a label's events are written on."""
        def line(event: Event) -> int:
            rel, _sep, n = event.source.rpartition(":")
            return int(n) if rel == of.relname and n.isdigit() else 0
        first = line(of.events[lo])
        last = line(of.events[hi]) - 1 if hi < len(of.events) \
            else len(of.lines)
        return (first, last) if 0 < first <= last else (1, 0)


class _Lines:
    """The lines of one label's copy, and the copying of what is written on
    them."""

    def __init__(self, writer: _Writer, of: FileParse, into: FileParse,
                 one: _Copy, span: tuple[int, int]) -> None:
        self.writer, self.of, self.into, self.one = writer, of, into, one
        self.lo, self.hi = span
        self.at = len(into.lines)
        self.places = writer.copies.places[into.relname]
        for n in range(self.lo, self.hi + 1):
            self._add(of.relname, n, of.lines[n - 1]
                      if n <= len(of.lines) else "")
        self.other: dict[tuple[str, int], int] = {}
        self.memo: dict[int, Any] = {}

    def _add(self, rel: str, n: int, text: str) -> int:
        self.into.lines.append(text)
        self.places.append((rel, n, self.one.key))
        return len(self.into.lines)

    def line(self, rel: str, n: int) -> int:
        """The copy's line of line ``n`` of the file ``rel``."""
        if rel == self.of.relname and self.lo <= n <= self.hi:
            return self.at + n - self.lo + 1
        if (rel, n) not in self.other:
            lines = self.writer.by_rel[rel].lines \
                if rel in self.writer.by_rel else []
            self.other[rel, n] = self._add(
                rel, n, lines[n - 1] if 0 < n <= len(lines) else "")
        return self.other[rel, n]

    def source(self, text: str) -> str:
        rel, _sep, n = text.rpartition(":")
        if rel not in self.writer.by_rel or not n.isdigit():
            return text
        return f"{self.into.relname}:{self.line(rel, int(n))}"

    def copy(self, one: Any) -> Any:
        """``one`` (an event, a step, a record) with the copy's places and
        names."""
        if isinstance(one, str):
            return self.source(one) if ":" in one else one
        if isinstance(one, list):
            return [self.copy(x) for x in one]
        if isinstance(one, tuple):
            return tuple(self.copy(x) for x in one)
        if isinstance(one, dict):
            return {self.copy(k): self.copy(v) for k, v in one.items()}
        if isinstance(one, (set, frozenset)):
            return type(one)(self.copy(x) for x in one)
        if isinstance(one, FileParse):
            return self.into if one is self.of else one
        if not dataclasses.is_dataclass(one) or isinstance(one, type):
            return one
        if id(one) in self.memo:
            return self.memo[id(one)]
        new = copy.copy(one)
        self.memo[id(one)] = new
        for f in dataclasses.fields(one):
            value = getattr(one, f.name)
            if value is None or isinstance(value, (int, float)):
                continue
            object.__setattr__(new, f.name, self.copy(value))
        names = self.one.names
        if isinstance(new, Event):
            if new.kind == "label":
                new.name = names.get(new.name or "", new.name)
            if new.code_line:
                new.code_line = self.line(one.source.rpartition(":")[0],
                                          new.code_line)
        elif isinstance(new, FlowStep):
            if new.kind == "label" or new.kind == "jump":
                new.target = names.get(new.target or "", new.target)
            if new.menu is not None:
                record = self.copy(self.of.menus[one.menu])
                new.menu = len(self.into.menus)
                self.into.menus.append(record)
        elif isinstance(new, conditions.ChainCondition):
            new.label = names.get(new.label or "", new.label)
        return new

    def facts(self) -> None:
        """What the script's lines set, take and call, for these lines."""
        of, into = self.of, self.into
        names = self.one.names

        def mine(source: str) -> bool:
            rel, _sep, n = source.rpartition(":")
            return rel == of.relname and self.lo <= int(n) <= self.hi

        def sets(found: list[Any]) -> list[Any]:
            return [dataclasses.replace(
                a, source=self.source(a.source),
                scope=names.get(a.scope or "", a.scope))
                for a in found if mine(a.source)]
        into.assignment_scan += sets(of.assignment_scan)
        into.attribute_sets += sets(of.attribute_sets)
        for name, new in names.items():
            if name in of.label_params:
                into.label_params[new] = of.label_params[name]
        into.call_sites += [
            (names.get(label, label), args, self.source(source))
            for label, args, source in of.call_sites if mine(source)]
        for table in ("timer_loops", "timer_targets", "timer_waits",
                      "timeouts_taken"):
            getattr(into, table).update(
                {self.source(k): self.copy(v)
                 for k, v in getattr(of, table).items() if mine(k)})
        into.chance_screens |= {self.source(s) for s in of.chance_screens
                                if mine(s)}
        into.attr_writes += [(a, b, self.source(s))
                             for a, b, s in of.attr_writes if mine(s)]


def expand(parses: list[tuple[str, FileParse]],
           start_label: str | None = None,
           also_labels: list[str] | None = None) -> Copies:
    """Copy each label called again for its later calls. Runs once for a
    project's parses."""
    if not parses:
        return Copies()
    have = parses[0][1].again
    if have is not None:
        return have
    challenges.place(parses)
    copies = parses[0][1].again = Copies()
    calls: dict[str, int] = {}
    for _rel, parsed in parses:
        for step in _calls(parsed.events):
            if step.kind == "call":
                calls[step.target or ""] = calls.get(step.target or "", 0) + 1
    if not calls:
        return copies

    def roots(ops: list[_Op], labels: dict[str, int]
              ) -> tuple[list[int], ...]:
        start = labels.get(start_label or "start")
        if start is None:
            return [], [], []
        starts = [start] + [labels[x] for x in also_labels or []
                            if x in labels]
        named: list[int] = []
        if any(op.kind in ("jump", "call") and op.target is None
               for op in ops):
            words: set[str] = set().union(
                *(op.made for op in ops),
                *(parsed.literals for _rel, parsed in parses))
            world: set[str] = set().union(
                *(parsed.world_labels for _rel, parsed in parses))
            named = sorted(n for name, n in labels.items() if name in words
                           and name not in world and not entry_label(name))
        others = [labels[step.target or ""]
                  for _n, step in screen_calls(ops, labels)]
        if start_label is None:
            others = [labels[x] for x, _source in other_starts(parses, labels)
                      ] + [labels[one.label] for one in handed_starts(
                          parses, labels)] + others
        return starts, named, others

    story = _Story(parses, roots)
    if not story.roots:
        return copies
    if _share(parses, story, copies):
        story = _Story(parses, roots)
    ops, labels = story.ops, story.labels
    later, first, items = story.sites()
    # A label that never returns: its calls are jumps.
    gone = {op.target for op in ops if op.kind == "call"
            and op.target in labels
            and not story.returns[labels[op.target]]}
    if gone and later:
        for _rel, parsed in parses:
            _as_jumps(parsed.events, gone, copies.gone)
    writer = _Writer(parses, copies)
    # The calls to read again: those of short labels, one call to its end
    # before the next, then the shortest first: (the label's items, 0 for a
    # short one; how far in, negative; the order they were found in; the
    # step, its label's region, the copy it is in, its key).
    waiting: list[tuple[int, int, int, FlowStep, _Region, _Copy | None, str,
                        frozenset[str]]] = []
    found = 0
    allowed = max(items // GROWTH, GROWTH_MIN)
    most = max(items, GROWTH_MIN)
    grown = 0

    def offer(step: FlowStep, above: _Copy | None, key: str,
              under: frozenset[str] = frozenset()) -> None:
        nonlocal found
        region = story.region(step.target or "", step.statement)
        if region is None:
            return
        source = copies.written(step.source)
        if region.quiet:
            copies.left[source] = NOTHING, None
        elif region.computed:
            copies.left[source] = COMPUTED, None
        elif region.work > SHORT and not region.says:
            copies.left[source] = CODE, None
        else:
            found += 1
            long = region.size if region.size > SHORT else 0
            heapq.heappush(waiting, (
                long, -above.depth if above is not None else 0, found, step,
                region, above, key, under))

    def pass_over(step: FlowStep) -> None:
        """Leave out a call of a label being read."""
        copies.left[copies.written(step.source)] = UNDER_WAY, None
        region = story.region(copies.names.get(
            step.target or "", step.target or ""), step.statement)
        if region is None or not region.quiet:
            copies.itself.add(step.source)

    # The scripts' own calls, sent to their copies once no more are made of
    # the labels they stand in.
    moves: list[tuple[FlowStep, str]] = []
    keys = _Keys(parses)
    for name, n in first.items():
        if ops[n].step is not None:
            copies.first[name] = keys.of(ops[n].step)
        region = story.region(name, ops[n].statement)
        if region is not None and region.quiet:
            copies.left[ops[n].source] = NOTHING, None
    for n, under in later:
        op = ops[n]
        if op.target in gone:
            continue
        if op.step is None or op.screen_alt:
            copies.left[op.source] = SCREEN, None
            continue
        if op.target in under:
            pass_over(op.step)
            continue
        offer(op.step, None, keys.of(op.step), under)
    while waiting:
        long, _depth, _n, step, region, above, key, under = heapq.heappop(
            waiting)
        size = region.size
        if grown + size > (allowed if long else most) or len(moves) >= most:
            copies.left[copies.written(step.source)] = TOO_LONG, region.items
            copies.long.setdefault(step.target or "", region.items)
            continue
        grown += size
        one = _Copy(region, key, {name: writer.name(name)
                                  for name in region.labels}, above,
                    under if above is None else above.under,
                    1 if above is None else above.depth + 1)
        copies.labels[key] = region.name
        copies.names.update({new: name for name, new in one.names.items()})
        moves.append((step, one.names[region.name]))
        events = writer.write(one)
        order: dict[str, int] = {}
        for inner in _calls(events):
            if inner.kind != "call" or inner.target not in labels:
                continue
            target = inner.target
            order[target] = order.get(target, 0) + 1
            again = one.under_way(target)
            if again is not None or target in one.under:
                if again is not None:
                    moves.append((inner, again.names[target]))
                pass_over(inner)
                continue
            offer(inner, one, f"{key}/{target}:{order[target]}")
    _move_sites(parses, moves)
    challenges.hand_over(parses, copies.names)
    return copies


def _share(parses: list[tuple[str, FileParse]], story: _Story,
           copies: Copies) -> bool:
    """Have the routes that call the same long scene and go on to the same
    place go through one reading of it: each after the first jumps to the
    first's call. Whether there were any."""
    groups = story.alike()
    marks: dict[int, str] = {}      # the first call's step -> its label
    jumps: dict[int, str] = {}
    for at, group in enumerate(groups):
        steps = [story.ops[n].step for n in group]
        name = f"{steps[0].target}{COPIES}same{at + 1}"
        marks[id(steps[0])] = name
        copies.names[name] = steps[0].target or ""
        jumps.update((id(step), name) for step in steps[1:])

    def read(events: list[Any]) -> None:
        out: list[Any] = []
        for one in events:
            step = one.flow if isinstance(one, Event) else one
            if step is not None:
                name = marks.get(id(step))
                if name is not None:
                    out.append(Event("label", one.source, name=name)
                               if isinstance(one, Event) else
                               FlowStep("label", one.source, target=name))
                elif id(step) in jumps:
                    step.kind, step.target = "jump", jumps[id(step)]
                    if isinstance(one, Event):
                        one.kind = "jump"
                for body in step.bodies or step.alternatives:
                    read(body)
            out.append(one)
        events[:] = out

    if groups:
        for _rel, parsed in parses:
            read(parsed.events)
    return bool(groups)


def _as_jumps(events: Iterable[Any], gone: set[Any], jumps: set[str]
              ) -> None:
    for one in events:
        step = one.flow if isinstance(one, Event) else one
        if step is None:
            continue
        if step.kind == "call" and step.target in gone:
            step.kind = "jump"
            jumps.add(step.source)
            if isinstance(one, Event):
                one.kind = "jump"
        for body in step.bodies or step.alternatives:
            _as_jumps(body, gone, jumps)


def _move_sites(parses: list[tuple[str, FileParse]],
                moves: list[tuple[FlowStep, str]]) -> None:
    """Have each call go to the label it is given."""
    to: dict[tuple[str, str], str] = {}
    for step, name in moves:
        to[step.source, step.target or ""] = name
        step.target = name
    for _rel, parsed in parses:
        parsed.call_sites[:] = [(to.get((source, label), label), args, source)
                                for label, args, source in parsed.call_sites]


class _Keys:
    """What names each call from one conversion to the next: the name its
    `from` clause gives it, or its label and which of that label's calls of
    the same scene it is."""

    def __init__(self, parses: list[tuple[str, FileParse]]) -> None:
        self._of: dict[int, str] = {}
        for _rel, parsed in parses:
            label = ""
            count: dict[tuple[str, str], int] = {}
            for event in parsed.events:
                if event.kind == "label":
                    label = event.name or ""
                for step in _calls([event]):
                    if step.kind != "call":
                        continue
                    at = (label, step.target or "")
                    count[at] = count.get(at, 0) + 1
                    self._of[id(step)] = _names_in(step.statement) \
                        or f"{label}/{step.target}:{count[at]}"

    def of(self, step: FlowStep) -> str:
        return self._of.get(id(step), step.source)


# -- the script's own places back ------------------------------------------


def _suffix(key: str) -> str:
    return "-" + hashlib.sha1(key.encode()).hexdigest()[:6]


def _again(base: str, key: str, used: set[str], longest: int) -> str:
    """The id of what a call reads again: its first reading's, then the
    call's."""
    end = _suffix(key)
    n = 1
    while (out := base[:longest - len(end)] + end) in used:
        n += 1
        end = _suffix(f"{key}#{n}")
    used.add(out)
    return out


def restore(result: Any, copies: Copies, longest: int) -> None:
    """Give the timeline's items the script's own places, and each item and
    decision a call reads again an id of its own: a statement's first reading
    keeps the id it has with no copies, its place among the first readings
    (at most ``longest`` letters)."""
    if not copies.names:
        return
    # Each statement -> the copy it is first read in (None: the script), and
    # how many items each copy has made of it.
    first: dict[tuple[str, str], str | None] = {}
    made: dict[tuple[str, str, str | None], list[str]] = {}
    count: dict[tuple[str, str, str | None], int] = {}
    again: list[tuple[Any, tuple[str, str], str | None, int]] = []
    used: set[str] = set()
    place = 0
    for record in result.items:
        key = copies.key_of(record.source)
        _records(record, copies)
        at = (record.source, record.item["type"])
        if first.setdefault(at, key) != key:
            k = count.get((*at, key), 0)
            count[*at, key] = k + 1
            again.append((record, at, key, k))
            continue
        place += 1
        slug = record.item["id"].rpartition("-")[0]
        number = f"-{place:03d}"
        _rename(record, slug[:longest - len(number)] + number)
        used.add(record.item["id"])
        made.setdefault((*at, key), []).append(record.item["id"])
    for record, at, key, k in again:
        ids = made[*at, first[at]]
        call = key or copies.first.get(copies.labels.get(first[at] or "", ""),
                                       "")
        base = ids[min(k, len(ids) - 1)]
        _rename(record, _again(base, call, used, longest))
        result.repeats[record.item["id"]] = {
            "of": base, "call": call}
    seen: dict[str, str | None] = {}
    used = set()
    for cand in sorted(result.branch_candidates,
                       key=lambda cand: cand["after_idx"]):
        record = cand["record"]
        key = copies.key_of(record.source)
        source = copies.written(record.source)
        if seen.setdefault(source, key) == key:
            used.add(record.decision_id)
            continue
        call = key or copies.first.get(
            copies.labels.get(seen[source] or "", ""), "")
        record.decision_id = _again(record.decision_id, call, used, longest)
    for cand in result.branch_candidates:
        for name in ("how", "join"):
            if name in cand:
                cand[name] = _said(cand[name], copies)
        for span in cand.get("shared", []):
            span["how"] = _said(span.get("how"), copies)
    result.walk = _said(result.walk, copies)


def _rename(record: Any, new: str) -> None:
    was = record.item["id"]
    record.item["id"] = new
    for frame in record.frames:
        if frame.item.get("id", "").startswith(was):
            frame.item["id"] = new + frame.item["id"][len(was):]


def _records(record: Any, copies: Copies) -> None:
    """A record's places as the script has them, its pictures' too."""
    record.source = copies.written(record.source)
    if record.text_source is not None:
        record.text_source = copies.written(record.text_source)
    record.text_parts = [(copies.written(source), text)
                         for source, text in record.text_parts]
    record.string_sources = {copies.written(s) for s in record.string_sources}
    record.notes = [copies.written(note) for note in record.notes]
    for one in record.frames:
        _records(one, copies)
    for layer in record.layer_parts:
        for one in layer.pictures():
            _records(one, copies)


def _said(value: Any, copies: Copies) -> Any:
    """``value`` (a ledger record) with every place as the script has it."""
    if isinstance(value, str):
        return copies.written(value)
    if isinstance(value, dict):
        return {_said(k, copies): _said(v, copies) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(_said(v, copies) for v in value)
    return value


def merge(parses: list[tuple[str, FileParse]], copies: Copies) -> None:
    """Take the copies' files out of ``parses`` once the decisions are
    settled: their menus' and tests' records and their reports go to their
    scripts, with the script's own places, one of each where several are
    alike."""
    if not copies.names:
        return
    of = {parsed.relname: parsed for _rel, parsed in parses}
    for rel, parsed in copies.files.items():
        into = of[rel.removesuffix(COPIES)]
        # A menu only its copies read has the first of their records in place
        # of the script's own (a route's way back names a record by its
        # place in the list).
        at = {record.source: k for k, record in enumerate(into.menus)}
        said = {(record.source, record.skip_reason) for record in into.menus}
        for record in parsed.menus:
            _place(record, copies)
            k = at.get(record.source)
            why = record.skip_reason
            if k is not None and why is not None and (
                    why == NOT_WALKED or why.startswith("not reached")
                    or (record.source, why) in said):
                continue
            said.add((record.source, why))
            if k is not None and into.menus[k].skip_reason == NOT_WALKED:
                into.menus[k] = record
            else:
                at.setdefault(record.source, len(into.menus))
                into.menus.append(record)
        for table in ("hook_converted", "read_converted"):
            getattr(into, table)[:] = _said(getattr(into, table), copies)
        known = {(r.source, r.statement, r.reason) for r in into.reports}
        for report in parsed.reports:
            report.source = copies.written(report.source)
            report.reason = copies.written(report.reason)
            what = (report.source, report.statement, report.reason)
            if what not in known:
                known.add(what)
                into.reports.append(report)
    for _rel, parsed in parses:
        for report in parsed.reports:
            report.reason = copies.written(report.reason)
        for record in parsed.menus:
            _place(record, copies)
        _word_picks(parsed.menus, copies)
    parses[:] = [(rel, parsed) for rel, parsed in parses
                 if parsed.relname not in copies.files]


def _word_picks(menus: list[MenuRecord], copies: Copies) -> None:
    """A test on an argument, read in line with one arm at one call and
    another at the next: each record says so of a call, not of every one."""
    picked: dict[str, list[MenuRecord]] = {}
    for record in menus:
        if record.condition is not None and record.condition.kind == "pick" \
                and len(record.condition.heads) == 1:
            picked.setdefault(record.source, []).append(record)
    for records in picked.values():
        if len({record.skip_reason for record in records}) > 1:
            for record in records:
                cond = record.condition
                assert cond is not None
                record.skip_reason = (
                    f"a call of label {copies.written(cond.label or '')} "
                    f"takes the arm its {cond.variable} picks "
                    f"({cond.heads[0] or 'the absent else'}): read in line")


def _place(record: MenuRecord, copies: Copies) -> None:
    """A menu's record with the script's own places."""
    for f in dataclasses.fields(record):
        value = getattr(record, f.name)
        if isinstance(value, (str, list, dict)) and f.name not in (
                "timeout_shows",):
            setattr(record, f.name, _said(value, copies))
    if record.condition is not None:
        for name in ("sources", "tie_check", "not_checked", "at_default",
                     "unread", "left_over", "start", "no_value"):
            setattr(record.condition, name,
                    _said(getattr(record.condition, name), copies))
