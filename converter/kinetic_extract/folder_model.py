"""What a Kinetic content folder's manifest refers to and how it reads:
the media paths it names, its audio tracks and voices, and its decisions
resolved as the player plays them, with the items a reading from the
opening shows (docs/content-format.md, "Branches", "Audio", "Voices").

tools/validate_content.py checks folders with these, and `kinetic
report` reads them, so the model lives in the package that installs
`kinetic`. Standard library only, like the rest of the converter's
helpers the validator imports. Every function takes a manifest as
parsed JSON and tolerates a malformed one: the schema reports that.
"""

from __future__ import annotations

import heapq
import math
from bisect import bisect_left, bisect_right, insort
from typing import Any, Iterator, NamedTuple, Union


def audio_tracks(manifest: Any) -> dict[str, Any]:
    """The manifest's `audio.tracks` object; {} when absent or malformed
    (the schema reports a malformed one)."""
    audio = manifest.get("audio") if isinstance(manifest, dict) else None
    tracks = audio.get("tracks") if isinstance(audio, dict) else None
    return tracks if isinstance(tracks, dict) else {}


def voice_entries(manifest: Any) -> Iterator[tuple[str, Any]]:
    """(location, value) for each voice: `voices.<speaker>` in the
    manifest's order, then `narrator`. Malformed containers yield
    nothing; the schema reports them."""
    if not isinstance(manifest, dict):
        return
    voices = manifest.get("voices")
    if isinstance(voices, dict):
        for speaker, voice in voices.items():
            yield f"voices.{speaker}", voice
    if "narrator" in manifest:
        yield "narrator", manifest["narrator"]


def iter_media_paths(manifest: Any) -> Iterator[tuple[str, Any]]:
    """(location, value) for every media path the manifest references:
    the items' files, frames, posters and layers and their transitions'
    masks, the routes' pictures,
    the text boxes' bubble pictures, then the audio track files and the
    voices' reference clips."""
    items = manifest.get("items") if isinstance(manifest, dict) else None
    yield from item_media_paths(items if isinstance(items, list) else [])
    yield from route_pictures(manifest)
    yield from bubble_files(manifest)
    yield from scripted_files(manifest)


def route_pictures(manifest: Any) -> Iterator[tuple[str, Any]]:
    """(location, value) for each route's `picture`, the picture drawn on
    its row of the choice screen (docs/content-format.md, "Branches"), in
    the order of `branches` and their routes. Malformed containers yield
    nothing; the schema reports them."""
    branches = manifest.get("branches") if isinstance(manifest, dict) \
        else None
    for d, branch in enumerate(branches if isinstance(branches, list)
                               else []):
        routes = branch.get("routes") if isinstance(branch, dict) else None
        for r, route in enumerate(routes if isinstance(routes, list)
                                  else []):
            if isinstance(route, dict) and "picture" in route:
                yield f"branches[{d}].routes[{r}].picture", route["picture"]


def bubble_files(manifest: Any) -> Iterator[tuple[str, Any]]:
    """(location, value) for each text box's bubble `file`, the picture
    drawn nine-slice behind its lines (docs/content-format.md, "Text
    boxes"), in the order of `boxes`, `in` before `out`. Malformed
    containers yield nothing; the schema reports them."""
    boxes = manifest.get("boxes") if isinstance(manifest, dict) else None
    for name, box in (boxes.items() if isinstance(boxes, dict) else []):
        bubbles = box.get("bubbles") if isinstance(box, dict) else None
        if not isinstance(bubbles, dict):
            continue
        for side in ("in", "out"):
            bubble = bubbles.get(side)
            if isinstance(bubble, dict) and "file" in bubble:
                yield f"boxes.{name}.bubbles.{side}.file", bubble["file"]


def scripted_files(manifest: Any) -> Iterator[tuple[str, Any]]:
    """(location, value) for every audio file the player reads from the
    script beside it: each track's `file`, then each voice's `file`
    (docs/content-format.md § Audio, § Voices)."""
    for track_id, track in audio_tracks(manifest).items():
        if isinstance(track, dict) and "file" in track:
            yield f"audio.tracks.{track_id}.file", track["file"]
    for loc, voice in voice_entries(manifest):
        if isinstance(voice, dict) and "file" in voice:
            yield f"{loc}.file", voice["file"]


# The item types that take `layers` (docs/content-format.md, "Layered
# pictures"): image items since 1.19.0, animation and video items since
# 1.20.0.
LAYERED_TYPES = frozenset({"image", "animation", "video"})


# How deep layers may nest (docs/content-format.md, "Layered pictures"):
# an item's own layers are depth 1, a layer inside one depth 2, and so on.
MAX_LAYER_DEPTH = 4
# Deeper than this the walks stop (the validator has reported the depth).
_WALK_DEPTH = 32


def walk_layers(layers: Any, base: str, depth: int = 1
                ) -> Iterator[tuple[str, dict[str, Any], int]]:
    """(location, layer, depth) for each layer of ``layers`` (the `layers`
    of ``base``, an item's or a layer's location) and each layer inside
    one (since 1.20.0), in drawing order: a layer, then the layers it
    holds; the item's own layers are depth 1. Entries that are no object
    are passed over (the schema reports them)."""
    if not isinstance(layers, list) or depth > _WALK_DEPTH:
        return
    for j, layer in enumerate(layers):
        if not isinstance(layer, dict):
            continue
        loc = f"{base}.layers[{j}]"
        yield loc, layer, depth
        yield from walk_layers(layer.get("layers"), loc, depth + 1)


def item_layers(item: Any, base: str
                ) -> Iterator[tuple[str, dict[str, Any], int]]:
    """``walk_layers`` of an image, animation or video item's `layers`
    (docs/content-format.md, "Layered pictures") or a text item's (its
    sprites over the reader's picture, "Sprites over the reader's
    picture", since 1.20.0); nothing for any other item."""
    if not isinstance(item, dict) or (item.get("type") not in LAYERED_TYPES
                                      and item.get("type") != "text"):
        return
    yield from walk_layers(item.get("layers"), base)


def item_shakes(manifest: Any) -> Iterator[tuple[str, dict[str, Any]]]:
    """(location, shake) for every item's `shake`, on any item type
    (docs/content-format.md, "Shakes", since 1.20.0); a `shake` that is
    not an object is the schema's problem and is left out."""
    items = manifest.get("items") if isinstance(manifest, dict) else None
    for i, item in enumerate(items if isinstance(items, list) else []):
        shake = item.get("shake") if isinstance(item, dict) else None
        if isinstance(shake, dict):
            yield f"items[{i}].shake", shake


def move_on(item: Any) -> float | str | None:
    """An item's `moveOn` as the player reads it (docs/content-format.md,
    "Timing", since 1.21.0): its seconds (a number at least 0), `"media"`
    on an animation or a video (it moves on when its counted loops or
    passes end), or None for an item that waits for the reader: no
    `moveOn`, a non-empty `text` (the validator refuses the pair, and the
    player waits there), `"media"` on another type or any other value."""
    if not isinstance(item, dict) or "moveOn" not in item:
        return None
    text = item.get("text")
    if isinstance(text, str) and text.strip():
        return None
    value = item["moveOn"]
    if value == "media":
        return value if item.get("type") in ("animation", "video") else None
    if isinstance(value, (int, float)) and not isinstance(value, bool) \
            and math.isfinite(value) and value >= 0:
        return float(value)
    return None


def timed_items(manifest: Any) -> list[int]:
    """The indexes of the items that move on by themselves (`move_on`)."""
    items = manifest.get("items") if isinstance(manifest, dict) else None
    return [i for i, item in enumerate(items if isinstance(items, list)
                                       else [])
            if move_on(item) is not None]


def layer_pictures(layer: Any, loc: str) -> Iterator[tuple[str, Any]]:
    """(location, value) for a layer's own pictures: its `file`, or each
    of its `frames` (an animated layer, since 1.20.0); not the layers it
    holds."""
    if not isinstance(layer, dict):
        return
    if "file" in layer:
        yield f"{loc}.file", layer["file"]
    frames = layer.get("frames")
    if isinstance(frames, list):
        for k, frame in enumerate(frames):
            yield f"{loc}.frames[{k}]", frame
    elif "frames" in layer:
        yield f"{loc}.frames", frames


