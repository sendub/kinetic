"""Stable ids on re-conversion: `kinetic extract --previous FOLDER`
(docs/plan.md Phase 61 item 15; docs/extracting.md, "Re-converting:
stable ids").

A reader's place, seen lines, picks and bookmarks, the translations
keyed by id (language files, PO files) and an agent's hand edits all
follow the folder's ids, and the converter numbers its items in story
order, so a line added near the start would give every later item
another id. With `--previous` the new folder takes the shipped folder's
ids wherever its content matches:

- Items: the two item arrays are aligned as a diff aligns two files
  (`align`, a patience diff: items unique to both sides anchor the
  match, the gaps between anchors are aligned the same way, then by
  `difflib`), keyed on type, speaker, text and picture (`item_key`;
  the text in its text_key form, whitespace runs one space and escapes
  read, the speaker as shown, its text tags read, in its name_key
  form).
  In a gap the same length on both sides, an item in the same place of
  the same type and speaker is matched too (`_loose`) unless both its
  text and its picture changed: a line reworded in place, or a picture
  shipped as other bytes, keeps its id, and a translation of it reads
  as stale rather than lost. An item with no picture (a line) or no
  text (a picture without words) thus keeps its id on type and
  speaker alone. Then content moved to another place (`_moved`, Phase
  64 item 7b): of the items still unmatched on both sides, those whose
  key is unique among OLD's unmatched items and among NEW's are
  matched; a key that repeats on either side stays unmatched. Before
  that, an item a later call of a label reads again (kinetic_extract
  .called_again) takes the item of the same call of the same statement,
  as both ledgers' `repeats` name them.
- Decisions: by their `after` item, else by the route starts most of
  their routes share. Routes and shared spans of a matched decision:
  by their first item, else by label (routes, in its text_key form)
  and last item. Chapters: by their first item, else by label.
- A matched one takes the previous id, a hand-renamed one included.
  Every other keeps the converter's id unless the previous folder used
  it, an earlier conversion retired it (`Retired`), or a matched one now
  holds it, when it takes the first free `-2`, `-3`, ... suffix. So a
  new id is never one any earlier conversion used: item, decision and
  chapter ids share one space, route and span ids are checked within
  their decision.
- Retired ids (docs/plan.md Phase 61 item 15b): the ids earlier
  conversions used that the previous folder no longer holds, so that a
  reader's save from two conversions back never lands on another line.
  The build ledger's `previousIds.retired` carries them from conversion
  to conversion, with each conversion's dropped ids added; a ledger
  written before the list (or none) gives its `dropped` lists only.
- Chapters: the converter writes none, so the previous folder's
  chapters, added there by hand, carry over with their ids wherever
  their first item matched (the main line, a route, a shared span); one
  whose first item was dropped is dropped too, and the summary says
  why.

`match` works out the ids from the new manifest and the previous one;
`IdMap.apply_manifest`, `apply_language` and `apply_ledger` rewrite
every reference: the manifest's items and `branches` (`after`,
`continueAt`, `continuingRoute`, `follows`, each route's `start`,
`end`, `then`, `when` and `returnTo`, each span's), `chapters`, the language files'
id-keyed tables and the build ledger (its `items`, the id fields of its
sections and the converter's notes). The previous folder is only read:
its manifest and, for the retired ids, its build ledger. `kinetic ids
match OLD NEW` (ids.py, Phase 63 item 2) runs the same on two folders
already made.
"""

from __future__ import annotations

import bisect
import difflib
import json
import re
from collections import Counter
from collections.abc import Callable, Hashable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import folder_model, text_tags
from .language_file import name_key, text_key
from .parser import ID_MAX

SPAN_KEYS = folder_model.SPAN_KEYS


class PreviousError(Exception):
    """A previous folder that cannot be read; the message says why."""


@dataclass
class Retired:
    """Ids earlier conversions used that a folder no longer holds: item,
    decision and chapter ids (one space), and per decision id the route
    and span ids it no longer has. No new id is one of them."""

    ids: set[str] = field(default_factory=set)
    routes: dict[str, set[str]] = field(default_factory=dict)

    def record(self) -> dict[str, Any]:
        """The ledger's `previousIds.retired`: sorted lists, a decision
        only when it has retired routes or spans."""
        return {"ids": sorted(self.ids),
                "routes": {d: sorted(self.routes[d])
                           for d in sorted(self.routes) if self.routes[d]}}


def _strings(value: Any) -> list[str]:
    return [v for v in value if isinstance(v, str)] \
        if isinstance(value, list) else []


def retired_from_ledger(ledger: Any) -> Retired:
    """The ids a build ledger's `previousIds` says earlier conversions
    used and its folder lacks: its `retired` list, and the ids its own
    conversion dropped (a ledger from before the list has only those). A
    ledger without `previousIds`, or of another shape, gives none."""
    out = Retired()
    record = ledger.get("previousIds") if isinstance(ledger, dict) else None
    if not isinstance(record, dict):
        return out
    kept = record.get("retired")
    if isinstance(kept, dict):
        out.ids.update(_strings(kept.get("ids")))
        routes = kept.get("routes")
        if isinstance(routes, dict):
            for decision, names in routes.items():
                if isinstance(decision, str):
                    out.routes.setdefault(decision, set()).update(
                        _strings(names))
    for kind in ("items", "decisions", "chapters"):
        tally = record.get(kind)
        if isinstance(tally, dict):
            out.ids.update(_strings(tally.get("dropped")))
    for kind in ("routes", "spans"):
        tally = record.get(kind)
        if isinstance(tally, dict):
            for entry in _strings(tally.get("dropped")):
                decision, slash, name = entry.partition("/")
                if slash:
                    out.routes.setdefault(decision, set()).add(name)
    return out


