"""`kinetic routes <folder>`: a game folder's branch structure as text an
agent can read in place of looking at the branch map (docs/plan.md Phase
57 item 6; CREATE.md, "kinetic routes").

Usage:

    kinetic routes <folder> [--dot | --json]

The model is the branch map's (player/src/render/mapmodel.ts,
`layOutStrip`), laid out the same way from the decisions the player
resolves (folder_model.resolve_decisions): the main line runs from the
first item to the last, a stretch of items up to each top-level
decision's `after` item, then the decision, then on from where its line
carries on (`continueAt`, or past the whole menu region for a pure
choice). Each route is a line of its own from its `start` to its `end`,
laid out the same way with the decisions nested in it. So the counts here
(decisions drawn, routes, stretches, endings, joins, chapters) are the
map's, which
player/src/render/routeshape.test.ts and converter/tests/test_routes.py
both hold to fixtures/route-shapes.json.

What the map cannot draw is listed apart: a decision whose `after` item
lies where no line reaches, the `branches` entries the player drops
(an unresolvable reference and the like: the validator says why), the
items on no line, and the items no reading from the opening reaches (the
validator's reachability, folder_model.shown_by_play_all).

A decision that follows an earlier one (docs/content-format.md,
"Branches") names it, each of its routes the picks there it takes, and
any pick no route takes, which passes the decision on to `continueAt`.
A pick that a `when` path names through a nested decision shows as the
path, its ids joined by " > " ("house > rooms > attic"); the JSON keeps
`when` and `passesOn` as the manifest writes them (a route id, or a path
list).

Each chapter the player shows (docs/content-format.md, "Chapters") is a
heading where it starts, on the line its start is on (the main line, a
route's, a shared span's), the stretch it falls in split there, as the
map draws it; the outline, the JSON (a `chapter` element of that line,
and `chapters` listing every one in story order) and DOT (a `cds` node
in the line) name it. A chapter whose start lies on no line is listed
with `drawn` false.

A decision's shared spans (`shared`, the same "Branches") come after its
routes, each once, as the map draws them: where it leads (its `result`)
and the routes reaching it, a route nested in another decision included
(`then`); each route with `then` says which span it goes on to. A
between-only span (`between`, since 1.18.0: played between one route and
the next, never after the last) says so: "between routes" in the outline
(in place of its `result`, which is moot) and DOT, `between` true in the
JSON; its end is drawn going back to its choice, as a `"return"` route's
is (outcome `returns`), and is never counted as an ending.

A route going back to an enclosing decision (`returnTo`, since 1.18.0)
says so: "goes back to the choice <id>" in the outline, `returnTo` (the
decision's id; null on any other route) in the JSON, a dashed "back" edge
to that decision's diamond in DOT. Its outcome is `returns`, its line
drawn into the named decision's join, as the map draws it. One marked
`filler` (since 1.19.0: it holds only its choice's text) says so too:
"(filler)" after the choice in the outline, `filler` true in the JSON
(false on any other route), "back, filler" on its DOT edge. Play all
routes never picks a filler one, so its items are not listed as never
reached; it takes one with content.

How far each choice reaches comes last (choice_reach.py says what each
word means): for every decision a reader answers, drawn or not, the items
from its `after` item to the last that a later test of it holds, the tests,
how many parts of the story differ on each of its routes, and what is read
only with one route of it and one of another choice; and the most choices
in play at one item. The JSON's `reach` lists the parts and pairings
themselves; in DOT they are lines of the choice's diamond and of the
graph's label.

Default output: an indented outline. `--dot` prints Graphviz DOT
(stretches as boxes, decisions as diamonds, endings as double circles,
shared spans as bold rounded boxes; each route's edge from its decision
labelled with its number and label, and a `then` edge into its span).
`--json` prints the model as one JSON object.

Exit codes, as `kinetic report`: 0 when it ran, whatever it found; 1,
printing nothing on stdout, when a decision breaks the span rules (a
route not after its `after` item, overlapping routes, a `continueAt` not
after every route end, as the validator reports them; listed on stderr);
2 for bad arguments, or a folder without a readable manifest.json (or
manifest.js).
"""

from __future__ import annotations

import argparse
import json
import sys
from bisect import bisect_left
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from kinetic_extract import text_tags
from kinetic_extract.choice_reach import (
    ChoiceReach,
    Pairing,
    Part,
    Picks,
    choice_reach,
)
from kinetic_extract.folder_model import (
    Chapter,
    Decision,
    SharedSpan,
    filler_items,
    resolve_chapters,
    resolve_decisions,
    shown_by_play_all,
    untaken_outcomes,
)
from kinetic_extract.report import (
    ReportError,
    _item_id,
    _items,
    _plural,
    _str,
    malformed_branches,
    read_manifest,
)
from kinetic_extract.version import kinetic_version

# How a route's span ends, as the map draws it (mapmodel.ts RouteOutcome):
# the continuing route and a "continue" route join at `continueAt`, a
# "return" route returns to its choice, any other ends; a route with `then`
# goes on into a shared span, whose own `result` is one of the first three.
CONTINUES = "continues"
RETURNS = "returns"
ENDS = "ends"
SHARED = "shared"

