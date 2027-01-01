"""A question answered once (docs/plan.md Phase 69 item 5e;
docs/extracting.md, "Conditions").

A chain the reader is asked at says something of the values it tests. A
later chain of the same values needs no question of its own where every way
to it passes the first and nothing after it may set them: the first one's
answer decides its arm, or leaves some of its arms impossible.

Answers.of gives what the chains asked before one say of it. Two things are
read: which arms of the later chain go with each arm of the first
(_Weigher: both are tried with a value for every stretch their tests tell
apart), and whether the first's answer still stands (kinetic_extract
.value_places says where the values may change; the story's ways are those of
kinetic_extract.choice_values.Ties).
"""

from __future__ import annotations

import ast
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from heapq import heappop, heappush
from itertools import product
from math import prod
from typing import Any

from . import conditions
from .conditions import Assignment, ChainCondition
from .value_places import COMPARED, HELD, Spots

# How many combinations of values two chains are tried with, how many chains
# asked before one are tried for it, and how many steps of the story all of
# them may take together, where an answer stands and then where an arm leads;
# and how many of either are followed on one reading of the story's ways:
# counts, so a story reads the same every time.
COMBINATIONS_MAX = 20_000
TRIED_MAX = 24
STEPS_MAX = 20_000_000
ARM_STEPS_MAX = 5_000_000
BITS_MAX = 2_000
_FLIP = {"<": ">", ">": "<", "=": "="}
_HOLDS = {"==": "=", "!=": "<>", "<": "<", "<=": "<=", ">": ">", ">=": ">="}
_WORD_RE = re.compile(r"[A-Za-z_]\w*")
_Terms = frozenset[tuple[str, str]]       # each a term and one of its uses
_Key = tuple[frozenset[int], frozenset[int]]
_STORY, _JUMPED, _CALLED, _LEFT = -1, -2, -3, -4


class _Unweighed(Exception):
    """A test that is not read as one of the values it names."""


@dataclass
class _Read:
    """A chain's tests, read: each a function of the state, a value for
    each term (`dice`, `len(jars)`) and for each fact of two of them."""

    tests: list[Callable[[dict[Any, Any]], bool] | None]
    # Each term's uses (value_places.COMPARED, HELD), and the literals it
    # is compared with; each fact -> the terms it is of.
    uses: dict[str, set[str]] = field(default_factory=dict)
    against: dict[str, list[Any]] = field(default_factory=dict)
    facts: dict[tuple[str, str, str], None] = field(default_factory=dict)

    def arm(self, state: dict[Any, Any]) -> int:
        return next((k for k, test in enumerate(self.tests)
                     if test is None or test(state)), len(self.tests) - 1)


def _rank(value: Any) -> tuple[int, Any]:
    """Python 2's order of values of two kinds, which old games' tests by
    size rely on."""
    if value is None:
        return 0, 0
    if isinstance(value, (int, float)):
        return 1, value
    return (2, value) if isinstance(value, str) else (3, len(value))