@dataclass
class Previous:
    """The shipped folder `--previous` names (or either folder of
    `kinetic ids match`): its path, its manifest, the ids its build
    ledger says earlier conversions retired, and that ledger (None when
    it has none)."""

    folder: Path
    manifest: dict[str, Any]
    retired: Retired = field(default_factory=Retired)
    ledger: Any = None


def read_previous(folder: Path, name: str = "--previous") -> Previous:
    """The folder's manifest, checked enough to match against: a JSON
    object of schemaVersion 1 whose items each have an id; and the
    retired ids of its build ledger (none when it has no ledger). `name`
    is what named the folder, for the messages."""
    path = Path(folder) / "manifest.json"
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise PreviousError(f"{path}: no such file ({name} names a "
                            "content folder)") from None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PreviousError(f"{path}: cannot read it: {exc}") from None
    if not isinstance(manifest, dict) \
            or manifest.get("schemaVersion") != 1 \
            or not isinstance(manifest.get("items"), list) \
            or not all(isinstance(i, dict) and isinstance(i.get("id"), str)
                       for i in manifest["items"]):
        raise PreviousError(f"{path}: not a Kinetic manifest of "
                            "schemaVersion 1 with an id on every item")
    ledger_path = Path(folder) / "build-ledger.json"
    try:
        ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        ledger = None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        # Without it the ids earlier conversions retired are unknown, and
        # a new item could take one: refuse rather than guess.
        raise PreviousError(f"{ledger_path}: cannot read it: {exc}") \
            from None
    return Previous(Path(folder), manifest, retired_from_ledger(ledger),
                    ledger)


# --------------------------------------------------------------------------
# Matching items
# --------------------------------------------------------------------------

def picture_of(item: dict[str, Any]) -> Hashable:
    """What an item shows: an image's file, an animation's frames, a
    video's file and range, each with its layers' files, in order, when
    it has any; None for a text item."""
    kind = item.get("type")
    if kind == "image":
        shown: Hashable = item.get("file")
    elif kind == "animation":
        frames = item.get("frames")
        shown = tuple(frames) if isinstance(frames, list) else None
    elif kind == "video":
        shown = (item.get("file"), item.get("startSeconds"),
                 item.get("endSeconds"))
    else:
        return None
    if shown is None:
        return None
    layers = item.get("layers")
    files = tuple(_layer_shown(layer) for layer in
                  (layers if isinstance(layers, list) else [])
                  if isinstance(layer, dict))
    return (shown, files) if files else shown


def _layer_shown(layer: dict[str, Any], depth: int = 0) -> Hashable:
    """What a layer shows: its file, as before; an animated layer's
    frames, and a layer holding layers what each of them shows
    (docs/content-format.md, "Layered pictures", since 1.20.0)."""
    frames = layer.get("frames")
    inner = layer.get("layers")
    if not isinstance(frames, list) and not isinstance(inner, list):
        return layer.get("file")
    held = tuple(_layer_shown(child, depth + 1) for child in
                 (inner if isinstance(inner, list) and depth < 32 else [])
                 if isinstance(child, dict))
    return (layer.get("file"),
            tuple(frames) if isinstance(frames, list) else None, held)


def _text(value: Any) -> Any:
    """A text as items and route labels match on: its text_key, so a
    text converted before 1.21.0 with runs of spaces, or before 1.22.0
    with escapes Ren'Py reads as the bare character, matches its text
    now (docs/plan.md Phase 66 item 7, Phase 67 item 9); anything else
    as it is."""
    return text_key(value) if isinstance(value, str) else value


def _speaker(item: dict[str, Any]) -> Any:
    """An item's speaker as shown, its text tags read: a folder converted
    before 1.21.0 kept a Character name's tags (`{color=#f00}Eve{/color}`)
    where the converter now writes `Eve` (docs/plan.md Phase 66 item
    8b), and the two are one speaker; and its name_key, so a name kept
    before 1.22.0 with escapes Python reads (`\\t`, `\\'`) matches the
    name now (Phase 67 item 9)."""
    speaker = item.get("speaker")
    return name_key(text_tags.plain_text(speaker)) \
        if isinstance(speaker, str) else speaker


def item_key(item: dict[str, Any]) -> Hashable:
    """What two items must share to be one item: type, speaker (its tags
    read, _speaker), text (whitespace runs one space, _text) and
    picture."""
    return (item.get("type"), _speaker(item), _text(item.get("text")),
            picture_of(item))


def _loose(old: dict[str, Any], new: dict[str, Any]) -> bool:
    """Whether two items in the same place of a gap are one item edited:
    the same type and speaker, and the same text or the same picture (so
    two lines, whose pictures are both None, need only the type and
    speaker, as do two pictures without words)."""
    return (old.get("type") == new.get("type")
            and _speaker(old) == _speaker(new)
            and (_text(old.get("text")) == _text(new.get("text"))
                 or picture_of(old) == picture_of(new)))


