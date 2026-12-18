"""A free-roam world played once per value the reader picked, the
versions merged into one story (docs/plan.md Phase 68 item 10;
docs/extracting.md, "Decisions in the unfolded story").

A world played by story day (kinetic_extract.simulation) may read a
value the story brings it from the reader's pick: a route chosen before
the town (`side`, a global switch), a meter the earlier menus moved. Its
buttons' tests, its chains or its computed names then read a value the
state does not know (hubs.Unknown), or its ways in bring a value one of
several ways (hubs.Choices, kinetic_extract.arrivals walked with
``choices``). play() then plays the world once per value (a version;
one per combination of values, at most hubs.VERSIONS_MAX), each version
from the state with that value, and merges the versions into one order:

- what every version plays in the same order is laid out once (difflib's
  alignment of the versions' copies, one version after another);
- what only some versions play is an `if` chain on the values (Chain:
  `if side == "guild":`), which the walk turns into a decision as any
  chain (docs/extracting.md, "Conditions"): following the menu that set
  the value, each route's `when` its versions, the other versions
  passing it at its `continueAt`; on a value no one menu sets, a
  decision worded by its condition. Parts of disjoint versions one after
  another are one chain of an arm each; a scene the versions order
  differently comes out once in each version's place.

A chain on a versioned value inside the world is resolved per version,
so its arms join the merge as any other part. A value the world never
changes (``pure``: a global switch) is not played per state past the way
out, where the game's own labels read it. A value only the reader's
later menu inside the world gives, or a random draw, stays unknown, and
the world is kept as before.
"""

from __future__ import annotations

import difflib
import itertools
from dataclasses import dataclass, field
from typing import Any, Callable

from .hubs import (ID_MAX, UNKNOWN, VERSIONS_MAX, Choices, HubFail, Unknown,
                   _Hub, slug)

# How many times a world's run may meet new unknown values before it is
# kept.
ROUNDS_MAX = 4

Ref = tuple[Any, ...]


@dataclass(eq=False)
class Chain:
    """An `if` chain of the parts only some versions play: each arm's
    test on the versioned values and its references (hubs.Run.refs)."""

    arms: list[tuple[str, list[Ref]]] = field(default_factory=list)


def play(hub: _Hub, s0: dict[str, Any],
         run: Callable[[dict[str, Any]], list[Ref]]) -> str:
    """The label holding the world played from ``s0`` by ``run`` (which
    returns the references it plays), once per version when ``s0``
    brings a value one of several ways or the run meets values it does
    not know that the story brings to the way in."""
    known = {k: v for k, v in s0.items() if isinstance(v, Choices)}
    if known:
        _add(hub, known)
    last: HubFail | None = None
    for _round in range(ROUNDS_MAX):
        snap = _snapshot(hub)
        versions = _versions(hub, known)
        if len(versions) > VERSIONS_MAX:
            raise HubFail(f"the values the reader picked before it "
                          f"({', '.join(sorted(known))}) give "
                          f"{len(versions)} versions, more than "
                          f"{VERSIONS_MAX}")
        try:
            runs = [(v, run({**s0, **v})) for v in versions]
            break
        except Unknown as why:
            got = _brought(hub, why.names - set(known))
            if not got:
                raise
            _restore(hub, snap)
            known.update(got)
            _add(hub, got)
            last = why
    else:
        raise last or HubFail("its values are not known")
    if len(runs) == 1:
        return hub.consed(runs[0][1])
    hub.versions = [v for v, _refs in runs]
    return hub.consed(merge(hub, runs))


def _versions(hub: _Hub, known: dict[str, Any]) -> list[dict[str, Any]]:
    """Each combination of the known values (a single value is one),
    each name's values in the order the scripts first set them (a menu's
    choices' order), so the decisions' routes come in that order."""
    names = sorted(known)
    pools = []
    for name in names:
        values = list(known[name]) if isinstance(known[name], Choices) \
            else [known[name]]
        order = [a.literal() for a in hub.prog.sets.get(name, [])]

        def first(value: Any, order: list[Any] = order) -> int:
            return next((k for k, v in enumerate(order)
                         if type(v) is type(value) and v == value),
                        len(order))
        pools.append(sorted(values, key=first))
    return [dict(zip(names, combo)) for combo in itertools.product(*pools)]