def still_layers(layers: Any, x: float = 0, y: float = 0, depth: int = 1
                 ) -> list[dict[str, Any]]:
    """``layers`` as one still draws them, flat, in drawing order: each
    layer that has a picture as ``{file, x, y, width, height}`` with its
    box in stage coordinates (a layer inside another moved by that one's
    corner), an animated layer's picture the frame it rests on (its last
    with a `loopCount`, else its first); motion is not applied. Malformed
    entries are passed over."""
    out: list[dict[str, Any]] = []
    if not isinstance(layers, list) or depth > MAX_LAYER_DEPTH:
        return out
    for layer in layers:
        if not isinstance(layer, dict):
            continue
        try:
            lx, ly = x + float(layer["x"]), y + float(layer["y"])
            box = {"x": lx, "y": ly, "width": float(layer["width"]),
                   "height": float(layer["height"])}
        except (KeyError, TypeError, ValueError):
            continue
        frames = layer.get("frames")
        file = layer.get("file")
        if isinstance(frames, list) and frames and file is None:
            file = frames[-1] if "loopCount" in layer else frames[0]
        if isinstance(file, str):
            out.append({"file": file, **box})
        out += still_layers(layer.get("layers"), lx, ly, depth + 1)
    return out


def layer_files(item: Any, base: str) -> Iterator[tuple[str, Any]]:
    """(location, value) for each layer picture of an image, animation or
    video item (docs/content-format.md, "Layered pictures") or a text
    item (its sprites over the reader's picture, "Sprites over the
    reader's picture", since 1.20.0), in drawing order: each layer's
    `file` or `frames`, then those of the layers inside it; nothing for a
    malformed `layers` (the schema reports it)."""
    for loc, layer, _depth in item_layers(item, base):
        yield from layer_pictures(layer, loc)


def transition_masks(item: Any, base: str) -> Iterator[tuple[str, Any]]:
    """(location, value) for each `imageDissolve` step's `mask` in an
    item's `transition`, one step or each of an array's
    (docs/content-format.md, "Transitions", since 1.20.0): the mask is a
    picture in the folder, but not one a language file replaces."""
    transition = item.get("transition") if isinstance(item, dict) else None
    steps = list(enumerate(transition)) if isinstance(transition, list) \
        else [(None, transition)]
    for k, step in steps:
        if isinstance(step, dict) and step.get("kind") == "imageDissolve" \
                and "mask" in step:
            where = f"{base}.transition" + ("" if k is None else f"[{k}]")
            yield f"{where}.mask", step["mask"]


def item_media_paths(items: list[Any]) -> Iterator[tuple[str, Any]]:
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        base = f"items[{i}]"
        yield from _item_own_paths(item, base)
        yield from transition_masks(item, base)


def _item_own_paths(item: dict[str, Any], base: str
                    ) -> Iterator[tuple[str, Any]]:
    """An item's own files, frames, poster, last frame and layers'."""
    item_type = item.get("type")
    if item_type == "animation":
        frames = item.get("frames")
        if isinstance(frames, list):
            for f, frame in enumerate(frames):
                yield f"{base}.frames[{f}]", frame
        elif "frames" in item:
            yield f"{base}.frames", frames
        yield from layer_files(item, base)
        return
    if item_type == "video":
        for field in ("file", "poster", "lastFrame"):
            if field in item:
                yield f"{base}.{field}", item[field]
        yield from layer_files(item, base)
        return
    for field in ("file", "poster"):
        if field in item:
            yield f"{base}.{field}", item[field]
    yield from layer_files(item, base)


def picture_locations(manifest: Any) -> Iterator[tuple[str, Any]]:
    """(location, value) for every picture path the manifest uses, the
    paths a language file's `files` may replace (docs/content-format.md,
    "Per-language pictures"): an image item's `file`, each animation
    frame, a video's `poster` and `lastFrame`, each of the item's layers'
    files after them (a text item's too), then each route's `picture` and
    each text box's
    bubble `file`. A video's own `file` and the audio files are not
    pictures."""
    items = manifest.get("items") if isinstance(manifest, dict) else None
    for i, item in enumerate(items if isinstance(items, list) else []):
        if not isinstance(item, dict):
            continue
        base = f"items[{i}]"
        kind = item.get("type")
        if kind == "image":
            if "file" in item:
                yield f"{base}.file", item["file"]
            yield from layer_files(item, base)
        elif kind == "animation":
            if isinstance(item.get("frames"), list):
                for f, frame in enumerate(item["frames"]):
                    yield f"{base}.frames[{f}]", frame
            yield from layer_files(item, base)
        elif kind == "video":
            for field in ("poster", "lastFrame"):
                if field in item:
                    yield f"{base}.{field}", item[field]
            yield from layer_files(item, base)
        elif kind == "text":
            yield from layer_files(item, base)
    yield from route_pictures(manifest)
    yield from bubble_files(manifest)


def picture_paths(manifest: Any) -> set[str]:
    """The picture paths the manifest uses (`picture_locations`)."""
    return {value for _loc, value in picture_locations(manifest)
            if isinstance(value, str)}


def language_pictures(data: Any) -> dict[str, str]:
    """A language file's `files` table, its string pairs only ({} when
    absent or malformed: the schema reports that)."""
    files = data.get("files") if isinstance(data, dict) else None
    if not isinstance(files, dict):
        return {}
    return {key: value for key, value in files.items()
            if isinstance(key, str) and isinstance(value, str)}


# A decision's span lists, in the order they resolve: `shared`, then
# `sharedHolding` (since 1.16.0), whose spans may hold decisions and which
# a player older than 1.16.0 never reads.
SPAN_KEYS = ("shared", "sharedHolding")


class SharedSpan(NamedTuple):
    """A decision's shared span resolved to item indices
    (docs/content-format.md, "Branches"): `index` is its entry's place in
    the decision's list `key`, `shared` or `sharedHolding`. `between` is
    true for a between-only span the player honours (since 1.18.0;
    `_shared_spans`): played after a route of its own decision only while
    another route of it is unplayed this pass."""

    start: int
    end: int
    result: str
    id: str
    index: int
    key: str = "shared"
    between: bool = False

    @property
    def where(self) -> str:
        """Its entry's place in its decision, as `shared[0]`."""
        return f"{self.key}[{self.index}]"


def span_entries(branch: Any) -> list[tuple[str, int, Any]]:
    """A `branches` entry's span entries as written, in the order they
    resolve: (list name, place in it, entry) for each of `shared`'s, then
    `sharedHolding`'s."""
    if not isinstance(branch, dict):
        return []
    out: list[tuple[str, int, Any]] = []
    for key in SPAN_KEYS:
        entries = branch.get(key)
        if isinstance(entries, list):
            out += [(key, k, entry) for k, entry in enumerate(entries)]
    return out


class Decision:
    """A decision resolved to item indices, as machine.ts `ResolvedDecision`."""

    __slots__ = ("index", "id", "after", "routes", "continuing",
                 "continue_at", "parent", "holder_span", "route_parent",
                 "region_end", "branch", "follows", "takes", "shared",
                 "thens", "span_thens", "menu_end", "returns", "fillers")

    def __init__(self, index: int, branch_id: Any, after: int,
                 routes: list[tuple[int, int, str]], continuing: int,
                 continue_at: int, branch: int = -1) -> None:
        self.index = index
        self.branch = branch  # its entry's index in `branches`
        self.id = branch_id
        self.after = after
        self.routes = routes  # (start, end, result) per route
        self.continuing = continuing
        self.continue_at = continue_at
        # The decision enclosing it: the one whose narrowest route span or
        # shared span holds its `after` item (`_resolve_nesting`), -1 at
        # the top level; `holder_span` the place in that decision's
        # resolved `shared` of the span holding it, -1 when a route does.
        # `route_parent` counts route spans only, as `follows` does.
        self.parent = -1
        self.holder_span = -1
        self.route_parent = -1
        self.region_end = max(end for _start, end, _result in routes)
        # The decision this one follows (`follows`), -1 for none, and for
        # each route of that decision what this one takes there (`Take`):
        # the route taking it, -1 where none does and the decision passes
        # on, or a nested decision whose picks decide (`_resolve_follows`).
        self.follows = -1
        self.takes: list[Take] = []
        # Its `shared` spans that resolve (`_resolve_shared`), and for each
        # route the span its `then` names, as (decision index, place in
        # that decision's `shared`), None without one that resolves.
        self.shared: list[SharedSpan] = []
        self.thens: list[tuple[int, int] | None] = [None] * len(routes)
        # For each of its resolved `shared` spans, the span its own `then`
        # names (since 1.16.0), as `thens` holds a route's.
        self.span_thens: list[tuple[int, int] | None] = []
        # The menu region's end counting its shared spans too, as machine.ts
        # `regionEnd`: a pure choice's close continues past both.
        self.menu_end = self.region_end
        # For each route, the index of the enclosing decision its
        # `returnTo` names (since 1.18.0), -1 without one that resolves
        # (`_resolve_returns`).
        self.returns: list[int] = [-1] * len(routes)
        # For each route, whether it goes back (`returns`) and carries
        # `filler: true` (since 1.19.0): Play all routes never picks it.
        self.fillers: list[bool] = [False] * len(routes)