def _unique_anchors(a: Sequence[int], alo: int, ahi: int,
                    b: Sequence[int], blo: int, bhi: int
                    ) -> list[tuple[int, int]]:
    """The longest run, in order on both sides, of the keys that occur
    exactly once in a[alo:ahi] and once in b[blo:bhi] (patience
    sorting)."""
    count_a = Counter(a[alo:ahi])
    count_b = Counter(b[blo:bhi])
    where_b = {b[j]: j for j in range(blo, bhi) if count_b[b[j]] == 1}
    pairs = [(i, where_b[a[i]]) for i in range(alo, ahi)
             if count_a[a[i]] == 1 and a[i] in where_b]
    if not pairs:
        return []
    # Longest increasing run of j, with back links.
    tails: list[int] = []      # j of the last pair of each run length
    tail_at: list[int] = []    # that pair's place in `pairs`
    back: list[int] = [-1] * len(pairs)
    for k, (_i, j) in enumerate(pairs):
        at = bisect.bisect_left(tails, j)
        if at > 0:
            back[k] = tail_at[at - 1]
        if at == len(tails):
            tails.append(j)
            tail_at.append(k)
        else:
            tails[at] = j
            tail_at[at] = k
    run: list[tuple[int, int]] = []
    k = tail_at[-1]
    while k >= 0:
        run.append(pairs[k])
        k = back[k]
    run.reverse()
    return run


def align(a: Sequence[Hashable], b: Sequence[Hashable]
          ) -> list[tuple[int, int]]:
    """The places (i, j), increasing on both sides, where a[i] equals b[j]
    in a diff of the two sequences (patience diff, gaps without a unique
    anchor by difflib)."""
    codes: dict[Hashable, int] = {}
    ca = [codes.setdefault(x, len(codes)) for x in a]
    cb = [codes.setdefault(x, len(codes)) for x in b]
    pairs: list[tuple[int, int]] = []
    todo = [(0, len(ca), 0, len(cb))]
    while todo:
        alo, ahi, blo, bhi = todo.pop()
        while alo < ahi and blo < bhi and ca[alo] == cb[blo]:
            pairs.append((alo, blo))
            alo, blo = alo + 1, blo + 1
        while alo < ahi and blo < bhi and ca[ahi - 1] == cb[bhi - 1]:
            ahi, bhi = ahi - 1, bhi - 1
            pairs.append((ahi, bhi))
        if alo >= ahi or blo >= bhi:
            continue
        anchors = _unique_anchors(ca, alo, ahi, cb, blo, bhi)
        if anchors:
            i0, j0 = alo, blo
            for i, j in anchors:
                pairs.append((i, j))
                todo.append((i0, i, j0, j))
                i0, j0 = i + 1, j + 1
            todo.append((i0, ahi, j0, bhi))
            continue
        matcher = difflib.SequenceMatcher(None, ca[alo:ahi], cb[blo:bhi],
                                          autojunk=False)
        for block in matcher.get_matching_blocks():
            pairs.extend((alo + block.a + k, blo + block.b + k)
                         for k in range(block.size))
    pairs.sort()
    return pairs


# What a later call of a label reads again: the item's id -> (the id of the
# item it repeats, the call), the build ledger's `items[id].repeats`.
Repeats = dict[str, tuple[str | None, str]]


def repeats_in(ledger: Any) -> Repeats:
    """The items a build ledger says a later call reads again."""
    items = ledger.get("items") if isinstance(ledger, dict) else None
    if not isinstance(items, dict):
        return {}
    return {name: (entry["repeats"].get("of"), entry["repeats"].get("call"))
            for name, entry in items.items() if isinstance(entry, dict)
            and isinstance(entry.get("repeats"), dict)}


def match_items(old: Sequence[dict[str, Any]], new: Sequence[dict[str, Any]],
                unformatted: dict[str, str] | None = None,
                repeats: tuple[Repeats, Repeats] = ({}, {})
                ) -> tuple[dict[int, int], set[int], set[int]]:
    """New item index -> old item index for every matched item; the new
    indices matched loosely (`_loose`) in equal gaps; and those matched
    out of story order (`_moved`). ``unformatted``: new item id -> its
    text as a converter before 1.22.0 showed it, its `%(name)s` fields
    as written (docs/plan.md Phase 67 item 9b), the key it matches on
    where OLD holds that text and not the text now. ``repeats``: what a
    later call of a label reads again, in OLD and in NEW (repeats_in): one
    not matched in order takes the item of the same call."""
    old_keys = [item_key(i) for i in old]
    new_keys = [item_key(i) for i in new]
    if unformatted:
        have = set(old_keys)
        for j, item in enumerate(new):
            text = unformatted.get(item.get("id"))
            if text is None or new_keys[j] in have:
                continue
            key = item_key({**item, "text": text})
            if key in have:
                new_keys[j] = key
    pairs = align(old_keys, new_keys)
    matched = {j: i for i, j in pairs}
    loose: set[int] = set()
    bounds = [(-1, -1)] + pairs + [(len(old), len(new))]
    for (i0, j0), (i1, j1) in zip(bounds, bounds[1:]):
        if i1 - i0 == j1 - j0 > 1:
            for k in range(1, i1 - i0):
                if _loose(old[i0 + k], new[j0 + k]):
                    matched[j0 + k] = i0 + k
                    loose.add(j0 + k)
    was, now = repeats
    if was and now:
        via = {new[j]["id"]: old[i]["id"] for j, i in matched.items()}
        taken = set(matched.values())
        held = {was[item["id"]]: i for i, item in enumerate(old)
                if item["id"] in was and i not in taken}
        for j, item in enumerate(new):
            if j not in matched and item["id"] in now:
                of, call = now[item["id"]]
                i = held.pop((via.get(of), call), None)
                if i is not None:
                    matched[j] = i
    moved = _moved(old_keys, new_keys, matched)
    matched.update(moved)
    return matched, loose, set(moved)