def _add(hub: _Hub, got: dict[str, Any]) -> None:
    """Follow the values played per version: tracked, and ``pure`` when
    nothing in the world or past it sets them."""
    hub.versioned |= set(got)
    hub.tracked = set(hub.tracked) | set(got)
    region = hub.world | hub.local
    setters = {a.target for b in hub.all_buttons() for a in b.actions
               if a.kind == "set"}
    for name in got:
        if name in setters or any(
                a.scope in region and a.op not in ("default", "define")
                for a in hub.prog.sets.get(name, [])):
            hub.pure.discard(name)
        else:
            hub.pure.add(name)


def _brought(hub: _Hub, names: set[str]) -> dict[str, Any]:
    """The values the story brings ``names`` to the layout's ways in
    (one value, or the values the reader may have picked: Choices), each
    name the same at every way in; {} when one is not known there or is
    not one the reader's choices set (hubs.READER_FED: a counter, a
    random draw, Ren'Py's own value)."""
    from .arrivals import arrivals, reaches
    from .hubs import READER_FED
    names = {n for n in names if hub.classes.get(n) in READER_FED}
    ways = hub.group_ways
    if not names or not ways or any(w[0] == "top" for w in ways) \
            or not all(reaches(hub.prog, w) for w in ways):
        return {}
    values = arrivals(hub.prog, names, choices=True)
    out: dict[str, Any] = {}
    for name in sorted(names):
        seen: list[Any] = []
        for way in ways:
            env = values.at_entry(way)
            value = UNKNOWN if env is None else env.get(name, UNKNOWN)
            if value is UNKNOWN:
                return {}
            seen += list(value) if isinstance(value, Choices) else [value]
        both = Choices.of(seen)
        if both is None:
            return {}
        out[name] = both if len(both) > 1 else both[0]
    return out


def _snapshot(hub: _Hub) -> dict[str, Any]:
    return {"noted": dict(hub.noted), "edges": dict(hub.edges),
            "wait_edges": dict(hub.wait_edges), "nodes": dict(hub.nodes),
            "menus": len(hub.parsed.menus),
            "menu_events": len(hub.menu_events),
            "resolved": set(hub.resolved), "sim": hub.sim,
            "days": hub.days_played, "reader": set(hub.reader_vars),
            "out_menus": dict(hub.out_menus)}


def _restore(hub: _Hub, snap: dict[str, Any]) -> None:
    hub.noted, hub.edges = snap["noted"], snap["edges"]
    hub.wait_edges, hub.nodes = snap["wait_edges"], snap["nodes"]
    del hub.parsed.menus[snap["menus"]:]
    del hub.menu_events[snap["menu_events"]:]
    hub.resolved, hub.sim = snap["resolved"], snap["sim"]
    hub.days_played, hub.reader_vars = snap["days"], snap["reader"]
    hub.out_menus = snap["out_menus"]


# --------------------------------------------------------------------------
# Merging
# --------------------------------------------------------------------------

def _key(ref: Ref) -> tuple[Any, ...]:
    if ref[0] == "jump":
        return ("jump", ref[1])
    if ref[0] == "return":
        return ("return",)
    return (ref[0], id(ref[1]))


def merge(hub: _Hub, runs: list[tuple[dict[str, Any], list[Ref]]]
          ) -> list[Ref]:
    """One order of every version's references: what every version
    plays once, the rest in chains on the versions' values."""
    merged: list[list[Any]] = [[_key(r), r, frozenset({0})]
                               for r in runs[0][1]]
    for n, (_values, refs) in enumerate(runs[1:], 1):
        a = [m[0] for m in merged]
        b = [_key(r) for r in refs]
        out: list[list[Any]] = []
        i = j = 0
        matcher = difflib.SequenceMatcher(None, a, b, autojunk=False)
        for ai, bj, size in matcher.get_matching_blocks():
            # Where the versions so far and this one differ, this one's
            # parts first: a stretch of parts from versions that do not
            # overlap stays one decision (_stretch).
            out += [[b[k], refs[k], frozenset({n})] for k in range(j, bj)]
            out += merged[i:ai]
            for k in range(size):
                one = merged[ai + k]
                out.append([one[0], one[1], one[2] | {n}])
            i, j = ai + size, bj + size
        merged = out
    every = frozenset(range(len(runs)))
    versions = [v for v, _refs in runs]
    result: list[Ref] = []
    # A stretch of parts only some versions play, with the `$` lines every
    # version runs met inside it (``every``), and those met after it.
    stretch: list[tuple[Ref, frozenset[int]]] = []
    after: list[Ref] = []
    for _key_, ref, which in merged:
        if which != every:
            stretch += [(r, every) for r in after]
            after = []
            stretch.append((ref, which))
        elif stretch and _quiet(ref):
            after.append(ref)
        else:
            result += _stretch(hub, stretch, versions, every) + after
            stretch, after = [], []
            result.append(ref)
    result += _stretch(hub, stretch, versions, every) + after
    return result


