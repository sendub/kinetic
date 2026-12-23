"""The coverage report: where every say line of a project ended up
(docs/plan.md Phase 68 item 5; docs/extracting.md, "Coverage of the
script").

Every say statement of the story's code (parser.say_lines: `.rpy` and
decompiled `.rpyc` files, archived ones too, as parsed; Python, screens,
`init` and ATL blocks are no story code) is classed as one of:

- ``placed``: an item shows it (its text, or a part of its text an
  `extend` added), or a decision's prompt is it; the ids that show it.
- ``dropped``: the converter left it out on purpose, by kind
  (DROPPED_KINDS): ``gallery copy`` (an arm of a chain on `_in_replay`
  only a gallery's replay takes), ``dead code`` (no label leads to it:
  after a `jump` or `return`, before a file's first label; in an `if`
  arm no value the script gives takes, reported `if arm never taken`;
  or in a label `config.label_overrides` replaces, Phase 68 item 16c),
  and a literal screen hub's ``refusal``, ``empty visit``, ``repeat``
  and ``other order`` (kinetic_extract.hubs, Phase 68 item 7). The
  other kinds are those later items of the phase drop.
- ``unreached``: the walk stopped short of it, with the label it is in
  and why (UNREACHED_REASONS): for a label the walk did not read, why
  that label (flow.WalkLines: a screen names it, a computed name, an
  object, a loop with no literal entry, Ren'Py's own entry label,
  nothing names it, or another such label leading to it, named as the
  entry); for a line of a label it read, a block the converter does not
  read (an `if` chain not converted, a `while`, a statement not
  converted: the statement), a line the walk did not come to, or one
  past `--max-items`.

The build ledger's `coverage` holds the counts per class and per
reason, each placed line's ids by file and line, and the dropped and
unreached lines as line ranges (`12-30,41`: every say line from 12 to
30, and 41; `7#2` a monologue's third paragraph) grouped by reason, and
for unreached lines by label; the extract summary prints the counts and
`kinetic report` reads them back (report.script_coverage_section).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .parser import FileParse, SayLine, say_key
from .settings import MIGRATION_LABELS

PLACED = "placed"
DROPPED = "dropped"
UNREACHED = "unreached"
CLASSES = (PLACED, DROPPED, UNREACHED)

# Why a line was dropped, in the order reports list them. Later items of
# Phase 68 drop lines of the first kinds (docs/plan.md Phase 68, the
# decision "New content only"); a new kind goes in this list, nowhere
# else.
GRIND = "grind"
EMPTY_VISIT = "empty visit"
REFUSAL = "refusal"
REPEAT = "repeat"
# A branch an any-order set laid out in one order does not take (a line
# about a scene that order plays later; docs/plan.md Phase 68 item 7).
OTHER_ORDER = "other order"
LOSING_OUTCOME = "losing outcome"
SETTING = "setting"
GALLERY_COPY = "gallery copy"
SAVE_MIGRATION = "save migration"
# A line the hints file leaves out: a scene dropped, an outcome not
# taken, a version dropped, a choice the branch rule does not take
# (docs/plan.md Phase 68 item 13).
HINTS = "hints"
DEAD_CODE = "dead code"
DROPPED_KINDS = (GRIND, EMPTY_VISIT, REFUSAL, REPEAT, OTHER_ORDER,
                 LOSING_OUTCOME, SETTING, HINTS, GALLERY_COPY,
                 SAVE_MIGRATION, DEAD_CODE)

# Why the walk stopped short of a line, in the order reports list them.
SCREEN_ACTION = "screen action"
COMPUTED_NAME = "computed name"
LOOP = "loop with no literal entry"
OBJECT = "object"
ENTRY = "entry label"
NO_JUMP = "nothing jumps to it"
NOT_WALKED_LABEL = "not walked"
BLOCK_NOT_READ = "block not read"
PAST_MAX_ITEMS = "past --max-items"
# A scene of a hub the simulation by story day never played: its gate
# never held (docs/plan.md Phase 68 item 9).
GATE = "gate never held"
# A line the walk read that no item shows, for no reason above: none in
# the corpus survey of the phase; kept so no line goes uncounted.
READ_NOT_PLACED = "read, not placed"
UNREACHED_REASONS = (SCREEN_ACTION, COMPUTED_NAME, LOOP, OBJECT, ENTRY,
                     NO_JUMP, NOT_WALKED_LABEL, BLOCK_NOT_READ, GATE,
                     PAST_MAX_ITEMS, READ_NOT_PLACED)


@dataclass
class Coverage:
    """The classes of a run's say lines (``build``); ``ledger()`` is the
    build ledger's `coverage`, ``summary()`` the extract summary's
    lines."""

    # file -> say key part after the file ("12", "12#1") -> ids.
    placed: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    # kind -> file -> (say key, its place among the file's say lines),
    # in line order.
    dropped: dict[str, dict[str, list[tuple[str, int]]]] = field(
        default_factory=dict)
    # (label, label source, reason, entry, block source, block statement)
    # -> (say key, place) of the label's file, in line order.
    unreached: dict[tuple[Any, ...], list[tuple[str, int]]] = field(
        default_factory=dict)

    def counts(self) -> dict[str, Any]:
        placed = sum(len(lines) for lines in self.placed.values())
        dropped = {kind: sum(len(keys) for keys in self.dropped[kind]
                             .values())
                   for kind in DROPPED_KINDS if kind in self.dropped}
        unreached: dict[str, int] = {}
        for entry, keys in self.unreached.items():
            unreached[entry[2]] = unreached.get(entry[2], 0) + len(keys)
        unreached = {reason: unreached[reason]
                     for reason in UNREACHED_REASONS if reason in unreached}
        total = placed + sum(dropped.values()) + sum(unreached.values())
        return {"sayLines": total, PLACED: placed,
                DROPPED: sum(dropped.values()),
                UNREACHED: sum(unreached.values()),
                "droppedBy": dropped, "unreachedBy": unreached}

    def ledger(self) -> dict[str, Any]:
        entries = []
        for (label, source, reason, entry, at, statement), keys in \
                self.unreached.items():
            one: dict[str, Any] = {"label": label, "source": source,
                                   "reason": reason}
            if entry is not None:
                one["entry"] = entry
            if at is not None:
                one["at"] = at
                one["statement"] = statement
            one["file"] = _file(keys[0][0])
            one["count"] = len(keys)
            one["lines"] = line_ranges(keys)
            entries.append(one)
        return {
            **self.counts(),
            "placedLines": {file: {line: " ".join(ids)
                                   for line, ids in lines.items()}
                            for file, lines in self.placed.items()},
            "droppedLines": {kind: {file: line_ranges(keys)
                                    for file, keys in files.items()}
                             for kind in DROPPED_KINDS
                             if (files := self.dropped.get(kind))},
            "unreachedLines": entries,
        }

    def summary(self) -> list[str]:
        return summary_lines(self.counts())


def summary_lines(counts: dict[str, Any]) -> list[str]:
    """The extract summary's lines for `coverage` counts (Coverage.
    counts; kinetic report prints the same)."""
    def by(reasons: dict[str, int]) -> str:
        return (" (" + ", ".join(f"{reason} {n}"
                                 for reason, n in reasons.items()) + ")"
                if reasons else "")

    return [
        f"coverage: {counts['sayLines']} say lines: placed "
        f"{counts[PLACED]}, dropped {counts[DROPPED]}, unreached "
        f"{counts[UNREACHED]}",
        f"coverage: dropped {counts[DROPPED]}{by(counts['droppedBy'])}",
        f"coverage: unreached {counts[UNREACHED]}"
        f"{by(counts['unreachedBy'])}",
    ]


def _file(key: str) -> str:
    return key.rsplit(":", 1)[0]


def _line_part(key: str) -> str:
    return key.rsplit(":", 1)[1]


def line_ranges(keys: list[tuple[str, int]]) -> str:
    """Say keys of one file with their places among the file's say
    lines, in order, as `12-30,41,7#2`: a run of keys next to each other
    among the file's say lines is written as its first and last key's
    line part (`7#2`: a monologue's third paragraph), one key alone as
    its own; the run holds every say line from the first to the last."""
    out: list[str] = []
    start = last = None
    for key, at in keys:
        if last is not None and at == last[1] + 1:
            last = (key, at)
            continue
        if start is not None:
            out.append(_run(start[0], last[0]))
        start = last = (key, at)
    if start is not None:
        out.append(_run(start[0], last[0]))
    return ",".join(out)


def _run(first: str, last: str) -> str:
    a, b = _line_part(first), _line_part(last)
    return a if a == b else f"{a}-{b}"


def placed_ids(records: list[Any], prompts: list[tuple[str, str]]
               ) -> dict[str, list[str]]:
    """Say key -> the ids showing it: each item record's text parts (the
    line and its `extend`s; ``records`` the items kept), then each
    decision prompt ``(caption say key, decision id)``."""
    out: dict[str, list[str]] = {}
    for record in records:
        keys = [key for key, _text in record.text_parts] or (
            [record.text_source] if record.text_source else [])
        for key in keys:
            ids = out.setdefault(key, [])
            if record.item["id"] not in ids:
                ids.append(record.item["id"])
    for key, decision in prompts:
        ids = out.setdefault(key, [])
        if decision not in ids:
            ids.append(decision)
    return out


def prompt_keys(parses: list[tuple[str, FileParse]],
                decisions: dict[int, str]) -> list[tuple[str, str]]:
    """``(caption say key, decision id)`` for each menu of ``parses``
    whose decision (``decisions``, by id() of its MenuRecord) shows its
    caption line as the prompt."""
    out: list[tuple[str, str]] = []
    for _rel, parsed in parses:
        for record in parsed.menus:
            decision = decisions.get(id(record))
            if decision is not None and record.prompt \
                    and not record.prompt_defaulted and record.caption_source:
                out.append((say_key(record.caption_source), decision))
    return out


def build(coverage: Coverage, parses: list[tuple[str, FileParse]],
          lines: Any, placed: dict[str, list[str]], prefix: str = "",
          max_items: int | None = None) -> None:
    """Class one project's say lines into ``coverage``: ``parses`` its
    files (their unprefixed names in the say keys), ``lines`` its walk's
    flow.WalkLines (None for a file-order walk), ``placed`` placed_ids,
    ``prefix`` its `epN:` in a game of several projects and
    ``max_items`` the run's --max-items."""
    copies = _copies(parses, lines, placed)
    for _rel, parsed in parses:
        reports: dict[str, list[Any]] = {}
        for report in parsed.reports:
            source = report.source[len(prefix):] if prefix \
                and report.source.startswith(prefix) else report.source
            reports.setdefault(source, []).append(report)
        for at, say in enumerate(parsed.say_lines):
            _class_one(coverage, say, at, parsed, lines, placed, prefix,
                       reports, max_items, copies)


