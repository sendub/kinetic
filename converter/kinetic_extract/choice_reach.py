"""How far each choice reaches (docs/plan.md Phase 69 item 1): for every
decision a reader answers, the later decisions that test the answer, the
parts of the story that differ from route to route, and the parts read only
with one route of each of two choices.

The same as player/src/machine/choicereach.ts, function for function, over
the decisions as folder_model.py resolves them. The comment at the top of
that file defines the words (choice, test, follower, reach, part, need,
pairing, in play) and the rules for shared scenes, endings, routes going
back and picks not known; change both together. fixtures/route-shapes.json
holds the two to the same answers (player/src/render/routeshape.test.ts,
converter/tests/test_routes.py), and `kinetic routes` prints them.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, NamedTuple

from kinetic_extract.folder_model import Decision, Take

# One way to come to something: for each choice it depends on, the routes
# that will do. A choice not in it may be answered any way.
Way = dict[int, tuple[int, ...]]
# How many of a choice's routes leave it open which was picked.
AllOf = Callable[[int], int]

# More ways than this to one place are taken as what they have in common.
WAYS = 32


class Picks(NamedTuple):
    """Some routes of one decision, by their positions, ascending."""

    decision: int
    routes: tuple[int, ...]


class Part(NamedTuple):
    """One part of a route: its own span, or its way through a follower
    (`route` -1, `start` and `end` -1 where the decision is passed)."""

    decision: int
    route: int
    start: int
    end: int
    needs: tuple[Picks, ...] = ()


class Pairing(NamedTuple):
    """A follower's route read only with these routes of two choices."""

    decision: int
    route: int
    start: int
    end: int
    picks: tuple[Picks, Picks]


@dataclass
class Reach:
    """How far one choice reaches."""

    decision: int
    followers: list[int]  # the tests of it, in story order
    end: int  # the last item it matters at
    parts: list[list[Part]]  # for each of its routes, in story order
    in_play: list[tuple[int, int]]  # disjoint spans of items, ascending


@dataclass
class ChoiceReach:
    choices: list[Reach] = field(default_factory=list)  # in story order
    pairings: list[Pairing] = field(default_factory=list)
    most_in_play: int = 0  # the most choices in play at once
    most_at: int = -1  # the first item where they are


# ---------------------------------------------------------------------------
# Ways
# ---------------------------------------------------------------------------

def _both(a: Way, b: Way) -> Way | None:
    """Both at once; None when no reader does both."""
    out = dict(a)
    for choice, routes in b.items():
        kept = tuple(r for r in out[choice] if r in routes) \
            if choice in out else routes
        if not kept:
            return None
        out[choice] = kept
    return out


def _within(a: Way, b: Way) -> bool:
    """Whether every reader who comes by ``a`` comes by ``b`` too."""
    return all(choice in a and set(a[choice]) <= set(routes)
               for choice, routes in b.items())


def _union(a: tuple[int, ...], b: tuple[int, ...]) -> tuple[int, ...]:
    return tuple(sorted({*a, *b}))


def _either(a: Way, b: Way, all_of: AllOf) -> Way | None:
    """The one way that is either of the two exactly; None where none is."""
    if _within(a, b):
        return b
    if _within(b, a):
        return a
    if a.keys() != b.keys():
        return None
    differs = [choice for choice in a if a[choice] != b[choice]]
    if len(differs) != 1:
        return None
    out = dict(a)
    choice = differs[0]
    out[choice] = _union(a[choice], b[choice])
    if len(out[choice]) >= all_of(choice):
        del out[choice]
    return out


def _common(ways: list[Way], all_of: AllOf) -> Way:
    """What every one of ``ways`` asks for: the least a reader needs."""
    out: Way = {}
    for choice in (ways[0] if ways else {}):
        if all(choice in way for way in ways):
            joined = tuple(sorted({r for way in ways for r in way[choice]}))
            if len(joined) < all_of(choice):
                out[choice] = joined
    return out


def _add_way(ways: list[Way], way: Way, all_of: AllOf) -> None:
    """Add a way to ``ways``, joined with those it differs little from."""
    k = 0
    while k < len(ways):
        joined = _either(ways[k], way, all_of)
        if joined is None:
            k += 1
            continue
        del ways[k]
        way = joined
        k = 0
    ways.append(way)
    if len(ways) > WAYS:
        ways[:] = [_common(ways, all_of)]