# How much of a prompt or label a DOT node or edge shows.
DOT_TEXT = 40


# ---------------------------------------------------------------------------
# The model
# ---------------------------------------------------------------------------

@dataclass
class Stretch:
    """Items `start`..`end` (indices, inclusive) on one line, no decision
    between: one stretch of the map."""

    start: int
    end: int


@dataclass
class ChapterMark:
    """Where a chapter starts on a line (docs/content-format.md,
    "Chapters"): the map draws its heading there, and the stretch it
    falls in is split at it."""

    chapter: Chapter

    @property
    def start(self) -> int:
        return self.chapter.start


@dataclass
class Route:
    """One route of a drawn decision and its own line."""

    index: int  # in its decision's routes: what a reader's pick numbers
    id: Any
    label: str  # as written, tags and all
    start: int
    end: int
    result: str  # "continuing", "continue", "return" or "ending"
    outcome: str  # CONTINUES, RETURNS, ENDS or SHARED
    line: list[Stretch | DecisionNode | ChapterMark] = field(
        default_factory=list)
    # On a following decision: the outcomes its `when` names, each a
    # route id of the followed decision or a path list through decisions
    # nested in its routes; None for a route without `when` (it takes the
    # rest) and on any other decision.
    when: list[Any] | None = None
    # The shared span its `then` names, as (decision index, place in that
    # decision's resolved `shared`); None without one (outcome SHARED).
    then: tuple[int, int] | None = None
    # The picture drawn on its choice row (docs/content-format.md,
    # "Branches"), the manifest's path; None without one. The map, and so
    # `kinetic routes`, keeps text.
    picture: str | None = None
    # The decision its `returnTo` names (since 1.18.0), a decision index:
    # its end goes back to that enclosing decision's choice, drawn into
    # that decision's join (outcome RETURNS); None for none.
    return_to: int | None = None
    # Whether it goes back and is marked `filler` (since 1.19.0): it holds
    # only its choice's text, and Play all routes never picks it.
    filler: bool = False


@dataclass
class SpanNode:
    """A shared span of a drawn decision, drawn once after its routes, a
    decision it holds drawn on its line as one inside a route."""

    span: SharedSpan
    # CONTINUES, RETURNS or ENDS, by its `result`; SHARED with `then`.
    outcome: str
    line: list[Element]
    # The routes reaching it: (their decision's node, the route), in the
    # order the map lays them out; one leading into a span whose `then`
    # names this one reaches it too (mapmodel.ts `MapSpan.leads`).
    leads: list[tuple[DecisionNode, Route]] = field(default_factory=list)
    # The shared span its own `then` names, as (decision index, place in
    # that decision's resolved `shared`); None without one.
    then: tuple[int, int] | None = None


@dataclass
class DecisionNode:
    """A decision the map draws."""

    decision: Decision
    prompt: str  # as written
    routes: list[Route]
    # Where its line carries on (`continueAt`, or the region end plus one
    # for a pure choice), an item index; may be past the line's end, or
    # past the last item.
    carries_on: int
    # The id of the decision it follows (docs/content-format.md,
    # "Branches"), None for none; and the outcomes there no route of this
    # one takes (route ids, or path lists through nested decisions), where
    # a reader's pick passes it on to continueAt.
    follows: Any = None
    passes: list[Any] = field(default_factory=list)
    spans: list[SpanNode] = field(default_factory=list)

    @property
    def pure(self) -> bool:
        return self.decision.continuing < 0


Element = Stretch | DecisionNode | ChapterMark


@dataclass
class Model:
    items: list[Any]
    line: list[Element]
    story_end: bool  # the main line ends in a stretch at the last item
    decisions: list[Decision]  # every decision the player resolves
    drawn: list[DecisionNode]  # the ones on a line, in resolved order
    dropped: list[Any]  # ids of `branches` entries the player drops
    unreachable: list[int]  # item indices no reading from the opening shows
    # The chapters the player shows (resolve_chapters), in story order,
    # and those drawn on a line, in the order the map lays them out.
    chapters: list[Chapter] = field(default_factory=list)
    drawn_chapters: list[Chapter] = field(default_factory=list)
    # How far each choice reaches, by the indices of `decisions`.
    reach: ChoiceReach = field(default_factory=ChoiceReach)

    def stretches(self) -> list[Stretch]:
        out: list[Stretch] = []

        def walk(line: list[Element]) -> None:
            for element in line:
                if isinstance(element, Stretch):
                    out.append(element)
                elif isinstance(element, DecisionNode):
                    for route in element.routes:
                        walk(route.line)
                    for span in element.spans:
                        walk(span.line)

        walk(self.line)
        return out

    def off_line(self) -> list[int]:
        """Item indices in no stretch, in array order."""
        on = {k for s in self.stretches() for k in range(s.start, s.end + 1)}
        return [k for k in range(len(self.items)) if k not in on]

    def counts(self) -> dict[str, int]:
        """What the branch map draws (mapmodel.ts `MapStrip`): decision
        nodes, route pills, stretches, end marks, join dots, shared span
        boxes and chapter headings; and how many decisions the player
        resolves, drawn or not."""
        routes = [r for d in self.drawn for r in d.routes]
        spans = [span for d in self.drawn for span in d.spans]
        joining = (CONTINUES, RETURNS)
        # A route going back (`returnTo`) draws its line into the join of
        # the decision it names, not its own.
        named = {r.return_to for r in routes}
        joins = sum(1 for d in self.drawn
                    if any(r.outcome in joining and r.return_to is None
                           for r in d.routes)
                    or d.decision.index in named
                    or any(span.outcome in joining for span in d.spans)
                    or d.carries_on > d.decision.after)
        return {
            "resolved": len(self.decisions),
            "decisions": len(self.drawn),
            "routes": len(routes),
            "stretches": len(self.stretches()),
            "endings": sum(1 for r in routes if r.outcome == ENDS)
                       + sum(1 for span in spans if span.outcome == ENDS)
                       + (1 if self.story_end else 0),
            "joins": joins,
            "spans": len(spans),
            "chapters": len(self.drawn_chapters),
        }


