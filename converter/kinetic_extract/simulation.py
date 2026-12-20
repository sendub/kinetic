"""The simulation by story day (docs/plan.md Phase 68 item 9;
docs/extracting.md, "The simulation by story day").

A free-roam hub (kinetic_extract.hubs: a screen the story comes back to
that is no closed set, or a dispatcher label the story loops through
with no screen) is played here as a reader of the whole game would play
it, instead of being offered as a decision per state; a hub whose picks
exclude each other (EXCLUSIVE) goes back to that reading. From the
state the story enters it with:

- each visit the hub offers is read as hubs._Hub reads it (its button's
  tests and actions, the `if` chains the values settle, a computed
  label name evaluated) and classed: ``out`` (the story leaves the hub),
  ``idle`` (it changes nothing a test reads; a counter moved past every
  test on it is no change: the repeating last step of a ladder),
  ``wait`` (only the clock moves: going home, sleeping), ``move`` (only
  the place moves: another of the world's screens, a room, item 9b),
  ``grind`` (a resource moves: money, points, energy) or ``step`` (the
  story moves on: a progress counter, a flag);
- a visit that shows something no placed visit showed (a line, a
  picture, a menu; for a wait or a move a line), nor the way in, is
  played: its content goes into
  the story, its effects into the state. Among several, the button
  played least lately goes first, then screen order, so chains take
  turns; a grind visit is played at most once per story day;
- with none, the shortest run of visits that leads to one is searched
  (breadth first over the states, up to SEARCH_DEPTH visits and
  SEARCH_STATES states): the clock moved by waits, resources earned by
  grind, the world's screens visited, a progress step that shows nothing
  new taken. Those visits are
  passed (counted in the ledger by kind), never shown;
- when nothing new can be reached, resources are taken as met (each set
  past any test, float("inf")) once, and the search runs again;
- then the story leaves by the way out offered (searched for as above
  when none is offered yet); several ways out are one decision. A hub
  whose run comes to a state with no way out is kept as before: the game
  would wait there for ever, so the run is stuck, not at the story's
  end.

Visits never played are hubs' drops, classed by this module's kinds:
``repeat`` for a counter moved past its tests (or lines its button
already showed), ``empty visit`` for a place the clock alone opens or
nothing ever opens, ``refusal`` for one the story must move on to open.
A line of the hub's labels left neither placed nor dropped is unreached,
``gate never held``, with the scene's gate from the scene model (Phase 68
item 8).

The ledger's hub record carries ``simulation`` (Sim.ledger).
"""

from __future__ import annotations

import re
from collections import Counter, deque
from typing import Any

from . import coverage, hook_engine, hubs, versions
from .hubs import UNKNOWN, HubFail, Visit, _Hub, _frozen
from .scenes import CLOCK, RESOURCE

# How far one search for something new looks, and how much one hub may
# play.
SEARCH_DEPTH = 64
SEARCH_STATES = 400
PLAYS_MAX = 2000
# How many states' visits a hook engine's world keeps at once, and how
# many it notes for its drops (hubs._Hub.note).
HOOK_CACHE = 300
# The ledger lists the first steps played.
STEPS_LISTED = 60

PLENTY = float("inf")
# Why a hub is not played by story day: its picks exclude each other.
EXCLUSIVE = "a pick leaves another's scenes unplayed: a choice, not an order"
_COMPARE = re.compile(r"(==|!=|<=|>=|<|>)")


def _clock_of(state: dict[str, Any], clock: Any) -> dict[str, Any]:
    """A step's clock as the ledger lists it, a value the run does not
    know as null (a hook engine's world follows such values)."""
    out: dict[str, Any] = {}
    for var in sorted(clock):
        value = state.get(var)
        out[var] = value if isinstance(
            value, (str, int, float, bool, type(None))) else None
    return out