def _both_of(a: list[Way], b: list[Way], all_of: AllOf) -> list[Way]:
    """The ways to do one of ``a`` and one of ``b`` at once."""
    out: list[Way] = []
    for one in a:
        for other in b:
            way = _both(one, other)
            if way is not None:
                _add_way(out, way, all_of)
    return out


def _admits(way: Way, choice: int, route: int) -> bool:
    """Whether a reader coming by ``way`` may have picked ``route``."""
    return choice not in way or route in way[choice]


def _without(way: Way, choice: int, held: Way) -> Way:
    """``way`` without what it asks of ``choice``, or what ``held`` asks
    as well."""
    return {at: routes for at, routes in way.items()
            if at != choice
            and not (at in held and set(held[at]) <= set(routes))}


def _picks_of(way: Way) -> tuple[Picks, ...]:
    return tuple(Picks(*pick) for pick in sorted(way.items()))


# ---------------------------------------------------------------------------
# The decisions
# ---------------------------------------------------------------------------

@dataclass
class _Answers:
    """What a decision's picks come to: for each of its routes, then for
    passing it, the ways to it from the choices it reads."""

    routes: list[list[Way]]
    passes: list[Way]


class _Coming(NamedTuple):
    """The routes of a choice at a later test: those that come to it, and
    how many read on as far as that, whether past it or to it."""

    routes: list[int]
    going: int


# Where a reader may come to: spans of items, disjoint and ascending.
Course = list[tuple[int, float]]


def _coming_by(course: list[Course], index: int) -> _Coming:
    return _Coming(
        [route for route, spans in enumerate(course)
         if _comes_to(spans, index)],
        sum(1 for spans in course if any(end >= index for _s, end in spans)))


class _Meeting(NamedTuple):
    """A choice's reader at one of its followers: the ways to come to it,
    and to each of its routes, by position, then to passing it."""

    test: int
    into: list[Way]
    ways: list[list[Way]]


def choice_reach(decisions: list[Decision]) -> ChoiceReach:
    """How far each choice among the resolved decisions reaches."""
    order = [d.index for d in sorted(decisions,
                                     key=lambda d: (d.after, d.index))]

    def route_count(choice: int) -> int:
        return len(decisions[choice].routes)

    followers = _followers(decisions, order)
    leads = _leads(decisions)
    courses = _Courses(decisions, leads)
    answers = _answers(decisions, courses, order, route_count)
    holders = _Holders(decisions, leads, answers, route_count)

    meetings: dict[int, list[_Meeting]] = {}
    # For each test and choice, the routes of the choice that come there. The
    # other tests of the choice before it count only for its followers.
    comings: dict[tuple[int, int], _Coming] = {}

    def coming(test: int, choice: int) -> _Coming:
        if (test, choice) not in comings:
            comings[test, choice] = _coming_by(
                [courses.route(choice, at)
                 for at in range(route_count(choice))],
                decisions[test].after)
        return comings[test, choice]

    for choice, tests in followers.items():
        held = holders.of(choice)
        least = _common(held, route_count)
        course = [courses.route(choice, at)
                  for at in range(route_count(choice))]
        meetings[choice] = []
        for test in tests:
            into = _both_of(held, holders.of(test), route_count)
            ways = [_both_of(into, answer, route_count) for answer
                    in [*answers[test].routes, answers[test].passes]]
            after = decisions[test].after
            here = comings[test, choice] = _coming_by(course, after)
            for route in here.routes:
                # Where the route always comes here, it reads on only as
                # its ways through do. What lies behind is done with: the
                # tests are in story order.
                if not any(_admits(way, choice, route)
                           and not _without(way, choice, least)
                           for way in into):
                    continue
                on = [courses.route(test, at) if at < route_count(test)
                      else courses.past(test)
                      for at, some in enumerate(ways)
                      if any(_admits(way, choice, route) for way in some)]
                if on:
                    course[route] = _turned(course[route], after,
                                            _joined(*on))
            meetings[choice].append(_Meeting(test, into, ways))

    pairings: dict[tuple[int, int, tuple[Picks, Picks]], Pairing] = {}
    choices: list[Reach] = []
    for choice in order:
        own = decisions[choice]
        if own.follows >= 0:
            continue
        parts = [[Part(choice, at, start, end)]
                 for at, (start, end, _result) in enumerate(own.routes)]
        least = _common(holders.of(choice), route_count)
        for meeting in meetings.get(choice, []):
            _add_parts(parts, pairings, choice, meeting, least, decisions,
                       lambda at, test=meeting.test: coming(test, at))
        tests = followers.get(choice, [])
        end = max(decisions[at].menu_end for at in [choice, *tests])
        choices.append(Reach(choice, tests, end, parts,
                             holders.played_in(choice, end)))
    most, most_at = _most(choices)
    return ChoiceReach(
        choices,
        sorted(pairings.values(), key=lambda pair: (
            pair.start, pair.picks[0].decision, pair.picks[1].decision)),
        most, most_at)