def _outcome(result: str, continuing: bool = False) -> str:
    """How a route's or a shared span's end leads on, by its `result`."""
    return CONTINUES if continuing or result == "continue" \
        else RETURNS if result == "return" else ENDS


def _carries_on(decision: Decision) -> int:
    """Where a decision's line carries on after it (mapmodel.ts
    `continuationOf`): `continueAt`, else past the menu region, its
    shared spans included."""
    return decision.continue_at if decision.continuing >= 0 \
        else decision.menu_end + 1


def _hashable(value: Any) -> bool:
    try:
        hash(value)
    except TypeError:  # a list or object id, which the schema reports
        return False
    return True


def build_model(manifest: dict[str, Any]) -> Model:
    """The branch map's model of the manifest (mapmodel.ts `stripOf`,
    without the geometry)."""
    items = _items(manifest)
    raw = manifest.get("branches")
    branches = raw if isinstance(raw, list) else []
    decisions = resolve_decisions(items, branches) if items else []
    by_id: dict[Any, dict[str, Any]] = {}
    for branch in branches:
        if isinstance(branch, dict) and isinstance(branch.get("id"), str):
            by_id.setdefault(branch["id"], branch)
    children: dict[int, list[Decision]] = {}
    for decision in decisions:
        children.setdefault(decision.parent, []).append(decision)
    for siblings in children.values():
        siblings.sort(key=lambda d: d.after)
    afters = {parent: [d.after for d in siblings]
              for parent, siblings in children.items()}
    placed: dict[int, DecisionNode] = {}
    # Each route's place in the order the map lays them out (a route after
    # the routes nested in it, mapmodel.ts `routes`).
    laid_out: dict[int, int] = {}
    chapters = resolve_chapters(manifest)
    starts = [c.start for c in chapters]
    drawn_chapters: list[Chapter] = []

    def branch_of(decision: Decision) -> dict[str, Any]:
        return by_id.get(decision.id, {}) \
            if isinstance(decision.id, str) else {}

    def stretch(elements: list[Element], lo: int, hi: int) -> None:
        """Items lo..hi as one stretch, split where a chapter starts, its
        heading before the stretch it opens, on whatever line it lies
        (mapmodel.ts `addRun`)."""
        for k in range(bisect_left(starts, lo), len(starts)):
            chapter = chapters[k]
            if chapter.start > hi:
                break
            if chapter.start > lo:
                elements.append(Stretch(lo, chapter.start - 1))
                lo = chapter.start
            elements.append(ChapterMark(chapter))
            drawn_chapters.append(chapter)
        elements.append(Stretch(lo, hi))

    def line(start: int, end: int, parent: int) -> list[Element]:
        elements: list[Element] = []
        idx = start
        siblings = children.get(parent, [])
        # Siblings are in `after` order: start at the first inside the
        # span and stop past it.
        first = bisect_left(afters[parent], start) if siblings else 0
        for k in range(first, len(siblings)):
            decision = siblings[k]
            if decision.after > end:
                break
            if decision.after < idx:
                continue
            if decision.index in placed:
                continue
            stretch(elements, idx, decision.after)
            elements.append(lay_out(decision))
            nxt = _carries_on(decision)
            if nxt <= decision.after or nxt > end:
                idx = end + 1
                break
            idx = nxt
        if idx <= end:
            stretch(elements, idx, end)
        return elements

    def lay_out(decision: Decision) -> DecisionNode:
        branch = branch_of(decision)
        route_defs = branch.get("routes") if isinstance(
            branch.get("routes"), list) else []
        node = DecisionNode(decision, _str(branch.get("prompt")) or "", [],
                            _carries_on(decision))
        followed_ids: list[Any] = []
        if decision.follows >= 0:
            followed = decisions[decision.follows]
            node.follows = followed.id
            followed_ids = [route.get("id") for route
                            in branch_of(followed).get("routes", [])]
            node.passes = untaken_outcomes(decision, decisions, branches)
        placed[decision.index] = node
        for ri, (start, end, result) in enumerate(decision.routes):
            route = route_defs[ri] if ri < len(route_defs) else {}
            continuing = ri == decision.continuing
            then = decision.thens[ri]
            outcome = SHARED if then is not None \
                else _outcome(result, continuing)
            when = route.get("when") if followed_ids else None
            node.routes.append(Route(
                ri, route.get("id"), _str(route.get("label")) or "", start,
                end, "continuing" if continuing else str(result), outcome,
                when=list(when) if isinstance(when, list) else None,
                then=then, picture=_str(route.get("picture")),
                return_to=(decision.returns[ri]
                           if decision.returns[ri] >= 0 else None),
                filler=decision.fillers[ri]))
        # Each route's line after the route records exist, in route order,
        # as the map lays them out; then the shared spans' lines, a
        # decision a span holds on its line.
        for route in node.routes:
            route.line = line(route.start, route.end, decision.index)
            laid_out[id(route)] = len(laid_out)
        # A between-only span's end offers its choice again whenever
        # reading enters it (it is skipped after the last route): drawn
        # returning, as the map draws it, never an ending.
        node.spans = [SpanNode(span, RETURNS if span.between
                               else _outcome(span.result), [],
                               then=decision.span_thens[at])
                      for at, span in enumerate(decision.shared)]
        for span in node.spans:
            if span.then is not None:
                span.outcome = SHARED
            span.line = line(span.span.start, span.span.end, decision.index)
        return node

    main = line(0, len(items) - 1, -1) if items else []
    story_end = bool(main) and isinstance(main[-1], Stretch)
    # Each route with `then` reaches its span, once both are drawn; and,
    # through a span's `then`, the span it names (a chain never goes
    # round: the player drops such a `then`).
    drawn_nodes = [placed[d.index] for d in decisions if d.index in placed]
    fed_by: dict[int, list[SpanNode]] = {}
    for node in drawn_nodes:
        for route in node.routes:
            if route.then is not None and route.then[0] in placed:
                placed[route.then[0]].spans[route.then[1]].leads.append(
                    (node, route))
        for span in node.spans:
            if span.then is not None and span.then[0] in placed:
                target = placed[span.then[0]].spans[span.then[1]]
                fed_by.setdefault(id(target), []).append(span)
    done: set[int] = set()

    def chain_leads(span: SpanNode) -> list[tuple[DecisionNode, Route]]:
        if id(span) not in done:
            done.add(id(span))
            for feeder in fed_by.get(id(span), []):
                for lead in chain_leads(feeder):
                    if all(lead[1] is not r for _, r in span.leads):
                        span.leads.append(lead)
        return span.leads

    for node in drawn_nodes:
        for span in node.spans:
            chain_leads(span)
            span.leads.sort(key=lambda lead: laid_out[id(lead[1])])
    # A filler route going back (`returnTo` with `filler`) is one Play
    # all routes never picks: its items are reached by a reader's pick,
    # not unreached.
    shown = shown_by_play_all(items, decisions) \
        | filler_items(decisions) if decisions and items \
        else set(range(len(items)))
    resolved_ids = {d.id for d in decisions if _hashable(d.id)}
    odd_ids = [d.id for d in decisions if not _hashable(d.id)]

    def resolved(branch_id: Any) -> bool:
        return branch_id in resolved_ids if _hashable(branch_id) \
            else branch_id in odd_ids

    dropped = [b.get("id") if isinstance(b, dict) else None
               for b in branches
               if not isinstance(b, dict) or not resolved(b.get("id"))]
    return Model(
        items=items, line=main, story_end=story_end, decisions=decisions,
        drawn=[placed[d.index] for d in decisions if d.index in placed],
        dropped=dropped,
        unreachable=[k for k in range(len(items)) if k not in shown],
        chapters=chapters, drawn_chapters=drawn_chapters,
        reach=choice_reach(decisions))