def resolve_decisions(items: list[Any], branches: list[Any],
                      loops: list[Any] | None = None) -> list[Decision]:
    """The decisions the player plays, as machine.ts `resolveDecisions`:
    one with an unresolvable reference, an inverted span, fewer than two
    routes, half a continuingRoute/continueAt pair or a `"continue"`
    route without a join is dropped, so its items play as plain ones.
    Each kept decision carries its `shared` spans and its routes' `then`
    (`_resolve_shared`)."""
    by_id: dict[str, int] = {}
    for i, item in enumerate(items):
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            by_id.setdefault(item["id"], i)

    def ref(value: Any) -> int:
        return by_id.get(value, -1) if isinstance(value, str) else -1

    resolved: list[Decision] = []
    for bi, branch in enumerate(branches):
        if not isinstance(branch, dict):
            continue
        routes = branch.get("routes")
        after = ref(branch.get("after"))
        if after < 0 or not isinstance(routes, list) or len(routes) < 2 \
                or not all(isinstance(route, dict) for route in routes):
            continue
        named = branch.get("continuingRoute")
        continuing = next((ri for ri, route in enumerate(routes)
                           if isinstance(named, str)
                           and route.get("id") == named), -1)
        continue_at = ref(branch.get("continueAt")) \
            if "continueAt" in branch else -1
        if (continuing >= 0) != (continue_at >= 0):
            continue
        spans: list[tuple[int, int, str]] = []
        for route in routes:
            start, end = ref(route.get("start")), ref(route.get("end"))
            result = route.get("result", "ending")
            if start < 0 or end < 0 or start > end \
                    or (result == "continue" and continue_at < 0):
                break
            spans.append((start, end, result))
        if len(spans) != len(routes):
            continue
        resolved.append(Decision(len(resolved), branch.get("id"), after,
                                  spans, continuing, continue_at, bi))
        resolved[-1].shared = _shared_spans(branch, ref, continue_at)
        resolved[-1].span_thens = [None] * len(resolved[-1].shared)
        resolved[-1].menu_end = max([resolved[-1].region_end]
                                    + [span.end for span in
                                       resolved[-1].shared])
    resolved = _keep_inside_spans(resolved)
    _resolve_follows(resolved, branches)
    _resolve_thens(resolved, branches, loops)
    _resolve_returns(resolved, branches)
    return resolved


def _resolve_returns(decisions: list[Decision], branches: list[Any]
                     ) -> None:
    """Set each decision's `returns`, as machine.ts `resolveReturns`: a
    route's `returnTo` names a decision enclosing the route's decision (up
    the `parent` chain, through routes and spans), on a route that is not
    the continuing one, has no `then` that resolves and whose `result` is
    `"return"`, and its decision keeps a route without one. Any other
    reads as absent, as a player older than 1.18.0 reads every one. A
    resolved one keeps its `filler: true` (`fillers`, since 1.19.0)."""
    for decision in decisions:
        routes = branches[decision.branch]["routes"]
        found = [-1] * len(routes)
        for ri, route in enumerate(routes):
            name = route.get("returnTo")
            if not isinstance(name, str) or ri == decision.continuing \
                    or decision.thens[ri] is not None \
                    or decision.routes[ri][2] != "return":
                continue
            at, depth = decision.parent, 0
            while at >= 0 and depth < len(decisions):
                if decisions[at].id == name:
                    found[ri] = at
                    break
                at, depth = decisions[at].parent, depth + 1
        if any(at < 0 for at in found):
            decision.returns = found
            decision.fillers = [at >= 0 and routes[ri].get("filler") is True
                                for ri, at in enumerate(found)]


def goes_back(decision: Decision, route_idx: int) -> bool:
    """Whether route ``route_idx`` of ``decision`` goes back to an
    enclosing decision (`returnTo`, since 1.18.0)."""
    return decision.returns[route_idx] >= 0


def is_filler(decision: Decision, route_idx: int) -> bool:
    """Whether route ``route_idx`` of ``decision`` is a filler route going
    back (`returnTo` with `filler: true`, since 1.19.0): Play all routes
    never picks it. One going back without the mark is content, which Play
    all routes takes once a pass."""
    return decision.fillers[route_idx]


def filler_items(decisions: list[Decision]) -> set[int]:
    """The item indices inside a filler route going back to an enclosing
    decision (`returnTo` with `filler`, since 1.19.0): Play all routes
    never picks one, so they are never shown by `shown_by_play_all` and
    are not unreached content (the validator's reachability warning,
    `kinetic check`'s items never shown, `u` and the end card leave them
    out). A route going back with content counts as any route does."""
    return {k for decision in decisions
            for ri, (start, end, _r) in enumerate(decision.routes)
            if decision.fillers[ri]
            for k in range(start, end + 1)}


def ways_in(items: list[Any], decisions: list[Decision]
            ) -> dict[int, set[int]]:
    """For each item a reading may enter other than from the item before
    it, the items it may be entered from by reading on (docs/plan.md
    Phase 65 item 3c), generous rather than exact: a route's first item
    from its decision's `after` item; it, a shared span's first item, a
    `continueAt` item and the item past a pure choice's region from
    every route and shared span end inside that decision's region, any
    decision's (a reopened choice, a route of a nested decision ending
    its enclosing route or going back to it, a `then`), the last two
    from the `after` item too (a decision passing on). The item before
    is a way in for every item but the first, and is not listed. An
    item listed here may be entered from fewer of them; none is left
    out."""
    ends = sorted({end for decision in decisions
                   for _start, end in region_parts(decision)})
    out: dict[int, set[int]] = {}

    def add(index: int, sources: list[int]) -> None:
        if 0 <= index < len(items):
            out.setdefault(index, set()).update(
                s for s in sources if s != index - 1)

    for decision in decisions:
        inside = ends[bisect_right(ends, decision.after):
                      bisect_right(ends, decision.menu_end)]
        for start, _end, _result in decision.routes:
            add(start, [decision.after, *inside])
        for span in decision.shared:
            add(span.start, inside)
        # Its `after` item too: a decision that follows another passes
        # on to its join where no route takes the pick, and one whose
        # routes have all played resolves past itself.
        add(decision.continue_at if decision.continue_at >= 0
            else decision.menu_end + 1, [decision.after, *inside])
    return out


def _keep_inside_spans(decisions: list[Decision]) -> list[Decision]:
    """Nest the decisions (`_resolve_nesting`), dropping each one a shared
    span holds that does not lie inside it (a route or span of it outside
    the span), as machine.ts `keepInsideSpans`: the player cannot tell
    where such a decision's routes belong, so it plays them as plain
    items. Dropping one can change another's holder, so the nesting is
    worked out again until every decision held by a span lies inside it."""
    while True:
        _resolve_nesting(decisions)
        kept = [d for d in decisions if _inside_holder(d, decisions)]
        if len(kept) == len(decisions):
            return decisions
        decisions = kept
        for at, decision in enumerate(decisions):
            decision.index = at


def _inside_holder(decision: Decision, decisions: list[Decision]) -> bool:
    """Whether a decision a shared span holds lies inside that span: each
    of its routes and spans (`region_parts`). Any other decision passes."""
    if decision.holder_span < 0:
        return True
    span = decisions[decision.parent].shared[decision.holder_span]
    return all(span.start <= start and end <= span.end
               for start, end in region_parts(decision))