def _moved(old_keys: Sequence[Hashable], new_keys: Sequence[Hashable],
           matched: dict[int, int]) -> dict[int, int]:
    """New index -> old index for content moved to another place: of the
    items the ordered match left unmatched on both sides, those whose key
    occurs once among OLD's unmatched items and once among NEW's. A key
    that repeats on either side pairs nothing, since which of its items
    is which cannot be told."""
    taken = set(matched.values())
    old_left = [i for i in range(len(old_keys)) if i not in taken]
    new_left = [j for j in range(len(new_keys)) if j not in matched]
    count_old = Counter(old_keys[i] for i in old_left)
    count_new = Counter(new_keys[j] for j in new_left)
    where_old = {old_keys[i]: i for i in old_left
                 if count_old[old_keys[i]] == 1}
    return {j: where_old[new_keys[j]] for j in new_left
            if count_new[new_keys[j]] == 1 and new_keys[j] in where_old}


# --------------------------------------------------------------------------
# The id map
# --------------------------------------------------------------------------

def free_id(base: str, taken: Callable[[str], bool]) -> str:
    """`base` if `taken` says no one holds it, else `base-2`, `base-3`,
    ... within the 64-character id limit (a long base loses characters
    from its end)."""
    if not taken(base):
        return base
    n = 2
    while True:
        suffix = f"-{n}"
        candidate = base[:ID_MAX - len(suffix)] + suffix
        if not taken(candidate):
            return candidate
        n += 1


def assign(wanted: Sequence[tuple[str, str | None]], used: set[str]
           ) -> list[str]:
    """The final id of each (converter id, previous id or None): a
    matched one takes its previous id; every other keeps its own unless
    `used` (the previous folder's ids) holds it, a matched one now does,
    an id given before it does, or another unmatched one still to come
    has it as its own, when it takes the first free suffix."""
    given = {previous for _mine, previous in wanted if previous is not None}
    pending = Counter(mine for mine, previous in wanted if previous is None)
    out = []
    for mine, previous in wanted:
        if previous is not None:
            out.append(previous)
            continue
        pending[mine] -= 1
        final = free_id(mine, lambda c: c in used or c in given
                        or pending[c] > 0)
        given.add(final)
        out.append(final)
    return out


@dataclass
class Tally:
    """Matched, new and dropped counts of one kind, with the dropped
    ids (as the previous folder has them)."""

    matched: int = 0
    new: int = 0
    dropped: list[str] = field(default_factory=list)

    def record(self) -> dict[str, Any]:
        return {"matched": self.matched, "new": self.new,
                "dropped": list(self.dropped)}


_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9_-])[A-Za-z0-9][A-Za-z0-9_-]*"
                       r"(?![A-Za-z0-9_-])")
_NOTE_DECISION_RE = re.compile(r"^decision ([A-Za-z0-9][A-Za-z0-9_-]*):")