# ---------------------------------------------------------------------------
# JSON
# ---------------------------------------------------------------------------

def _ids(model: Model, indices: list[int]) -> list[str]:
    return [_item_id(model.items[k], k) for k in indices]


def model_json(model: Model, folder: Path, manifest: dict[str, Any]
               ) -> dict[str, Any]:
    items = model.items

    def iid(k: int) -> str:
        return _item_id(items[k], k)

    def maybe(k: int) -> str | None:
        return iid(k) if 0 <= k < len(items) else None

    def then_of(route: Route | SpanNode) -> tuple[Any, Any]:
        """The span a route's (or a span's) `then` names and the decision
        holding it."""
        if route.then is None:
            return None, None
        holder = model.decisions[route.then[0]]
        return holder.shared[route.then[1]].id, holder.id

    def span_json(d: Decision, span: SpanNode) -> dict[str, Any]:
        return {
            "id": span.span.id,
            "result": span.span.result,
            "between": span.span.between,
            "outcome": span.outcome,
            "items": span.span.end - span.span.start + 1,
            "first": iid(span.span.start),
            "last": iid(span.span.end),
            "joinsAt": (maybe(d.continue_at)
                        if span.outcome == CONTINUES else None),
            "then": then_of(span)[0],
            "thenDecision": then_of(span)[1],
            "reachedFrom": [route_name(node.decision.id, route.id)
                            for node, route in span.leads],
            "line": line_json(span.line),
        }

    def line_json(line: list[Element]) -> list[Any]:
        out: list[Any] = []
        for element in line:
            if isinstance(element, Stretch):
                out.append({"kind": "items", "first": iid(element.start),
                            "last": iid(element.end),
                            "items": element.end - element.start + 1})
                continue
            if isinstance(element, ChapterMark):
                out.append({"kind": "chapter", "id": element.chapter.id,
                            "label": element.chapter.label,
                            "start": iid(element.start)})
                continue
            d = element.decision
            out.append({
                "kind": "decision",
                "id": d.id,
                "after": iid(d.after),
                "prompt": text_tags.plain_text(element.prompt),
                "pureChoice": element.pure,
                "continueAt": maybe(d.continue_at),
                "carriesOnAt": maybe(element.carries_on),
                "follows": element.follows,
                "passesOn": element.passes,
                "routes": [{
                    "id": route.id,
                    "label": text_tags.plain_text(route.label),
                    "result": route.result,
                    "outcome": route.outcome,
                    "items": route.end - route.start + 1,
                    "first": iid(route.start),
                    "last": iid(route.end),
                    "joinsAt": (maybe(d.continue_at)
                                if route.outcome == CONTINUES else None),
                    "when": route.when,
                    "returnTo": (model.decisions[route.return_to].id
                                 if route.return_to is not None else None),
                    "filler": route.filler,
                    "then": then_of(route)[0],
                    "thenDecision": then_of(route)[1],
                    "line": line_json(route.line),
                } for route in element.routes],
                "shared": [span_json(d, span) for span in element.spans],
            })
        return out

    drawn = {node.decision.index for node in model.drawn}
    main_items = sum(e.end - e.start + 1 for e in model.line
                     if isinstance(e, Stretch))
    return {
        "folder": str(folder),
        "kinetic": kinetic_version(),
        "title": _str(manifest.get("title")),
        "items": len(items),
        "counts": model.counts(),
        "mainLine": {"items": main_items, "line": line_json(model.line)},
        "storyEnd": iid(len(items) - 1) if model.story_end else None,
        "notDrawn": [{"id": d.id, "after": iid(d.after)}
                     for d in model.decisions if d.index not in drawn],
        "dropped": model.dropped,
        "offLine": _ids(model, model.off_line()),
        "unreachable": _ids(model, model.unreachable),
        "chapters": [{"id": c.id, "label": c.label, "start": iid(c.start),
                      "drawn": c in model.drawn_chapters}
                     for c in model.chapters],
        "reach": reach_json(model, manifest),
    }