def region_parts(decision: Decision) -> list[tuple[int, int]]:
    """A decision's route spans and shared spans, as (start, end)."""
    return [(start, end) for start, end, _result in decision.routes] + \
        [(span.start, span.end) for span in decision.shared]


def holder_end(decisions: list[Decision], decision: Decision) -> int:
    """The last item of the route or shared span holding a nested
    decision's `after` item; -1 for a top-level one."""
    if decision.parent < 0:
        return -1
    parent = decisions[decision.parent]
    if decision.holder_span >= 0:
        return parent.shared[decision.holder_span].end
    return next((end for start, end, _r in parent.routes
                 if start <= decision.after <= end), -1)


def encloses(decisions: list[Decision], outer: Decision,
             inner: Decision) -> bool:
    """Whether ``outer`` is ``inner`` or encloses it, through routes and
    shared spans (the `parent` chain)."""
    at, depth = inner.index, 0
    while at >= 0 and depth <= len(decisions):
        if at == outer.index:
            return True
        at, depth = decisions[at].parent, depth + 1
    return False


def _shared_spans(branch: dict[str, Any], ref: Any, continue_at: int
                  ) -> list[SharedSpan]:
    """A decision's `shared` and `sharedHolding` spans that resolve, in
    that order: both ends name items in order, with an id, and a
    `"continue"` one has a join. Any other is left out, so a route naming
    it reads as one without `then`. `between: true` counts, as machine.ts
    `resolveShared` reads it, only on a `shared` span with no `then` of a
    pure choice (no join); elsewhere the span plays as any other."""
    spans: list[SharedSpan] = []
    for key, si, span in span_entries(branch):
        if not isinstance(span, dict) or not isinstance(span.get("id"), str):
            continue
        start, end = ref(span.get("start")), ref(span.get("end"))
        result = span.get("result", "ending")
        if start < 0 or end < 0 or start > end \
                or result not in ("ending", "return", "continue") \
                or (result == "continue" and continue_at < 0):
            continue
        between = span.get("between") is True and key == "shared" \
            and continue_at < 0 and "then" not in span
        spans.append(SharedSpan(start, end, result, span["id"], si, key,
                                between))
    return spans


def _resolve_thens(decisions: list[Decision], branches: list[Any],
                   loops: list[Any] | None = None) -> None:
    """Set each decision's `thens` and `span_thens`, as machine.ts
    `resolveThens`: a route's or a shared span's `then` names a span of
    its own decision or, failing that, of the nearest enclosing decision
    that has one of that id (up the `parent` chain, through routes and
    spans). The continuing route's names a span of its own decision whose
    span `then`s, each a span of its own decision, lead to a `"continue"`
    one. A span names neither itself nor (`_loops`) one that leads back
    into a span holding the route or span naming it, which would read
    forever. Any other `then` reads as absent, as a player older than
    1.15.0 reads every route's and one older than 1.16.0 every span's."""
    def find(decision: Decision, name: Any) -> tuple[int, int] | None:
        if not isinstance(name, str):
            return None
        holder, depth = decision, 0
        while True:
            at = next((k for k, span in enumerate(holder.shared)
                       if span.id == name), -1)
            if at >= 0:
                return holder.index, at
            if holder.parent < 0 or depth >= len(decisions):
                return None
            holder, depth = decisions[holder.parent], depth + 1

    # Spans' `then`s first, so the continuing route's chain is known when
    # its own `then` is checked.
    sites: list[tuple[Decision, str, int, tuple[int, int]]] = []
    for decision in decisions:
        branch = branches[decision.branch]
        for k, span in enumerate(decision.shared):
            found = find(decision, branch[span.key][span.index].get("then"))
            if found is not None and found != (decision.index, k):
                sites.append((decision, "span", k, found))
    for decision in decisions:
        for ri, route in enumerate(branches[decision.branch]["routes"]):
            found = find(decision, route.get("then"))
            if found is not None and (ri != decision.continuing or
                                      _continues(decisions, decision,
                                                 found)):
                sites.append((decision, "route", ri, found))
    edges: dict[tuple[int, int], set[tuple[int, int]]] = {}
    for decision, kind, at, target in sites:
        start, end = (decision.routes[at][:2] if kind == "route"
                      else (decision.shared[at].start,
                            decision.shared[at].end))
        holders = [(d.index, k) for d in decisions
                   for k, span in enumerate(d.shared)
                   if span.start <= start and end <= span.end
                   and (kind == "route" or (d.index, k) != (decision.index,
                                                            at))]
        own = [(decision.index, at)] if kind == "span" else []
        back = _reaches(edges, target, set(holders + own))
        if back is not None:
            if loops is not None:  # it would read a span holding it again
                place = (decision.shared[at].index if kind == "span"
                         else at)
                held = decisions[back[0]]
                loops.append((decision.branch,
                              decision.shared[at].key if kind == "span"
                              else "routes",
                              place, decisions[target[0]].shared[
                                  target[1]].id,
                              held.shared[back[1]].id, held.id))
            continue
        for holder in holders + own:
            edges.setdefault(holder, set()).add(target)
        if kind == "span":
            decision.span_thens[at] = target
        else:
            decision.thens[at] = target


def _reaches(edges: dict[tuple[int, int], set[tuple[int, int]]],
             start: tuple[int, int], goals: set[tuple[int, int]]
             ) -> tuple[int, int] | None:
    """The first of ``goals`` that span ``start`` is, or leads on to
    through ``edges`` (a `then` inside or of a span); None for none."""
    todo, met = [start], {start}
    while todo:
        here = todo.pop()
        if here in goals:
            return here
        for nxt in sorted(edges.get(here, ())):
            if nxt not in met:
                met.add(nxt)
                todo.append(nxt)
    return None


def _continues(decisions: list[Decision], decision: Decision,
               then: tuple[int, int]) -> bool:
    """Whether the span chain from ``then`` (span `then`s) stays in
    ``decision``'s own spans and ends in a `"continue"` one."""
    at: tuple[int, int] | None = then
    for _depth in range(len(decision.shared) + 1):
        if at is None or at[0] != decision.index:
            return False
        nxt = decision.span_thens[at[1]]
        if nxt is None:
            return decision.shared[at[1]].result == "continue"
        at = nxt
    return False


def span_chain(decisions: list[Decision], then: tuple[int, int]
               ) -> list[tuple[int, int]]:
    """The spans read one after another from span ``then``: it, then the
    span its `then` names, and so on (no loops: `_resolve_thens`)."""
    chain = [then]
    while len(chain) <= sum(len(d.shared) for d in decisions):
        nxt = decisions[chain[-1][0]].span_thens[chain[-1][1]]
        if nxt is None:
            break
        chain.append(nxt)
    return chain


def between_span(decisions: list[Decision], decision: Decision,
                 route_idx: int) -> bool:
    """Whether route ``route_idx`` of ``decision`` goes on into a
    between-only span of its own decision (`SharedSpan.between`; since
    1.18.0): the player plays that span only while another route of the
    decision is unplayed this pass, and otherwise skips it, the route's
    own end acting (machine.ts `skipsBetween`). A route of another
    decision naming such a span reads it as any span."""
    then = decision.thens[route_idx]
    return then is not None and then[0] == decision.index \
        and decisions[then[0]].shared[then[1]].between


def _resolve_follows(decisions: list[Decision], branches: list[Any]
                     ) -> None:
    """Set each decision's `follows` and `takes`, as machine.ts
    `resolveFollows`: where its `follows` names another resolved decision
    whose `after` comes first and which does not enclose it, every `when`
    entry names a route of it or a path through decisions nested in its
    routes with no outcome named twice (`_takes_for`), at most one route
    has no `when`, and an outcome no route takes has a `continueAt` to
    pass on to. Anything else leaves an ordinary decision."""
    by_id: dict[str, Decision] = {}
    for decision in decisions:
        if isinstance(decision.id, str):
            by_id.setdefault(decision.id, decision)
    for decision in decisions:
        branch = branches[decision.branch]
        named = branch.get("follows")
        followed = by_id.get(named) if isinstance(named, str) else None
        if followed is None or followed.after >= decision.after:
            continue
        parent, depth = decision.route_parent, 0
        while parent >= 0 and parent != followed.index \
                and depth < len(decisions):
            parent, depth = decisions[parent].route_parent, depth + 1
        if parent == followed.index:
            continue  # it encloses this decision by its route spans
        takes = _takes_for(followed, branch["routes"], branches, by_id)
        if takes is None:
            continue
        if takes_pass(takes) and decision.continue_at < 0:
            continue
        decision.follows = followed.index
        decision.takes = takes


