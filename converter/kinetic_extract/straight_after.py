"""A test straight after its menu (docs/plan.md Phase 69 item 6;
docs/extracting.md, "Conditions").

A menu whose choices set a variable, then an `if` chain on it with nothing
said between, is one choice written in two places: the reader who picks
"Mint" reads the chain's Mint arm next, every time. Read as two decisions
the second stands on nothing (the converter had to say a line of its own
before it), so the chain is read as if each arm were written at the end of
the choices that take it.

fold() rewrites the walk's program (kinetic_extract.flow) that way, before
the walk. For a chain that follows a menu (conditions.ChainCondition,
``follow``, ``when``) it reads back from the test over what stands there
with nothing said: pictures, sounds, settings, labels and jumps (the lead).
Every way into that stretch must come from choices that take one arm. Then
each such way goes on through its own copy of the rest of the lead into its
arm, and the arm ends where the chain did. Choices taking one arm share one
copy, which the walk lays out as a shared scene. A chain after the arms of
one read so is read the same way, so a row of them unfolds one after
another; one whose arms would part ways that already share a scene stays the
decision it is. An arm that shows nothing is no scene: each way has its own
copy of it.

The events are the same objects in every copy. The program as written is
kept for the walk's own accounts of what it read (Folded.before), each copy
naming the statements it stands for (Folded.stands_for).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

from .conditions import NEVER, ChainCondition
from .parser import FileParse

# How the ledger's `branchDetection` says a chain is read so.
READ_IN = ("no decision of its own: nothing is said between it and the "
           "{what} at {menu}, each of whose choices goes on through the arm "
           "its value takes")
# How many statements the lead may hold, and how many the ways from the
# menu's choices to it.
_LEAD_MAX = 200
_WAY_MAX = 20_000
# What a story statement of the lead may be: anything that shows, plays or
# sets something and says nothing.
_SAID = frozenset({"dialogue", "video"})


@dataclass
class Folded:
    """What fold() made of the program: the ``chains`` read in the menus
    before them (each its record, the menus its ways pass through and its
    fork's op), the ops ``before`` it, which of those each new op stands for
    (``stands_for``) and the menu whose choices hold each chain's arms
    (``held_by``, by their ops)."""

    chains: list[tuple[ChainCondition, list[Any], int]] = field(
        default_factory=list)
    before: list[Any] = field(default_factory=list)
    stands_for: dict[int, list[int]] = field(default_factory=dict)
    held_by: dict[int, int] = field(default_factory=dict)


@dataclass
class Way:
    """A way into a chain's lead: from op ``at`` to op ``to``, taking
    ``arm``, from ``choices`` (paths through the menus followed)."""

    at: int
    to: int
    arm: int
    choices: set[tuple[int, ...]]


def foldable(cond: Any, op: Any) -> bool:
    """Whether the chain at the fork ``op`` is tied for certain to one menu
    (or a chain the reader is asked at) by its choices."""
    return cond is not None and cond.kind == "follows" and not cond.apart \
        and cond.follow is not None and cond.tree is not None \
        and cond.tie_check in (None, "proven", "missed") \
        and len(cond.when) == len(op.alts) \
        and cond.record.skip_reason is None \
        and cond.record.parse_reason is None \
        and cond.follow.skip_reason is None \
        and cond.follow.parse_reason is None \
        and getattr(cond.follow, "follow_first", None) is None \
        and cond.record.follow_first_join is None


def fold(parses: list[tuple[str, FileParse]], ops: list[Any],
         labels: dict[str, int], entries: set[int]) -> Folded:
    """Rewrite the program (module doc), ``ops`` in place; ``entries`` are
    the ops the walk may start at or reach by a computed jump."""
    out = Folded()
    forks: dict[int, list[int]] = {}
    todo: list[int] = []
    for n, op in enumerate(ops):
        if op.kind != "fork" or op.menu is None:
            continue
        record = parses[op.file][1].menus[op.menu]
        forks.setdefault(id(record), []).append(n)
        if foldable(record.condition, op):
            todo.append(n)
    if not todo:
        return out
    out.before = list(ops)
    program = _Program(parses, ops, labels, entries, forks, out)
    # A chain whose menu's arms are not laid in yet waits for them.
    while todo:
        left = [n for n in todo if not program.fold(n)]
        if len(left) == len(todo):
            break
        todo = left
    held = {id(cond.follow) for cond, _menus, _fork in out.chains}
    for n in todo:
        op = ops[n]
        cond = parses[op.file][1].menus[op.menu].condition
        if id(cond.follow) in held:
            program.settle(n)
    return out


class _Program:
    """The program as fold() rewrites it: the ways into each op, and which
    ops the story comes to at all."""

    def __init__(self, parses: list[tuple[str, FileParse]], ops: list[Any],
                 labels: dict[str, int], entries: set[int],
                 forks: dict[int, list[int]], out: Folded) -> None:
        self.parses, self.ops, self.labels = parses, ops, labels
        self.entries, self.forks, self.out = entries, forks, out
        self.reached = bytearray(len(ops))
        self.into: list[list[int]] = [[] for _ in ops]
        for n in range(len(ops)):
            for m in self.nexts(n):
                self.into[m].append(n)
        ahead = [n for n in entries if n < len(ops)]
        while ahead:
            n = ahead.pop()
            if not self.reached[n]:
                self.reached[n] = 1
                ahead += self.nexts(n)

    def nexts(self, n: int) -> list[int]:
        """Where op ``n`` goes on, a call both into its label and past
        it."""
        op = self.ops[n]
        if op.kind in ("return", "end", "back"):
            return []
        if op.kind == "goto":
            return [op.to] if 0 <= op.to < len(self.ops) else []
        found: list[int] = []
        if op.kind in ("jump", "call") and op.target in self.labels:
            found.append(self.labels[op.target])
        if op.kind == "jump":
            return found
        if op.kind == "fork":
            found += op.alts
            if op.falls_through:
                found.append(n + 1)
            return found
        return [*found, n + 1] if n + 1 < len(self.ops) else found

    def quiet(self, n: int) -> bool:
        """Whether op ``n`` goes on to one place and says nothing."""
        op = self.ops[n]
        if op.kind == "emit":
            return op.event is None or op.event.kind not in _SAID
        return op.kind in ("label", "goto") or op.kind == "jump" \
            and op.target in self.labels and not op.screen_alt \
            and op.timer is None

    def near(self, fork: int) -> bool:
        """Whether the chain at op ``fork`` may stand straight after a
        menu: not where the one way to it says something."""
        n, steps = fork, 0
        while steps < _LEAD_MAX:
            into = [p for p in self.into[n] if self.reached[p]]
            if len(into) != 1:
                return bool(into)
            n, steps = into[0], steps + 1
            if not self.quiet(n):
                return False
        return False

    def lead(self, fork: int, menus: set[int],
             leaves: dict[int, tuple[tuple[int, ...], int]]
             ) -> tuple[set[int], list[Way]] | None:
        """The statements straight before the chain at op ``fork`` that say
        nothing and that choices taking more than one arm come to, and each
        way into them (or to the chain), of one arm; None when some way is
        of more, or misses the menu."""
        arm_of = {path: arm for path, arm in leaves.values()}
        inside: set[int] = set()
        ways: list[Way] = []
        ahead = [fork]
        while ahead:
            n = ahead.pop()
            if n in self.entries:
                return None
            for p in self.into[n]:
                if not self.reached[p] or p in inside:
                    continue
                found = self.comes_from(p, fork, menus, leaves)
                if not found:
                    return None
                arms = {arm_of[path] for path in found}
                op = self.ops[p]
                if len(arms) == 1:
                    if op.kind == "fork" or op.kind == "call" and (
                            op.target is None
                            or self.labels.get(op.target) == n) \
                            or op.kind == "jump" and not self.quiet(p):
                        return None
                    ways.append(Way(p, n, arms.pop(), found))
                elif self.quiet(p) and len(inside) < _LEAD_MAX:
                    inside.add(p)
                    ahead.append(p)
                else:
                    return None
        return inside, ways

    def leaves(self, cond: ChainCondition, menus: dict[tuple[int, ...], int]
               ) -> dict[int, tuple[tuple[int, ...], int]] | None:
        """The op each way through the menus the chain follows starts at ->
        (its choices, from the menu inwards, and the arm they take);
        ``menus`` gets each menu's op by the choices leading to it. None
        when one is not laid out once with those choices."""
        found: dict[int, tuple[tuple[int, ...], int]] = {}
        for path, value in cond.tree.leaves():
            for depth in range(len(path)):
                menu = self.forks.get(id(cond.tree.menu_at(
                    path[:depth + 1])), [])
                if len(menu) != 1 or path[depth] >= len(
                        self.ops[menu[0]].alts):
                    return None
                menus[path[:depth]] = menu[0]
            if value is NEVER:
                continue
            arm = next((k for k, ways in enumerate(cond.when)
                        if any(path[:len(way)] == way for way in ways)), None)
            if arm is None:
                return None
            start = self.ops[menus[path[:-1]]].alts[path[-1]]
            if start in found:
                return None
            found[start] = path, arm
        return found

    def comes_from(self, n: int, fork: int, menus: set[int],
                   leaves: dict[int, tuple[tuple[int, ...], int]]
                   ) -> set[tuple[int, ...]] | None:
        """The ways through the menus (their choices) that lead to op ``n``
        without passing a menu again; None when some way there passes none,
        or passes the chain itself."""
        found: set[tuple[int, ...]] = set()
        seen, ahead = {n}, [n]
        while ahead:
            n = ahead.pop()
            if n in self.entries or n == fork or len(seen) > _WAY_MAX:
                return None
            if n in leaves:
                found.add(leaves[n][0])
            for p in self.into[n]:
                if not self.reached[p] or p in seen:
                    continue
                if p in menus:
                    if n not in leaves:
                        return None
                    continue
                seen.add(p)
                ahead.append(p)
        return found

    def fold(self, fork: int) -> bool:
        """Lay the arms of the chain at op ``fork`` at the end of the
        choices that take them; False when it stays as it is."""
        op = self.ops[fork]
        cond = self.parses[op.file][1].menus[op.menu].condition
        if not self.reached[fork] or not self.near(fork):
            return False
        menus: dict[tuple[int, ...], int] = {}
        leaves = self.leaves(cond, menus)
        if leaves is None:
            return False
        got = self.lead(fork, set(menus.values()), leaves)
        if got is None or not got[1]:
            return False
        inside, ways = got
        records = [self.parses[self.ops[n].file][1].menus[self.ops[n].menu]
                   for n in dict.fromkeys(menus.values())]
        self.out.chains.append((cond, records, fork))
        if len({way.arm for way in ways}) == 1:
            self.in_line(fork, ways[0].arm)
            return True
        self.lay(fork, cond, ways, menus)
        for n in (fork, *inside):
            self.reached[n] = 0
        self.out.held_by[fork] = menus[()]
        return True

    def in_line(self, fork: int, arm: int) -> None:
        """Read the chain at op ``fork`` as its ``arm``, which every choice
        that comes to it takes."""
        op = self.ops[fork]
        for m in op.alts:
            self.into[m].remove(fork)
        block = (op.alts[arm], op.alt_ends[arm])
        for n in (n for at in self.forks.values() for n in at):
            # What the choices holding the chain hold, its arm is of too.
            menu = self.ops[n]
            for k, span in enumerate(zip(menu.alts, menu.alt_ends)):
                spans = [span, *menu.own.get(k, ())]
                if block not in spans and _in(fork, spans):
                    menu.own.setdefault(k, []).append(block)
        self.ops[fork] = _goto(op.file, op.alts[arm])
        self.into[op.alts[arm]].append(fork)

    def settle(self, fork: int) -> None:
        """Read the chain at op ``fork`` in line where it now lies in the
        arm of one read in its menu's choices and the choices that lead
        there take one arm of it: the reader has answered it."""
        op = self.ops[fork]
        cond = self.parses[op.file][1].menus[op.menu].condition
        menus: dict[tuple[int, ...], int] = {}
        leaves = self.leaves(cond, menus) if self.reached[fork] else None
        found = leaves and self.comes_from(fork, -1, set(menus.values()),
                                           leaves)
        if not leaves or not found:
            return
        arms = {arm for path, arm in leaves.values() if path in found}
        if len(arms) == 1:
            self.out.chains.append((cond, [
                self.parses[self.ops[n].file][1].menus[self.ops[n].menu]
                for n in dict.fromkeys(menus.values())], fork))
            self.in_line(fork, arms.pop())

    def lay(self, fork: int, cond: ChainCondition, ways: list[Way],
            menus: dict[tuple[int, ...], int]) -> None:
        """Send each of ``ways`` through its arm's copy of the lead into the
        arm."""
        op = self.ops[fork]
        copies: dict[tuple[int, int, int], int] = {}
        # What belongs to the choices taking each arm: it and its copies.
        of_arm = {k: [(lo, hi)] for k, (lo, hi) in enumerate(
            zip(op.alts, op.alt_ends))}

        def block(steps: list[Any], to: int) -> int:
            """A new block: ``steps``, then on to op ``to``."""
            at = len(self.ops)
            self.ops += [*steps, _goto(op.file, to)]
            self.into += [[] for _ in range(len(steps) + 1)]
            self.reached += bytes([1] * (len(steps) + 1))
            for n in range(at, len(self.ops)):
                for m in self.nexts(n):
                    self.into[m].append(n)
            return at

        def shows(arm: int, n: int) -> bool:
            """Whether the way from op ``n`` of the lead on through ``arm``
            may show an item."""
            while n != fork:
                if self.ops[n].kind == "emit" and _shown(self.ops[n]):
                    return True
                n = self.nexts(n)[0]
            return any(_shown(self.ops[m]) if self.ops[m].kind == "emit"
                       else self.ops[m].kind not in ("jump", "return")
                       for m in range(op.alts[arm], op.alt_ends[arm]))

        def copy(arm: int, n: int, own: int) -> int:
            """The op that reads on from op ``n`` of the lead into ``arm``:
            a label, where a scene two choices share may start; ``own``,
            the way it is for, or -1 for all who take the arm."""
            passed: list[int] = []
            while n != fork and self.ops[n].kind in ("goto", "jump"):
                passed.append(n)
                n = self.nexts(n)[0]
            if (arm, n, own) not in copies:
                start = _label(op.file, cond.sources[arm] or op.source)
                stands = [n]
                if n != fork:
                    at = block([start, self.ops[n]], copy(arm, n + 1, own))
                elif own < 0:
                    at = block([start], op.alts[arm])
                else:
                    body = range(op.alts[arm], op.alt_ends[arm])
                    at = block([start, *(self.ops[m] for m in body)],
                               op.alt_ends[arm])
                    for m in body:
                        self.out.stands_for[at + 1 + m - body.start] = [m]
                self.out.stands_for[at] = stands
                copies[(arm, n, own)] = at
                of_arm[arm].append((at, len(self.ops) - 1))
            at = copies[(arm, n, own)]
            self.out.stands_for[at] += passed
            return at

        for way in ways:
            # What shows nothing is no scene to share: each way has its own.
            at = copy(way.arm, way.to, -1 if shows(way.arm, way.to)
                      else way.at)
            came = self.ops[way.at]
            spans = of_arm[way.arm]
            if came.kind == "goto":
                now = replace(came, to=at)
            elif came.kind == "jump":
                name = f"~straight-{at}"
                self.labels[name] = at
                now = replace(came, target=name)
            else:
                moved = block([came], at)
                self.out.stands_for[moved] = [way.at]
                spans = [*spans, (moved, len(self.ops) - 1)]
                now = _goto(op.file, moved)
            for m in self.nexts(way.at):
                self.into[m].remove(way.at)
            self.ops[way.at] = now
            for m in self.nexts(way.at):
                self.into[m].append(way.at)
            for path in way.choices:
                for depth in range(len(path)):
                    held = self.ops[menus[path[:depth]]].own.setdefault(
                        path[depth], [])
                    held += [span for span in spans if span not in held]


def _in(n: int, spans: list[tuple[int, int]]) -> bool:
    return any(lo <= n <= hi for lo, hi in spans)


def _shown(op: Any) -> bool:
    """Whether the statement ``op`` shows an item."""
    from .flow import _STORY_KINDS
    return op.event is not None and op.event.kind in _STORY_KINDS


def _goto(file: int, to: int) -> Any:
    from .flow import _Op
    return _Op("goto", file, to=to)


def _label(file: int, source: str) -> Any:
    from .flow import _Op
    return _Op("label", file, source=source)