def reach_json(model: Model, manifest: dict[str, Any]) -> dict[str, Any]:
    """How far each choice reaches (choice_reach.py), by ids."""
    reach, decisions = model.reach, model.decisions
    route_ids = [[r.get("id") for r in manifest["branches"][d.branch]
                  ["routes"]] for d in decisions]

    def picks_json(picks: Picks) -> dict[str, Any]:
        return {"decision": decisions[picks.decision].id,
                "routes": [route_ids[picks.decision][r]
                           for r in picks.routes]}

    def place(part: Part | Pairing) -> dict[str, Any]:
        """A decision's route, or null where the decision is passed."""
        passed = part.route < 0
        return {
            "decision": decisions[part.decision].id,
            "route": (None if passed
                      else route_ids[part.decision][part.route]),
            "items": 0 if passed else part.end - part.start + 1,
            "first": (None if passed
                      else _item_id(model.items[part.start], part.start)),
            "last": (None if passed
                     else _item_id(model.items[part.end], part.end)),
        }

    return {
        "mostInPlay": reach.most_in_play,
        "mostInPlayFrom": (_item_id(model.items[reach.most_at], reach.most_at)
                           if reach.most_at >= 0 else None),
        "choices": [{
            "id": decisions[c.decision].id,
            "items": c.end - decisions[c.decision].after,
            "last": _item_id(model.items[c.end], c.end),
            "testedBy": [decisions[at].id for at in c.followers],
            "routes": [{
                "id": route_ids[c.decision][at],
                "parts": [place(part) | {"needs": list(map(picks_json,
                                                           part.needs))}
                          for part in parts],
            } for at, parts in enumerate(c.parts)],
        } for c in reach.choices],
        "pairings": [place(pair) | {"picks": list(map(picks_json,
                                                      pair.picks))}
                     for pair in reach.pairings],
    }


# ---------------------------------------------------------------------------
# The outline
# ---------------------------------------------------------------------------

def _span(first: str, last: str) -> str:
    return first if first == last else f"{first}..{last}"


def route_name(decision_id: Any, route_id: Any) -> str:
    """A route by its decision, as `kinetic export` heads it."""
    return f"{decision_id}/{route_id}"


def _quote(text: str) -> str:
    return '"' + " ".join(text.split()) + '"'


def _list(ids: list[str], limit: int = 10) -> str:
    more = f" and {len(ids) - limit} more" if len(ids) > limit else ""
    return ", ".join(ids[:limit]) + more