@dataclass
class IdMap:
    """The converter's ids -> the ids the new folder gets."""

    # Item, decision and chapter ids (one space): converter id -> final.
    items: dict[str, str] = field(default_factory=dict)
    decisions: dict[str, str] = field(default_factory=dict)
    chapters: dict[str, str] = field(default_factory=dict)
    # Per decision (by its converter id): route and span ids -> final.
    routes: dict[str, dict[str, str]] = field(default_factory=dict)
    # Per decision: its own route and span ids, then those of the spans
    # of each decision enclosing it, the nearest first, for the notes.
    scopes: dict[str, dict[str, str]] = field(default_factory=dict)
    # Per decision and route or span `then`: the decision whose span it
    # names (converter ids), keyed (decision, list name, place).
    then_owner: dict[tuple[str, str, int], str] = field(
        default_factory=dict)
    reworded: int = 0
    # Items matched out of story order (content moved to another place).
    moved: int = 0
    # The previous folder's chapters carried over (copies, ids unchanged),
    # and why each dropped chapter was dropped.
    carried: list[dict[str, Any]] = field(default_factory=list)
    chapter_reasons: dict[str, str] = field(default_factory=dict)
    # The ids no folder from now on may give a new item, decision, chapter,
    # route or span: the previous retired ones and those dropped now, less
    # those the new folder holds.
    retired: Retired = field(default_factory=Retired)
    tallies: dict[str, Tally] = field(default_factory=lambda: {
        kind: Tally() for kind in ("items", "decisions", "routes", "spans",
                                   "chapters")})
    _changed: dict[str, str] | None = field(default=None, repr=False)

    # ---- rewriting -----------------------------------------------------

    def item(self, value: Any) -> Any:
        return self.items.get(value, value) if isinstance(value, str) \
            else value

    def decision(self, value: Any) -> Any:
        return self.decisions.get(value, value) \
            if isinstance(value, str) else value

    def route(self, decision: Any, value: Any) -> Any:
        if not isinstance(value, str) or not isinstance(decision, str):
            return value
        return self.routes.get(decision, {}).get(value, value)

    def _global(self) -> dict[str, str]:
        """The item, decision and chapter ids that change, worked out once
        (the map is complete by the time anything is rewritten)."""
        if self._changed is None:
            self._changed = {k: v for table in (self.items, self.decisions,
                                                self.chapters)
                             for k, v in table.items() if k != v}
        return self._changed

    def rewrite_text(self, text: Any, decision: str | None = None) -> Any:
        """`text` with each item, decision and chapter id the converter
        wrote replaced by the id it now has, and with `decision` (a
        converter id) each route and span id of it and of the decisions
        enclosing it; one pass, so no id is replaced twice."""
        if not isinstance(text, str):
            return text
        table = self._global()
        scope = self.scopes.get(decision, {}) if decision else {}
        if not table and not any(k != v for k, v in scope.items()):
            return text

        def swap(m: re.Match[str]) -> str:
            token = m.group(0)
            if token in table:
                return table[token]
            return scope.get(token, token)
        return _TOKEN_RE.sub(swap, text)

    def apply_manifest(self, manifest: dict[str, Any]) -> None:
        """Rewrite the manifest's ids in place (its item dicts are the
        converter's records', so the summary prints the new ids too)."""
        items = manifest.get("items", [])
        for item in items:
            item["id"] = self.item(item["id"])
        for branch in manifest.get("branches", []):
            own = branch["id"]
            followed = branch.get("follows")
            for key in ("after", "continueAt"):
                if key in branch:
                    branch[key] = self.item(branch[key])
            if "continuingRoute" in branch:
                branch["continuingRoute"] = self.route(
                    own, branch["continuingRoute"])
            for route_k, route in enumerate(branch.get("routes", [])):
                route["id"] = self.route(own, route["id"])
                route["start"] = self.item(route["start"])
                route["end"] = self.item(route["end"])
                if "then" in route:
                    owner = self.then_owner.get((own, "routes", route_k),
                                                own)
                    route["then"] = self.route(owner, route["then"])
                if "when" in route:
                    route["when"] = [self._when(followed, entry)
                                     for entry in route["when"]]
                if "returnTo" in route:
                    route["returnTo"] = self.decision(route["returnTo"])
            for key in SPAN_KEYS:
                for k, span in enumerate(branch.get(key, [])):
                    span["id"] = self.route(own, span["id"])
                    span["start"] = self.item(span["start"])
                    span["end"] = self.item(span["end"])
                    if "then" in span:
                        owner = self.then_owner.get((own, key, k), own)
                        span["then"] = self.route(owner, span["then"])
            if followed is not None:
                branch["follows"] = self.decision(followed)
            branch["id"] = self.decision(own)
        chapters = manifest.get("chapters", [])
        for chapter in chapters:
            chapter["id"] = self.chapters.get(chapter["id"], chapter["id"])
            chapter["start"] = self.item(chapter["start"])
        if self.carried:
            # In story order of their starts, as an author would list
            # them (the format no longer requires it).
            where = {item["id"]: k for k, item in enumerate(items)}
            manifest["chapters"] = sorted(
                [*chapters, *(dict(c) for c in self.carried)],
                key=lambda c: where.get(c.get("start"), len(items)))

    def _when(self, followed: Any, entry: Any) -> Any:
        """A `when` entry: a route id of the followed decision, or a path
        alternating route and decision ids from it inwards."""
        if not isinstance(entry, list):
            return self.route(followed, entry)
        out: list[Any] = []
        holder = followed
        for k, part in enumerate(entry):
            if k % 2 == 0:
                out.append(self.route(holder, part))
            else:
                holder = part
                out.append(self.decision(part))
        return out

    def apply_language(self, data: dict[str, Any]) -> dict[str, Any]:
        """A language file with its id-keyed tables rewritten: `items`,
        `decisions` (and each one's `routes`), `chapters` and
        `voice.items`."""
        out = dict(data)
        if isinstance(data.get("items"), dict):
            out["items"] = {self.item(k): v for k, v in data["items"].items()}
        if isinstance(data.get("decisions"), dict):
            decisions = {}
            for k, entry in data["decisions"].items():
                if isinstance(entry, dict) \
                        and isinstance(entry.get("routes"), dict):
                    entry = dict(entry)
                    entry["routes"] = {self.route(k, r): v for r, v
                                       in entry["routes"].items()}
                decisions[self.decision(k)] = entry
            out["decisions"] = decisions
        if isinstance(data.get("chapters"), dict):
            out["chapters"] = {self.chapters.get(k, k): v
                               for k, v in data["chapters"].items()}
        voice = data.get("voice")
        if isinstance(voice, dict) and isinstance(voice.get("items"), dict):
            out["voice"] = dict(voice)
            out["voice"]["items"] = {self.item(k): v for k, v
                                     in voice["items"].items()}
        return out

    def apply_ledger(self, ledger: dict[str, Any]) -> None:
        """Rewrite the build ledger in place: `items` re-keyed, each
        item's notes (the converter's records hold the same lists), the
        report's reasons, the `branchDetection` notes and the id fields
        of `interpolations`, `conditions`, `likelyDeadEnds`,
        `converterWords`, `screenChoices`, `followFirst`,
        `followFirstNearMisses` and `timedChoices`, and the ids of
        `coverage`'s placed lines."""
        items = ledger.get("items", {})
        for entry in items.values():
            again = entry.get("repeats")
            if again:
                again["of"] = self.item(again["of"])
            notes = entry.get("notes")
            if isinstance(notes, list):
                notes[:] = [self.rewrite_text(n) for n in notes]
        ledger["items"] = {self.item(k): v for k, v in items.items()}
        for report in ledger.get("report", []):
            report["reason"] = self.rewrite_text(report["reason"])
        for note in ledger.get("branchDetection", []):
            for key in ("note", "reason"):
                if key in note:
                    m = _NOTE_DECISION_RE.match(note[key])
                    note[key] = self.rewrite_text(
                        note[key], m.group(1) if m else None)
        interpolations = ledger.get("interpolations") or {}
        for kept in interpolations.get("kept", []):
            self._fields(kept)
        for group in interpolations.get("byVariable", []):
            group["examples"] = [self.decisions.get(x) or self.item(x)
                                 for x in group.get("examples", [])]
        for entry in ledger.get("conditions", []):
            self._fields(entry)
            if entry.get("follows") is not None:
                entry["follows"] = self.decision(entry["follows"])
            entry["followsThrough"] = [
                self.decision(d) for d in entry.get("followsThrough", [])]
        placed = (ledger.get("coverage") or {}).get("placedLines") or {}
        for lines in placed.values():
            # The ids showing each say line (docs/plan.md Phase 68 item
            # 5): items' and decisions' (a prompt's line).
            for line, ids in lines.items():
                lines[line] = " ".join(self.decisions.get(x) or self.item(x)
                                       for x in ids.split())
        for section in ("likelyDeadEnds", "converterWords", "screenChoices",
                        "followFirst", "followFirstNearMisses",
                        "timedChoices"):
            for entry in ledger.get(section, []):
                self._fields(entry)
                if "joinItem" in entry:
                    entry["joinItem"] = self.item(entry["joinItem"])

    def _fields(self, entry: dict[str, Any]) -> None:
        """A ledger entry's `item`, `decision`, `route`, `routes`
        (route ids, or objects with a `route`) and `between` (a span id)
        rewritten in place."""
        own = entry.get("decision")
        if "item" in entry:
            entry["item"] = self.item(entry["item"])
        if "route" in entry:
            entry["route"] = self.route(own, entry["route"])
        if isinstance(entry.get("routes"), list):
            routes = []
            for r in entry["routes"]:
                if isinstance(r, dict) and "route" in r:
                    r = {**r, "route": self.route(own, r["route"])}
                elif isinstance(r, str):
                    r = self.route(own, r)
                routes.append(r)
            entry["routes"] = routes
        if isinstance(entry.get("between"), str):
            # A 'which path to follow first' menu's between-only span
            # (docs/plan.md Phase 63 item 5), a span id of its decision.
            entry["between"] = self.route(own, entry["between"])
        if own is not None:
            entry["decision"] = self.decision(own)

    # ---- reporting -----------------------------------------------------

    def record(self, folder: Path) -> dict[str, Any]:
        """The build ledger's `previousIds`: the folder matched against
        and per kind the counts and the dropped ids."""
        out: dict[str, Any] = {"folder": str(folder)}
        for kind, tally in self.tallies.items():
            out[kind] = tally.record()
        out["items"]["reworded"] = self.reworded
        out["items"]["moved"] = self.moved
        out["retired"] = self.retired.record()
        return out

    def summary_lines(self, folder: Path) -> list[str]:
        """The extract summary's lines: counts per kind, then each
        dropped id."""
        parts = []
        for kind, tally in self.tallies.items():
            text = f"{kind} {tally.matched} matched"
            notes = [f"{self.moved} moved"] if kind == "items" \
                and self.moved else []
            if kind == "items" and self.reworded:
                notes.append(f"{self.reworded} reworded in place")
            if notes:
                text += f" ({', '.join(notes)})"
            parts.append(f"{text}, {tally.new} new, "
                         f"{len(tally.dropped)} dropped")
        lines = [f"previous ids (from {folder}): " + "; ".join(parts)]
        for kind, tally in self.tallies.items():
            for gone in tally.dropped:
                why = self.chapter_reasons.get(gone) \
                    if kind == "chapters" else None
                lines.append(f"  dropped {kind[:-1]} {gone}"
                             + (f" ({why})" if why else ""))
        return lines