def _add_parts(parts: list[list[Part]],
               pairings: dict[tuple[int, int, tuple[Picks, Picks]], Pairing],
               choice: int, meeting: _Meeting, least: Way,
               decisions: list[Decision],
               coming: Callable[[int], _Coming]) -> None:
    """Add what each route of ``choice`` reads at one of its followers and
    the routes beside it do not, and note the pairings there."""
    test, into, ways = meeting

    def all_of(at: int) -> int:
        return coming(at).going

    # Only the routes that come here count: an answer that suits all of them
    # is no difference.
    here = [route for route in coming(choice).routes
            if any(_admits(way, choice, route) for way in into)]
    for at, some in enumerate(ways):
        left = [_without(way, -1, least)
                for way in _lasting_by(some, coming)]
        passed = at == len(decisions[test].routes)
        start, end = (-1, -1) if passed else decisions[test].routes[at][:2]
        place = (test, -1 if passed else at, start, end)
        if not passed:
            _pair(pairings, place, choice, left)
        mine: list[list[Way]] = []
        for route in here:
            out: list[Way] = []
            for way in left:
                if _admits(way, choice, route):
                    _add_way(out, _without(way, choice, {}), all_of)
            mine.append(out)
        texts = [sorted(_picks_of(way) for way in out) for out in mine]
        if all(text == texts[0] for text in texts):
            continue
        for route, out in zip(here, mine):
            if out:
                parts[route].append(
                    Part(*place, _picks_of(_common(out, all_of))))


def _pair(pairings: dict[tuple[int, int, tuple[Picks, Picks]], Pairing],
          place: tuple[int, int, int, int], choice: int,
          ways: list[Way]) -> None:
    """Note the pairings of ``choice`` that ``ways`` to a follower's route
    make."""
    for way in ways:
        if choice not in way:
            continue
        for other, routes in way.items():
            if other == choice:
                continue
            first, second = sorted([Picks(choice, way[choice]),
                                    Picks(other, routes)])
            # A test of both is met from each of them.
            pairings.setdefault((place[0], place[1], (first, second)),
                                Pairing(*place, (first, second)))


def _lasting_by(ways: list[Way], coming: Callable[[int], _Coming]
                ) -> list[Way]:
    """``ways`` for the routes that come to a test, asking for no needless
    one."""
    out: list[Way] = []
    for way in ways:
        kept = {choice: tuple(r for r in routes
                              if r in coming(choice).routes)
                for choice, routes in way.items()}
        if all(kept.values()):
            _add_way(out, {choice: routes for choice, routes in kept.items()
                           if len(routes) < coming(choice).going},
                     lambda choice: coming(choice).going)
    return out


def _read_by(decision: Decision) -> list[int]:
    """The decisions a test's table reads, at any depth."""
    if decision.follows < 0:
        return []
    out = [decision.follows]

    def walk(takes: list[Take]) -> None:
        for take in takes:
            if not isinstance(take, int):
                out.append(take[0])
                walk(take[1])

    walk(decision.takes)
    return out


def _followers(decisions: list[Decision], order: list[int]
               ) -> dict[int, list[int]]:
    """For each choice that any test comes down to, those tests in story
    order."""
    roots: dict[int, dict[int, None]] = {}
    out: dict[int, list[int]] = {}
    for at in order:
        found: dict[int, None] = {}
        for read in _read_by(decisions[at]):
            found.update({read: None} if decisions[read].follows < 0
                         else roots.get(read, {}))
        roots[at] = found
        for root in found:
            out.setdefault(root, []).append(at)
    return out