def route_then(route: dict[str, Any], decision: Any = None) -> str:
    """Where a route (or a shared span) leads once read, in words; a
    route with `then` names its span, and the decision holding it when
    that is not `decision`, the route's own."""
    if route["outcome"] == SHARED:
        holder = route["thenDecision"]
        of = f" (decision {holder})" if holder != decision else ""
        return f"then {route['then']}{of}"
    if route["outcome"] == CONTINUES:
        return f"joins at {route['joinsAt']}"
    if route.get("returnTo") is not None:
        filler = " (filler)" if route.get("filler") else ""
        return f"goes back to the choice {route['returnTo']}{filler}"
    if route["outcome"] == RETURNS:
        return "returns to the choice"
    return "an ending (the choice is offered again)"


def _picks(ids: list[Any]) -> str:
    """Outcomes in words: route ids, a path's ids joined by " > "."""
    return " or ".join(" > ".join(map(str, pick)) if isinstance(pick, list)
                       else str(pick) for pick in ids)


def route_after(route: dict[str, Any], decision: dict[str, Any]) -> str:
    """On a following decision, the pick at the followed decision a
    route takes, in words; "" on any other decision."""
    if decision["follows"] is None:
        return ""
    if route["when"] is None:
        return f"after any other pick at {decision['follows']}"
    return f"after {_picks(route['when'])} at {decision['follows']}"


def decision_then(decision: dict[str, Any]) -> str:
    if not decision["pureChoice"]:
        return f"carries on at {decision['continueAt']}"
    if decision["carriesOnAt"] is None:
        return "a pure choice: the story ends once every route has played"
    return (f"a pure choice: carries on at {decision['carriesOnAt']} once "
            "every route has played")


def format_outline(data: dict[str, Any]) -> str:
    out: list[str] = []
    add = out.append
    counts = data["counts"]
    add(f"kinetic routes: {data['folder']} (Kinetic {data['kinetic']})")
    spans = f", {_plural(counts['spans'], 'shared span')}" \
        if counts["spans"] else ""
    chapters = f", {_plural(len(data['chapters']), 'chapter')}" \
        if data["chapters"] else ""
    add(f"{data['title'] or '(no title)'}: {_plural(data['items'], 'item')}, "
        f"{_plural(counts['decisions'], 'decision')}, "
        f"{_plural(counts['routes'], 'route')}, "
        f"{_plural(counts['endings'], 'ending')}{spans}{chapters}")
    add("")

    def line(elements: list[Any], depth: int) -> None:
        pad = "  " * depth
        for e in elements:
            if e["kind"] == "items":
                add(f"{pad}items {_span(e['first'], e['last'])} "
                    f"({_plural(e['items'], 'item')})")
                continue
            if e["kind"] == "chapter":
                add(f"{pad}chapter {e['id']} {_quote(e['label'])} from "
                    f"{e['start']}")
                continue
            follows = f"follows {e['follows']}, " \
                if e["follows"] is not None else ""
            add(f"{pad}decision {e['id']} after {e['after']}, {follows}"
                f"{decision_then(e)}: {_quote(e['prompt'])}")
            for n, r in enumerate(e["routes"], 1):
                after = route_after(r, e)
                after = f"{after}; " if after else ""
                add(f"{pad}  {n}. route {r['id']} {_quote(r['label'])}: "
                    f"{r['result']}, {_plural(r['items'], 'item')}, "
                    f"{_span(r['first'], r['last'])}; {after}"
                    f"{route_then(r, e['id'])}")
                line(r["line"], depth + 2)
            for span in e["shared"]:
                reached = _list(span["reachedFrom"]) or "none"
                kind = "between routes (not after the last)" \
                    if span["between"] else span["result"]
                add(f"{pad}  shared span {span['id']}: {kind}, "
                    f"{_plural(span['items'], 'item')}, "
                    f"{_span(span['first'], span['last'])}; "
                    f"{route_then(span, e['id'])}; reached from routes "
                    f"{reached}")
                line(span["line"], depth + 2)
            if e["passesOn"]:
                add(f"{pad}  after {_picks(e['passesOn'])} at "
                    f"{e['follows']}: no route, the decision passes on to "
                    f"{e['continueAt']}")

    main = data["mainLine"]
    add(f"main line: {_plural(main['items'], 'item')}")
    line(main["line"], 1)
    if data["storyEnd"]:
        add(f"  the story ends at {data['storyEnd']}")
    if data["notDrawn"]:
        add("")
        add("decisions on no line (their after item lies where no line "
            "reaches):")
        for d in data["notDrawn"]:
            add(f"  {d['id']} after {d['after']}")
    if data["dropped"]:
        add("")
        add("branches the player drops (kinetic validate says why): "
            + ", ".join(map(str, data["dropped"])))
    if data["offLine"]:
        add("")
        add(f"items on no line: {_plural(len(data['offLine']), 'item')} "
            f"({_list(data['offLine'])})")
    add("")
    if data["unreachable"]:
        add(f"never reached from the opening: "
            f"{_plural(len(data['unreachable']), 'item')} "
            f"({_list(data['unreachable'])})")
    else:
        add("every item is reached from the opening")
    reach = data["reach"]
    if reach["choices"]:
        add("")
        add(f"how far each choice reaches (at most {reach['mostInPlay']} in "
            f"play at once, first at {reach['mostInPlayFrom']}):")
    paired = _paired(reach)
    for choice in reach["choices"]:
        tested = f"tested by {_list(choice['testedBy'])}; parts per route: " \
            f"{_parts(choice)}" if choice["testedBy"] \
            else "no later decision tests it"
        add(f"  {choice['id']}: {_plural(choice['items'], 'item')}, to "
            f"{choice['last']}; {tested}")
        for (own, other), places in paired.get(str(choice["id"]), {}).items():
            add(f"    {own} with {other}: {_list(places)}")
    return "\n".join(out) + "\n"