def _copies(parses: list[tuple[str, FileParse]], lines: Any,
            placed: dict[str, list[str]]) -> frozenset[str]:
    """The gallery's copies whose originals the story reaches
    (parser.Gallery.copies, docs/plan.md Phase 68 item 16c): an original
    is reached when the walk read its label or an item shows one of its
    lines (a scene a hub's layout laid out under labels of its own).
    Every copy found for a file-order walk."""
    if not parses:
        return frozenset()
    facts = parses[0][1].gallery
    if not (facts.fixed or facts.needs):
        # None found, or a parse that names its copies alone.
        return parses[0][1].gallery_labels
    if lines is None or not lines.sources:
        return facts.copies()
    reached = set(lines.reached)
    reached.update(say.label.split(".")[0] for _rel, parsed in parses
                   for say in parsed.say_lines
                   if say.label is not None and say.key in placed)
    return facts.copies(reached)


def _class_one(coverage: Coverage, say: SayLine, at: int,
               parsed: FileParse, lines: Any,
               placed: dict[str, list[str]], prefix: str,
               reports: dict[str, list[Any]], max_items: int | None,
               copies: frozenset[str]) -> None:
    key = prefix + say.key
    file, part = _file(key), _line_part(key)
    ids = placed.get(say.key)
    if ids:
        coverage.placed.setdefault(file, {})[part] = ids
        return
    if say.replay_only:
        _drop(coverage, GALLERY_COPY, file, (key, at))
        return
    if say.hinted:
        _drop(coverage, HINTS, file, (key, at))
        return
    if say.setting_only:
        # An arm a settled setting rules out (kinetic_extract.settings,
        # docs/plan.md Phase 68 item 12).
        _drop(coverage, SETTING, file, (key, at))
        return
    hub_kind = getattr(parsed, "hub_drops", {}).get(say.key)
    if hub_kind is not None:
        # A visit or branch a literal screen hub's layout leaves out
        # (kinetic_extract.hubs, docs/plan.md Phase 68 item 7).
        _drop(coverage, hub_kind, file, (key, at))
        return
    gate = getattr(parsed, "hub_unreached", {}).get(say.key)
    if gate is not None:
        # A scene the simulation by story day never played (kinetic_
        # extract.simulation, docs/plan.md Phase 68 item 9): the scene
        # and its gate.
        label, scene, test = gate
        source = (prefix + lines.sources[label]
                  if label in lines.sources else None)
        coverage.unreached.setdefault(
            (label, source, GATE, None,
             prefix + scene if scene else None, test),
            []).append((key, at))
        return
    fact = lines.says.get(say.key)
    held = fact
    if fact is None:
        # A line the program does not hold: where its innermost block is.
        rel = parsed.relname
        held = next((lines.steps[f"{rel}:{line}"]
                     for line in reversed(say.blocks)
                     if f"{rel}:{line}" in lines.steps), None)
    label = say.label if held is None or say.label is not None else held[2]
    # A file-order walk (no label start) reads every file from its top.
    in_labels = bool(lines.sources)
    if held is not None and not held[1] \
            or label is None and fact is None and in_labels:
        _drop(coverage, DEAD_CODE, file, (key, at))
        return
    source = (prefix + lines.sources[label]
              if label in lines.sources else None)
    if label in lines.unreached:
        reason, entry = lines.unreached[label]
        if (entry or label) in getattr(parsed, "replaced_labels", ()):
            # A label `config.label_overrides` replaces: every jump and
            # call naming it plays another (docs/plan.md Phase 68 item
            # 16c), and nothing falls into it; or a label only such a
            # label leads to.
            kind: str | None = DEAD_CODE
        else:
            kind = _left_out(label, entry, copies)
        if kind is not None:
            _drop(coverage, kind, file, (key, at))
            return
        coverage.unreached.setdefault(
            (label, source, reason, entry, None, None), []).append((key, at))
        return
    if fact is None:
        block, statement = _block(say, parsed, reports)
        if block is DEAD_ARM:
            _drop(coverage, DEAD_CODE, file, (key, at))
            return
        coverage.unreached.setdefault(
            (label, source, BLOCK_NOT_READ, None,
             prefix + block if block else None, statement),
            []).append((key, at))
        return
    reason = (((READ_NOT_PLACED if max_items is None else PAST_MAX_ITEMS)
               if fact[0] else NOT_WALKED_LABEL))
    coverage.unreached.setdefault(
        (label, source, reason, None, None, None), []).append((key, at))