def _answers(decisions: list[Decision], courses: _Courses,
             order: list[int], all_of: AllOf) -> dict[int, _Answers]:
    """Each decision's `_Answers`, by its index. A pick whose route does not
    come to a test (it ended the story, say) is none of the test's
    answers."""
    answers: dict[int, _Answers] = {}
    for at in order:
        decision = decisions[at]
        if decision.follows < 0:
            answers[at] = _Answers(
                [[{at: (route,)}] for route in range(len(decision.routes))],
                [])
            continue
        found: list[list[Way]] = [[] for _route in decision.routes]
        passes: list[Way] = []

        def add(to: list[Way], ways: list[Way]) -> None:
            for way in ways:
                _add_way(to, way, all_of)

        after = decision.after

        def walk(tested: int, takes: list[Take], by: list[Way]) -> None:
            # Not come to yet, or passed: no pick is known, so the test asks.
            known = answers.get(tested)
            unknown = by if known is None \
                else _both_of(by, known.passes, all_of)
            for to in found:
                add(to, unknown)
            for route, take in enumerate(takes):
                if known is None:
                    break
                ways = _both_of(by, known.routes[route], all_of)
                if not ways or not _comes_to(courses.route(tested, route),
                                             after):
                    continue
                if isinstance(take, int):
                    add(passes if take < 0 else found[take], ways)
                else:
                    walk(take[0], take[1], ways)

        walk(decision.follows, decision.takes, [{}])
        answers[at] = _Answers(found, passes)
    return answers


# What goes on into each shared span, by (decision, place): the routes and
# the other spans whose `then` names it, as (decision, route, -1) or
# (decision, -1, span).
Leads = dict[tuple[int, int], list[tuple[int, int, int]]]


def _leads(decisions: list[Decision]) -> Leads:
    leads: Leads = {}
    for own in decisions:
        for k, then in enumerate(own.thens):
            if then is not None:
                leads.setdefault(then, []).append((own.index, k, -1))
        for k, then in enumerate(own.span_thens):
            if then is not None:
                leads.setdefault(then, []).append((own.index, -1, k))
    return leads


def _joined(*courses: Course) -> Course:
    out: Course = []
    for start, end in sorted(part for course in courses for part in course):
        if out and start <= out[-1][1] + 1:
            out[-1] = (out[-1][0], max(out[-1][1], end))
        else:
            out.append((start, end))
    return out


def _comes_to(course: Course, index: int) -> bool:
    return any(start <= index <= end for start, end in course)


def _turned(course: Course, index: int, on: Course) -> Course:
    """From ``index`` on, what ``course`` has past it that ``on`` has
    too."""
    out: Course = [(index, index)]
    for start, end in course:
        for first, last in on:
            low, high = max(start, first, index + 1), min(end, last)
            if low <= high:
                out.append((low, high))
    return _joined(out)


# A route or a shared span, by its decision and its place there.
_Place = tuple[str, int, int]


class _Courses:
    """Where a decision's readers read on."""

    def __init__(self, decisions: list[Decision], leads: Leads) -> None:
        self.decisions = decisions
        self.known: dict[_Place, Course] = {}
        # For each route and span, the ways out of it to a span of an outer
        # decision before its own end: from which decision directly inside
        # it, and to which span.
        self.leaving: dict[_Place, list[tuple[int, tuple[int, int]]]] = {}
        for to, sources in leads.items():
            for at, _route, _span in sources:
                for _depth in range(len(decisions)):
                    holder = self._holder(at)
                    if at == to[0] or holder is None:
                        break
                    self.leaving.setdefault(holder, []).append((at, to))
                    at = decisions[at].parent

    def route(self, at: int, place: int) -> Course:
        """All a reader of a route may come to from its first item on."""
        def find() -> Course:
            start, end, _result = self.decisions[at].routes[place]
            return _joined([(start, end)], self._route_end(at, place),
                           *self._out(("route", at, place), -1))

        return self._once(("route", at, place), find)

    def past(self, at: int) -> Course:
        """All a reader may come to past a decision's join or close."""
        def find() -> Course:
            own = self.decisions[at]
            start = own.continue_at if own.continuing >= 0 \
                else own.menu_end + 1
            holder = self._holder(at)
            if holder is None:
                return [(start, math.inf)]
            kind, parent, place = holder
            end = self.decisions[parent].routes[place][1] \
                if kind == "route" \
                else self.decisions[parent].shared[place].end
            on = self._route_end(parent, place) if kind == "route" \
                else self._span_end(parent, place)
            return _joined([(start, end)] if start <= end else [], on,
                           *self._out(holder, own.after))

        return self._once(("past", at, -1), find)

    def _span(self, at: int, place: int) -> Course:
        def find() -> Course:
            span = self.decisions[at].shared[place]
            return _joined([(span.start, span.end)],
                           self._span_end(at, place),
                           *self._out(("span", at, place), -1))

        return self._once(("span", at, place), find)

    def _span_end(self, at: int, place: int) -> Course:
        """On from the end of a shared span."""
        own = self.decisions[at]
        then = own.span_thens[place]
        if then is not None:
            return self._span(*then)
        return self.past(at) if own.shared[place].result == "continue" \
            or own.continuing < 0 else []

    def _route_end(self, at: int, place: int) -> Course:
        """On from the end of a route."""
        own = self.decisions[at]
        then = own.thens[place]
        if then is not None:
            return self._span(*then)
        if own.returns[place] >= 0:
            return []
        return self.past(at) if place == own.continuing \
            or own.routes[place][2] == "continue" or own.continuing < 0 \
            else []

    def _out(self, holder: _Place, after: int) -> list[Course]:
        """Out of a route or span by a decision in it after an item."""
        return [self._span(*to) for at, to in self.leaving.get(holder, [])
                if self.decisions[at].after > after]

    def _holder(self, at: int) -> _Place | None:
        """The route or span holding a decision."""
        own = self.decisions[at]
        if own.holder_span >= 0:
            return "span", own.parent, own.holder_span
        route = _holding_route(self.decisions, at)
        return None if route < 0 else ("route", own.parent, route)

    def _once(self, key: _Place, find: Callable[[], Course]) -> Course:
        if key not in self.known:
            self.known[key] = []  # what a table that goes round comes to
            self.known[key] = find()
        return self.known[key]