# What a following decision takes at one outcome of the decision it follows
# (machine.ts `Take`): a route index (-1 none: it passes on), or a nested
# decision's index and what it takes at each of its routes.
Take = Union[int, tuple[int, list["Take"]]]


def takes_pass(takes: list[Take]) -> bool:
    """Whether some outcome, at any depth, takes no route."""
    return any(take < 0 if isinstance(take, int) else takes_pass(take[1])
               for take in takes)


def _route_ids(decision: Decision, branches: list[Any]) -> list[Any]:
    return [route.get("id") for route in branches[decision.branch]["routes"]]


def _takes_for(followed: Decision, routes: list[Any], branches: list[Any],
               by_id: dict[str, Decision]) -> list[Take] | None:
    """As machine.ts `takesFor`: for each route of ``followed`` what the
    routes take there, a `when` entry being a route id or a path (route,
    nested decision, route, ...) each decision's `after` in the route
    before it; an outcome named twice, a route named whole and below, or
    one route refined by two decisions is unsound (None). The `when`-less
    route takes what none names; a nested decision whose routes all go to
    one route is that route."""
    root: list[Any] = [None] * len(followed.routes)
    rest = -1
    for ri, route in enumerate(routes):
        if "when" not in route:
            if rest >= 0:
                return None  # two routes without `when`
            rest = ri
            continue
        when = route.get("when")
        if not isinstance(when, list) or not when:
            return None
        for entry in when:
            if isinstance(entry, str):
                path = [entry]
            elif isinstance(entry, list) and len(entry) >= 3 \
                    and len(entry) % 2 == 1 \
                    and all(isinstance(part, str) for part in entry):
                path = entry
            else:
                return None
            holder, draft = followed, root
            for step in range(0, len(path), 2):
                ids = _route_ids(holder, branches)
                at = next((k for k, route_id in enumerate(ids)
                           if route_id == path[step]), -1)
                if at < 0:
                    return None
                slot = draft[at]
                if step + 1 == len(path):
                    if slot is not None:
                        return None  # named twice, or below too
                    draft[at] = ri
                    break
                inner = by_id.get(path[step + 1])
                start, end, _result = holder.routes[at]
                if inner is None or not start <= inner.after <= end:
                    return None  # no such decision, or not in that route
                if slot is None:
                    slot = draft[at] = [inner.index,
                                        [None] * len(inner.routes)]
                elif not isinstance(slot, list) or slot[0] != inner.index:
                    return None  # named whole, or refined by another one
                holder, draft = inner, slot[1]

    def fill(draft: list[Any]) -> list[Take]:
        out: list[Take] = []
        for slot in draft:
            if slot is None:
                out.append(rest)
            elif isinstance(slot, int):
                out.append(slot)
            else:
                takes = fill(slot[1])
                first = takes[0]
                out.append(first if isinstance(first, int)
                           and all(take == first for take in takes)
                           else (slot[0], takes))
        return out

    return fill(root)


def untaken_outcomes(decision: Decision, decisions: list[Decision],
                     branches: list[Any]) -> list[Any]:
    """A following decision's outcomes of the decision it follows that no
    route takes (it passes on there), as `when` writes them: a route id,
    or a path list through the nested decisions."""
    if decision.follows < 0:
        return []

    def walk(holder: Decision, takes: list[Take],
             prefix: list[str]) -> list[list[str]]:
        ids = _route_ids(holder, branches)
        out: list[list[str]] = []
        for route_id, take in zip(ids, takes):
            here = prefix + [route_id]
            if isinstance(take, int):
                if take < 0:
                    out.append(here)
            else:
                inner = decisions[take[0]]
                out += walk(inner, take[1], here + [inner.id])
        return out

    return [path[0] if len(path) == 1 else path
            for path in walk(decisions[decision.follows], decision.takes,
                             [])]


def span_problems(decisions: list[Decision]) -> list[str]:
    """The ways the decisions the player plays break the span rules of
    docs/content-format.md "Branches", worded as tools/validate_content.py
    words them: a route that does not start after its decision's `after`
    item, two routes of one decision that overlap, a `continueAt` not
    after every route end, and the same of a decision's `shared` spans
    (one not after `after`, one overlapping a route or another span, one
    not ending before `continueAt`). A manifest with any has no well-defined
    reading (a join can lead backwards), so `kinetic report`, `routes`
    and `export` and the validator's reach warnings skip it. Entries the
    player drops (an unresolvable reference and the like) are not among
    them: they play as plain items."""
    problems: list[str] = []
    for decision in decisions:
        base = f"manifest.json: branches[{decision.branch}]"
        after = decision.after
        for ri, (start, end, _result) in enumerate(decision.routes):
            if start > after:
                continue
            where = (f"route span items[{start}]..items[{end}] contains the "
                     f"decision's after item items[{after}]"
                     if after <= end else
                     f"route must start after the decision's after item "
                     f"items[{after}] (found items[{start}])")
            problems.append(f"{base}.routes[{ri}].start: {where}")
        for ri, (a_s, a_e, _result) in enumerate(decision.routes):
            for rj in range(ri):
                b_s, b_e, _result = decision.routes[rj]
                if max(a_s, b_s) <= min(a_e, b_e):
                    problems.append(
                        f"{base}.routes[{ri}]: route span items[{a_s}].."
                        f"items[{a_e}] overlaps the span items[{b_s}].."
                        f"items[{b_e}] of branches[{decision.branch}]"
                        f".routes[{rj}]")
        if 0 <= decision.continue_at <= decision.region_end:
            problems.append(
                f"{base}.continueAt: must resolve to an item after every "
                f"route end items[{decision.region_end}] (found "
                f"items[{decision.continue_at}])")
        problems += _shared_span_problems(decision, base)
    return problems


def _shared_span_problems(decision: Decision, base: str) -> list[str]:
    """`span_problems` for a decision's resolved `shared` spans."""
    problems: list[str] = []
    after = decision.after
    for k, span in enumerate(decision.shared):
        sbase = f"{base}.{span.where}"
        if span.start <= after:
            where = (f"shared span items[{span.start}]..items[{span.end}] "
                     f"contains the decision's after item items[{after}]"
                     if after <= span.end else
                     f"shared span must start after the decision's after "
                     f"item items[{after}] (found items[{span.start}])")
            problems.append(f"{sbase}.start: {where}")
        others = [(start, end, f"routes[{ri}]") for ri, (start, end, _r)
                  in enumerate(decision.routes)]
        others += [(other.start, other.end, other.where)
                   for other in decision.shared[:k]]
        for start, end, where in others:
            if max(span.start, start) <= min(span.end, end):
                problems.append(
                    f"{sbase}: shared span items[{span.start}].."
                    f"items[{span.end}] overlaps the span items[{start}].."
                    f"items[{end}] of branches[{decision.branch}].{where}")
        if 0 <= decision.continue_at <= span.end:
            problems.append(
                f"{sbase}.end: shared span must end before the decision's "
                f"continueAt items[{decision.continue_at}] (found "
                f"items[{span.end}])")
    return problems


def enclosing_holders(items: list[Any], branches: list[Any]
                      ) -> dict[int, tuple[int, tuple[str, int] | None]]:
    """For the validator: each `branches` entry's index -> (the index of
    the entry enclosing it, the span holding it as its list's name and its
    place there, or None when a route does): the narrowest route span or
    shared span holding its `after` item (`_resolve_nesting`), over every
    entry whose `after` and at least one route or span resolve, kept or
    not by `resolve_decisions`."""
    loose = _loose_decisions(items, branches)
    _resolve_nesting(loose, spans=True)
    out: dict[int, tuple[int, tuple[str, int] | None]] = {}
    for d in loose:
        if d.parent < 0:
            continue
        span = loose[d.parent].shared[d.holder_span] \
            if d.holder_span >= 0 else None
        out[d.branch] = (loose[d.parent].branch,
                         None if span is None else (span.key, span.index))
    return out