# --------------------------------------------------------------------------
# Working out the map
# --------------------------------------------------------------------------

def _branches(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    got = manifest.get("branches")
    return [b for b in got if isinstance(b, dict)] \
        if isinstance(got, list) else []


def _pair(new: Sequence[Any], old: Sequence[Any],
          keys: Iterable[Callable[[Any], Any]],
          old_keys: Iterable[Callable[[Any], Any]] | None = None
          ) -> dict[int, int]:
    """New index -> old index, by each key in turn: a new entry takes the
    first unpaired old entry whose key equals its own (None never
    pairs)."""
    paired: dict[int, int] = {}
    used: set[int] = set()
    keys = list(keys)
    old_keys = list(old_keys) if old_keys is not None else keys
    for new_key, old_key in zip(keys, old_keys):
        index: dict[Any, list[int]] = {}
        for k, entry in enumerate(old):
            if k not in used:
                value = old_key(entry)
                if value is not None:
                    index.setdefault(value, []).append(k)
        for n, entry in enumerate(new):
            if n in paired:
                continue
            value = new_key(entry)
            for k in index.get(value, []) if value is not None else []:
                if k not in used:
                    paired[n] = k
                    used.add(k)
                    break
    return paired


def _then_owners(manifest: dict[str, Any]) -> dict[tuple[str, str, int],
                                                    str]:
    """Each `then` of a route or span, keyed (decision id, list name,
    place), -> the decision whose span it names, found as the player
    finds it: its own decision, then each enclosing one outwards."""
    items = manifest.get("items", [])
    branches = _branches(manifest)
    decisions = folder_model.resolve_decisions(items, branches)
    by_branch = {d.branch: d for d in decisions}
    out: dict[tuple[str, str, int], str] = {}

    def owner(bi: int, name: Any) -> str | None:
        here = by_branch.get(bi)
        depth = 0
        while here is not None and depth <= len(decisions):
            branch = branches[here.branch]
            if any(isinstance(s, dict) and s.get("id") == name
                   for _key, _k, s in folder_model.span_entries(branch)):
                return branch["id"]
            here = decisions[here.parent] if here.parent >= 0 else None
            depth += 1
        return None

    for bi, branch in enumerate(branches):
        sites = [("routes", k, r) for k, r in enumerate(branch["routes"])]
        sites += [(key, k, s) for key, k, s
                  in folder_model.span_entries(branch)]
        for key, k, entry in sites:
            if isinstance(entry, dict) and "then" in entry:
                found = owner(bi, entry["then"])
                if found is not None:
                    out[(branch["id"], key, k)] = found
    return out


def _enclosing(manifest: dict[str, Any]) -> dict[str, list[str]]:
    """Decision id -> the ids of the decisions enclosing it, the nearest
    first."""
    branches = _branches(manifest)
    decisions = folder_model.resolve_decisions(manifest.get("items", []),
                                               branches)
    out: dict[str, list[str]] = {}
    for d in decisions:
        chain, at, depth = [], d.parent, 0
        while at >= 0 and depth <= len(decisions):
            chain.append(branches[decisions[at].branch]["id"])
            at, depth = decisions[at].parent, depth + 1
        out[branches[d.branch]["id"]] = chain
    return out


def match(new: dict[str, Any], old: dict[str, Any],
          extra_items: Iterable[str] = (),
          retired: Retired | None = None,
          unformatted: dict[str, str] | None = None,
          repeats: tuple[Repeats, Repeats] = ({}, {})) -> IdMap:
    """The ids the new manifest's items, decisions, routes, spans and
    chapters take from the previous manifest `old`, and the chapters of
    `old` that carry over. `extra_items` are item ids outside the
    manifest (items the converter dropped, which the build ledger still
    lists): they keep their ids unless one is taken. `retired` are the
    ids earlier conversions used that `old` lacks: no new id is one.
    `unformatted`: the lines' texts with `%(name)s` fields as written, and
    `repeats` what `old` and `new` read again (match_items)."""
    ids = IdMap()
    retired = retired if retired is not None else Retired()
    extra_items = list(extra_items)
    new_items, old_items = new.get("items", []), old.get("items", [])
    found, loose, moved = match_items(old_items, new_items, unformatted,
                                     repeats)
    ids.reworded = len(loose)
    ids.moved = len(moved)
    old_branches, new_branches = _branches(old), _branches(new)
    old_chapters = [c for c in old.get("chapters", []) if isinstance(c, dict)]
    new_chapters = [c for c in new.get("chapters", []) if isinstance(c, dict)]
    # One space for item, decision and chapter ids: what the previous
    # folder used, and what this one holds, is taken.
    taken = {i["id"] for i in old_items}
    taken.update(b.get("id") for b in old_branches)
    taken.update(c.get("id") for c in old_chapters)
    taken.update(retired.ids)
    via = {new_items[j]["id"]: old_items[i]["id"] for j, i in found.items()}

    def old_item(new_id: Any) -> Any:
        return via.get(new_id) if isinstance(new_id, str) else None

    # Decisions: by `after`, then by the route starts they share.
    def starts(branch: dict[str, Any]) -> set[str]:
        return {r.get("start") for r in branch.get("routes", [])
                if isinstance(r, dict)}

    paired = _pair(new_branches, old_branches,
                   [lambda b: old_item(b.get("after"))],
                   [lambda b: b.get("after")])
    used = set(paired.values())
    for n, branch in enumerate(new_branches):
        if n in paired:
            continue
        mine = {old_item(s) for s in starts(branch)} - {None}
        best, best_count = -1, 0
        for k, other in enumerate(old_branches):
            count = len(mine & starts(other)) if k not in used else 0
            if count > best_count:
                best, best_count = k, count
        if best >= 0:
            paired[n] = best
            used.add(best)

    # Final ids: the matched take the previous ones first, then the rest
    # keep theirs or take a free one.
    keeps: list[tuple[dict[str, str], str, str | None]] = []
    keeps += [(ids.items, i["id"], via.get(i["id"])) for i in new_items]
    keeps += [(ids.decisions, b["id"],
               old_branches[paired[n]]["id"] if n in paired else None)
              for n, b in enumerate(new_branches)]
    chapter_pairs = _pair(
        new_chapters, old_chapters,
        [lambda c: old_item(c.get("start")), lambda c: c.get("label")],
        [lambda c: c.get("start"), lambda c: c.get("label")])
    keeps += [(ids.chapters, c["id"],
               old_chapters[chapter_pairs[n]]["id"]
               if n in chapter_pairs else None)
              for n, c in enumerate(new_chapters)]
    wanted = [(mine, previous) for _t, mine, previous in keeps]
    wanted += [(mine, None) for mine in extra_items]
    tables = [table for table, _m, _p in keeps] \
        + [ids.items] * len(extra_items)
    for table, (mine, _p), final in zip(tables, wanted,
                                        assign(wanted, taken)):
        table[mine] = final

    # Routes and spans, within each decision.
    tallies = ids.tallies
    dropped_routes: dict[str, set[str]] = {}
    for n, branch in enumerate(new_branches):
        new_routes = [r for r in branch.get("routes", [])
                      if isinstance(r, dict)]
        new_spans = [s for _key, _k, s in folder_model.span_entries(branch)
                     if isinstance(s, dict)]
        if n not in paired:
            ids.routes[branch["id"]] = {e["id"]: e["id"]
                                        for e in new_routes + new_spans}
            tallies["routes"].new += len(new_routes)
            tallies["spans"].new += len(new_spans)
            continue
        before = old_branches[paired[n]]
        old_routes = [r for r in before.get("routes", [])
                      if isinstance(r, dict)]
        old_spans = [s for _key, _k, s in folder_model.span_entries(before)
                     if isinstance(s, dict)]
        route_pairs = _pair(
            new_routes, old_routes,
            [lambda r: old_item(r.get("start")),
             lambda r: _text(r.get("label")),
             lambda r: old_item(r.get("end"))],
            [lambda r: r.get("start"), lambda r: _text(r.get("label")),
             lambda r: r.get("end")])
        span_pairs = _pair(
            new_spans, old_spans,
            [lambda s: old_item(s.get("start")),
             lambda s: old_item(s.get("end"))],
            [lambda s: s.get("start"), lambda s: s.get("end")])
        local = [(e["id"], olds[pairs[k]]["id"] if k in pairs else None)
                 for entries, olds, pairs in ((new_routes, old_routes,
                                               route_pairs),
                                              (new_spans, old_spans,
                                               span_pairs))
                 for k, e in enumerate(entries)]
        table = dict(zip(
            [mine for mine, _p in local],
            assign(local, {e.get("id") for e in old_routes + old_spans}
                   | retired.routes.get(before["id"], set()))))
        ids.routes[branch["id"]] = table
        for kind, entries, olds, pairs in (
                ("routes", new_routes, old_routes, route_pairs),
                ("spans", new_spans, old_spans, span_pairs)):
            tallies[kind].matched += len(pairs)
            tallies[kind].new += len(entries) - len(pairs)
            kept = set(pairs.values())
            gone = [e.get("id") for k, e in enumerate(olds)
                    if k not in kept]
            tallies[kind].dropped += [f"{before['id']}/{g}" for g in gone]
            dropped_routes.setdefault(before["id"], set()).update(
                g for g in gone if isinstance(g, str))
    kept_branches = set(paired.values())
    for k, before in enumerate(old_branches):
        if k in kept_branches:
            continue
        for kind, entries in (
                ("routes", before.get("routes", [])),
                ("spans", [s for _key, _k, s
                           in folder_model.span_entries(before)])):
            tallies[kind].dropped += [f"{before.get('id')}/{e.get('id')}"
                                      for e in entries
                                      if isinstance(e, dict)]

    # Counts of items, decisions and chapters.
    reused = set(via.values())
    tallies["items"].matched = len(found)
    tallies["items"].new = len(new_items) - len(found)
    tallies["items"].dropped = [i["id"] for i in old_items
                                if i["id"] not in reused]
    tallies["decisions"].matched = len(paired)
    tallies["decisions"].new = len(new_branches) - len(paired)
    tallies["decisions"].dropped = [b.get("id") for k, b
                                    in enumerate(old_branches)
                                    if k not in kept_branches]
    # The previous folder's other chapters were added there by hand (the
    # converter writes none): each carries over, its id and label as
    # they were, wherever its first item matched (docs/plan.md Phase 61
    # item 15b; Phase 63 item 1 dropped the main-line condition).
    kept_chapters = set(chapter_pairs.values())
    at_new = {old_items[i]["id"]: j for j, i in found.items()}
    for k, chapter in enumerate(old_chapters):
        if k in kept_chapters:
            continue
        start = chapter.get("start")
        if not isinstance(start, str) or start not in at_new:
            ids.chapter_reasons[chapter.get("id")] = (
                f"its first item {start} was dropped")
        else:
            ids.carried.append(dict(chapter))
            kept_chapters.add(k)
    tallies["chapters"].matched = len(chapter_pairs) + len(ids.carried)
    tallies["chapters"].new = len(new_chapters) - len(chapter_pairs)
    tallies["chapters"].dropped = [c.get("id") for k, c
                                   in enumerate(old_chapters)
                                   if k not in kept_chapters]

    # What no later conversion may give out again: the ids retired before
    # and those dropped now, less what the new folder holds.
    holders = set(ids.items.values()) | set(ids.decisions.values()) \
        | set(ids.chapters.values()) | {c.get("id") for c in ids.carried}
    gone_ids = set(retired.ids)
    for kind in ("items", "decisions", "chapters"):
        gone_ids.update(g for g in tallies[kind].dropped
                        if isinstance(g, str))
    ids.retired.ids = gone_ids - holders
    for branch in new_branches:
        final = ids.decisions.get(branch["id"], branch["id"])
        names = (retired.routes.get(final, set())
                 | dropped_routes.get(final, set())) \
            - set(ids.routes[branch["id"]].values())
        if names:
            ids.retired.routes[final] = names

    # What the rewriting needs of the new manifest's nesting.
    ids.then_owner = _then_owners(new)
    enclosing = _enclosing(new)
    named = {b["id"]: b for b in new_branches}
    for branch in new_branches:
        scope: dict[str, str] = {}
        for outer in reversed(enclosing.get(branch["id"], [])):
            spans = {s.get("id") for _key, _k, s
                     in folder_model.span_entries(named[outer])}
            scope.update((k, v) for k, v in ids.routes[outer].items()
                         if k in spans)
        scope.update(ids.routes[branch["id"]])
        ids.scopes[branch["id"]] = scope
    return ids