def _left_out(label: str, entry: str | None, gallery: frozenset[str]
              ) -> str | None:
    """The kind a label the walk does not reach is left out as
    (docs/plan.md Phase 68 item 12): ``gallery copy`` for a copy of a
    scene only a gallery replays (``gallery``, parser.Gallery.copies:
    one whose original the walk reached, item 16c) and ``save
    migration`` for Ren'Py's `after_load`, and for a label only such a
    label leads to (``entry``); else None."""
    for name in (label, entry):
        if name is None:
            continue
        top = name.split(".")[0]
        if top in gallery:
            return GALLERY_COPY
        if top in MIGRATION_LABELS:
            return SAVE_MIGRATION
    return None


def _drop(coverage: Coverage, kind: str, file: str,
          key: tuple[str, int]) -> None:
    coverage.dropped.setdefault(kind, {}).setdefault(file, []).append(key)


# _block's answer for a line in an `if` arm the converter found no
# value takes (conditions: `if arm never taken`): dead code.
DEAD_ARM = object()
NEVER_TAKEN = "if arm never taken"


def _block(say: SayLine, parsed: FileParse, reports: dict[str, list[Any]]
           ) -> tuple[Any, str | None]:
    """The block a line the statement walk did not read is in: DEAD_ARM
    when one of its blocks is an `if` arm never taken, else its
    innermost block the walk reported (an `if` chain not converted, at
    its `if` line, a `while`, a statement not converted), else its
    innermost block; ``(source, statement)`` (the statement None when
    not reported), ``(None, None)`` for a line in no block."""
    rel = parsed.relname
    found: tuple[str, str] | None = None
    for line in say.blocks:
        for at in (line, parsed.arm_heads.get(line)):
            if at is None:
                continue
            for report in reports.get(f"{rel}:{at}", []):
                if at == line and report.reason.startswith(NEVER_TAKEN):
                    return DEAD_ARM, None
                found = (f"{rel}:{at}", report.statement)
    if found is not None:
        return found
    if say.blocks:
        return f"{rel}:{say.blocks[-1]}", None
    return None, None