def _cap_of(op: str, value: int, left: bool) -> int:
    """The value from which a counter compared by ``op`` with ``value``
    (the counter on the ``left``) reads the same."""
    if not left:
        op = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}.get(op, op)
    if op in ("<", ">="):
        return value
    return value + 1


def caps(hub: _Hub) -> dict[str, int]:
    """Each tracked counter that only rises (``+=`` a positive whole
    number) and is read only by comparisons with whole numbers: the value
    from which every comparison on it reads the same (past it, the
    counter's moves change nothing a test tells)."""
    prog = hub.prog
    # Each counter's cap, once per program (item 9b: every way into every
    # hub starts a run of its own).
    known: dict[Any, int | None] | None = getattr(prog, "_caps", None)
    if known is None:
        known = prog._caps = {}
    # The buttons' tests as read (a loop's test from a string the script
    # writes out, docs/plan.md Phase 68 item 14b) are read too.
    tests = tuple(sorted({t for b in hub.all_buttons()
                          for t in b.tests + ([b.sensitive] if b.sensitive
                                              else [])}))
    out: dict[str, int] = {}
    for var in sorted(hub.tracked):
        key = (var, tests)
        if key not in known:
            known[key] = _cap(prog, var, _texts(hub) + list(tests))
        if known[key] is not None:
            out[var] = known[key]
    return out


def _cap(prog: Any, var: str, texts: list[str]) -> int | None:
    """caps() for one counter: None for none."""
    value = prog.defaults.get(var)
    if not isinstance(value, int) or isinstance(value, bool):
        return None
    sets = [a for a in prog.sets.get(var, [])
            if a.op not in ("default", "define")]
    if not sets or any(a.op != "+=" for a in sets):
        return None
    word = re.compile(rf"(?<![\w.]){re.escape(var)}(?![\w(])")
    rises = re.compile(rf"(?<![\w.]){re.escape(var)}\s*\+=\s*(\d+)")
    left = re.compile(rf"(?<![\w.]){re.escape(var)}\s*"
                      rf"(==|!=|<=|>=|<|>)\s*(-?\d+)(?![\w.])")
    right = re.compile(rf"(?<![\w.])(-?\d+)\s*(==|!=|<=|>=|<|>)\s*"
                       rf"{re.escape(var)}(?![\w(])")
    cap = 0
    ok = True
    for text in [t for t in texts if var in t]:
        found = len(word.findall(text))
        if not found:
            continue
        seen = 0
        for m in rises.finditer(text):
            if int(m.group(1)) <= 0:
                ok = False
            seen += 1
        for m in left.finditer(text):
            cap = max(cap, _cap_of(m.group(1), int(m.group(2)), True))
            seen += 1
        for m in right.finditer(text):
            cap = max(cap, _cap_of(m.group(2), int(m.group(1)), False))
            seen += 1
        if seen != found:
            ok = False
        if not ok:
            break
    return max(cap, value) if ok else None


def _texts(hub: _Hub) -> list[str]:
    """Every text of the scripts a value may be read in: statements,
    lines, `if` heads, menu choices' tests and the screens' lines."""
    if hasattr(hub.prog, "_texts"):
        return hub.prog._texts
    out: list[str] = []

    def events(evs: list[Any], parsed: Any) -> None:
        for e in evs:
            if e.text:
                out.append(e.text)
            if e.kind == "dialogue" and getattr(e, "who", None):
                out.append(str(e.who))
            flow = e.flow
            if flow is None:
                continue
            out.append(flow.statement or "")
            out.extend(flow.heads or [])
            todo = list(flow.alternatives)
            while todo:
                for step in todo.pop():
                    out.append(step.statement or "")
                    out.extend(step.heads or [])
                    todo += step.alternatives
            if flow.menu is not None:
                record = parsed.menus[flow.menu]
                out.extend(t for t in record.choice_tests if t)
                out.extend(record.choices)
            for body in flow.bodies:
                events(body, parsed)

    for _rel, parsed in hub.prog.parses:
        events(parsed.events, parsed)
        for _name, (head, block) in parsed.screen_blocks.items():
            out.append(head)
            out.extend(text for _n, text, _d in block)
    hub.prog._texts = out
    return out