def _loose_decisions(items: list[Any], branches: list[Any]
                     ) -> list[Decision]:
    """Every `branches` entry whose `after` and one route resolve, as a
    Decision with its resolving routes and shared spans."""
    by_id: dict[str, int] = {}
    for i, item in enumerate(items):
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            by_id.setdefault(item["id"], i)

    def ref(value: Any) -> int:
        return by_id.get(value, -1) if isinstance(value, str) else -1

    loose: list[Decision] = []
    for bi, branch in enumerate(branches):
        if not isinstance(branch, dict):
            continue
        after = ref(branch.get("after"))
        routes = branch.get("routes")
        spans = [(start, end, "ending")
                 for route in (routes if isinstance(routes, list) else [])
                 if isinstance(route, dict)
                 for start, end in [(ref(route.get("start")),
                                     ref(route.get("end")))]
                 if 0 <= start <= end]
        if after >= 0 and spans:
            loose.append(Decision(len(loose), branch.get("id"), after,
                                  spans, -1, -1, bi))
            loose[-1].shared = _shared_spans(branch, ref, 0)
    return loose


def then_loops(items: list[Any], branches: list[Any]
               ) -> list[tuple[int, str, int, Any, Any, Any]]:
    """For the validator: each `then` the player drops because it would
    read a span holding it again (`_resolve_thens`), as (entry index in
    `branches`, "routes", "shared" or "sharedHolding", the index in that
    list, the span id
    it names, the id of the held span it leads back to and that span's
    decision's id)."""
    found: list[tuple[int, str, int, Any, Any, Any]] = []
    resolve_decisions(items, branches, found)
    return found


def enclosing_parents(items: list[Any], branches: list[Any]
                      ) -> dict[int, int]:
    """For the validator: each `branches` entry's index -> the index of the
    entry enclosing it (the narrowest route span holding its `after`
    item, as `_resolve_nesting`), over every entry whose `after` and at
    least one route resolve, kept or not by `resolve_decisions`, so a
    rule on nesting is checked however the rest of an entry breaks."""
    by_id: dict[str, int] = {}
    for i, item in enumerate(items):
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            by_id.setdefault(item["id"], i)

    def ref(value: Any) -> int:
        return by_id.get(value, -1) if isinstance(value, str) else -1

    loose: list[Decision] = []
    for bi, branch in enumerate(branches):
        if not isinstance(branch, dict):
            continue
        after = ref(branch.get("after"))
        routes = branch.get("routes")
        spans = [(start, end, "ending")
                 for route in (routes if isinstance(routes, list) else [])
                 if isinstance(route, dict)
                 for start, end in [(ref(route.get("start")),
                                     ref(route.get("end")))]
                 if 0 <= start <= end]
        if after >= 0 and spans:
            loose.append(Decision(len(loose), branch.get("id"), after,
                                  spans, -1, -1, bi))
    _resolve_nesting(loose, spans=False)
    return {d.branch: loose[d.parent].branch for d in loose
            if d.parent >= 0}


def _resolve_nesting(decisions: list[Decision], spans: bool = True
                     ) -> None:
    """Set each decision's `route_parent`: the other decision with the
    narrowest route span holding its `after` item, the earliest decision
    on a tie; and with ``spans`` its `parent` and `holder_span`: the same
    counting shared spans too (a span holding a decision encloses it, as
    a route does; docs/content-format.md, "Branches"). Without ``spans``
    `parent` is `route_parent`."""
    for decision, (parent, _k) in zip(decisions,
                                      _narrowest(decisions, False)):
        decision.route_parent = parent
    holders = _narrowest(decisions, True) if spans \
        else [(d.route_parent, -1) for d in decisions]
    for decision, (parent, k) in zip(decisions, holders):
        decision.parent, decision.holder_span = parent, k


def _narrowest(decisions: list[Decision], spans: bool
               ) -> list[tuple[int, int]]:
    """Per decision, (decision, span place or -1) of the narrowest route
    span, or with ``spans`` route or shared span, of another decision
    holding its `after` item, the earliest decision on a tie; (-1, -1) for
    none.

    One sweep in item order, near-linear in spans and decisions for any
    shape (overlapping spans of a malformed manifest included): spans
    join a heap keyed (width, decision) when the sweep reaches their start
    and leave it once past their end, so the heap's top at each `after`
    item is the holder, unless it is the child's own, set aside for that
    one query."""
    parts = [(start, end, decision.index, -1)
             for decision in decisions
             for start, end, _result in decision.routes]
    if spans:
        parts += [(span.start, span.end, decision.index, k)
                  for decision in decisions
                  for k, span in enumerate(decision.shared)]
    parts.sort()
    found = [(-1, -1)] * len(decisions)
    # (width, decision, span place, end)
    open_parts: list[tuple[int, int, int, int]] = []
    next_part = 0
    for child in sorted(decisions, key=lambda d: d.after):
        at = child.after
        while next_part < len(parts) and parts[next_part][0] <= at:
            start, end, owner, k = parts[next_part]
            heapq.heappush(open_parts, (end - start, owner, k, end))
            next_part += 1
        own: list[tuple[int, int, int, int]] = []
        while open_parts:
            top = open_parts[0]
            if top[3] < at:
                heapq.heappop(open_parts)  # past its end for good
            elif top[1] == child.index:
                own.append(heapq.heappop(open_parts))
            else:
                found[child.index] = (top[1], top[2])
                break
        for part in own:
            heapq.heappush(open_parts, part)
    return found


