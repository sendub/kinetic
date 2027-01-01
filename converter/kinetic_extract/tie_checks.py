"""Whether a tie of kinetic_extract.conditions._followed holds on every way
of the story (docs/plan.md Phase 69 item 5d; docs/extracting.md,
"Conditions").

That rule ties an `if` chain to the one menu whose choices set its
variable by where the lines stand, not by how the story runs. Two stories
break it: one that comes to the test past the menu, reading an arm no
choice takes, whose lines the tie leaves out; and one that comes back
through the menu and picks a choice that sets nothing, where the value is
the earlier pick's. TieChecks says of each tie:

- PROVEN: every way of the story (kinetic_extract.choice_values.Ties, each
  `if` arm one a way may take) reads the arm the tie gives.
- MISSED: so it is after every choice, and some ways miss the menu. The
  arms they read are the answer's second part.
- DISPROVED: a play of the story reads another arm after a choice.
- UNCHECKED: neither, and why.

The ways alone never disprove a tie: a program's shape allows ways no
reader can go (a scene played once looks like a loop, a test the same as
the one round the menu may seem to go the other way). So where they do not
prove one the story is played (_play): from its start, each variable set
as its lines set it, only the arms and choices the values allow taken.
A test the converter does not read gives one answer all through a play. A
play ends where the converter only supposes how the story goes on (a
computed jump, a screen's button that may not show), so it may miss a way,
not make one up. A variable a function or a screen sets is not known past
each call of it (kinetic_extract.value_places), and one that may change at
any time is never known (docs/plan.md Phase 69 item 5e).
"""

from __future__ import annotations

import ast
import bisect
import random
import re
from collections.abc import Callable
from typing import Any

from . import conditions
from .choice_values import _TooLarge
from .conditions import UNKNOWN, Assignment, ChoiceTree

PROVEN, MISSED, DISPROVED, UNCHECKED = ("proven", "missed", "disproved",
                                        "unchecked")
# How many steps the ways of all the ties may take together; how many
# times the story is played, the steps of all plays together and of one,
# and how often one may come to the same place: counts, so a story reads the
# same every time.
STEPS_MAX = 20_000_000
PLAYS_MAX = 400
PLAY_STEPS_MAX = 2_000_000
PLAY_MAX = 50_000
TURNS_MAX = 100

# A value not known, nothing assumed of it yet (_assumed); one not set yet
# and with no default, at a test of which Ren'Py stops.
_FREE: Any = ("free", None, frozenset())
_UNSET: Any = ("unset",)

_HEAD_RE = re.compile(r"^(?:if|elif)\b(.*):\s*$", re.S)

# (PROVEN, MISSED, DISPROVED or UNCHECKED; the arms that ways missing the
# menu read; why it is UNCHECKED).
Answer = tuple[str, set[int], str]