class Sim:
    """One hub played by story day (the module's docstring)."""

    def __init__(self, hub: _Hub) -> None:
        self.hub = hub
        classes = hub.classes
        self.clock = {v for v in hub.tracked if classes.get(v) == CLOCK}
        self.resources = {v for v in hub.tracked
                          if classes.get(v) == RESOURCE}
        self.caps = caps(hub)
        # The clock's values that count on (the day), found once.
        self.days: list[str] | None = None
        hub.key = self.key
        self.placed: set[Any] = set()
        self.turn = 0
        self.last: dict[int, int] = {}
        self.grind_day: dict[int, tuple[Any, ...]] = {}
        self.cache: dict[tuple[Any, ...], list[Visit]] = {}
        self.met = False
        self.unplayed = 0
        self.plays = 0
        self.steps: list[dict[str, Any]] = []
        self.passed: Counter = Counter()
        self.clock_moves = 0
        self.end = "way out"
        self.steps_more = 0
        # The lines each visit offered on the story's way shows: a pick
        # that leaves one unplayed is a choice, not an order (_exclusive).
        self.offered: set[str] = set()
        # The ways out offered on the story's way, and those taken: one
        # offered that reads otherwise than any taken is the reader's.
        self.outs_offered: set[tuple[Any, ...]] = set()
        self.outs_taken: set[tuple[Any, ...]] = set()
        # The hints file's (docs/plan.md Phase 68 item 13; hints.
        # WorldHints): chains one at a time, scenes kept and dropped (by
        # their say keys), pins.
        wh = getattr(hub.prog, "hints", None)
        self.wh = wh
        self.by_chain = wh is not None and wh.by == "chain"
        self.keep = wh.keep_keys() if wh is not None else frozenset()
        self.dropped = wh.drop_keys() if wh is not None else frozenset()
        self.pins = list(wh.pins) if wh is not None else []
        self.pins_off = False
        # One chain at a time: the button whose step played last.
        self.current: int | None = None
        # How often each pinned scene was held back.
        self.holds: Counter = Counter()

    # -- states -------------------------------------------------------

    def key(self, state: dict[str, Any]) -> tuple[Any, ...]:
        """``state`` with each counter past its last test as one."""
        if not self.caps:
            return _frozen(state)
        one = dict(state)
        for var, cap in self.caps.items():
            value = one.get(var)
            if isinstance(value, (int, float)) and value is not UNKNOWN \
                    and value > cap:
                one[var] = cap
        return _frozen(one)

    def clock_of(self, state: dict[str, Any]) -> tuple[Any, ...]:
        return tuple(repr(state.get(v)) for v in sorted(self.clock))

    # -- visits -------------------------------------------------------

    def options(self, state: dict[str, Any]) -> list[Visit]:
        """The visits the hub offers at ``state``, each classed (its
        ``cat``), noted for the drops."""
        concrete = _frozen(state)
        if concrete in self.cache:
            return self.cache[concrete]
        if self.hub.hooks and len(self.cache) >= HOOK_CACHE:
            # A hook engine's world: its states' visits are many and
            # large; the ones met lately are kept.
            self.cache.clear()
        opts = self.hub.options(state)
        for v in opts:
            v.cat = self.category(v, state)
            if v.cat == "idle" and v.kind == "productive":
                # A counter moved past every test on it: the visit
                # repeats its step (hubs._Hub.drops).
                v.kind = "idle"
                v.moved = True
        self.hub.note(state, opts)
        here = self.key(state)
        for v in opts:
            if v.cat in ("wait", "move"):
                self.hub.wait_edges.setdefault(here, set()).add(
                    self.key(v.after))
        self.cache[concrete] = opts
        return opts

    def category(self, v: Visit, state: dict[str, Any]) -> str:
        if v.kind == "out":
            return "out"
        if v.kind == "idle":
            return "idle"
        if v.kind == "move":
            return "move"
        before, after = _pairs(self.key(state)), _pairs(self.key(v.after))
        own = v.run.labels - self.hub.site_labels
        changed = {k for k in set(before) | set(after)
                   if before.get(k) != after.get(k)
                   and self.hub._read_elsewhere(k, own)}
        # A visit that moves a resource and nothing else the story reads
        # (but the clock) is grind; one that spends it on a step is that
        # step.
        if self.resources and self._touches(v, self.resources) \
                and not changed - self.resources - self.clock:
            return "grind"
        if not changed:
            return "idle"
        if changed <= self.clock:
            return "wait"
        return "step"

    @staticmethod
    def _touches(v: Visit, names: set[str]) -> bool:
        from .hubs import assignment, stored_names
        for ref in v.run.refs:
            if ref[0] != "event" or ref[1].kind not in ("set", "assign"):
                continue
            got = assignment(ref[1].text or "")
            if isinstance(got, tuple) and got[0] in names:
                return True
            if got == "other" and stored_names(ref[1].text) & names:
                return True
        return False

    def content(self, v: Visit) -> set[Any]:
        """What a visit shows: its lines, and (but for a wait or a move
        to another of the world's screens) its pictures and menus."""
        out: set[Any] = set(v.run.says)
        if getattr(v, "cat", "") in ("wait", "move"):
            return out
        for ref in v.run.refs:
            if ref[0] == "event" and ref[1].kind in ("visual", "video"):
                out.add(("picture", ref[1].source))
            elif ref[0] == "fork":
                out.add(("menu", ref[1].source))
        return out

    def held(self, v: Visit) -> bool:
        """Whether a pin holds the visit back: it shows a pinned scene
        whose earlier scene has not played yet (hints)."""
        if self.pins_off:
            return False
        says = set(v.run.says)
        return any(keys & says and after and not after & self.placed
                   for _s, keys, _a, after in self.pins)

    def kept(self, v: Visit) -> bool:
        """A visit the simulation would leave (a refusal, an empty visit,
        a repeat) showing a line of a scene the hints file keeps, not
        yet shown."""
        return bool(self.keep) and getattr(v, "cat", "") != "out" \
            and bool(set(v.run.says) & self.keep - self.placed) \
            and not set(v.run.says) & self.dropped and not self.held(v)

    def new(self, v: Visit, state: dict[str, Any]) -> bool:
        if getattr(v, "cat", "") not in ("step", "grind", "wait", "move"):
            return False
        if self.dropped and set(v.run.says) & self.dropped:
            # A scene the hints file drops: passed, never shown.
            return False
        if self.pins and self.held(v):
            self.holds.update(scene for scene, keys, _a, _k in self.pins
                              if keys & set(v.run.says))
            return False
        if not self.content(v) - self.placed:
            return False
        if v.cat == "grind" and self.clock \
                and self.grind_day.get(v.button.index) \
                == self.clock_of(state):
            # Kept chores on different days.
            return False
        return True

    def choose(self, visits: list[Visit]) -> Visit:
        """The button played least lately, then the first on screen; one
        chain at a time (the hints file), the one played most lately."""
        if self.by_chain:
            return min(visits, key=lambda v: (
                self.later(v), -self.last.get(v.button.index, -1),
                v.button.index))
        return min(visits, key=lambda v: (self.later(v),
                                          self.last.get(v.button.index, -1),
                                          v.button.index))

    def search(self, state: dict[str, Any], goal: str,
               only: int | None = None,
               before: tuple[Any, ...] | None = None
               ) -> list[Visit] | None:
        """The shortest run of visits from ``state`` to one showing
        something new (``goal`` "new", that visit last) or to a state
        offering a way out ("out"); with ``only``, to that button's next
        new visit, passing no visit that shows something new."""
        seen = {self.key(state)}
        frontier: deque[tuple[dict[str, Any], list[Visit]]] = deque(
            [(state, [])])
        while frontier:
            s, path = frontier.popleft()
            opts = self.options(s)
            if path:
                if goal == "new":
                    fresh = [v for v in opts if self.new(v, s)
                             and (only is None or v.button.index == only)
                             and (before is None
                                  or self.later(v) < before)]
                    if fresh:
                        return path + [self.choose(fresh)]
                elif any(v.cat == "out" for v in opts):
                    return path
            if len(path) >= SEARCH_DEPTH:
                continue
            for v in sorted(opts, key=self.later):
                if v.cat not in ("step", "grind", "wait", "move"):
                    continue
                if only is not None and self.new(v, s):
                    continue
                if before is not None and self.later(v) >= before:
                    continue
                k = self.key(v.after)
                if k in seen:
                    continue
                if len(seen) >= SEARCH_STATES:
                    return None
                seen.add(k)
                frontier.append((v.after, path + [v]))
        return None

    def later(self, v: Visit) -> tuple[Any, ...]:
        """How far a visit moves the clock's numbers (the day): the
        search tries the visits that move it least first, so the story
        waits for this evening before the next morning."""
        return self.now(v.after)

    def now(self, state: dict[str, Any]) -> tuple[Any, ...]:
        """The clock's counting numbers at ``state`` (the day; 0 for a
        value no number), in a hook engine's world (docs/plan.md Phase 68
        item 15c); none elsewhere."""
        if not self.hub.hooks:
            return ()
        if self.days is None:
            prog = self.hub.prog
            self.days = sorted(
                var for var in self.clock
                if any(a.op == "+=" or a.op == "=" and re.match(
                    rf"\s*{re.escape(var)}\s*\+", a.value or "")
                    for a in prog.sets.get(var, [])))
        return tuple(state.get(var) if isinstance(state.get(var), int)
                     and not isinstance(state.get(var), bool) else 0
                     for var in self.days)

    # -- playing ------------------------------------------------------

    def play(self, v: Visit, state: dict[str, Any],
             refs: list[tuple[Any, ...]]) -> dict[str, Any]:
        self._count()
        self.hub.unshown(v.run)
        refs += v.run.refs
        self.placed |= self.content(v)
        self.turn += 1
        self.last[v.button.index] = self.turn
        if v.cat == "step":
            self.current = v.button.index
        if v.cat == "grind":
            self.grind_day[v.button.index] = self.clock_of(state)
        if v.cat == "wait":
            self.clock_moves += 1
        if len(self.steps) < STEPS_LISTED:
            one: dict[str, Any] = {
                "button": v.button.source, "kind": v.cat,
                "labels": sorted(l for l in v.run.labels
                                 if l != self.hub.label)}
            if self.clock:
                one["clock"] = _clock_of(state, self.clock)
            self.steps.append(one)
        else:
            self.steps_more += 1
        return dict(v.after)

    def pass_(self, v: Visit) -> dict[str, Any]:
        """A visit taken to move on, showing nothing new."""
        self._count()
        kind = {"wait": "wait", "grind": coverage.GRIND,
                "move": "move"}.get(v.cat, coverage.REPEAT)
        if v.cat == "wait":
            self.clock_moves += 1
        self.passed[(kind, v.button.source)] += 1
        return dict(v.after)

    def _count(self) -> None:
        self.plays += 1
        if self.plays > PLAYS_MAX:
            raise HubFail("its simulation plays too long")

    def meet(self, state: dict[str, Any]) -> dict[str, Any]:
        """``state`` with the resources taken as met: each one past any
        test."""
        one = dict(state)
        for var in self.resources:
            if one.get(var) is not UNKNOWN:
                one[var] = PLENTY
        return one

    def on_way(self, opts: list[Visit]) -> list[Visit]:
        """``opts`` offered on the story's way: their lines noted."""
        for v in opts:
            if v.cat in ("step", "grind"):
                self.offered.update(v.run.says)
            elif v.cat == "out":
                self.outs_offered.add(v.key())
        return opts

    def run(self, s0: dict[str, Any]) -> list[tuple[Any, ...]]:
        """The references the run from ``s0`` plays."""
        hub = self.hub
        arrival = hub.arrive_or_fail(s0)
        refs: list[tuple[Any, ...]] = list(arrival.refs)
        state = dict(arrival.outcome.state)
        if hub.hooks and hubs._BASE[0] is None:
            # A hook engine's world: its states kept against where it
            # starts (hubs._Delta).
            hubs._BASE[0] = dict(state)
        # What the way in shows is shown: a visit coming back through it
        # (the hub's own lines before its screen) shows nothing new.
        self.placed |= shows(arrival)
        self._run(state, refs)
        if self.wh is not None:
            if self.by_chain:
                self.wh.note("interleave", {"hub": hub.label,
                                            "by": "chain"})
            for scene, _keys, after, _k in self.pins:
                if self.holds[scene]:
                    self.wh.note("interleave", {
                        "hub": hub.label, "pin": scene, "after": after})
        if hub.label == hook_engine.WORLD:
            # A hook engine's world (docs/plan.md Phase 68 item 15c): the
            # scenes a pick left unplayed are the world's own choices the
            # converter does not read; their lines are counted in the
            # ledger, unplayed.
            self.unplayed = len(self.offered - self.placed - self.dropped)
        elif self.offered - self.placed - self.dropped \
                or self.outs_offered - self.outs_taken:
            # Order only reorders: a pick that leaves another's scenes
            # unplayed is the reader's (a pool), read by state instead
            # (hubs.unfold).
            raise HubFail(EXCLUSIVE)
        return refs

    def _run(self, state: dict[str, Any],
             refs: list[tuple[Any, ...]]) -> None:
        hub = self.hub
        while True:
            opts = self.on_way(self.options(state))
            if self.by_chain and self.current is not None and not any(
                    v.button.index == self.current and self.new(v, state)
                    for v in opts):
                # One chain at a time (the hints file): the chain played
                # last goes on, the clock moved for it, while it can.
                path = self.search(state, "new", self.current)
                if path:
                    for v in path[:-1]:
                        self.on_way(self.options(state))
                        state = self.pass_(v)
                    self.on_way(self.options(state))
                    state = self.play(path[-1], state, refs)
                    continue
            fresh = [v for v in opts if self.new(v, state)]
            if fresh and self.clock and min(map(self.later, fresh)) \
                    > self.now(state):
                # Only a move of the clock's day shows something new (a
                # night whose dawn plays a scene): something new sooner
                # (this evening's scene) goes first.
                path = self.search(state, "new",
                                   before=min(map(self.later, fresh)))
                if path:
                    for v in path[:-1]:
                        self.on_way(self.options(state))
                        state = self.pass_(v)
                    self.on_way(self.options(state))
                    state = self.play(path[-1], state, refs)
                    continue
            if fresh:
                state = self.play(self.choose(fresh), state, refs)
                continue
            kept = [v for v in opts if self.kept(v)]
            if kept:
                # A scene the hints file keeps (a refusal, an empty
                # visit): played where the story has nothing newer to
                # play, as the game offers it.
                state = self.play(self.choose(kept), state, refs)
                continue
            path = self.search(state, "new")
            if path is None and self.resources and not self.met:
                # Resources taken as met, when that opens something new.
                trial = self.meet(state)
                if self.search(trial, "new") is not None:
                    state, self.met = trial, True
                    continue
            if path:
                for v in path[:-1]:
                    self.on_way(self.options(state))
                    state = self.pass_(v)
                self.on_way(self.options(state))
                state = self.play(path[-1], state, refs)
                continue
            if self.pins and not self.pins_off:
                # A pin whose earlier scene never plays: held no longer,
                # so its scene is not lost (noted in the ledger).
                self.pins_off = True
                if any(self.new(v, state) for v in opts) \
                        or self.search(state, "new") is not None:
                    if self.wh is not None:
                        self.wh.note("interleave", {
                            "hub": self.hub.label, "pins": "released: an "
                            "earlier scene never played before them"})
                    continue
                self.pins_off = False
            outs = [v for v in opts if v.cat == "out"]
            if not outs:
                path = self.search(state, "out")
                if path is None and self.resources and not self.met:
                    state, self.met = self.meet(state), True
                    continue
                for v in path or []:
                    self.on_way(self.options(state))
                    state = self.pass_(v)
                opts = self.on_way(self.options(state))
                outs = [v for v in opts if v.cat == "out"]
            if not outs:
                if not self.steps:
                    raise HubFail("at a state it reaches, no button moves "
                                  "the story on")
                # The game itself would wait here for ever: the run is
                # stuck, not at the story's end, and ending the story here
                # would lose what the ways in go on to (docs/plan.md
                # Phase 68 item 14).
                if hub.label == hook_engine.WORLD:
                    # A hook engine's world (docs/plan.md Phase 68 item
                    # 15) has no way out: when nothing is left to play,
                    # the build's content has ended.
                    self.end = "nothing left to play"
                    refs.append(("return", hub.screen_event))
                    break
                left = _world_says(hub) - self.placed
                stuck = HubFail(f"its run ends with no way out, "
                                f"{len(left)} of its lines not played")
                stuck.stuck = True
                raise stuck
            self.outs_taken |= {v.key() for v in outs}
            for v in outs:
                hub.unshown(v.run)
            if len(outs) == 1:
                refs += outs[0].run.refs
                self.placed |= self.content(outs[0])
            else:
                entries = [(v, hub.consed(v.run.refs)) for v in outs]
                # One decision of the same ways out for every version of
                # the world (docs/plan.md Phase 68 item 10).
                key = tuple((v.button.index, label) for v, label in entries)
                if key not in hub.out_menus:
                    hub.out_menus[key] = hub.menu(entries, None, None)
                refs.append(("jump", hub.out_menus[key]))
            break

    def ledger(self) -> dict[str, Any]:
        passed: dict[str, list[dict[str, Any]]] = {}
        for (kind, button), n in sorted(self.passed.items()):
            passed.setdefault(kind, []).append({"button": button,
                                                "count": n})
        out: dict[str, Any] = {
            "played": self.turn,
            "clockMoves": self.clock_moves,
            "steps": self.steps,
            "passed": passed,
            "end": self.end,
        }
        if self.steps_more:
            out["moreSteps"] = self.steps_more
        if self.unplayed:
            out["linesOfferedNotPlayed"] = self.unplayed
        if self.clock:
            out["clock"] = sorted(self.clock)
        if self.caps:
            out["counters"] = dict(sorted(self.caps.items()))
        if self.met:
            out["resourcesMet"] = sorted(self.resources)
        return out