def shown_by_play_all(items: list[Any], decisions: list[Decision]
                       ) -> set[int]:
    """The item indices a reading from the opening shows under Play all
    routes, given the manifest's non-empty `items` and its decisions.

    A port of the player's forward flow (player/src/machine/machine.ts:
    `moveForward`, `fireDecision`, `nextAutoRoute`, `handleRouteEnd`,
    `endJoins`, `enterSpan`, `endSpan`, `spanReturn`, `spanJoins`, `join`,
    `autoResolve`, `closeIfPureAndComplete`, `relevantDecision`,
    `atRouteEnd`, `nothingFollows`), with each choice taken at once as
    play-all takes it: a route going back to an enclosing decision with
    content (`returnTo` without `filler`) first, then the shortest route
    not played this pass, the continuing route last, never a filler route
    going back, whose items it therefore never shows (`filler_items`). A
    route going back with content goes back (`return_to_choice`), leaving
    the route holding its decision unplayed this pass, and its own record
    lasts for the pass of the decision it goes back to (`pass_anchor`),
    so the walk comes back through that route to the decision's other
    routes. A route with `then` goes on into its shared
    span (a between-only one only while a route of its decision is
    unplayed this pass), and the span's end acts at the span's decision,
    except that one
    entered from a nested route first offers again the innermost decision
    between them with a route unplayed this pass, or closes a pure one
    played through inside its route (`span_return`), walking out from a
    decision inside a span through the route that led into that span; a
    span play-all skips through shows its items all the same. Play-all
    shows every item any reading by choices shows (a reader picks among
    the same routes and joins at the same `continueAt`, and an ending
    route's end, where a manual reading stops, re-offers the choice
    here), so an item it never shows no reading reaches; bookmarks and
    `u` jump rather than read. player/src/machine/reach.test.ts holds
    this port to the machine. A story with a `follows` is read there by
    whole routes (since 1.24.0), in another order, to the same items.

    The walk ends: entering a route marks it played this pass, and that
    record shrinks only where a route is entered again (`forget_inside`)
    or a route going back with content leaves the route holding it, which
    each route going back does once a pass of the decision it goes back
    to, so the entries are bounded; and between two entries every move of
    a manifest without span problems (`span_problems`) goes forward (a
    step, a join to a `continueAt` past its routes, a close past a menu
    region). A malformed one can join backwards, so the walk also stops
    where a position and its open routes repeat with no route entered
    since: from there the moves would repeat, showing nothing new; and
    a cap on route entries stops it whatever the manifest.
    """
    count = len(items)
    by_after: dict[int, list[Decision]] = {}
    for decision in decisions:
        by_after.setdefault(decision.after, []).append(decision)
    route_ends = {end for decision in decisions
                  for _start, end, _result in decision.routes}
    route_ends |= {span.end for decision in decisions
                   for span in decision.shared}

    stack: list[tuple[Decision, int]] = []  # open (decision, route) frames
    # The frame whose route last led into each span (decision, place).
    entered: dict[tuple[int, int], tuple[Decision, int]] = {}
    played: dict[int, set[int]] = {}  # routes entered this pass
    # The same records by the item they belong to (`pass_anchor`), and
    # those items in order, so a route entered again forgets the records
    # inside it without scanning every one (`forget_inside`).
    by_anchor: dict[int, set[tuple[int, int]]] = {}
    anchors: list[int] = []
    shown = {0}
    cursor = 0
    # Route entries so far, and a cap no well-formed walk comes near:
    # each route going back with content brings its holders' routes back
    # at most once a pass of the decision it goes back to.
    entries = 0
    backs = sum(1 for decision in decisions for ri in range(
        len(decision.routes)) if decision.returns[ri] >= 0)
    cap = (sum(len(decision.routes) for decision in decisions) + 1) \
        * (backs + 1) ** 2 + count
    # (cursor, open routes) after each move since the last route entered.
    seen: set[tuple[int, tuple[tuple[int, int], ...]]] = set()

    def show(index: int) -> None:
        nonlocal cursor
        cursor = index
        shown.add(index)

    def relevant_decision(index: int) -> Decision | None:
        candidates = by_after.get(index)
        if not candidates:
            return None
        for decision in candidates:
            if not stack:
                if decision.parent < 0:
                    return decision
                continue
            frame = stack[-1]
            if decision is frame[0] or holds(frame, decision):
                return decision
        return None

    def holds(frame: tuple[Decision, int], decision: Decision) -> bool:
        """Whether the open frame holds a decision: it is in the span the
        decision lies in (the frame's route led into it), or in the route
        holding it."""
        here = current_span(frame)
        if here is not None:
            return decision.holder_span >= 0 \
                and (decision.parent, decision.holder_span) == here
        frame_decision, route_idx = frame
        start, end, _result = frame_decision.routes[route_idx]
        return decision.holder_span < 0 \
            and decision.parent == frame_decision.index \
            and start <= decision.after <= end

    def next_auto_route(decision: Decision) -> int:
        # A route going back with content first (the shortest); never a
        # filler one: a decision whose only routes left are filler counts
        # as all played.
        done = played.get(decision.index, set())
        best = -1
        for ri, (start, end, _result) in enumerate(decision.routes):
            if decision.returns[ri] < 0 or decision.fillers[ri] \
                    or ri in done:
                continue
            if best < 0 or end - start < (decision.routes[best][1]
                                          - decision.routes[best][0]):
                best = ri
        if best >= 0:
            return best
        for ri, (start, end, _result) in enumerate(decision.routes):
            if ri == decision.continuing or ri in done \
                    or decision.returns[ri] >= 0:
                continue
            if best < 0 or end - start < (decision.routes[best][1]
                                          - decision.routes[best][0]):
                best = ri
        if best >= 0:
            return best
        if decision.continuing >= 0 and decision.continuing not in done:
            return decision.continuing
        return -1

    def close_frames_for(decision: Decision) -> None:
        for depth in range(len(stack) - 1, -1, -1):
            if stack[depth][0] is decision:
                del stack[depth:]
                return

    def close_inside(decision: Decision) -> None:
        """Drop the open frames of ``decision`` and of every decision it
        encloses (machine.ts `closeInside`)."""
        for depth, (frame_decision, _route) in enumerate(stack):
            if encloses(decisions, decision, frame_decision):
                del stack[depth:]
                return

    def pass_anchor(decision: Decision, route_idx: int) -> int:
        """The item a route's played-this-pass record belongs to
        (machine.ts `passAnchor`): its decision's `after`, or for a route
        going back with content that of the decision it goes back to."""
        back = decision.returns[route_idx]
        if back >= 0 and not decision.fillers[route_idx]:
            return decisions[back].after
        return decision.after

    def mark(index: int, route_idx: int) -> None:
        """Record a route as played this pass."""
        played.setdefault(index, set()).add(route_idx)
        anchor = pass_anchor(decisions[index], route_idx)
        records = by_anchor.get(anchor)
        if records is None:
            records = by_anchor[anchor] = set()
            insort(anchors, anchor)
        records.add((index, route_idx))

    def unmark(index: int, route_idx: int) -> None:
        """Drop a route's played-this-pass record, if it has one."""
        routes = played.get(index)
        if routes is None or route_idx not in routes:
            return
        routes.discard(route_idx)
        if not routes:
            del played[index]
        anchor = pass_anchor(decisions[index], route_idx)
        records = by_anchor[anchor]
        records.discard((index, route_idx))
        if not records:
            del by_anchor[anchor]
            del anchors[bisect_left(anchors, anchor)]

    def forget_anchors(lo: int, hi: int) -> None:
        """Drop every record belonging to an item from ``anchors[lo]``
        up to, not including, ``anchors[hi]``."""
        for anchor in anchors[lo:hi]:
            for index, route_idx in by_anchor.pop(anchor):
                routes = played[index]
                routes.discard(route_idx)
                if not routes:
                    del played[index]
        del anchors[lo:hi]

    def forget_inside(start: int, end: int) -> None:
        """machine.ts `forgetPassInside`: the routes whose record belongs
        inside a route entered again count as unplayed this pass."""
        forget_anchors(bisect_left(anchors, start),
                       bisect_right(anchors, end))

    def enter_route(decision: Decision, route_idx: int) -> None:
        nonlocal entries
        entries += 1
        seen.clear()  # a route not played before: no earlier state recurs
        close_frames_for(decision)
        start, end, _result = decision.routes[route_idx]
        forget_inside(start, end)
        mark(decision.index, route_idx)
        stack.append((decision, route_idx))
        show(start)

    def frames_around_decision(decision: Decision
                               ) -> list[tuple[Decision, int]]:
        """The route frames around ``decision``'s `after` item, outermost
        first (machine.ts `framesAround`): each route holding it, and for
        a shared span holding it the route that led in."""
        found: list[tuple[Decision, int]] = []
        inner = decision
        for _depth in range(2 * len(decisions) + 1):
            if inner.parent < 0:
                break
            frame = holder_frame(inner)
            if frame is not None:
                found.insert(0, frame)
            inner = decisions[inner.parent]
        return found

    def way_in(inner: Decision, outer: Decision
               ) -> list[tuple[Decision, int]]:
        """machine.ts `wayIn`: the routes a reading came through from
        ``outer`` into ``inner``, innermost first: each decision's holding
        route, or for one inside a span the route that led into it."""
        way: list[tuple[Decision, int]] = []
        at = inner
        for _depth in range(2 * len(decisions) + 1):
            if at is outer or at.parent < 0:
                break
            frame = holder_frame(at)
            if frame is None or frame[0] is at:
                at = decisions[at.parent]
                continue
            way.append(frame)
            at = frame[0]
        return way

    def return_to_choice(frame: tuple[Decision, int]) -> None:
        """machine.ts `returnToChoice` under Play all routes, for a route
        going back with content (play-all takes no filler one): the routes
        it came in by from the decision gone back to count as unplayed
        this pass (`way_in`); with none left there, the pass starts afresh
        at that decision (machine.ts `passAt`), the route going back
        kept."""
        decision, route_idx = frame
        outer = decisions[decision.returns[route_idx]]
        for left, ri in way_in(decision, outer):
            unmark(left.index, ri)
        close_inside(outer)
        if next_auto_route(outer) < 0:
            forget_anchors(bisect_left(anchors, outer.after), len(anchors))
            for d, ri in frames_around_decision(outer):
                mark(d.index, ri)
            mark(decision.index, route_idx)
        offer(outer)

    def leaves_enclosing(decision: Decision, target: int) -> bool:
        return bool(stack) and holds(stack[-1], decision) \
            and target > frame_end(stack[-1])

    def close_if_pure_and_complete(decision: Decision) -> bool:
        if decision.continuing >= 0 or next_auto_route(decision) >= 0:
            return False
        close_frames_for(decision)
        target = decision.menu_end + 1
        if leaves_enclosing(decision, target):
            handle_route_end()
        elif target < count:
            show(target)
        return True

    def join(decision: Decision) -> None:
        if leaves_enclosing(decision, decision.continue_at):
            handle_route_end()
        else:
            show(decision.continue_at)

    def auto_resolve(decision: Decision) -> None:
        close_frames_for(decision)
        if decision.continue_at >= 0:
            join(decision)
        else:
            close_if_pure_and_complete(decision)

    def offer(decision: Decision) -> None:
        route_idx = next_auto_route(decision)
        if route_idx >= 0:
            enter_route(decision, route_idx)
        else:
            auto_resolve(decision)

    def current_span(frame: tuple[Decision, int]) -> tuple[int, int] | None:
        """The span of the frame route's chain (its `then`, then each
        span's `then`) the cursor is in, or None (machine.ts
        `currentSpan`)."""
        then = frame[0].thens[frame[1]]
        if then is None:
            return None
        for ref in reversed(span_chain(decisions, then)):
            span = decisions[ref[0]].shared[ref[1]]
            if span.start <= cursor <= span.end:
                return ref
        return None

    def in_span(frame: tuple[Decision, int]) -> bool:
        return current_span(frame) is not None

    def frame_end(frame: tuple[Decision, int]) -> int:
        here = current_span(frame)
        if here is not None:
            return decisions[here[0]].shared[here[1]].end
        return frame[0].routes[frame[1]][1]

    def enter_span(frame: tuple[Decision, int], then: tuple[int, int]
                   ) -> None:
        stack.pop()
        close_inside(decisions[then[0]])
        stack.append(frame)
        entered[then] = frame
        show(decisions[then[0]].shared[then[1]].start)

    def holder_route(decision: Decision) -> int:
        """The route of its parent holding a nested decision's `after`."""
        parent = decisions[decision.parent]
        return next(ri for ri, (start, end, _r) in enumerate(parent.routes)
                    if start <= decision.after <= end)

    def holder_frame(decision: Decision) -> tuple[Decision, int] | None:
        """The frame open around a nested decision: the route of its
        parent holding it, or for one a span holds the route that last led
        into that span (machine.ts `framesAround`'s `spanLead`)."""
        if decision.holder_span >= 0:
            return entered.get((decision.parent, decision.holder_span))
        return decisions[decision.parent], holder_route(decision)

    def span_return(frame: tuple[Decision, int], owner: Decision
                    ) -> tuple[Decision, bool] | None:
        """machine.ts `spanReturn`: from the leading route's decision
        outwards, short of the span's own, through the way each was
        reached (for a decision inside a span, the route that led into
        that span, `led_from`), the first with a route unplayed this pass
        (offered again), or a pure choice all played whose fall-through
        lies inside the route holding it (closed)."""
        decision = frame[0]
        for _depth in range(2 * len(decisions) + 1):
            if decision is owner or decision.parent < 0:
                return None
            if next_auto_route(decision) >= 0:
                return decision, False
            if decision.continuing < 0 and decision.menu_end + 1 <= \
                    holder_end(decisions, decision):
                return decision, True
            decision = led_from(decision)
        return None

    def led_from(decision: Decision) -> Decision:
        """The decision a reading reached a nested ``decision`` from
        (machine.ts `ledFrom`): for one inside a span, the decision of the
        route that last led into that span, which may lie deeper than the
        span's own; otherwise its parent."""
        lead = holder_frame(decision) if decision.holder_span >= 0 else None
        if lead is not None and lead[0] is not decision:
            return lead[0]
        return decisions[decision.parent]

    def reopen_around(decision: Decision, owner: Decision) -> None:
        """Push the frames of the routes holding ``decision``, from the
        route of ``owner`` (or the one led into its span) inwards."""
        frames: list[tuple[Decision, int]] = []
        inner = decision
        while inner is not owner and inner.parent >= 0:
            frame = holder_frame(inner)
            if frame is not None:
                frames.insert(0, frame)
            inner = decisions[inner.parent]
        stack.extend(frames)

    def end_span(frame: tuple[Decision, int]) -> None:
        then = current_span(frame)
        assert then is not None
        nxt = decisions[then[0]].span_thens[then[1]]
        if nxt is not None:
            enter_span(frame, nxt)  # the span goes on into another
            return
        stack.pop()
        owner = decisions[then[0]]
        back = span_return(frame, owner)
        if back is not None:
            reopen_around(back[0], owner)
            if back[1]:
                close_if_pure_and_complete(back[0])
            else:
                offer(back[0])
            return
        if close_if_pure_and_complete(owner):
            return
        continuing = frame[0] is owner and frame[1] == owner.continuing
        joins = owner.shared[then[1]].result == "continue" and (
            continuing or next_auto_route(owner) < 0)
        if joins:
            join(owner)
        else:
            offer(owner)

    def handle_route_end() -> None:
        decision, route_idx = stack[-1]
        then = decision.thens[route_idx]
        # A between-only span is skipped once every route has played this
        # pass: the route's own end acts (machine.ts `skipsBetween`).
        if then is not None and not in_span(stack[-1]) \
                and between_span(decisions, decision, route_idx) \
                and next_auto_route(decision) < 0:
            then = None
        if then is not None:
            if in_span(stack[-1]):
                end_span(stack[-1])
            else:
                enter_span(stack[-1], then)
            return
        if decision.returns[route_idx] >= 0:
            return_to_choice(stack[-1])
            return
        if close_if_pure_and_complete(decision):
            return
        stack.pop()
        _start, _end, result = decision.routes[route_idx]
        joins = route_idx == decision.continuing or (
            result == "continue" and next_auto_route(decision) < 0)
        if joins:
            join(decision)
        else:
            offer(decision)

    def at_route_end() -> bool:
        return bool(stack) and cursor == frame_end(stack[-1])

    def move_forward() -> bool:
        """One forward settle; False where the story ends."""
        before = len(shown), cursor
        decision = relevant_decision(cursor)
        if decision is not None:
            if not close_if_pure_and_complete(decision):
                offer(decision)
        elif at_route_end():
            handle_route_end()
        elif cursor >= count - 1 or cursor in route_ends:
            return False  # `nothingFollows`
        else:
            show(cursor + 1)
        return (len(shown), cursor) != before

    while move_forward():
        if entries > cap:
            break
        state = (cursor, tuple((d.index, r) for d, r in stack))
        if state in seen:
            break  # a backward join: the moves would repeat from here
        seen.add(state)
    return shown