class TieChecks:
    """The checks of one story's ties, on the ways of ``ties``."""

    def __init__(self, ties: Any) -> None:
        self._t = ties
        self._left = STEPS_MAX
        self._done: dict[str, dict[int, Answer]] = {}
        # The tests of each fork (_tests_at), and each part's Test.
        self._tests: dict[int, list[ast.AST | None]] = {}
        self._atoms: dict[int, Any] = {}
        # The plays: per test, each reading (the play, its step, the
        # value); per play, each menu's picks as (step, choice).
        self._reads: dict[int, list[tuple[int, int, Any]]] | None = None
        self._picks: list[dict[int, list[tuple[int, int]]]] = []
        self._starts: dict[str, Any] = {}
        self._sets: dict[str, list[Assignment]] = {}
        self._lines: dict[int, list[tuple[Assignment, bool]]] = {}
        # The variables a test reads that no line of the program sets:
        # those not known past a node, and those never known.
        self._read: set[str] = set()
        self._shaken: dict[int, list[str]] = {}
        self._never: set[str] = set()

    def check(self, record: Any, var: str, sets: list[Assignment],
              tree: ChoiceTree) -> Answer:
        """What the ways say of ``tree``, which ties the chain ``record``
        on ``var``."""
        t = self._t
        at = t._menu_at.get(id(record))
        if at is None or not t._story[at] or t._any_time[at]:
            return UNCHECKED, set(), "no way from the story's start to it"
        if var not in self._done:
            self._done[var] = self._all(var, sets, tree)
        return self._done[var].get(at, (
            UNCHECKED, set(), "its tests are not read there"))

    def _all(self, var: str, sets: list[Assignment], tree: ChoiceTree
             ) -> dict[int, Answer]:
        """The answer for each test of ``var``, all of which ``tree``
        ties (_followed reads the variable alone)."""
        t = self._t
        tests = {at: arms for at in t._tests[var]
                 if t._story[at] and not t._any_time[at]
                 and (arms := self._arms(at)) is not None}

        def none(why: str) -> dict[int, Answer]:
            return {at: (UNCHECKED, set(), why) for at in tests}

        out: dict[int, Answer] = {}
        held, left = var in t._vars, t._left
        t._left = self._left
        try:
            known = t._sets_of(var, sets)
            if known is None:
                return none(f"a line that sets {var} is on no way the "
                            "converter follows, or may run at any time")
            menus = self._menus(tree)
            if menus is None:
                return none("its menu is not read there")
            for at, arm_of in tests.items():
                given = dict(tree.ways(arm_of))
                wrong, past = self._ways(at, var, known, arm_of, tree, given)
                lost = past - set(given.values())
                if wrong or lost:
                    out[at] = self._played(at, arm_of, menus, given)
                    if not wrong and out[at][1] >= lost:
                        out[at] = (MISSED, past, "")
                else:
                    out[at] = (MISSED if past else PROVEN, past, "")
        except _TooLarge:
            if not held:
                t._vars.pop(var, None)
            return none("its ways are too many to follow")
        finally:
            self._left, t._left = max(t._left, 0), left
        return out

    def _arms(self, at: int) -> Callable[[Any], int] | None:
        """The arm a value takes at the test ``at``; None when its tests
        are not on one variable."""
        tests = [None if expr is None else self._atom(expr) or UNKNOWN
                 for expr in self._tests_at(at)]
        if not tests or UNKNOWN in tests:
            return None
        return lambda value: next(
            (k for k, test in enumerate(tests)
             if test is None or test.holds(value)), len(tests) - 1)

    def _menus(self, tree: ChoiceTree) -> dict[tuple[int, ...], int] | None:
        """The menus of ``tree``, each by the choices leading to it; None
        when one is not in the program as its record has it."""
        out: dict[tuple[int, ...], int] = {}
        todo: list[tuple[ChoiceTree, tuple[int, ...]]] = [(tree, ())]
        while todo:
            one, path = todo.pop()
            fork = self._t._menu_at.get(id(one.record))
            if fork is None \
                    or len(self._t._alts[fork]) != len(one.values):
                return None
            out[path] = fork
            todo += [(inner, path + (k,)) for k, inner in enumerate(one.nested)
                     if inner is not None]
        return out

    # -- every way, each `if` arm one it may take ---------------------------

    def _ways(self, at: int, var: str, known: Any,
              arm_of: Callable[[Any], int], tree: ChoiceTree,
              given: dict[tuple[int, ...], int]) -> tuple[bool, set[int]]:
        """Whether some way to the test ``at`` reads another arm than the
        one ``given`` for the choices it passed last; and the arms read by
        those that miss a menu of ``tree``, which are given none."""
        t = self._t
        past: set[int] = set()

        def differs(path: tuple[int, ...], facts: int) -> bool:
            """Whether ways that leave ``facts`` after the choices
            ``path`` do not read the arm given for them."""
            arms = set()
            for bit, (value, source) in enumerate(known.gives):
                if not facts >> bit & 1:
                    continue
                if bit == 1 and source is None:
                    continue   # no `default`: Ren'Py stops at a test of it
                arms.add(arm_of(value))
            arm = _given(given, path)
            if arm is None:
                past.update(arms)
                return False
            return bool(arms - {arm})

        def wrong(one: ChoiceTree, path: tuple[int, ...],
                  stops: frozenset[int], before: int) -> bool:
            fork = t._menu_at[id(one.record)]
            stops = stops | {fork}
            found = False
            for m in t._succ[fork]:
                if m not in t._alt_of:
                    # Past the menu, its choices all used up.
                    found |= differs(path, known.through(
                        t._ways(var, stops, m, at), before))
            for k, alt in enumerate(t._alts[fork]):
                inner, way = one.nested[k], path + (k,)
                if inner is None:
                    found |= differs(way, known.through(
                        t._ways(var, stops, alt, at), before))
                    continue
                within = t._menu_at[id(inner.record)]
                found |= differs(way, known.through(
                    t._ways(var, stops | {within}, alt, at), before))
                found |= wrong(inner, way, stops, known.through(
                    t._ways(var, stops, alt, within), before))
            return found

        fork = t._menu_at[id(tree.record)]
        differs((), t._ways(var, frozenset({fork}), None, at))
        found = wrong(tree, (), frozenset(),
                      t._ways(var, frozenset(), None, fork))
        return found, past

    # -- the story played ----------------------------------------------------

    def _played(self, at: int, arm_of: Callable[[Any], int],
                menus: dict[tuple[int, ...], int],
                given: dict[tuple[int, ...], int]) -> Answer:
        """The answer the plays give for a tie the ways do not prove."""
        if self._reads is None:
            self._play_all()
        assert self._reads is not None
        lost: set[int] = set()
        for play, step, value in self._reads.get(at, ()):
            arm = arm_of(value)
            of = _given(given, self._picked(play, step, menus))
            if of is None:
                lost.add(arm)
            elif of != arm:
                return DISPROVED, set(), ""
        return UNCHECKED, lost, (
            "some way of the program would read another arm there, and no "
            "play of the story was found that does")

    def _picked(self, play: int, step: int,
                menus: dict[tuple[int, ...], int]) -> tuple[int, ...]:
        """The choices last picked at a tie's ``menus`` before ``step`` of
        the play, from the outer one inwards."""
        out: tuple[int, ...] = ()
        since = -1
        while out in menus:
            made = self._picks[play].get(menus[out], [])
            k = bisect.bisect_left(made, (step, -1)) - 1
            if k < 0 or made[k][0] < since:
                break
            since, choice = made[k]
            out += (choice,)
        return out

    def _play_all(self) -> None:
        """Play the story from its start, each time taking what the plays
        before took least, and keep what the tests of a tie read."""
        t = self._t
        self._reads = {}
        for n in t._heads:
            for expr in self._tests_at(n):
                self._name_items(expr)
        for var in [*(v for v in t._assigned if not v.endswith(
                (conditions.ITEMS, conditions.HELD))), *self._sets]:
            assigned = self._sets_of(var)
            loose = t._loose.get(var, ())
            for a in assigned:
                if a.op in ("default", "define"):
                    continue
                for n in t._sources.get(a.source, ()):
                    self._lines.setdefault(n, []).append((a, False))
                for n, source in loose:
                    if source == a.source:
                        self._lines.setdefault(n, []).append((a, True))
        self._shake()
        chance = random.Random(69)
        taken: dict[int, int] = {}
        left = PLAY_STEPS_MAX
        for play in range(PLAYS_MAX if t._starts else 0):
            self._picks.append({})
            left -= self._play(play, chance.choice(t._starts), taken, chance)
            if left <= 0:
                break

    def _shake(self) -> None:
        """Where the variables the tests read are set by lines a play does
        not run: a function's, a screen's, one that sets it by its name."""
        t = self._t
        for var in sorted(self._read):
            if t._name_sets.why(var, True) is not None:
                self._never.add(var)
                continue
            sources = {a.source for a in self._sets_of(var)
                       if a.op not in ("default", "define")
                       and a.source not in t._sources
                       and not any(source == a.source for _n, source
                                   in t._loose.get(var, ()))
                       and (var, a.source) not in t._replayed}
            if not sources:
                continue
            spots = t.places().of_lines(sorted(sources))
            if spots is None or spots.lasting:
                self._never.add(var)
                continue
            for n in spots.nodes:
                if t._skip[n] >= 0:
                    self._shaken.setdefault(t._skip[n], []).append(var)
        for var in sorted(self._read - self._never):
            for n in t.unseen(var, self._sets_of(var), set()):
                self._shaken.setdefault(n, []).append(var)

    def _play(self, play: int, n: int, taken: dict[int, int],
              chance: random.Random) -> int:
        """One play from the node ``n``; the steps it took."""
        t, reads, picks = self._t, self._reads, self._picks[play]
        assert reads is not None
        values: dict[str, Any] = {}
        back: list[int] = []
        been: dict[int, int] = {}
        for step in range(PLAY_MAX):
            n = t._skip[n]
            if n < 0 or t._is_return[n] and not back:
                return step
            for var in self._shaken.get(n, ()):
                values[var] = _FREE
            if t._is_return[n]:
                n = back.pop()
                continue
            if n in t._callees:
                entries = t._callees[n]
                if entries:
                    if (n, entries[0]) in t._supposed:
                        return step
                    back.append(n + 1)
                n = entries[0] if entries else n + 1
                continue
            for line, weak in self._lines.get(n, ()):
                before = self._value(values, line.var)
                after = _set_by(line, before)
                values[line.var] = _FREE if line.var in self._never \
                    or weak and after != before else after
            record = t._record_at.get(n)
            if record is not None and record.condition is not None:
                value = self._value(values, record.condition.variable)
                if not _is_free(value) and value != _UNSET:
                    reads.setdefault(n, []).append((play, step, value))
            ways = [(m, held) for j, m in enumerate(t._succ[n])
                    if (n, m) not in t._supposed
                    and (held := self._enter(n, j, values)) is not None]
            if not ways:
                return step
            if len(ways) > 1:
                least = min(taken.get(m, 0) for m, _held in ways)
                ways = [way for way in ways if taken.get(way[0], 0) == least]
            n, held = chance.choice(ways) if len(ways) > 1 else ways[0]
            values.update(held)
            taken[n] = taken.get(n, 0) + 1
            been[n] = been.get(n, 0) + 1
            if been[n] > TURNS_MAX:
                return step   # a loop these values never leave
            if n in t._alt_of:
                fork, k = t._alt_of[n]
                picks.setdefault(fork, []).append((step, k))
        return PLAY_MAX

    # -- values and tests ----------------------------------------------------

    def _name_items(self, expr: ast.AST | None) -> None:
        """Keep the variables a test reads (_shake), and the dictionary
        parts (conditions.item_name) among those a play sets, each one that
        some line the play does not run may change as set nowhere: it may
        be anything."""
        if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not):
            self._name_items(expr.operand)
        elif isinstance(expr, ast.BoolOp):
            for part in expr.values:
                self._name_items(part)
        elif expr is None or (test := self._atom(expr)) is None:
            return
        elif not conditions.is_item(test.var):
            self._read.add(test.var)
        elif test.var not in self._sets:
            sets = conditions.sets_of(test.var, self._t._assigned)
            self._sets[test.var] = sets if all(
                a.unread() is None and (a.op in ("default", "define")
                                        or a.source in self._t._sources)
                for a in sets) else []

    def _sets_of(self, name: str) -> list[Assignment]:
        return self._sets[name] if name in self._sets \
            else conditions.sets_of(name, self._t._assigned)

    def _value(self, values: dict[str, Any], name: str) -> Any:
        """The variable's value, its `default` until a line sets it. A
        field Ren'Py keeps between plays is None in a reader's first; one
        only Python sets may be anything, the same all through."""
        if name in values:
            return values[name]
        if name not in self._starts:
            sets = self._sets_of(name)
            starts = [a for a in sets if a.op in ("default", "define")]
            value = starts[0].literal() if len(starts) == 1 else UNKNOWN
            self._starts[name] = \
                _FREE if name in self._never else \
                None if not starts and name.startswith("persistent.") else \
                _FREE if not sets else \
                _UNSET if not starts else \
                _FREE if value is UNKNOWN else value
        return self._starts[name]

    def _tests_at(self, n: int) -> list[ast.AST | None]:
        """Each arm's or choice's test at the fork ``n``, None for an
        `else` or a choice always offered; [] when they are not known."""
        if n not in self._tests:
            heads = self._t._heads.get(n, [])
            if len(heads) != len(self._t._alts.get(n, ())):
                heads = []
            self._tests[n] = [self._parse(head, self._is_menu(n))
                              for head in heads]
        return self._tests[n]

    def _is_menu(self, n: int) -> bool:
        record = self._t._record_at.get(n)
        return record is not None and record.condition is None

    def _parse(self, head: str | None, menu: bool) -> ast.AST | None:
        """A test as Python: an `if` line's, or a choice's own; one that
        is none reads as a name no script sets."""
        text = head or ""
        if not menu:
            line = _HEAD_RE.match(text)
            text = line[1] if line else ""
        if not text.strip():
            return None
        try:
            return ast.parse(text.strip(), mode="eval").body
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            return ast.Name("?", ast.Load())

    def _atom(self, expr: ast.AST) -> Any:
        """The conditions.Test one part of a test is, or None."""
        if id(expr) not in self._atoms:
            try:
                got = conditions.read_test(ast.unparse(expr),
                                           self._t._assigned, True)[0]
            except (ValueError, RecursionError):
                got = None
            self._atoms[id(expr)] = got
        return self._atoms[id(expr)]

    def _enter(self, n: int, j: int, values: dict[str, Any]
               ) -> dict[str, Any] | None:
        """What the way ``j`` out of the fork ``n`` shows of the values,
        each test before an arm not met and its own met; None when they
        do not allow it."""
        tests = self._tests_at(n)
        held: dict[str, Any] | None = {}
        if j < len(tests):
            for k in ([j] if self._is_menu(n) else range(j + 1)):
                expr = tests[k]
                if expr is not None and held is not None:
                    held = self._hold(expr, k == j, values, held)
        return held

    def _hold(self, expr: ast.AST, truth: bool, values: dict[str, Any],
              held: dict[str, Any]) -> dict[str, Any] | None:
        """``held``, what is known over ``values``, with ``expr`` found
        ``truth``; None when they do not allow it. Of a value not known
        each test read is held to until a line sets it again."""
        if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not):
            return self._hold(expr.operand, not truth, values, held)
        if isinstance(expr, ast.BoolOp):
            if isinstance(expr.op, ast.And) == truth:
                for part in expr.values:
                    got = self._hold(part, truth, values, held)
                    if got is None:
                        return None
                    held = got
                return held
            may = [got for part in expr.values if (got := self._hold(
                part, truth, values, held)) is not None]
            return may[0] if len(may) == 1 else held if may else None
        if isinstance(expr, ast.Constant):
            return held if bool(expr.value) == truth else None
        test = self._atom(expr)
        if test is None:
            # Not read: one answer all through the play.
            said = ast.unparse(expr)
            before = held.get(said, values.get(said))
            return {**held, said: truth} if before in (None, truth) else None
        value = held[test.var] if test.var in held \
            else self._value(values, test.var)
        if value == _UNSET:
            return None
        if not _is_free(value):
            return held if test.holds(value) == truth else None
        got = _assumed(value, test if truth else test.negated())
        return None if got is None else {**held, test.var: got}