def _pairs(key: tuple[Any, ...]) -> dict[str, Any]:
    """A state's key (hubs._frozen) as its names' values; for one kept
    against a base, those that differ from it (a name met in one key
    and not the other differs)."""
    if key and key[0] == hubs._DIFF:
        key = key[1:]
    return dict(key)


def shows(run: Any) -> set[Any]:
    """What a reading shows: its lines, pictures and menus."""
    return set(run.says) | {("picture", r[1].source) for r in run.refs
                            if r[0] == "event"
                            and r[1].kind in ("visual", "video")} \
        | {("menu", r[1].source) for r in run.refs if r[0] == "fork"}


def _sim(hub: _Hub) -> Sim:
    """A run of its own for each state a way into the hub carries (its
    ways in are paths no one reader takes together); the ledger records
    the first."""
    sim = Sim(hub)
    if hub.sim is None:
        hub.sim = sim
    return sim


def lay_out(hub: _Hub, s0: dict[str, Any]) -> str:
    """The hub played by story day from ``s0``: the label its entry goes
    to; once per value the reader picked (kinetic_extract.versions)."""
    hub.layout = "days"

    def run(state: dict[str, Any]) -> list[tuple[Any, ...]]:
        sim = _sim(hub)
        refs = sim.run(state)
        hub.days_played += sim.turn
        return refs

    return versions.play(hub, s0, run)