def _holding_route(decisions: list[Decision], at: int) -> int:
    """The route of its parent holding a decision; -1 when none does."""
    own = decisions[at]
    if own.parent < 0 or own.holder_span >= 0:
        return -1
    return next((k for k, (start, end, _result)
                 in enumerate(decisions[own.parent].routes)
                 if start <= own.after <= end), -1)


class _Holders:
    """What the routes and spans holding a decision make of it."""

    def __init__(self, decisions: list[Decision], leads: Leads,
                 answers: dict[int, _Answers], all_of: AllOf) -> None:
        self.decisions = decisions
        self.leads = leads
        self.answers = answers
        self.all_of = all_of
        self.known: dict[int, list[Way]] = {}
        self.into: dict[tuple[int, int], list[Way]] = {}

    def of(self, at: int) -> list[Way]:
        """The ways into everything that holds a decision."""
        if at not in self.known:
            self.known[at] = [{}]  # what a table that goes round comes to
            own = self.decisions[at]
            route = _holding_route(self.decisions, at)
            if own.holder_span >= 0:
                self.known[at] = self._ways_into(
                    (own.parent, own.holder_span))
            elif route >= 0:
                self.known[at] = _both_of(
                    self.of(own.parent),
                    self.answers[own.parent].routes[route], self.all_of)
        return self.known[at]

    def _ways_into(self, ref: tuple[int, int]) -> list[Way]:
        """By any route, or the end of any other span, that goes on into a
        shared span."""
        if ref not in self.into:
            self.into[ref] = []  # what a table that goes round comes to
            out: list[Way] = []
            for at, route, span in self.leads.get(ref, []):
                ways = self._ways_into((at, span)) if route < 0 \
                    else _both_of(self.of(at), self.answers[at].routes[route],
                                  self.all_of)
                for way in ways:
                    _add_way(out, way, self.all_of)
            self.into[ref] = out
        return self.into[ref]

    def played_in(self, choice: int, end: int) -> list[tuple[int, int]]:
        """Where a choice reaching to item ``end`` is in play."""
        start = self.decisions[choice].after + 1
        left: list[tuple[int, int]] = []
        at = choice
        for _depth in range(len(self.decisions)):
            parent = self.decisions[at].parent
            if parent < 0:
                break
            held = _holding_route(self.decisions, at)
            if held >= 0:
                left += [(first, last) for k, (first, last, _result)
                         in enumerate(self.decisions[parent].routes)
                         if k != held and first >= start]
            at = parent
        out: list[tuple[int, int]] = []
        for first, last in sorted(left):
            if first > end:
                break
            if first > start:
                out.append((start, first - 1))
            start = max(start, last + 1)
        if start <= end:
            out.append((start, end))
        return out


def _most(choices: list[Reach]) -> tuple[int, int]:
    """The most choices in play at one item, and the first such item."""
    steps: dict[int, int] = {}
    for reach in choices:
        for start, end in reach.in_play:
            steps[start] = steps.get(start, 0) + 1
            steps[end + 1] = steps.get(end + 1, 0) - 1
    now = most = 0
    most_at = -1
    for index in sorted(steps):
        now += steps[index]
        if now > most:
            most, most_at = now, index
    return most, most_at
