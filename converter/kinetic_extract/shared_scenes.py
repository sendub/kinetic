"""Scenes reached from several depths (docs/plan.md Phase 69 item 8;
docs/extracting.md, "Cross-linked menus").

The walk (kinetic_extract.flow) reads each scene once, on the first way that
comes to it: in the route of one choice, though other choices, at any depth,
jump there too. Scenes.plan lays such a scene out as a shared span of the
innermost decision around every way in, whatever stands at its head, and says
which decision each route and span goes on in.

The region is that of the outermost menu open. Each choice's body in the
walk's events is cut where a path elsewhere rejoins it: what comes before the
first cut is its route, the run from each cut to the next, or to where the
body ends, a scene. Pieces go on into one another by `then`, falling or
jumping; a way back to what is read already, which would go round for ever,
goes back to the first menu it comes to. A menu none of this can say stays
linear, its choices read in a row in the piece holding it, and only that one:
the plan is made again without it until it holds.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

Choice = tuple[int, int]                   # a menu's fork op, a choice of it
Piece = tuple[str, Any]                    # ("r", Choice), ("s", op), ROOT
ROOT: Piece = ("root", None)
# Statements that show nothing passed on the way to a place read already.
_QUIET_MAX = 64
# How long a way back to a menu may be.
_ROUND_MAX = 5000
# How many times a place other ways come to is cut there, only for those ways
# to go elsewhere once it is, before it stays whole.
_CUTS_MAX = 3
# How many times a region is planned again before it is left as it was.
_ROUNDS_MAX = 400


@dataclass
class Reading:
    """What Scenes reads of the walk (kinetic_extract.flow, follow_labels'
    ``run``): its program, its events and path ends, and where it first read
    each op a path may stop at."""

    ops: list[Any]
    labels: dict[str, int]
    events: list[Any]
    ends: list[dict[str, Any]]
    first_read: dict[int, tuple[Any, ...]]
    menus: dict[int, dict[str, Any]]
    passed_on: dict[int, int]              # flow's skip_to
    story: frozenset[str]                  # the event kinds showing an item
    record: Callable[[int], Any]           # a menu's fork op -> its record
    way_end: Callable[[int], int]
    may_go_back: Callable[[Any], bool]
    may_return: Callable[[int], bool]      # the `return` of a call it is in
    # The first of the ops given, or the `return`, that the way from an op
    # comes to with nothing shown (flow's quiet_way).
    quiet_way: Callable[[int, frozenset[int]], int | None]
    # Why a menu stays linear, its routes' endings and whether each shows
    # anything given (flow's menu_reason).
    reason: Callable[[int, list[set[str]], list[bool]], str | None]


@dataclass
class Plan:
    """Where the region's pieces lie: ``linear``, the menus that stay so,
    each with the choice at fault, the source it leads to and whether that
    comes round again (None: for a reason of its own); each decision's
    routes' ``endings``; ``then`` (a piece -> the scene it goes on into);
    each scene's ``owner``, ``got``
    (join, menu or exit) and ``end``; ``back`` (a route -> the decision it
    goes back to and the op it jumped to); ``joins_at`` (a decision -> the
    scene its choices meet at); ``link``; ``past`` (a decision whose choices
    end the route or scene holding it, as that goes back to an earlier
    decision -> that decision); ``order``, the scenes in layout
    order; ``runs``, each scene's events; ``story``, the routes with an item
    of their own; ``holding``, the scenes holding decisions; ``bare``, where
    a route with no item of its own is first cut; ``passing``, the path ends
    that go on past a scene showing nothing."""

    linear: dict[int, tuple[int, str, bool] | None]
    endings: dict[int, list[set[str]]] = field(default_factory=dict)
    then: dict[Piece, int] = field(default_factory=dict)
    owner: dict[int, int] = field(default_factory=dict)
    got: dict[int, str] = field(default_factory=dict)
    end: dict[int, tuple[int, str]] = field(default_factory=dict)
    back: dict[Choice, tuple[int, int]] = field(default_factory=dict)
    joins_at: dict[int, int] = field(default_factory=dict)
    link: dict[int, int | None] = field(default_factory=dict)
    past: dict[int, int] = field(default_factory=dict)
    order: list[int] = field(default_factory=list)
    runs: dict[int, tuple[int, int]] = field(default_factory=dict)
    story: dict[Choice, bool] = field(default_factory=dict)
    holding: set[int] = field(default_factory=set)
    bare: dict[int, Choice] = field(default_factory=dict)
    passing: list[int] = field(default_factory=list)


class _Again(Exception):
    """A cut or a linear menu was added: the region is planned again."""


class Scenes:
    """The region of the menus ``menus_in``, the outermost last; ``linear``
    holds those that stay linear whatever is laid out."""

    def __init__(self, reading: Reading, menus_in: list[int],
                 linear: set[int]) -> None:
        self.r = reading
        self.menus_in = menus_in
        self.outer = menus_in[-1]
        top = reading.menus[self.outer]
        self.lo, self.hi = top["open_at"], top["close_at"]
        self.linear: dict[int, tuple[int, str, bool] | None] = {
            f: None for f in linear}
        self.cuts: set[int] = set()
        self.whole: set[int] = set()       # never cut
        self.uncut: dict[int, int] = {}    # how often no other way came
        self.passes: set[int] = set()      # cut, a scene showing nothing
        self.forward: set[Piece] = set()   # a way back only for some of the
                                           # ways in
        self.stuck: set[Piece] = set()
        self.moved: set[Piece] = set()     # going on where a menu they left
                                           # meets, a scene of its own
        # A piece -> what it ends on -> the scene and the decisions that way
        # comes round to.
        self.loops: dict[Piece, dict[Any, tuple[int, frozenset[int]]]] = {}
        self.body: dict[Choice, list[int]] = {}
        self.atoms: dict[Choice, list[tuple[Any, ...]]] = {}
        self.target: dict[int, tuple[Any, ...]] = {}
        # The choices reading on past a way into content read elsewhere (in
        # a call that comes back, in an `if` not converted), and where that
        # way leads: a decision would leave that content out.
        self.passing: dict[Choice, tuple[Any, ...]] = {}
        self.known: dict[int, tuple[Any, ...]] = {}
        self.meets: dict[int, frozenset[int]] = {}    # _meeting
        self.calls: dict[int, int] = {}    # each call under way (_calls)
        self.stacks: dict[tuple[int, int], int] = {}
        self.rounds: dict[int, bool] = {}
        # What the last round made and this one may keep (_pieces): each
        # body read whole -> its pieces, the cuts and the linear menus they
        # were made with, what each piece ends on, the routes in it, and
        # where each path end leads (_leads).
        self.made: dict[Any, list[Piece]] = {}
        # A menu whose every choice goes back to a decision around it -> its
        # innermost such way, found with this many menus linear.
        self.all_back: dict[int, tuple[Any, ...]] = {}
        self.back_with = -1
        self.made_with: tuple[set[int], set[int]] = set(), set()
        self.ends_on: dict[Piece, tuple[Any, ...]] = {}
        self.routes_in: dict[Piece, list[Piece]] = {}
        self.led: tuple[dict[int, tuple[Any, ...]], ...] = {}, {}
        self.items: dict[Piece, list[tuple[Any, ...]]] = {}
        self.held_in: dict[int, Piece] = {}
        self.at_piece: dict[int, Piece] = {}
        self.runs: dict[int, tuple[int, int]] = {}
        self.sound = self._read()
        # The body each menu and each op stands in.
        self.lies_in: dict[int, Any] = {self.outer: ROOT}
        self.lies_at: dict[int, Choice] = {}
        for body, atoms in self.atoms.items():
            for atom in atoms:
                if atom[0] == "m":
                    self.lies_in[atom[2]] = body
                elif atom[0] == "c":
                    self.lies_at[atom[2]] = body

    # -- the region as the walk read it --------------------------------------

    def _read(self) -> bool:
        """Each choice's body and what stands in it, in order: ``s`` (story
        events) and ``a`` (a sound), ``m`` (a menu), ``e`` (a path's end) and
        ``c`` (an op the walk first read there that a path stops at, a menu
        meets at, or a call goes on at)."""
        r, menus = self.r, self.r.menus
        inside = set(self.menus_in)
        by_key = {id(menus[f]["lead_event"]): f for f in self.menus_in}
        wanted: set[int] = {menus[f]["join"] for f in self.menus_in}
        first = menus[self.outer]["r_open"]
        after = next((n for n in range(first, len(r.ends))
                      if not r.ends[n]["ctx"]
                      or r.ends[n]["ctx"][0][0] != self.outer), len(r.ends))
        marks: dict[int, list[tuple[Any, ...]]] = {}
        # Each choice's last path end at content read elsewhere, till another
        # end follows it.
        astray: dict[Choice, tuple[Any, ...]] = {}
        for n in range(first, after):
            rec = r.ends[n]
            if rec["internal"] or rec.get("unreached"):
                continue    # an `if` block's end: its join goes on
            target = self._target(rec)
            self.target[n] = target
            if target[0] == "op":
                wanted.add(target[1])
            fk = rec["ctx"][-1][:2]
            marks.setdefault(rec["at"], []).append((n, 1, 0, "e", n, fk))
            if fk in astray:
                self.passing.setdefault(fk, astray.pop(fk))
            if rec["kind"] == "stop" \
                    and rec["got"].get(len(rec["ctx"]) - 1) == "rejoin" \
                    and rec["n"] not in self._meeting(fk[0]):
                astray[fk] = target
        for n in wanted:
            seen = r.first_read.get(n)
            if seen is None or not self.lo <= seen[0] <= self.hi \
                    or not seen[4] or seen[4][0][0] != self.outer:
                continue
            marks.setdefault(seen[0], []).append(
                (seen[1], 0, seen[3], "c", n, seen[4][-1][:2]))
        for at in marks:
            marks[at].sort()
        open_menus: list[list[int]] = []
        for at in range(self.lo, self.hi + 1):
            for _r, _k, _p, what, n, fk in marks.get(at, ()):
                if fk not in self.atoms:
                    return False
                self.atoms[fk].append((what, at, n))
            event = r.events[at][1]
            kind = event.kind
            if kind == "menu-lead":
                f = by_key.get(id(event))
                if f is None or f not in inside:
                    return False
                if open_menus:
                    here = (open_menus[-1][0], open_menus[-1][1])
                    if here not in self.atoms:
                        return False
                    self.atoms[here].append(("m", at, f))
                open_menus.append([f, -1])
            elif not open_menus:
                continue    # what stands before the region's first menu
            elif kind == "choice-open":
                f, k = open_menus[-1]
                if k >= 0:
                    self.body[(f, k)][1] = at
                open_menus[-1][1] = k + 1
                self.body[(f, k + 1)] = [at + 1, -1]
                self.atoms[(f, k + 1)] = []
            elif kind == "menu-close":
                f, k = open_menus.pop()
                if k >= 0:
                    self.body[(f, k)][1] = at
            elif kind in r.story or kind == "audio":
                here = (open_menus[-1][0], open_menus[-1][1])
                if here not in self.atoms:
                    return False
                what = "s" if kind in r.story else "a"
                got = self.atoms[here]
                if not got or got[-1][0] != what:
                    got.append((what, at, 0))
        return not open_menus and all(
            (f, k) in self.body for f in self.menus_in
            for k in range(len(r.ops[f].alts)))

    def _meeting(self, f: int) -> frozenset[int]:
        """Where the choices of menu ``f`` meet, and those of the menus
        around it."""
        new = []
        while f not in self.meets:
            new.append(f)
            ctx = self.r.menus[f]["ctx"]
            if not ctx:
                break
            f = ctx[-1][0]
        got = self.meets.get(f, frozenset())
        for g in reversed(new):
            join = self.r.menus[g]["join"]
            got = self.meets[g] = got if join in got else got | {join}
        return got

    def _target(self, rec: dict[str, Any]) -> tuple[Any, ...]:
        """Where a path ends: ("op", op, the calls it is in), ("exit",) or
        ("unknown",). A `return` in a call goes on after the call."""
        r = self.r
        rets = rec["rets"]
        if rec["kind"] == "stop":
            return self._settle(rec["n"], rets,
                                self._meeting(rec["ctx"][-1][0]))
        if rec["kind"] != "exit":
            return ("unknown",)
        if not rets:
            return ("exit",)
        for f, _k, _s in reversed(rec["ctx"][rec["floor"]:]):
            if r.menus[f]["join_returns"]:
                return ("op", r.menus[f]["join"], rets)
        return self._returned(rets)

    def _returned(self, rets: tuple[Any, ...]) -> tuple[Any, ...]:
        if not rets or not rets[-1].call:
            return ("exit",)
        return self._settle(rets[-1].task[0], rets[-1].task[7])

    def _settle(self, n: int, rets: tuple[Any, ...],
                joins: frozenset[int] = frozenset()
                ) -> tuple[Any, ...]:
        """Op ``n``, or the first one past it the walk may be asked about:
        the ends of blocks and bare jumps are passed."""
        ops, first = self.r.ops, self.r.first_read
        end = self.r.quiet_way(n, joins)
        if end is not None:
            # Nothing is shown before it, whoever read it first.
            return ("op", end, rets) if end in joins \
                else self._returned(rets)
        for _step in range(_QUIET_MAX):
            if not 0 <= n < len(ops):
                return ("exit",)
            op = ops[n]
            if n in joins:
                return ("op", n, rets)
            if op.kind in ("return", "end"):
                return self._returned(rets) if rets else ("exit",)
            if n in first:
                return ("op", n, rets)
            if op.kind == "goto":
                n = op.to
            elif n in self.r.passed_on:
                n = self.r.passed_on[n]
            elif op.kind == "jump" and op.target in self.r.labels:
                n = self.r.labels[op.target]
            else:
                break
        return ("op", n, rets)

    # -- the plan ------------------------------------------------------------

    def plan(self) -> Plan | None:
        """The region laid out, or None where it cannot be read."""
        if not self.sound:
            return None
        for _round in range(_ROUNDS_MAX):
            try:
                return self._plan()
            except _Again:
                continue
        return None

    def _keep(self, f: int, k: int, where: str, loop: bool) -> None:
        if f not in self.linear:
            self.linear[f] = (k, where, loop)

    def _where(self, target: tuple[Any, ...]) -> str:
        """The source of where a way leads, or of the first statement past
        it with one."""
        ops, n = self.r.ops, target[1] if len(target) > 1 else -1
        return next((op.source for op in ops[n:n + _QUIET_MAX]
                     if op.source), "") if n >= 0 else ""

    def _unit(self, body: Any) -> Any:
        """The body ``body`` is read in: its own, or for a choice of a
        linear menu, that of the body holding the menu; ROOT for what
        holds the region's first menu."""
        while body != ROOT and body[0] in self.linear:
            body = self.lies_in[body[0]]
        return body

    def _pieces(self) -> None:
        """The pieces the cuts make of the bodies: what each holds, in
        order, the choices of a linear menu read in its place, and a ``h``
        where a cut takes the rest of a body away. Only the bodies this
        round's cuts and linear menus change are read again."""
        cuts, linear = self.made_with
        if self.made:
            new = self.linear.keys() - linear
            units = {self._unit(self.lies_in[f]) for f in new} | {
                self._unit(self.lies_at[n]) for n in self.cuts ^ cuts}
            for f in new:
                self.held_in.pop(f, None)
                for k in range(len(self.r.ops[f].alts)):
                    self._forget((f, k))
        else:
            units = {ROOT, *(self._unit(body) for body in self.atoms)}
        for unit in units:
            self._forget(unit)
            self._read_unit(unit)
        self.made_with = set(self.cuts), set(self.linear)

    def _forget(self, unit: Any) -> None:
        for piece in self.made.pop(unit, ()):
            del self.items[piece]
            self.ends_on.pop(piece, None)
            self.routes_in.pop(piece, None)
            if piece[0] == "s":
                del self.runs[piece[1]]

    def _read_unit(self, unit: Any) -> None:
        """The pieces of the body ``unit`` (_pieces)."""
        begun: dict[Any, Choice] = {}      # a scene -> the body it is in

        def opens(f: int, piece: Piece) -> list[tuple[Any, ...]]:
            """The steps that read menu ``f`` where it stands."""
            if f not in self.linear:
                self.held_in[f] = piece
                self.items[piece].append(("m", 0, f))
                return []
            steps: list[tuple[Any, ...]] = [("in", piece, f)]
            for k in range(len(self.r.ops[f].alts)):
                steps += [("body", piece, (f, k), 0), ("arm", piece, f)]
            return steps + [("out", piece, f)]

        first: Piece = ROOT if unit == ROOT else ("r", unit)
        made = self.made[unit] = [first]
        self.items[first] = []
        stack = opens(self.outer, ROOT)[::-1] if unit == ROOT \
            else [("body", first, unit, 0)]
        while stack:
            step = stack.pop()
            if step[0] != "body":
                self.items[step[1]].append((step[0], 0, step[2]))
                continue
            _what, piece, body, i = step
            got = self.atoms[body]
            while i < len(got):
                atom = got[i]
                i += 1
                if atom[0] == "c":
                    n = atom[2]
                    if n in self.cuts and piece == ROOT:
                        # No decision holds it: it stays where it is.
                        self.cuts.discard(n)
                        self.whole.add(n)
                    if n in self.cuts:
                        self.items[piece].append(("h", 0, n))
                        if begun.get(piece[1]) == body:
                            self.runs[piece[1]] = (
                                self.runs[piece[1]][0], atom[1])
                        piece = ("s", n)
                        made.append(piece)
                        self.items[piece] = []
                        self.runs[n] = (atom[1], -1)
                        begun[n] = body
                    self.at_piece[n] = piece
                    self.items[piece].append(atom)
                elif atom[0] == "m":
                    more = opens(atom[2], piece)
                    if more:
                        stack.append(("body", piece, body, i))
                        stack += more[::-1]
                        break
                else:
                    self.items[piece].append(atom)
            else:
                if begun.get(piece[1]) == body:
                    at = self.body[body][1]
                    while self.r.events[at - 1][1].kind == "choice-text":
                        at -= 1
                    self.runs[piece[1]] = (self.runs[piece[1]][0], at)

    def _shows(self, piece: Piece) -> bool:
        return any(atom[0] in ("s", "m") for atom in self.items[piece])

    def _last(self, piece: Piece) -> tuple[Any, ...]:
        """What a piece ends on: ("e", path end), ("h", op), ("m", menu) or
        ("none",). Of a linear menu's choices, which are read in a row, the
        last that goes on."""
        last = self.ends_on.get(piece)
        if last is None:
            last = self.ends_on[piece] = self._ends_on(self.items[piece])
        return last

    def _ends_on(self, got: list[tuple[Any, ...]]) -> tuple[Any, ...]:

        def tail(i: int, stop: int) -> list[tuple[Any, ...]]:
            """The ways on from the end of ``got[stop:i]``."""
            i -= 1
            while i >= stop and got[i][0] in ("a", "c"):
                i -= 1
            if i < stop or got[i][0] == "s":
                return []
            what, _at, n = got[i]
            if what == "e" and self._round(n):
                # It comes round to what this body read: another path says
                # how it ends.
                return next(([(a, m)] for a, _at, m in reversed(
                    got[stop:i]) if a == "e" and not self._round(m)),
                    [(what, n)])
            if what in ("e", "h", "m"):
                return [(what, n)]
            # The end of a linear menu: its choices, the last first.
            ways: list[tuple[Any, ...]] = []
            depth, end, i = 0, i, i - 1
            while i >= stop:
                kind = got[i][0]
                if kind == "out":
                    depth += 1
                elif kind == "in":
                    if depth == 0:
                        return ways
                    depth -= 1
                elif kind == "arm" and depth == 0:
                    end = i
                    start = i - 1
                    inner = 0
                    while got[start][0] not in ("in", "arm") or inner:
                        inner += (got[start][0] == "out") - (
                            got[start][0] == "in")
                        start -= 1
                    ways += tail(end, start + 1)
                    i = start
                    continue
                i -= 1
            return ways

        ways = tail(len(got), 0)
        for way in ways:
            if way[0] != "e" or self.target[way[1]][0] == "op":
                return way
        return ways[0] if ways else ("none",)

    def _round(self, r: int) -> bool:
        """Whether path end ``r`` stops at what its own choice read, no
        menu between."""
        if r in self.rounds:
            return self.rounds[r]
        target, ctx = self.target[r], self.r.ends[r]["ctx"]
        seen = self.r.first_read.get(target[1]) if target[0] == "op" \
            else None
        self.rounds[r] = seen is not None and seen[1] <= r \
            and len(seen[4]) == len(ctx) and self._around(seen[4], ctx) \
            and target[1] not in self._meeting(ctx[-1][0])
        return self.rounds[r]

    @staticmethod
    def _around(outer: tuple[Any, ...], ctx: tuple[Any, ...]) -> bool:
        """Whether the choices ``outer`` are the first of ``ctx``: a menu is
        read in one place, so the innermost says it."""
        return not outer or len(outer) <= len(ctx) \
            and outer[-1][:2] == ctx[len(outer) - 1][:2]

    def _menus_around(self, piece: Piece) -> list[int]:
        """The decisions enclosing ``piece`` in the layout, innermost
        first."""
        if piece == ROOT:
            return []
        f = piece[1][0] if piece[0] == "r" else self.owner[piece[1]]
        out = self.around.get(f)
        if out is None:
            chain, g = [], f
            while g not in self.around:
                chain.append(g)
                holder = self.held_in[g]
                if holder == ROOT:
                    rest: list[int] = []
                    break
                g = holder[1][0] if holder[0] == "r" \
                    else self.owner[holder[1]]
            else:
                rest = self.around[g]
            for g in reversed(chain):
                rest = self.around[g] = [g, *rest]
            out = self.around[f]
        return out

    def _way(self, piece: Piece) -> tuple[Any, ...]:
        """Where ``piece`` goes on, as the walk's own nesting says it:
        ("then", op), ("join", op), ("loop", key, op, the decisions it comes
        back to), ("menu", g), ("exit",) or ("other", target)."""
        last = self.ends_on.get(piece) or self._last(piece)
        loops = self.loops.get(piece)
        if loops is not None and last in loops:
            return ("loop", *loops[last])
        if last[0] == "h":
            return ("then", last[1])
        if last[0] == "m":
            return self.all_back.get(last[1], ("menu", last[1]))
        if last[0] == "none":
            f = piece[1][0] if piece[0] == "r" else None
            join = -1 if f is None else self.r.menus[f]["join"]
            return ("join", join) if join >= 0 else ("exit",)
        return self._reach(last[1], piece in self.forward)

    def _reach(self, end: int, forward: bool) -> tuple[Any, ...]:
        """Where path end ``end`` goes on."""
        led = self.led[forward].get(end)
        if led is None or led[0] == "join" \
                and self.known[end][0] <= self.linear.keys() \
                or led[0] == "loop" and not led[2].isdisjoint(self.linear):
            led = self.led[forward][end] = self._leads(end, forward)
        if led[0] != "read":
            return led
        n = led[1]
        if n in self.whole or n not in self.at_piece:
            return ("other", self.target[end])
        if n not in self.cuts:
            self.cuts.add(n)
            self.changed = True
        return ("then", n)

    def _leads(self, end: int, forward: bool) -> tuple[Any, ...]:
        """_reach, but ("read", op) for what the region's own content is
        read at; the same till a menu around the end becomes linear."""
        r, target, linear = self.r, self.target[end], self.linear
        if target[0] == "exit":
            # A screen's button on the way may lead on to what is read
            # elsewhere, which the walk says nothing of (``astray``).
            f, k = r.ends[end]["ctx"][-1][:2]
            return ("other", ("unknown",)) \
                if k in r.menus[f].get("astray", ()) else ("exit",)
        if target[0] != "op":
            return ("other", target)
        n = target[1]
        # What the walk says of it, the same in every round.
        ctx = r.ends[end]["ctx"]
        known = self.known.get(end)
        if known is None:
            seen, back = r.first_read.get(n), r.way_end(n)
            # Where in ``ctx`` what it comes round to, read before, stands;
            # whether the region holds it, and if not, the menu it leads
            # straight to.
            within = len(seen[4]) if seen is not None \
                and self._around(seen[4], ctx) \
                and self._still_in(target[2], seen[6]) else -1
            lies = seen is not None and self.lo <= seen[0] <= self.hi
            straight = -1 if seen is None or lies else self._comes_to(n)
            known = self.known[end] = (
                frozenset(f for f, _k, _s in ctx if r.menus[f]["join"] == n)
                if n in self._meeting(ctx[-1][0]) else frozenset(),
                self._depth(back, ctx), seen is not None, within,
                self._depth(straight, ctx),
                lies and (self._calls(target[2]) == self._calls(seen[6])
                          or not r.may_return(n)))
        joins, back, read, within, straight, lies = known
        if not joins <= linear.keys():
            return ("join", n)

        def since(at: int) -> frozenset[int]:
            return frozenset(f for f, _k, _s in ctx[at:] if f not in linear)

        if back >= 0 and ctx[back][0] not in linear \
                and not (forward and n in self.at_piece):
            return ("loop", n, since(back))
        if not read:
            return ("other", target)
        if within >= 0 and not forward:
            # Read before, on the way here: it comes round again.
            return ("loop", n, since(within))
        if straight >= 0 and ctx[straight][0] not in linear:
            # What stands between was read before, elsewhere.
            return ("loop", n, since(straight))
        return ("read", n) if lies else ("other", target)

    def _depth(self, f: int, ctx: tuple[Any, ...]) -> int:
        """Where menu ``f`` stands in ``ctx``, -1 where it does not."""
        at = self.r.menus[f]["depth"] if f in self.r.menus else -1
        return at if 0 <= at < len(ctx) and ctx[at][0] == f else -1

    def _comes_to(self, n: int) -> int:
        """The first fork the way on from op ``n`` comes to, past lines and
        jumps; -1 when a call or a `return` stands before it."""
        ops = self.r.ops
        for _step in range(_ROUND_MAX):
            if not 0 <= n < len(ops):
                break
            op = ops[n]
            if op.kind == "fork":
                return n
            if op.kind in ("label", "emit"):
                n += 1
            elif op.kind == "goto":
                n = op.to
            elif op.kind == "jump" and op.target in self.r.labels:
                n = self.r.labels[op.target]
            else:
                break
        return -1

    def _still_in(self, rets: tuple[Any, ...], first: tuple[Any, ...]
                  ) -> bool:
        """Whether a path in the calls ``rets`` is still in those what it
        comes to was first read in (``first``): the `return` of a scene
        called on the way here goes on elsewhere for a jump there."""
        there = self._calls(first)
        while self._calls(rets) != there:
            if not rets:
                return False
            rets = rets[-1].task[7]
        return True

    def _calls(self, rets: tuple[Any, ...]) -> int:
        """A number for the calls ``rets``: the same for two stacks of calls
        just when each `return` goes on at one place in both."""
        new = []
        while rets and id(rets[-1]) not in self.calls:
            new.append(rets[-1])
            rets = rets[-1].task[7]
        got = self.calls[id(rets[-1])] if rets else 0
        for call in reversed(new):
            got = self.calls[id(call)] = self.stacks.setdefault(
                (call.task[0], got), len(self.stacks) + 1)
        return got

    def _plan(self) -> Plan:
        self.changed = False
        if self.back_with != len(self.linear):
            self.all_back, self.back_with = {}, len(self.linear)
        self._pieces()
        # A scene with nothing to show is none: a way to it goes on where
        # the piece holding it does.
        bare = {n for n in self.cuts if not self._shows(("s", n))}
        if bare:
            for n in bare:
                self.cuts.discard(n)
                self.whole.add(n)
                self.passes.add(n)
            raise _Again
        ways = {p: self._onward(p) for p in self.items if p != ROOT}
        for p, way in ways.items():
            if way[0] == "loop" and not way[2]:
                # Round and round with nothing asked: an `if` in the loop may
                # end the story; with no way out read, what ends the loop is
                # nothing the walk knows (a screen, the game's own code).
                ways[p] = ("exit",) if self.r.may_return(way[1]) \
                    else ("other", ("op", way[1]))
        if self.changed:
            raise _Again
        self.ways = ways
        order = self._order(ways)
        self._owners(order, ways)
        return self._judge(ways, order)

    def _onward(self, piece: Piece) -> tuple[Any, ...]:
        """_way past the scenes with nothing to show; for a piece that
        leaves its decision for where another's choices meet, to the scene
        there."""
        way = self._way(piece)
        if way[0] == "other":
            way = self._pass(way)
        for _step in range(_QUIET_MAX):
            if piece not in self.moved or way[0] not in ("join", "menu"):
                break
            join = way[1] if way[0] == "join" \
                else self.r.menus[way[1]]["join"]
            if join in self.cuts:
                return ("then", join)
            if join not in self.passes:
                break
            way = self._pass(("other", ("op", join, ())))
        return way

    def _pass(self, way: tuple[Any, ...], depth: int = 0) -> tuple[Any, ...]:
        """``way`` past the scenes with nothing to show."""
        if way[0] == "other" and way[1][0] == "op" \
                and way[1][1] in self.passes \
                and way[1][1] in self.at_piece and depth < _QUIET_MAX:
            piece = self.at_piece[way[1][1]]
            if piece != ROOT and self._nothing_after(way[1][1], piece):
                return self._pass(self._way(piece), depth + 1)
        return way

    def _nothing_after(self, n: int, piece: Piece) -> bool:
        got = self.items[piece]
        at = next((i for i, atom in enumerate(got)
                   if atom[0] == "c" and atom[2] == n), len(got))
        return all(atom[0] not in ("s", "m") for atom in got[at:])

    def _order(self, ways: dict[Piece, tuple[Any, ...]]) -> list[int]:
        """The scenes in an order that has each after every piece going on
        into it; a way leading back into what holds it is a loop. Reached
        from the region's first menu, else no scene."""
        state: dict[Piece, int] = {ROOT: 1}
        done: list[Piece] = []
        path: list[Piece] = []

        def onward(p: Piece) -> list[Piece]:
            out = self.routes_in.get(p)
            if out is None:
                out = self.routes_in[p] = [
                    ("r", (atom[2], k)) for atom in self.items[p]
                    if atom[0] == "m"
                    for k in range(len(self.r.ops[atom[2]].alts))]
            return [*out, ("s", ways[p][1])] \
                if p != ROOT and ways[p][0] == "then" else out

        stack: list[tuple[Piece, Iterator[Piece]]] = [
            (ROOT, iter(onward(ROOT)))]
        path.append(ROOT)
        again = False
        while stack:
            p, left = stack[-1]
            q = next(left, None)
            if q is None:
                stack.pop()
                path.pop()
                state[p] = 2
                done.append(p)
                continue
            if state.get(q) == 1:
                at = path.index(q)
                on_path = frozenset(s[1][0] for s in path[at:]
                                    if s[0] == "r")
                last = self._last(p)
                self.loops.setdefault(p, {})[last] = (q[1], on_path)
                again = True
            elif q not in state:
                state[q] = 1
                path.append(q)
                stack.append((q, iter(onward(q))))
        if again:
            raise _Again
        lost = {n for n in self.cuts if ("s", n) not in state}
        if lost:
            # Back where they were read; those only they lead to may be
            # reached then.
            inner: set[int] = set()
            for n in lost:
                todo, met = [*onward(("s", n))], {("s", n)}
                while todo:
                    q = todo.pop()
                    if q not in met:
                        met.add(q)
                        todo += onward(q)
                inner |= {q[1] for q in met if q[0] == "s"} - {n}
            lost = lost - inner or {min(
                lost, key=lambda n: self.r.first_read[n][0])}
            self.cuts -= lost
            self.whole |= lost
            raise _Again
        return [p[1] for p in reversed(done) if p[0] == "s"]

    def _owners(self, order: list[int], ways: dict[Piece, tuple[Any, ...]]
                ) -> None:
        """Each scene's decision: the innermost around every way in for
        which the scene ends at the join, the menu or the story's end."""
        self.owner: dict[int, int] = {}
        self.around: dict[int, list[int]] = {}
        self.into: dict[int, list[Piece]] = {n: [] for n in self.cuts}
        unfit: set[int] = set()            # no decision holds them
        for p, way in ways.items():
            if way[0] == "then":
                self.into[way[1]].append(p)
        for n in order:
            if len(self.into[n]) == 1 \
                    and self._last(self.into[n][0]) == ("h", n):
                # Only what stands before it goes on into it.
                self.cuts.discard(n)
                self.uncut[n] = self.uncut.get(n, 0) + 1
                if self.uncut[n] >= _CUTS_MAX:
                    self.whole.add(n)
                self.changed = True
                continue
            if self.changed:
                continue
            if unfit and any(self._lies_in(p, unfit) for p in self.into[n]):
                continue
            chains = [self._menus_around(p) for p in self.into[n]]
            common = [f for f in chains[0]
                      if all(f in chain for chain in chains[1:])]
            fits = next((f for f in common
                         if self._class(("s", n), f, common) is not None),
                        None)
            if self.changed:
                raise _Again
            if fits is None and self._break_before(n):
                raise _Again
            if fits is None:
                unfit.add(n)
            else:
                self.owner[n] = fits
        if unfit:
            self.cuts -= unfit
            self.whole |= unfit
            raise _Again
        if self.changed:
            raise _Again

    def _lies_in(self, piece: Piece, unfit: set[int]) -> bool:
        """Whether ``piece`` lies in one of the scenes ``unfit``, or in one
        with no decision yet for lying in one."""
        while piece != ROOT:
            if piece[0] == "s":
                if piece[1] in unfit or piece[1] not in self.owner:
                    return True
                f = self.owner[piece[1]]
            else:
                f = piece[1][0]
            piece = self.held_in[f]
        return False

    def _break_before(self, n: int) -> bool:
        """Whether scene ``n``, which leads back to what only some of the
        ways into it come from, is read on from by the others: those that
        would go round go back at once instead."""
        p = ("s", n)
        way = self.ways[p]
        if way[0] != "loop" or p in self.forward:
            return False
        round_ = [q for q in self.into[n] if any(
            f in way[2] for f in self._menus_around(q))]
        if not round_ or len(round_) == len(self.into[n]):
            return False
        for q in round_:
            self.loops.setdefault(q, {})[self._last(q)] = (n, way[2])
        self.loops.get(p, {}).pop(self._last(p), None)
        self.forward.add(p)
        return True

    def _goes_back(self, members: frozenset[int], around: list[int]
                   ) -> int | None:
        """The decision a way back to what was read already asks again: the
        outermost menu it comes to of those around it."""
        found = None
        for f in around:
            if f in members and self.r.record(f).condition is None:
                found = f
        return found

    def _class(self, piece: Piece, f: int, around: list[int]) -> str | None:
        """How ``piece`` ends for the decision ``f``: ``then``, ``join``,
        ``menu``, ``exit``, or None for none of them."""
        way = self.ways[piece]
        if way[0] in ("then", "exit"):
            return way[0]
        if way[0] == "loop":
            return "menu" if self._goes_back(way[2], around) == f else None
        if way[0] == "menu":
            g = way[1]
            join = self.r.menus[g]["join"]
            if join < 0:
                return "exit"
        elif way[0] == "join":
            join = way[1]
        else:
            return None
        if self.r.menus[f]["join"] == join:
            return "join"
        # It leaves ``f`` for where an enclosing decision's choices meet, or
        # the menu meeting there no longer holds it: what it goes on to is a
        # scene of its own, unless it is read past the region.
        if join in self.at_piece and (
                join not in self.whole or join in self.passes) \
                and (piece not in self.moved or join not in self.whole):
            if join not in self.passes:
                self.cuts.add(join)
            self.moved.add(piece)
            self.stuck.discard(piece)
            self.changed = True
        return None

    def _judge(self, ways: dict[Piece, tuple[Any, ...]], order: list[int]
               ) -> Plan:
        """Each decision's routes; a decision with a route none of the
        format's results says stays linear."""
        r = self.r
        plan = Plan(dict(self.linear), owner=dict(self.owner),
                    runs=dict(self.runs))
        bad = False
        self.stuck = set(self.moved)       # moved, and still ending nowhere
        for f in self.menus_in:
            if f in self.linear:
                continue
            got: list[set[str]] = []
            for k in range(len(r.ops[f].alts)):
                p = ("r", (f, k))
                if (f, k) in self.passing:
                    self._keep(f, k, self._where(self.passing[(f, k)]), False)
                    bad = True
                    got.append(set())
                    continue
                around = self._menus_around(p)
                kind = self._class(p, f, around)
                way = ways[p]
                if kind is None and way[0] == "loop":
                    d = self._goes_back(way[2], around)
                    if d is not None and d != f \
                            and r.may_go_back(r.record(d)):
                        plan.back[(f, k)] = (d, way[1])
                        plan.story[(f, k)] = self._shows(p)
                        got.append({"back"})
                        continue
                if kind is None:
                    if p not in self.moved or p in self.stuck:
                        self._keep(f, k, self._where(
                            way[1] if way[0] == "other" else way),
                            way[0] == "loop")
                        bad = True
                    got.append(set())
                    continue
                if kind == "then":
                    plan.then[p] = way[1]
                    kind = self._final(p, f)
                got.append({kind})
                plan.story[(f, k)] = self._shows(p)
            plan.endings[f] = got
            if got and all(kinds == {"back"} for kinds in got):
                self._all_go_back(f, got, plan)
            if all(got) and r.reason(f, got, [
                    plan.story.get((f, k), True) or ("r", (f, k)) in plan.then
                    for k in range(len(got))]) is not None:
                self.linear[f] = None
                bad = True
        if self.changed or bad:
            raise _Again
        plan.order = self._layout()
        for n in order:
            p = ("s", n)
            f = self.owner[n]
            kind = self._class(p, f, self._menus_around(p))
            if kind == "then":
                plan.then[p] = ways[p][1]
                kind = self._final(p, f)
            plan.got[n] = kind or "exit"
            way = ways[p]
            plan.end[n] = (way[1] if way[0] in ("loop", "join") else -1,
                           plan.got[n])
            if any(atom[0] == "m" for atom in self.items[p]):
                plan.holding.add(n)
        for f in self.menus_in:
            if f in self.linear:
                continue
            for k in range(len(r.ops[f].alts)):
                plan.story.setdefault((f, k), self._shows(("r", (f, k))))
                if not plan.story[(f, k)] and r.menus[f]["story_n"][k]:
                    hole = next((atom[2] for atom in self.items[
                        ("r", (f, k))] if atom[0] == "h"), None)
                    if hole is not None:
                        plan.bare[hole] = (f, k)
            self._goes_on(f, ways, plan)
        plan.passing = [r for r, target in self.target.items()
                        if target[0] == "op" and target[1] in self.passes]
        return plan

    def _all_go_back(self, f: int, got: list[set[str]], plan: Plan
                     ) -> None:
        """Every choice of ``f`` goes back to a decision around it (docs/
        plan.md Phase 69 item 8b): what holds ``f`` goes back with it, to
        the innermost of those, and a route going back there goes on to the
        end of what holds it."""
        around = self._menus_around(("r", (f, 0)))
        ends = {k: plan.back[(f, k)][0] for k in range(len(got))}
        k = min(ends, key=lambda k: around.index(ends[k]))
        if f not in self.all_back:
            self.all_back[f] = self.ways[("r", (f, k))]
            self.changed = True
        plan.past[f] = ends[k]
        for other, target in ends.items():
            if target == ends[k]:
                got[other] = {"join"}
                del plan.back[(f, other)]

    def _layout(self) -> list[int]:
        """The scenes in the order they are laid out: as they were read,
        each after the scenes holding a way into it."""
        held: dict[int, set[int]] = {}
        for n in self.cuts:
            held[n] = set()
            for p in self.into[n]:
                while p[0] == "r":
                    p = self.held_in[p[1][0]]
                if p[0] == "s" and p[1] != n:
                    held[n].add(p[1])
        left = sorted(self.cuts, key=lambda n: self.runs[n][0])
        out: list[int] = []
        while left:
            done = set(out)
            ready = [n for n in left if held[n] <= done]
            out += ready
            left = [n for n in left if n not in ready]
        return out

    def _final(self, piece: Piece, f: int) -> str:
        """How the scenes ``piece`` goes on through end for decision
        ``f``: what a player that knows no `then` acts on."""
        for _step in range(len(self.cuts) + 1):
            way = self.ways[piece]
            if way[0] != "then":
                break
            piece = ("s", way[1])
        kind = self._class(piece, f, self._menus_around(("r", (f, 0))))
        return kind if kind in ("join", "menu", "exit") else "exit"

    def _goes_on(self, f: int, ways: dict[Piece, tuple[Any, ...]],
                 plan: Plan) -> None:
        """Where decision ``f``'s choices meet: at a scene (``joins_at``)
        or where an enclosing decision's do (``link``)."""
        info = self.r.menus[f]
        plan.link[f] = None
        if f in plan.past:
            return
        piece = self.held_in[f]
        if piece == ROOT or info["join"] < 0:
            return
        got = self.items[piece]
        i = next(i for i, atom in enumerate(got)
                 if atom[0] == "m" and atom[2] == f) + 1
        while i < len(got) and got[i][0] in ("a", "c", "arm", "out", "in"):
            i += 1
        if i < len(got) and got[i][0] in ("s", "m"):
            return
        if i < len(got) and got[i][0] == "h" and info["walk_join"]:
            plan.joins_at[f] = got[i][2]
            return
        way = ways[piece]
        if way[0] == "then":
            plan.joins_at[f] = way[1]
            return
        join = way[1] if way[0] == "join" else info["join"]
        plan.link[f] = next((d for d in self._menus_around(piece)
                             if self.r.menus[d]["join"] == join), None)