def _world_says(hub: _Hub) -> set[str]:
    """The say keys of the labels of the hub's world and those its
    buttons lead to."""
    from .hubs import _dialogue_keys
    got = getattr(hub, "_world_says", None)
    if got is not None:
        return got
    prog = hub.prog
    out: set[str] = set()
    names = set(hub.world) | {a.target for b in hub.buttons
                              for a in b.actions
                              if a.kind in ("jump", "call") and a.target}
    for name in names:
        if name not in prog.labels:
            continue
        f, i = prog.labels[name]
        events = prog.parses[f][1].events
        k = i + 1
        while k < len(events) and events[k].kind != "label":
            out.update(_dialogue_keys([events[k]]))
            k += 1
    hub._world_says = out
    return out


def run_dispatcher(hub: _Hub, s0: dict[str, Any]) -> str:
    """A dispatcher label the story loops through with no screen (a chain
    that jumps to the scene for the day): its passes played in turn, each
    from the state the last left, until one leaves the loop. A pass that
    shows nothing new is passed (``repeat``); one that changes nothing
    loops for ever and leaves the hub as before. Once per value the reader
    picked, as lay_out."""
    hub.layout = "days"
    return versions.play(hub, s0, lambda state: _dispatch(hub, state))


def _dispatch(hub: _Hub, s0: dict[str, Any]) -> list[tuple[Any, ...]]:
    """run_dispatcher's references from ``s0``."""
    sim = _sim(hub)
    f, events, i = hub.label_pos(hub.label)
    refs: list[tuple[Any, ...]] = []
    state = dict(s0)
    if hub.entry is not None and hub.entry != hub.label:
        # The story enters the loop at another of its labels (docs/plan.md
        # Phase 68 item 9b): read from there to the dispatcher.
        arrival = hub.arrive(state)
        if arrival.outcome.kind != "hub":
            raise HubFail("its entry does not come to it")
        hub.unshown(arrival)
        refs += arrival.refs
        sim.placed |= shows(arrival)
        state = dict(arrival.outcome.state)
    while True:
        got = hub.run((f, events, i + 1), state)
        sim._count()
        seen = shows(got)
        if got.outcome.kind != "hub":
            hub.unshown(got)
            refs += got.refs
            break
        if sim.key(got.outcome.state) == sim.key(state):
            raise HubFail("its loop comes back with nothing changed")
        if seen - sim.placed or got.skipped:
            hub.unshown(got)
            refs += got.refs
            sim.placed |= seen
            sim.turn += 1
            if len(sim.steps) < STEPS_LISTED:
                one: dict[str, Any] = {"labels": sorted(got.labels - {
                    hub.label})}
                if sim.clock:
                    one["clock"] = _clock_of(state, sim.clock)
                sim.steps.append(one)
            else:
                sim.steps_more += 1
        else:
            sim.passed[(coverage.REPEAT, hub.screen_event.source)] += 1
        if any(got.outcome.state.get(v) != state.get(v) for v in sim.clock):
            sim.clock_moves += 1
        state = dict(got.outcome.state)
    hub.days_played += sim.turn
    return refs