def _given(given: dict[tuple[int, ...], int], path: tuple[int, ...]
           ) -> int | None:
    """The arm a tie gives a reader who made the picks ``path``; None for
    one who is asked, a pick it needs not made."""
    return next((given[path[:n]] for n in range(len(path), 0, -1)
                 if path[:n] in given), None)


def _is_free(value: Any) -> bool:
    return isinstance(value, tuple) and value[0] == "free"


def _set_by(line: Assignment, value: Any) -> Any:
    """What the line leaves the variable as."""
    if line.op == "=":
        got = line.literal()
        return _FREE if got is UNKNOWN else got
    if line.op in ("+=", "-=") and type(value) in (int, float):
        try:
            by = ast.literal_eval(line.value.strip())
        except (ValueError, SyntaxError, TypeError, MemoryError,
                RecursionError):
            return _FREE
        if type(by) in (int, float):
            return value + by if line.op == "+=" else value - by
    return _FREE


def _assumed(value: Any, test: Any) -> Any:
    """A value not known once ``test`` holds of it, None when the tests
    held of it before rule that out: whole numbers as ranges, any other
    test as itself."""
    _free, ranges, held = value
    numbers = test.whole_numbers()
    if numbers is not None and test.op:
        left = numbers if ranges is None else conditions.minus(
            list(ranges), conditions.complement(numbers))
        return ("free", tuple(conditions.normal(left)), held) if left \
            else None
    truth, back = test.truth(), test.negated()
    key, other = ((truth, not truth) if truth is not None else
                  ((test.op, test.values), (back.op, back.values)))
    return None if other in held else ("free", ranges, held | {key})