def _parts(choice: dict[str, Any]) -> str:
    """How many parts of the story each route of a choice has."""
    return ", ".join(f"{route['id']} {len(route['parts'])}"
                     for route in choice["routes"])


def _paired(reach: dict[str, Any]
            ) -> dict[str, dict[tuple[str, str], list[str]]]:
    """What is read only with one route of each of two choices: for each
    choice, by its own route (or any one of several) and the other's."""
    out: dict[str, dict[tuple[str, str], list[str]]] = {}
    for pair in reach["pairings"]:
        text = f"{route_name(pair['decision'], pair['route'])} " \
            f"({_plural(pair['items'], 'item')})"
        for own, other in (pair["picks"], pair["picks"][::-1]):
            picks = ("|".join(map(str, own["routes"])),
                     route_name(other["decision"],
                                "|".join(map(str, other["routes"]))))
            out.setdefault(str(own["decision"]), {}).setdefault(
                picks, []).append(text)
    return out


# ---------------------------------------------------------------------------
# DOT
# ---------------------------------------------------------------------------

def _dot_str(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + escaped.replace("\n", "\\n") + '"'


def _cut(text: str, limit: int = DOT_TEXT) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit - 3] + "..."


def format_dot(model: Model, manifest: dict[str, Any]) -> str:
    items = model.items
    out = ["digraph routes {", "  rankdir=LR;",
           '  node [fontname="Helvetica", fontsize=10];',
           '  edge [fontname="Helvetica", fontsize=9];']
    title = _str(manifest.get("title"))
    reach = reach_json(model, manifest)
    reaches = {c.decision: choice for c, choice
               in zip(model.reach.choices, reach["choices"])}
    paired: dict[str, dict[str, None]] = {}  # the choices each pairs with
    for pair in reach["pairings"]:
        one, two = (str(picks["decision"]) for picks in pair["picks"])
        paired.setdefault(one, {})[two] = None
        paired.setdefault(two, {})[one] = None
    heading = [title] if title else []
    if reaches:
        most = _plural(reach["mostInPlay"], "choice")
        heading.append(f"at most {most} in play at once, first at "
                       f"{reach['mostInPlayFrom']}")
    if heading:
        text = _dot_str("\n".join(heading))
        out.append(f"  label={text};")
    add = out.append
    ends = 0

    def iid(k: int) -> str:
        return _item_id(items[k], k)

    def end_node() -> str:
        nonlocal ends
        ends += 1
        name = f"end{ends}"
        add(f'  {name} [shape=doublecircle, label="end", width=0.3];')
        return name

    def first_node(element: Element) -> str:
        if isinstance(element, ChapterMark):
            return f"c{element.chapter.index}"
        return f"s{element.start}" if isinstance(element, Stretch) \
            else f"d{element.decision.index}"

    # `follow`: what comes after a line's last element, made on demand
    # (an end mark is made only where a line ends in one): a node name
    # and edge attributes, or None where nothing follows.
    Follow = Callable[[], "tuple[str, str] | None"]

    def once(follow: Follow) -> Follow:
        """`follow`, its node made at the first call only: the routes that
        join where a line ends share one target."""
        made: list[tuple[str, str] | None] = []

        def target() -> tuple[str, str] | None:
            if not made:
                made.append(follow())
            return made[0]

        return target

    def edge(src: str, follow: Follow) -> None:
        target = follow()
        if target is not None:
            dst, attrs = target
            add(f"  {src} -> {dst}{attrs};")

    def line(elements: list[Element], follow: Follow) -> None:
        for k, element in enumerate(elements):
            after: Follow
            if k + 1 < len(elements):
                nxt = first_node(elements[k + 1])
                after = (lambda nxt=nxt: (nxt, ""))
            else:
                after = once(follow)
            if isinstance(element, Stretch):
                n = element.end - element.start + 1
                label = (f"{_span(iid(element.start), iid(element.end))}\n"
                         f"{_plural(n, 'item')}")
                add(f"  s{element.start} [shape=box, "
                    f"label={_dot_str(label)}];")
                edge(f"s{element.start}", after)
                continue
            if isinstance(element, ChapterMark):
                name = first_node(element)
                label = f"chapter {element.chapter.id}\n" \
                    f"{_cut(element.chapter.label)}"
                add(f"  {name} [shape=cds, label={_dot_str(label)}];")
                edge(name, after)
                continue
            node = element
            name = f"d{node.decision.index}"
            prompt = _cut(text_tags.plain_text(node.prompt))
            label = f"{node.decision.id}\n{prompt}"
            if node.follows is not None:
                label += f"\nfollows {node.follows}"
            if node.decision.index in reaches:
                choice = reaches[node.decision.index]
                label += f"\nreach {_plural(choice['items'], 'item')}"
                if choice["testedBy"]:
                    label += f"\nparts {_parts(choice)}"
                if str(choice["id"]) in paired:
                    label += "\npaired with " \
                        f"{_list(list(paired[str(choice['id'])]))}"
            add(f"  {name} [shape=diamond, label={_dot_str(label)}];")
            def lead_on(outcome: str, name: str = name,
                        after: Follow = after) -> Follow:
                """Where a route's or a span's end leads, by its outcome."""
                if outcome == CONTINUES:
                    return after
                if outcome == RETURNS:
                    return (lambda: (name, ' [style=dashed, label="back"]'))
                return (lambda: (end_node(), ""))

            for route in node.routes:
                route_follow: Follow
                if route.then is not None:
                    span_name = f"x{route.then[0]}_{route.then[1]}"
                    route_follow = (lambda span_name=span_name: (
                        span_name, ' [label="then"]'))
                elif route.return_to is not None:
                    back = f"d{route.return_to}"
                    style = ' [style=dashed, label="back, filler"]' \
                        if route.filler else ' [style=dashed, label="back"]'
                    route_follow = (lambda back=back, style=style: (
                        back, style))
                else:
                    route_follow = lead_on(route.outcome)
                text = f"{route.index + 1}. " \
                    f"{_cut(text_tags.plain_text(route.label))}"
                if node.follows is not None:
                    text += (f" (after {_picks(route.when)})"
                             if route.when is not None else " (any other)")
                add(f"  {name} -> {first_node(route.line[0])} "
                    f"[label={_dot_str(text)}];")
                line(route.line, route_follow)
            # A shared span is one node, its items; one holding a decision
            # is a node before its line.
            for k, span in enumerate(node.spans):
                span_name = f"x{node.decision.index}_{k}"
                first, last = span.span.start, span.span.end
                span_follow: Follow
                if span.then is not None:
                    onward = f"x{span.then[0]}_{span.then[1]}"
                    span_follow = (lambda onward=onward: (
                        onward, ' [label="then"]'))
                else:
                    span_follow = lead_on(span.outcome)
                kind = "between routes" if span.span.between \
                    else "shared span"
                label = (f"{kind} {span.span.id}\n"
                         f"{_span(iid(first), iid(last))}\n"
                         f"{_plural(last - first + 1, 'item')}")
                add(f'  {span_name} [shape=box, style="rounded,bold", '
                    f"label={_dot_str(label)}];")
                if len(span.line) == 1 and isinstance(span.line[0], Stretch):
                    edge(span_name, span_follow)
                    continue
                add(f"  {span_name} -> {first_node(span.line[0])};")
                line(span.line, span_follow)
            if node.pure:
                target = after()
                if target is not None:
                    add(f"  {name} -> {target[0]} [style=dotted, "
                        'label="after every route"];')
            elif node.passes:
                target = after()
                if target is not None:
                    passing = _dot_str(f"after {_picks(node.passes)}: "
                                       "passes on")
                    add(f"  {name} -> {target[0]} [style=dotted, "
                        f"label={passing}];")

    line(model.line, (lambda: (end_node(), "")) if model.story_end
         else (lambda: None))
    out.append("}")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# The command