def _compare(op: str, value: Any, other: Any) -> bool:
    if op == "is":
        return value is other
    if op == "is not":
        return value is not other
    if op in ("in", "not in"):
        return (value in other) == (op == "in")
    if op in ("==", "!="):
        return (value == other) == (op == "==")
    a, b = _rank(value), _rank(other)
    return {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[op]


class _Reader:
    """Reads one chain's tests (_Read)."""

    def __init__(self, variables: dict[str, list[Assignment]]) -> None:
        self._variables = variables
        self.out = _Read([])

    def term(self, node: ast.AST, *uses: str) -> str:
        """The name a value read by a test goes by."""
        name = conditions.item_name(node, self._variables)
        if name is None and isinstance(node, (ast.Name, ast.Attribute)):
            name = conditions._variable(node)[0]
        if name is None:
            if not isinstance(node, (ast.Attribute, ast.Subscript, ast.BinOp,
                                     ast.UnaryOp, ast.Call)):
                raise _Unweighed
            name = ast.unparse(node)
        self.out.uses.setdefault(name, set()).update(uses)
        self.out.against.setdefault(name, [])
        return name

    def test(self, node: ast.AST) -> Callable[[dict[Any, Any]], bool]:
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            inner = self.test(node.operand)
            return lambda state: not inner(state)
        if isinstance(node, ast.BoolOp):
            parts = [self.test(value) for value in node.values]
            every = all if isinstance(node.op, ast.And) else any
            return lambda state: every(part(state) for part in parts)
        if isinstance(node, ast.Compare):
            sides = [node.left, *node.comparators]
            pairs = [self.pair(sides[k], op, sides[k + 1])
                     for k, op in enumerate(node.ops)]
            return lambda state: all(pair(state) for pair in pairs)
        if isinstance(node, ast.Constant):
            return lambda _state: bool(node.value)
        name = self.term(node, HELD)
        return lambda state: bool(state[name])

    def pair(self, left: ast.AST, kind: ast.cmpop, right: ast.AST
             ) -> Callable[[dict[Any, Any]], bool]:
        op = conditions._OPS.get(type(kind))
        if op is None:
            raise _Unweighed
        many = op in ("in", "not in")
        on_left = conditions._literals(left, False)
        on_right = conditions._literals(right, many)
        if on_left is not None and on_right is not None:
            said = _compare(op, on_left[0], on_right if many else on_right[0])
            return lambda _state: said
        if on_right is not None:
            return self.literal(self.term(left, COMPARED), op, on_right)
        if many:
            holder = self.term(right, HELD)
            what = repr(on_left[0]) if on_left is not None \
                else self.term(left, COMPARED)
            return self.fact("in", what, holder, op == "in")
        if on_left is not None:
            return self.literal(self.term(right, COMPARED),
                                conditions._FLIPPED[op]
                                if op in conditions._FLIPPED else op, on_left)
        a = self.term(left, COMPARED, HELD)
        b = self.term(right, COMPARED, HELD)
        if op in ("is", "is not"):
            return self.fact("is", *sorted((a, b)), op == "is")
        holds = _HOLDS[op]
        if a > b:
            a, b = b, a
            holds = "".join(_FLIP[c] for c in holds)
        key = ("than", a, b)
        self.out.facts[key] = None
        return lambda state: state[key] in holds

    def fact(self, kind: str, a: str, b: str, positive: bool
             ) -> Callable[[dict[Any, Any]], bool]:
        key = (kind, a, b)
        self.out.facts[key] = None
        return lambda state: state[key] == positive

    def literal(self, name: str, op: str, values: tuple[Any, ...]
                ) -> Callable[[dict[Any, Any]], bool]:
        if op in ("is", "is not") and not all(
                v is None or isinstance(v, bool) for v in values) \
                or op in conditions.ORDERING and (
                    isinstance(values[0], (str, bool)) or values[0] is None):
            raise _Unweighed
        self.out.against[name] += values
        other = values if op in ("in", "not in") else values[0]
        return lambda state: _compare(op, state[name], other)


def _numbers_of(against: Iterable[Any]) -> list[float]:
    return sorted({0, 1} | {v for v in against
                            if isinstance(v, (int, float))
                            and not isinstance(v, bool)})


def _any_values(against: list[Any]) -> list[Any]:
    """A value of each kind ``against`` tells apart: for one the converter
    cannot read, which may be any."""
    numbers = _numbers_of(against)
    out: list[Any] = [None, True, False, (), (None,), "", "\x00other"]
    out += dict.fromkeys(v for v in against if isinstance(v, str))
    out += [numbers[0] - 1, *numbers, numbers[-1] + 1]
    out += [(a + b) / 2 for a, b in zip(numbers, numbers[1:])]
    return out


@dataclass
class Answer:
    """What the chains asked before one say of it: ``dead``, its arms no
    answer leaves possible, with the source of the chain that says so; and
    the chain it follows (``follow``), whose arms (as they are kept, None:
    no way leads on from it to this one) each leave it the arm in
    ``arms``."""

    dead: dict[int, ChainCondition] = field(default_factory=dict)
    follow: ChainCondition | None = None
    arms: list[int | None] = field(default_factory=list)


class Answers:
    """What the chains asked say of one another, on the ways of ``ties``
    (kinetic_extract.choice_values.Ties)."""

    def __init__(self, ties: Any,
                 variables: dict[str, list[Assignment]],
                 name_sets: conditions.NameSets,
                 chains: list[ChainCondition]) -> None:
        self._t = ties
        self._variables = variables
        self._name_sets = name_sets
        self._left = STEPS_MAX
        self._weighed: dict[Any, dict[int, set[int]] | None] = {}
        self._reads: dict[Any, _Read | None] = {}
        self._domains: dict[Any, list[Any]] = {}
        # What stands (_ask): the terms asked for -> where they may change
        # (None: at any time), and for each (that, a chain) the pass it is
        # worked out in with its bit there.
        self._spots: dict[_Terms, _Key | None] = {}
        self._held: dict[tuple[_Key, int], tuple[dict[int, int], int]] = {}
        self._last: dict[int, tuple[dict[int, int], int]] | None = None
        self._at: dict[int, int] = {}
        # The chains asked, by a term of their tests, in the story's order.
        self._by_term: dict[str, list[ChainCondition]] = {}
        order = ties._order()
        for cond in chains:
            at = ties._menu_at.get(id(cond.record))
            if at is not None and conditions.asks(cond) \
                    and self._read(cond) is not None:
                self._at[id(cond)] = at
        self.chains = sorted((c for c in chains if id(c) in self._at),
                             key=lambda c: order[self._at[id(c)]])
        for cond in self.chains:
            for term in self._read(cond).uses:
                self._by_term.setdefault(term, []).append(cond)
        self._forks = {self._at[id(cond)] for cond in self.chains}
        self._before = self._pairs()

    def _pairs(self) -> dict[int, list[ChainCondition]]:
        """For each chain, those whose answer still stands at it."""
        singles: dict[int, list[tuple[_Terms, list[ChainCondition]]]] = {}
        for cond in self.chains:
            singles[id(cond)] = [
                (frozenset((term, use) for use in uses), sharing)
                for term, uses in self._read(cond).uses.items()
                if len(sharing := self._by_term[term]) > 1]
        try:
            self._ask((terms, c) for asked in singles.values()
                      for terms, sharing in asked for c in sharing)
            found = {id(cond): list({
                id(c): c for terms, sharing in singles[id(cond)]
                if self._key(terms) is not None for c in sharing
                if c is not cond
                and self._holds(terms, c, self._at[id(cond)])}.values())
                for cond in self.chains}
            self._ask((self._shared(c, cond), c) for cond in self.chains
                      for c in found[id(cond)])
            return {id(cond): [
                c for c in found[id(cond)] if self._holds(
                    self._shared(c, cond), c, self._at[id(cond)])]
                for cond in self.chains}
        except _TooFar:
            return {}

    def of(self, cond: ChainCondition) -> Answer:
        """What the chains asked before ``cond`` say of it."""
        out, at = Answer(), self._at[id(cond)]
        order = self._t._order()
        before = sorted(self._before.get(id(cond), ()),
                        key=lambda c: -order[self._at[id(c)]])
        tried = 0
        for first in before:
            if not conditions.asks(first):
                continue
            goes = self._weigh(first, cond)
            if goes is None:
                continue
            tried += 1
            if tried > TRIED_MAX:
                break
            fork = self._at[id(first)]
            arms: list[int | None] = []
            left: set[int] = set()
            sure = True
            for arm in first.kept or ():
                some = goes.get(arm, set()) - out.dead.keys() \
                    if self._reaches(fork, arm, at) else set()
                left |= some
                sure = sure and len(some) < 2
                arms.append(next(iter(some)) if len(some) == 1 else None)
            if not left:
                continue   # no way at all: not for this module to say
            for arm in cond.kept or ():
                if arm not in left:
                    out.dead.setdefault(arm, first)
            if len(left) == 1:
                break
            if sure:
                out.follow, out.arms = first, arms
                break
        return out

    # -- the tests ----------------------------------------------------------

    def _read(self, cond: ChainCondition) -> _Read | None:
        key = tuple(cond.texts) + (None,) * (
            len(cond.written) + cond.absent_else - len(cond.texts))
        if key not in self._reads:
            reader = _Reader(self._variables)
            try:
                reader.out.tests = [
                    None if text is None else reader.test(ast.parse(
                        text.strip(), mode="eval").body) for text in key]
                self._reads[key] = reader.out
            except (_Unweighed, SyntaxError, ValueError, TypeError,
                    RecursionError):
                self._reads[key] = None
        return self._reads[key]

    def _values(self, name: str, against: list[Any]) -> list[Any]:
        """The values one term is tried with: those the script gives a
        variable when the converter reads every line that sets it."""
        key = (name, frozenset((type(v), v) for v in against))
        if key not in self._domains:
            got = None
            if (_WORD_RE.fullmatch(name) or conditions.item_name(
                    ast.parse(name, mode="eval").body, self._variables)) \
                    and self._name_sets.why(name) is None \
                    and not self._t.unseen_sets(name):
                numbers = {0} | {v for v in against
                                 if conditions._whole(v)}
                try:
                    got = conditions._values_of(
                        name, conditions.sets_of(name, self._variables),
                        numbers if all(type(v) is int for v in against)
                        else None)
                except conditions._Unnamed:
                    got = None
            self._domains[key] = got or _any_values(against)
        return self._domains[key]

    def _weigh(self, first: ChainCondition, cond: ChainCondition
               ) -> dict[int, set[int]] | None:
        """The arms of ``cond`` that may go with each arm of ``first``, the
        values both read being the same; None when they say nothing."""
        a, b = self._read(first), self._read(cond)
        assert a is not None and b is not None
        key = (id(a), id(b), tuple(first.kept or ()), tuple(cond.kept or ()))
        if key not in self._weighed:
            got = self._try(a, b, set(first.kept or ()), set(cond.kept or ()))
            every = set(cond.kept or ())
            self._weighed[key] = None if got is None or all(
                got.get(arm) == every for arm in first.kept or ()) else got
        return self._weighed[key]

    def _try(self, a: _Read, b: _Read, of_a: set[int], of_b: set[int]
             ) -> dict[int, set[int]] | None:
        terms = list(dict.fromkeys([*a.uses, *b.uses]))
        facts = list(dict.fromkeys([*a.facts, *b.facts]))
        needed = [name for name in terms
                  if a.against.get(name) or b.against.get(name)
                  or HELD in a.uses.get(name, set()) | b.uses.get(name, set())]
        values = [self._values(name, a.against.get(name, [])
                               + b.against.get(name, []))
                  for name in needed]
        values += [["<", "=", ">"] if fact[0] == "than" else [True, False]
                   for fact in facts]
        if prod(map(len, values)) > COMBINATIONS_MAX:
            return None
        out: dict[int, set[int]] = {}
        for given in product(*values):
            state = dict(zip([*needed, *facts], given))
            one, two = a.arm(state), b.arm(state)
            if one in of_a and two in of_b:
                out.setdefault(one, set()).add(two)
        return out

    # -- the ways -------------------------------------------------------------

    def _shared(self, first: ChainCondition, cond: ChainCondition) -> _Terms:
        """The values both chains read, by how either does."""
        a, b = self._read(first), self._read(cond)
        assert a is not None and b is not None
        return frozenset((name, use) for name in a.uses.keys() & b.uses.keys()
                         for use in a.uses[name] | b.uses[name])

    def _key(self, terms: _Terms) -> _Key | None:
        """Where the values of ``terms`` may change, as `_skip` has the
        nodes: at some, and at every one after others."""
        if terms not in self._spots:
            nodes: set[int] = set()
            lasting: set[int] = set()
            key: _Key | None = (frozenset(), frozenset())
            for name, use in sorted(terms):
                spots: Spots | None = self._t.places().of_term(name, use)
                if spots is None:
                    key = None
                    break
                nodes |= spots.nodes
                lasting |= spots.lasting
            self._spots[terms] = key and (frozenset(nodes),
                                          frozenset(lasting))
        return self._spots[terms]

    def _holds(self, terms: _Terms, first: ChainCondition, at: int) -> bool:
        """Whether every way to ``at`` passes ``first``, no value of
        ``terms`` set after it (_ask)."""
        key = self._key(terms)
        if key is None:
            return False
        marks, bit = self._held[key, id(first)]
        return bool(marks.get(at, 0) >> bit & 1)

    def _ask(self, pairs: Iterable[tuple[_Terms, ChainCondition]]) -> None:
        """Work out for each of ``pairs`` where its chain's answer stands,
        BITS_MAX of them in one pass."""
        by_key: dict[_Key, dict[int, ChainCondition]] = {}
        for terms, cond in pairs:
            key = self._key(terms)
            if key is not None and (key, id(cond)) not in self._held:
                by_key.setdefault(key, {})[id(cond)] = cond
        todo = [(key, cond) for key, chains in by_key.items()
                for cond in chains.values()]
        skip = self._t._skip
        for lo in range(0, len(todo), BITS_MAX):
            part = todo[lo:lo + BITS_MAX]
            of_key: dict[_Key, int] = {}
            given: dict[int, int] = {}
            for bit, (key, cond) in enumerate(part):
                of_key[key] = of_key.get(key, 0) | 1 << bit
                at = self._at[id(cond)]
                given[at] = given.get(at, 0) | 1 << bit
            ends: dict[int, int] = {}
            for (nodes, lasting), bits in of_key.items():
                touched = {skip[n] for n in nodes}
                if lasting:
                    touched |= {skip[n] for n, on in enumerate(
                        self._t._after(sorted(lasting))) if on}
                for n in touched:
                    ends[n] = ends.get(n, 0) | bits
            keep = {n: ~bits for n, bits in ends.items() if n >= 0}
            marks = self._masks(
                lambda n, mask: mask & keep[n] if n in keep else mask,
                lambda n, mask: mask | given[n] if n in given else mask,
                True, len(part))
            for bit, (key, cond) in enumerate(part):
                self._held[key, id(cond)] = marks, bit

    def _reaches(self, fork: int, arm: int, at: int) -> bool:
        """Whether a way leads from an arm of the chain at ``fork`` to
        ``at``, the chain not passed again."""
        t = self._t
        if self._last is None:
            self._last = {}
            forks = sorted({
                self._at[id(first)] for cond in self.chains
                for first in self._before.get(id(cond), ())
                if conditions.asks(first) and conditions.asks(cond)
                and self._weigh(first, cond) is not None} | {fork})
            alts = [alt for n in forks for alt in t._alts[n]]
            self._left = ARM_STEPS_MAX
            try:
                for lo in range(0, len(alts), BITS_MAX):
                    self._arrive(alts[lo:lo + BITS_MAX])
            except _TooFar:
                pass
        ids = t._arm_ids[fork]
        got = self._last.get(t._alts[fork][ids.index(arm)]) \
            if arm in ids else None
        # One not worked out may lead there.
        return arm in ids and (got is None or bool(
            got[0].get(at, 0) >> got[1] & 1))

    def _arrive(self, alts: list[int]) -> None:
        """Work out where each of ``alts``, arms of chains, may be the last
        one taken of its chain."""
        t = self._t
        bit = {alt: k for k, alt in enumerate(alts)}
        others = {alt: ~sum(1 << bit[one] for one in t._alts[
            t._alt_of[alt][0]] if one in bit) for alt in {
                one for alt in alts for one in t._alts[t._alt_of[alt][0]]}}
        given = {alt: 1 << bit[alt] if alt in bit else 0 for alt in others}
        marks = self._masks(
            lambda _n, mask: mask,
            lambda n, mask: mask & others[n] | given[n]
            if n in others else mask, False, len(alts))
        assert self._last is not None
        self._last.update((alt, (marks, k)) for alt, k in bit.items())

    def _masks(self, before: Callable[[int, int], int],
               past: Callable[[int, int], int], every: bool, bits: int
               ) -> dict[int, int]:
        """The ``bits`` marks at each fork, those all ways from the start bring
        there (``every``) or any does. A way starts with none; coming to a
        node makes them ``before(node, marks)``, going on past it
        ``past(node, marks)`` of those. Read as Ties._arrive reads ways,
        each called label once, for the marks it is called with as what it
        makes of none and of all of them. What the story comes to by itself
        and copies of a label (kinetic_extract.called_again) jump out to is
        read once for all of them, not for each."""
        t = self._t
        skip, succ, callees = t._skip, t._succ, t._callees
        all_ = (1 << max(bits, 1)) - 1
        # context -> node -> what comes there: (of none, of all).
        # The story is in the context _STORY, the scenes a screen may jump to
        # from anywhere in _JUMPED (their `return` ends any call), those
        # called from anywhere in _CALLED, what copies jump out to in _LEFT.
        there: dict[int, dict[int, tuple[int, int]]] = {
            _STORY: {}, _JUMPED: {}, _CALLED: {}, _LEFT: {}}
        alone = t.by_itself()
        leaving: set[int] = set()
        ends_any = False
        gives: dict[int, tuple[int, int]] = {}
        users: dict[int, set[tuple[int, int]]] = {}
        # What is to go on from, the first in the story's order next.
        order = t._order()
        todo: list[tuple[int, int, int]] = []
        waiting: set[tuple[int, int]] = set()

        def meet(have: tuple[int, int] | None, more: tuple[int, int]
                 ) -> tuple[int, int]:
            if have is None:
                return more
            return (have[0] & more[0], have[1] & more[1]) if every \
                else (have[0] | more[0], have[1] | more[1])

        def add(one: tuple[int, int]) -> None:
            if one not in waiting:
                waiting.add(one)
                heappush(todo, (order[one[1]], *one))

        def put(ctx: int, node: int, more: tuple[int, int]) -> None:
            node = skip[node]
            if node < 0:
                return
            have = there[ctx].get(node)
            got = meet(have, more)
            if got != have:
                there[ctx][node] = got
                add((ctx, node))

        def through(entry: tuple[int, int], got: tuple[int, int]
                    ) -> tuple[int, int]:
            return entry[0] | got[0] & entry[1], entry[0] | got[1] & entry[1]

        def give(ctx: int, more: tuple[int, int]) -> None:
            got = meet(gives.get(ctx), more)
            if got != gives.get(ctx):
                gives[ctx] = got
                for user in users.get(ctx, ()):
                    add(user)

        for ctx, roots in ((_STORY, t._starts), (_JUMPED, t.places().jumped),
                           (_CALLED, t.places().called)):
            for n in roots:
                put(ctx, n, (0, 0))
        while todo:
            _place, ctx, n = heappop(todo)
            waiting.discard((ctx, n))
            self._left -= 1
            if self._left < 0:
                raise _TooFar
            lo, hi = there[ctx][n]
            if ctx >= 0 and alone[n] and t.copied(ctx):
                leaving.add(ctx)
                put(_LEFT, n, (lo, hi))
                if _LEFT in gives:
                    give(ctx, gives[_LEFT])
                continue
            lo, hi = before(n, lo), before(n, hi)
            if t._is_return[n]:
                if ctx != _STORY:
                    give(ctx, (lo, hi))
                    if ctx == _LEFT:
                        for of in leaving:
                            give(of, gives[_LEFT])
                    if ctx == _JUMPED and not ends_any:
                        ends_any = True
                        for of, at in list(there.items()):
                            for call in callees.keys() & at.keys():
                                add((of, call))
                continue
            if n in callees:
                if ends_any:
                    put(ctx, n + 1, (0, 0))
                if not callees[n]:
                    put(ctx, n + 1, (lo, hi))
                for entry in callees[n]:
                    if entry not in there:
                        there[entry] = {}
                        users[entry] = set()
                        put(entry, entry, (0, all_))
                    users[entry].add((ctx, n))
                    if entry in gives:
                        put(ctx, n + 1, through(gives[entry], (lo, hi)))
                continue
            lo, hi = past(n, lo), past(n, hi)
            for m in succ[n]:
                put(ctx, m, (lo, hi))
        # What each called label is called with.
        brought: dict[int, tuple[int, int]] = {
            _STORY: (0, 0), _JUMPED: (0, 0), _CALLED: (0, 0)}
        changed = True
        while changed:
            changed = False
            for ctx in leaving & brought.keys():
                got = meet(brought.get(_LEFT), brought[ctx])
                if got != brought.get(_LEFT):
                    brought[_LEFT], changed = got, True
            for entry, sites in users.items():
                for ctx, n in sites:
                    if ctx not in brought:
                        continue
                    lo, _hi = through(there[ctx][n], brought[ctx])
                    lo = before(n, lo)
                    got = meet(brought.get(entry), (lo, lo))
                    if got != brought.get(entry):
                        brought[entry], changed = got, True
        out: dict[int, int] = {}
        for ctx, at in there.items():
            if ctx not in brought:
                continue
            for n in self._forks & at.keys():
                lo = before(n, through(at[n], brought[ctx])[0])
                out[n] = lo if n not in out else \
                    out[n] & lo if every else out[n] | lo
        return out


class _TooFar(Exception):
    """STEPS_MAX or ARM_STEPS_MAX is used up."""