def _stretch(hub: _Hub, stretch: list[tuple[Ref, frozenset[int]]],
             versions: list[dict[str, Any]], every: frozenset[int]
             ) -> list[Ref]:
    """A stretch of parts only some versions play, as chains: parts of
    version sets that do not overlap are one chain of an arm per set
    (each version reads its own arm, so their order in the stretch does
    not matter), a part whose set overlaps one already in the chain
    starts the next. ``every`` marks a `$` line every version runs, met
    inside the stretch: it goes into each arm when every version has an
    arm, else after the chain when nothing in it reads what the line
    sets, else the chain is cut there."""
    out: list[Ref] = []
    group: list[tuple[Ref, frozenset[int]]] = []
    sets: set[frozenset[int]] = set()
    for ref, which in stretch:
        if which != every and which not in sets \
                and any(which & w for w in sets):
            out += _group(hub, group, versions, every)
            group, sets = [], set()
        group.append((ref, which))
        if which != every:
            sets.add(which)
    return out + _group(hub, group, versions, every)


def _group(hub: _Hub, group: list[tuple[Ref, frozenset[int]]],
           versions: list[dict[str, Any]], every: frozenset[int]
           ) -> list[Ref]:
    """One chain of a group whose version sets do not overlap (_stretch),
    the `$` lines every version runs placed as it says."""
    last = max((k for k, (_r, w) in enumerate(group) if w != every),
               default=-1)
    tail = [r for r, _w in group[last + 1:]]
    group = group[:last + 1]
    if not group:
        return tail
    sets = sorted(dict.fromkeys(w for _r, w in group if w != every),
                  key=min)
    shared = [r for r, w in group if w == every]
    if shared and frozenset().union(*sets) != every:
        mentioned = _read_in([r for r, w in group if w != every])
        if "*" in mentioned or _stored(shared) & mentioned:
            # Cut at each such line: the versions without an arm run it
            # too.
            out: list[Ref] = []
            part: list[tuple[Ref, frozenset[int]]] = []
            for ref, which in group:
                if which == every:
                    out += _group(hub, part, versions, every) + [ref]
                    part = []
                else:
                    part.append((ref, which))
            return out + _group(hub, part, versions, every) + tail
        chain = Chain([(_test(which, versions),
                        [r for r, w in group if w == which])
                       for which in sets])
        _check(hub, chain)
        return [("chain", chain)] + shared + tail
    chain = Chain([(_test(which, versions),
                    [r for r, w in group if w == which or w == every])
                   for which in sets])
    _check(hub, chain)
    return [("chain", chain)] + tail


def _quiet(ref: Ref) -> bool:
    """A reference that shows nothing and leads nowhere: a `$` line."""
    return ref[0] == "event" and ref[1].kind in ("set", "assign")


def _stored(refs: list[Ref]) -> set[str]:
    from .hubs import stored_names
    out: set[str] = set()
    for ref in refs:
        out |= stored_names(ref[1].text or "")
    return out