# ---------------------------------------------------------------------------
# Chapters (docs/content-format.md, "Chapters"; docs/plan.md Phase 61
# item 3)
# ---------------------------------------------------------------------------

CHAPTER_LABEL_MAX = 120


class Chapter(NamedTuple):
    """A manifest chapter the player shows (an author's bookmark at any
    item): `start` its item's index, `index` its entry's place in
    `chapters`."""

    id: str
    label: str
    start: int
    index: int


def resolve_chapters(manifest: Any) -> list[Chapter]:
    """The manifest's chapters as the player shows them
    (player/src/render/chapters.ts `resolveChapters`), in story order of
    their starts: each entry with an id not used by an earlier one, a
    label holding a non-space character and a `start` naming an item no
    earlier entry starts at, on the main line, in a route or in a shared
    span. Any other entry is skipped, so a malformed manifest still
    reads."""
    if not isinstance(manifest, dict):
        return []
    chapters = manifest.get("chapters")
    items = manifest.get("items")
    if not isinstance(chapters, list) or not isinstance(items, list):
        return []
    by_id: dict[str, int] = {}
    for i, item in enumerate(items):
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            by_id.setdefault(item["id"], i)
    kept: list[Chapter] = []
    ids: set[str] = set()
    starts: set[int] = set()
    for at, entry in enumerate(chapters):
        if not isinstance(entry, dict):
            continue
        chapter_id, label = entry.get("id"), entry.get("label")
        start = by_id.get(entry.get("start"), -1) \
            if isinstance(entry.get("start"), str) else -1
        if not isinstance(chapter_id, str) or chapter_id in ids \
                or not isinstance(label, str) or not label.strip() \
                or start < 0 or start in starts:
            continue
        ids.add(chapter_id)
        starts.add(start)
        kept.append(Chapter(chapter_id, label, start, at))
    return sorted(kept, key=lambda c: c.start)


def chapter_at(chapters: list[Chapter], index: int) -> Chapter | None:
    """The chapter holding item `index` (the Esc screen's line): the last
    whose start is at or before it in array order, None before the first.
    `chapters` are in story order (`resolve_chapters`); inside a route
    this may be a neighbouring route's chapter earlier in the array."""
    found = None
    for chapter in chapters:
        if chapter.start > index:
            break
        found = chapter
    return found