# ---------------------------------------------------------------------------

def run(args: argparse.Namespace) -> int:
    folder = Path(args.folder)
    try:
        manifest = read_manifest(folder)
    except ReportError as exc:
        print(f"kinetic routes: {exc}", file=sys.stderr)
        return 2
    if malformed_branches("routes", folder, manifest):
        return 1
    model = build_model(manifest)
    if args.dot:
        sys.stdout.write(format_dot(model, manifest))
        return 0
    data = model_json(model, folder, manifest)
    if args.json:
        sys.stdout.write(json.dumps(data, indent=2, ensure_ascii=False)
                         + "\n")
    else:
        sys.stdout.write(format_outline(data))
    return 0


def register(subcommands: Any) -> None:
    """Add `routes` to the `kinetic` command (kinetic_cli)."""
    argp = subcommands.add_parser(
        "routes", help="the branch structure: decisions, routes, where each "
                       "ends or rejoins",
        description="Print a game folder's branch structure as text an "
                    "agent can read in place of looking at the branch map "
                    "(CREATE.md, \"kinetic routes\").")
    argp.add_argument("folder", help="the game folder (its manifest.json)")
    form = argp.add_mutually_exclusive_group()
    form.add_argument("--dot", action="store_true",
                      help="print Graphviz DOT")
    form.add_argument("--json", action="store_true",
                      help="print the model as one JSON object")
    argp.set_defaults(run=run)