def _read_in(refs: list[Ref]) -> set[str]:
    """Every name the references' statements, lines and blocks mention
    (more than they read)."""
    import re
    words: set[str] = set()

    def say(*texts: Any) -> None:
        for text in texts:
            if text:
                words.update(re.findall(r"[A-Za-z_]\w*", str(text)))

    def add(event: Any, parsed: Any) -> None:
        say(event.text, getattr(event, "who", None))
        flow = event.flow
        if flow is None:
            return
        say(flow.statement, *(flow.heads or []))
        if flow.menu is not None:
            if parsed is None:
                words.add("*")
            else:
                record = parsed.menus[flow.menu]
                say(*record.choices, *(t for t in record.choice_tests if t))
                if record.condition is not None:
                    say(*record.condition.heads)
        for body in flow.bodies:
            for one in body:
                add(one, parsed)

    for ref in refs:
        if ref[0] == "event":
            add(ref[1], None)
        elif ref[0] == "fork":
            add(ref[1], ref[2])
        elif ref[0] == "menu":
            words.add("*")
        elif ref[0] == "chain":
            for arm in arm_refs(ref):
                words |= _read_in(arm)
        elif ref[0] == "jump":
            # A label jumped to may read anything: hold nothing past it.
            words.add("*")
    return words


def _literal(value: Any) -> str:
    return repr(value)


def _one_test(name: str, values: list[Any]) -> str:
    if len(values) == 1:
        value = values[0]
        if value is None or isinstance(value, bool):
            return f"{name} is {value!r}"
        return f"{name} == {_literal(value)}"
    return f"{name} in ({', '.join(_literal(v) for v in values)})"


def _test(which: frozenset[int], versions: list[dict[str, Any]]) -> str:
    """The test the versions ``which`` pass and no other does."""
    names = sorted(versions[0])
    varying = [n for n in names
               if len({(type(v[n]).__name__, repr(v[n]))
                       for v in versions}) > 1]
    if len(varying) == 1:
        name = varying[0]
        got = Choices.of([versions[k][name] for k in sorted(which)])
        return _one_test(name, list(got or ()))
    parts = []
    for k in sorted(which):
        parts.append(" and ".join(_one_test(n, [versions[k][n]])
                                  for n in varying))
    return " or ".join(f"({p})" if len(parts) > 1 else p for p in parts)


def _check(hub: _Hub, chain: Chain) -> None:
    """Refuse a chain the walk could not read as a decision."""
    from . import conditions
    known = hub.prog.parses[0][1].known_variables
    read = conditions.read_chain([t for t, _refs in chain.arms], known)
    if isinstance(read, str):
        raise HubFail(f"its versions differ where the converter cannot say "
                      f"the condition ({read})")


def chain_event(hub: _Hub, chain: Chain,
                materialize: Callable[[list[Ref]], list[Any]]) -> Any:
    """The `if` chain fork of ``chain`` in the hub's file, its record a
    condition the walk words (conditions.prepare) and its arms the
    references copied; ids `hub-LABEL-LINE-vN`."""
    from . import conditions
    from .parser import Event, FlowStep, MenuRecord
    known = hub.prog.parses[0][1].known_variables
    tests = [t for t, _refs in chain.arms]
    read = conditions.read_chain(tests, known)
    assert not isinstance(read, str), read
    event = hub.screen_event
    source = event.source
    line = source.rsplit(":", 1)[1]
    hub.chains += 1
    heads = [f"{'if' if k == 0 else 'elif'} {t}:"
             for k, t in enumerate(tests)]
    bodies = [materialize(refs) for _t, refs in chain.arms]
    read.heads = list(heads)
    read.written = list(heads)
    read.sources = [source] * len(heads)
    read.label = None
    bodies.append([])
    read.tests.append(None)
    read.heads.append("")
    read.sources.append(source)
    read.absent_else = True
    record = MenuRecord(
        source=source, statement=heads[0],
        decision_id=(f"hub-{slug(hub.label, 'hub')}-{line}-v{hub.chains}"
                     )[:ID_MAX],
        prompt="", prompt_defaulted=False,
        choices=list(read.heads), choice_sources=list(read.sources),
        condition=read)
    step = FlowStep("fork", source, heads[0], menu=len(hub.parsed.menus),
                    bodies=bodies)
    read.step, read.record = step, record
    hub.parsed.menus.append(record)
    return Event("fork", source, text=heads[0], flow=step)


def arm_refs(ref: Ref) -> list[list[Ref]]:
    """The references of a chain's arms (none for any other reference)."""
    if ref[0] != "chain":
        return []
    return [refs for _t, refs in ref[1].arms]

