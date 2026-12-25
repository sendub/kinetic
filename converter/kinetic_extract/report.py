"""`kinetic report <folder>`: what a game folder holds, as text an agent
can read in place of looking at the screen (docs/plan.md Phase 57 item
5; CREATE.md, "Checking a conversion: kinetic report").

Usage:

    kinetic report <folder> [--json]

The report has these sections, each in the text output and as a key of
the `--json` object:

- `timing`: reading time with auto-forward at the player's default
  settings, by the hold rule of docs/content-format.md "Timing": each
  item holds `max(minHoldMs, shown code points * msPerChar * factor /
  readingSpeed)` with minHoldMs 1500, msPerChar 60 and readingSpeed 1,
  the code points counted after the text tags are read (text_tags), the
  factor the player's for the manifest's `language` (2.85 Simplified and
  2.82 Traditional Chinese, 2.17 Japanese, 1.96 Korean, else 1). An
  animation, or a video, holds at least its loops (a loop its
  `frameSeconds` summed, else its frames over `fps`) or passes unless a
  `text` item follows it (a chain, which advances on text holds alone; a
  picture with `carries: false` starts none);
  the last line of a video's chain waits out its `minPlaySeconds`; an
  item's recorded voice line (`audio.voice`) holds it while it plays; a
  timed item (`moveOn`, docs/content-format.md "Timing", since 1.21.0)
  holds its own time alone: its seconds, or with `"media"` its loops or
  passes. A figure (`items`, `ms`) holding timed items also counts them
  and their time (`timedItems`, `timedMs`, absent with none), which the
  text adds in brackets, `(12 timed, 0.5 s)`.
  Choice screens, transitions, generated voices and translations are
  not counted. The figures: every item a reading from the opening shows
  once (what Play all routes reads), the shortest reading from the
  opening to an ending (each decision's shortest way on, or a route that
  ends the story; a pure choice plays all its routes; a route with
  `then` goes on through its shared span, docs/content-format.md
  "Branches", and a between-only span plays between each two routes of
  its pure choice), the main line (shown items in no route and no shared
  span), each route of each decision (its shown items, nested decisions'
  routes included, and with `then` its span's; a route going back to an
  enclosing decision, `returnTo`, which the shortest reading never takes
  and Play all routes takes only without `filler`, counts its own items,
  names that decision in `returnTo`, None on any other, and says in
  `filler` whether it is marked so) and each decision's shared
  spans (the routes reaching each named), with the items no reading
  reaches counted apart. A span's items count once in the total, however
  many routes reach it. With `chapters` (docs/content-format.md,
  "Chapters"), each chapter the player shows, wherever it starts, in
  story order, with the items a reading from the opening shows from its
  start up to the next chapter's in array order (routes included, so a
  chapter inside one route runs on over the routes after it in the
  array), and those before the first chapter
  (`beforeChapters`, None without chapters); with malformed branches
  the chapters are listed without figures.
- `stopsWithNoLine`: each item the reader presses a key on with no line
  on screen (docs/plan.md Phase 67 item 11; CREATE.md, "Checking a
  conversion: kinetic report"): an item of any type with no non-empty
  `text` and no `moveOn`, in item order, with its `id` and `type`, the
  `decision` and the `route` or shared `span` holding it (the narrowest;
  all None on the main line) and `lineBefore`, the nearest item with a
  line on the path back (`id`, `speaker`, its shown `text` on one line;
  None at the start): a route's first item goes back to its decision's
  `after` item, a shared span's first item to the end of the first
  route (else span) whose `then` names it, a join (`continueAt`) to its
  continuing route's end, and any other item to the one before it in the
  array. `counts` has each type's count (`image`, `animation`, `video`,
  `text`). The text names the first 20 and counts the rest.
- `picturedDecisions`: how many decisions have a route with a picture on
  its choice row (docs/content-format.md, "Branches"); each route of
  `timing` names its `picture` (None without one), and the text names
  it on the route's line.
- `speakers`: lines (items with text) per speaker, the narration count,
  and pairs of names that differ only in text tags, case or spacing or
  by one letter (an edit distance of 1, a digit for a digit excepted,
  since `Guard 1` and `Guard 2` are meant), often a typo or a
  mis-extracted speaker; the last three are read on the names as shown.
- `characters`: the `characters` entries, how many set each colour, the
  entries no speaker uses and the speakers with lines but no entry.
- `transitions`: picture items (image, animation, video) with a dissolve,
  a fade, another kind or an array of transitions (`other`, named in the
  text only when there are any), or none (a cut), and `noCarry`, those that do not carry on
  (`carries: false`: the lines after them show the picture before them,
  docs/content-format.md "Text items"), named in the text only when
  there are any.
- `layers`: the image, animation and video items with `layers`
  (docs/content-format.md, "Layered pictures": the converter's sprites
  over a scene, a video or an animation), the text items with them
  (`lines`, "Sprites over the reader's picture"), the layers
  they draw in all and the distinct files those name; the text report
  adds a `Layered pictures:` line under the transitions when there are
  any.
- `motion`: the image, animation and video items with a `motion` of
  their own (docs/content-format.md, "Motion"), the layers with one (a
  text item's sprites among them), and of those the motions that go on
  for ever (a track with `repeat: true`) and those with `leave` tracks;
  the text report adds a `Motion:` line under the layered pictures when
  there are any.
- `shakes`: the items with a `shake` (docs/content-format.md, "Shakes":
  a converter's `hpunch`, `vpunch` and other screen shakes), of those
  the text items (`lines`: a line with no picture change), and how many
  move along a wave (`wave`) or a path (`path`); the text report adds a
  `Shakes:` line under the motion when there are any.
- `textTags`: each text tag problem (text_tags: an unknown tag, an
  unclosed or crossed one, a closer with nothing open, a `{` that never
  ends, a pause with no time in seconds, and `whole-pause`, a tag that
  paces a line in a prompt or a route label, which shows whole) in item
  texts, prompts, route labels and the listed language files' texts,
  where it is.
- `unknownTextTags`: each unknown tag's name (a game's custom tag the
  converter kept as written, or a typo) with the texts holding it, the
  most first (docs/plan.md Phase 64 item 13); the text report lists them
  under the text tag problems, `{shake}: 12 texts`.
- `unusedFiles`: files in the folder nothing references: no item's file,
  frame or poster, no route's picture, no track, voice clip or recorded line (nor its
  `.js` script), no listed language file or its script. The player's
  and the tools' own files are not listed: index.html, app.js,
  manifest.json, manifest.js, the schema copies, the build and media
  ledgers, the apps (`*.app`, `*.exe`), licence and readme files at the
  top, and hidden and system files.
- `longestLines`: the 20 longest lines by shown code points, with id,
  speaker, length and their first 60 characters.
- `coverage`: each listed language's translation coverage, computed
  by the validator's own code (validate_content.language_coverage, the
  same object `kinetic validate --json` prints): for each language
  whose file loads, the base language left out, its base strings, the
  translated ones, the missing rest, the stale (translated from an
  earlier base text), unchecked (no `from`) and long (an item text over
  1.5 times its base or the game's longest base text) ones among the
  translated, and the percentage, rounded down to 0.1. `{}` for a folder
  without languages, whose text report leaves the section out; a listed
  language whose file does not load reads `no readable lang/<tag>.json`
  there. The top-level `language` and `languages` keys hold the base
  language and the listed tags.
- `pictures`: for each listed language whose file reads, how many of
  the manifest's picture paths (image files, animation frames, video
  posters and last frames, route pictures) its `files` replaces (`replaced`), of how
  many (`pictures`); docs/content-format.md, "Per-language pictures".
  The text report adds a `pictures replaced: N of M` line under a
  language's coverage when it replaces any.

- `conditions`: each decision the converter made from an `if` chain
  (docs/extracting.md, "Conditions"), from the folder's build ledger
  (`build-ledger.json`, its `conditions`) for the decisions the manifest
  still has: its id, the chain's source and heads as written, its kind
  (`follows`, `ranges` or `words`), the decision it follows, the
  decisions inside that one whose picks its `when` paths read too
  (`followsThrough`, docs/content-format.md, "Branches"; `[]` for none,
  and for a ledger from before 1.16.0), its route labels, and the
  languages whose words fell back to English (`[]` for a folder without
  a ledger or such decisions). The text report says "follows D through
  N" for such a decision.
- `likelyDeadEnds`: each route that is the case an `if` chain with no
  `else` leaves over and that ends the story with no line of its own
  (docs/plan.md Phase 69 item 5c; docs/extracting.md, "Conditions"), often
  a value the author's tests forgot, or one the game never gives: from
  the build ledger's `likelyDeadEnds` for the decisions the manifest still
  has, its `decision`, `route` and `label`, the chain's `source` and heads
  as written (`condition`) and `why` the converter cannot leave the case
  out (`[]` as `conditions`). The text report lists them only when there
  are any.
- `screenChoices`: each decision the converter made from a choice on a
  screen (docs/extracting.md, "Choices made on a screen"), from the
  build ledger's `screenChoices` for the decisions the manifest still
  has: its id, the `call screen` line's source, the screen and its
  source, the `if` chain's source, the prompt line's source (null for
  the converter's words) and per route its id, label, where the label
  came from (`names`, `text`, `value`), the values returned and its
  picture (`[]` as `conditions`).
- `followFirst`: each "which path to follow first" menu the converter
  made a pure choice (docs/extracting.md, "Which path to follow
  first"), from the build ledger's `followFirst` for the decisions the
  manifest still has: its id, the menu's source, its routes (the
  storylines), the sources of the `if` chains they ended in, the join's
  label, the item the choice closes onto and the between-only span of
  its scene between storylines (`between`, null for none; `[]` as
  `conditions`).
- `followFirstNearMisses`: each menu that looks like a "which path to
  follow first" menu but failed a later condition of the shape, from
  the build ledger's `followFirstNearMisses`: the decision it became
  (null when it stayed linear or the manifest no longer has it), the
  menu's source, the condition it failed and where it first failed
  (`[]` as `conditions`).
- `timerLoops`: each loop only a shown screen's `timer` ends, which the
  converter reads once and goes on where the timer's action jumps
  (docs/plan.md Phase 68 item 1; docs/extracting.md, "Loops a screen's
  timer ends"), from the build ledger's `timerLoops`: the `jump` closing
  the loop (`source`, `statement`) and its label (`loop`), the
  `screen`, where it is shown (`shown`), its timer (`timer`,
  `timerStatement`), the label the timer jumps to (`goesTo`), the
  menus whose routes read the loop and the screen's `timer` and `text`
  lines, which are not converted (`notConverted`; `[]` for a folder
  without a ledger or such loops). The text report lists them only
  when there are any.
- `timedChoices`: each menu that gained a timed choice's time-out
  route, the route a reader who lets a shown countdown run out takes
  (docs/plan.md Phase 68 item 1b; docs/extracting.md, "A timed choice's
  time-out"), from the build ledger's `timedChoices`: the menu
  (`source`), the `decision` it became (null when it stayed linear),
  the `screen`, where it is shown (`shown`), its timer (`timer`,
  `timerStatement`), the label the time-out goes to (`goesTo`), the
  variable that named it (`variable`, null for a literal) and the
  screen's `timer` and `text` lines, which are not converted
  (`notConverted`; `[]` for a folder without a ledger or such menus).
  The text report lists them only when there are any.
- `settings`: each setting the converter settled (docs/plan.md Phase
  68 items 12 and 13; docs/extracting.md, "Settings, galleries and save
  migration"), from the build ledger's `settings`: its `name`, `value`,
  `kind` and `why`, the say lines it hid (`hid`) and the first 20
  places it changed (`places`: `source`, `statement`, `what`); `[]` for
  a folder without a ledger or settings. The text report names each
  setting's first five places.
- `hints`: the build ledger's `hints` (docs/extracting.md, "Free-roam
  games: the hints file"): the keys the hints file gave (`keys`), the
  adapter and interleaving in force and what the run did with each key
  (`applied`), and the worlds a hint keeps from being laid out
  (`keptWorlds`: each one's `hub` and `source`, the `hints` and the
  `reason`), absent when there are none; None for a run without a hints
  file. The text report counts what each key applied to and names each
  such world.
- `scriptCoverage`: where the converter left every say line of the
  game's scripts (docs/plan.md Phase 68 item 5; docs/extracting.md,
  "Coverage of the script"), from the build ledger's `coverage`: the
  say lines (`sayLines`), those `placed`, `dropped` and `unreached`,
  the dropped by kind (`droppedBy`) and the unreached by reason
  (`unreachedBy`), and `unreachedLabels`, each label with lines not
  reached, the most first: its `label`, `source`, `reason`, the label
  the reason comes from (`entry`, None for its own) and its `lines`
  (None for a folder whose ledger has none, which the text report
  leaves out). The text report names the first ten labels.
- `converterWords`: each place the story shows the converter's own
  words, from the build ledger's `converterWords` for the decisions and
  items the manifest still has: its `kind`, `prompt` (a decision's
  prompt for a menu with no caption, `What happens next?`), `label` (a
  decision's route labels for conditional choices, its `routes` so
  labelled), `timeout` (a timed choice's time-out route, `(Let the
  time run out)`, its `routes`; Phase 68 item 1b) or `line` (a line
  before a decision saying a choice follows, or a time-out route's
  label when it reads nothing of its own, with its `text`), its
  `decision` or `item` id, its source,
  and the languages (base and language files) whose words are English
  because the converter's catalogue lacks them (docs/plan.md Phase 60
  items 9o3b, 9o3d; `[]` as `conditions`). The text report counts each
  kind, and names, per such language and kind, the first ten,
  `conditions`' English words among them.

- `interpolations`: the `[name]` fields the converter kept as written
  because it does not know the value where the text shows (docs/plan.md
  Phase 60 item 9q; docs/extracting.md, "Variables in text"), from the
  build ledger's `interpolations` for the items and decisions the
  manifest still has: `kept`, the fields kept, and `expressions`, each
  field's expression (`mc_name`, `persistent.name`, `p.name`) with its
  count, its count per kind (`line`, `speaker`, `prompt`, `label`), why
  the converter does not know it (the first reason met) and the first
  items or decisions that show it, the most kept first (`{"kept": 0,
  "expressions": []}` for a folder without a ledger or such fields).
  `kinetic extract --values FILE` gives values for them.
- `autoVoice`: the voice files the game's `config.auto_voice` pattern
  names (docs/plan.md Phase 63 item 11; docs/extracting.md, "Auto-voice
  files"), from the build ledger's `autoVoice`: the `pattern`, where it
  is set (`source`), `used` (true, or `off` with `--no-auto-voice`,
  `notLiteral`, `notFilled`) and, when used, `base` (the lines with no
  voice statement of their own and an identifier, those `matched` to a
  file, `missing`, `notShipped`, and the lines with a voice statement of
  their own, `explicit`) and per language with a file the same counts,
  `own` being its own recordings (None for a folder whose ledger has
  none). The text report counts matched and missing per language.

Where a decision the player keeps breaks the span rules of
docs/content-format.md "Branches" (a route not after its `after` item,
two of its routes overlapping, a `continueAt` not after every route
end; the validator reports each as a problem), there is no well-defined
reading: `timing` lists those problems as `branchProblems` in place of
its figures, and the rest of the report is as ever. Entries the player
drops play as plain items and change nothing here.

Exit codes: 0 when the report ran, whatever it found (its findings are
information, not failures); 1 when it ran but the branches are
malformed, so the timing is missing; 2 for bad arguments, or a folder
without a readable manifest.json (or manifest.js).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import textwrap
from pathlib import Path
from typing import Any

from kinetic_extract import (
    audio_format,
    conditions,
    fill,
    folder_model,
    language_file,
    text_tags,
    validate_content,
)
from kinetic_extract import hints as hints_mod
from kinetic_extract.folder_model import (
    LAYERED_TYPES,
    Decision,
    audio_tracks,
    filler_items,
    iter_media_paths,
    layer_pictures,
    move_on,
    resolve_chapters,
    resolve_decisions,
    scripted_files,
    shown_by_play_all,
    span_chain,
    span_problems,
    walk_layers,
)
from kinetic_extract.schema_copy import COPY_NAMES
from kinetic_extract.version import kinetic_version

MANIFEST_NAME = "manifest.json"
SHIM_NAME = "manifest.js"
SHIM_PREFIX = "window.KINETIC_MANIFEST = "

# The player's default timing settings (docs/content-format.md, "Timing").
MIN_HOLD_MS = 1500
MS_PER_CHAR = 60
READING_SPEED = 1.0
# The player's reading-time factors (player/src/i18n/languages.ts).
READING_FACTORS = {"zh-Hans": 2.85, "zh-Hant": 2.82, "ja": 2.17, "ko": 1.96}
# Regions whose Chinese is written in Traditional characters.
HANT_REGIONS = frozenset({"TW", "HK", "MO"})

LONGEST_COUNT = 20
LONGEST_START = 60
# How many stops with no line the text report names (the JSON report
# has every one).
STOPS_NAMED = 20
# The decisions or items the text report names per language and kind
# whose converter words are English (the JSON report has every one).
ENGLISH_NAMED = 10
# How many kept interpolations' expressions the text report names, and
# its words for each kind, in its order.
INTERPOLATIONS_NAMED = 20
INTERPOLATION_KINDS = (("line", "lines"), ("speaker", "speakers"),
                       ("prompt", "prompts"), ("label", "labels"))
# How many labels with unreached lines the text report names, the most
# lines first (the JSON report has every one).
COVERAGE_LABELS_NAMED = 10
# The kinds of converter words, as the text report names them, in its
# order: the ledger's `converterWords` kinds, then `conditions`.
WORD_KINDS = (("prompt", "default prompts"), ("label", "choice labels"),
              ("timeout", "time-out labels"), ("line", "lines"),
              ("condition", "conditions"))

# Files at the folder's top that belong to the player or the tools, not
# the story: the bundle, the manifest and its shim, the schema copies and
# the ledgers (docs/content-format.md, "Folder layout").
OWN_FILES = frozenset({
    "index.html", "app.js", MANIFEST_NAME, SHIM_NAME, *COPY_NAMES,
    "build-ledger.json", "media-ledger.json",
})
# Licence and readme files at the top, any case and extension.
OWN_PREFIXES = ("license", "licence", "copying", "notice", "readme")
# Files an operating system leaves in folders.
SYSTEM_FILES = frozenset({"thumbs.db", "desktop.ini"})

PICTURE_TYPES = ("image", "animation", "video")


class ReportError(Exception):
    """The folder cannot be reported on (exit 2)."""


# ---------------------------------------------------------------------------
# Reading the folder
# ---------------------------------------------------------------------------

def read_manifest(folder: Path) -> dict[str, Any]:
    """The folder's manifest: manifest.json, else the JSON manifest.js
    embeds. Raises ReportError when neither reads as a JSON object."""
    if not folder.is_dir():
        raise ReportError(f"{folder} is not a folder")
    json_path, shim_path = folder / MANIFEST_NAME, folder / SHIM_NAME
    try:
        if json_path.is_file():
            data = json.loads(json_path.read_text(encoding="utf-8"))
        elif shim_path.is_file():
            text = shim_path.read_text(encoding="utf-8").strip()
            if not text.startswith(SHIM_PREFIX):
                raise ReportError(f"{shim_path} does not start with "
                                  f"{SHIM_PREFIX.strip()!r}")
            data = json.loads(text[len(SHIM_PREFIX):].rstrip(";"))
        else:
            raise ReportError(f"{folder} has no {MANIFEST_NAME} or "
                              f"{SHIM_NAME}")
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise ReportError(f"cannot read the manifest in {folder}: {exc}") \
            from exc
    if not isinstance(data, dict):
        raise ReportError(f"the manifest in {folder} is not a JSON object")
    return data


def _items(manifest: dict[str, Any]) -> list[Any]:
    items = manifest.get("items")
    return items if isinstance(items, list) else []


def _str(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _num(obj: dict[str, Any], key: str, default: float | None
         ) -> float | None:
    value = obj.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return value


def _item_id(item: Any, index: int) -> str:
    found = item.get("id") if isinstance(item, dict) else None
    return found if isinstance(found, str) else f"items[{index}]"


def _has_text(item: Any) -> bool:
    text = item.get("text") if isinstance(item, dict) else None
    return isinstance(text, str) and text.strip() != ""


def _listed_languages(manifest: dict[str, Any]) -> list[str]:
    tags = manifest.get("languages")
    return [tag for tag in (tags if isinstance(tags, list) else [])
            if isinstance(tag, str)
            and language_file.canonical_tag(tag) == tag]


def _language_files(folder: Path, manifest: dict[str, Any]
                    ) -> list[tuple[str, dict[str, Any]]]:
    """(tag, data) for each listed language file that reads as an
    object."""
    out = []
    for tag in _listed_languages(manifest):
        try:
            data = json.loads((folder / language_file.json_path(tag))
                              .read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError):
            continue
        if isinstance(data, dict):
            out.append((tag, data))
    return out


# ---------------------------------------------------------------------------
# Reading time
# ---------------------------------------------------------------------------

def reading_factor(tag: str) -> float:
    """The player's reading-time factor for a language tag: Chinese reads
    as Simplified unless its script or region says Traditional."""
    parts = tag.split("-")
    language = parts[0].lower()
    if language == "zh":
        hant = "Hant" in parts[1:] or any(part.upper() in HANT_REGIONS
                                          for part in parts[1:])
        return READING_FACTORS["zh-Hant" if hant else "zh-Hans"]
    return READING_FACTORS.get(language, 1.0)


def text_hold_ms(text: Any, factor: float = 1.0) -> float:
    """The hold of an item's text: max(minHoldMs, shown code points *
    msPerChar * factor / readingSpeed); minHoldMs with no text. A line in
    parts holds for each (`part_holds`)."""
    before, last = part_holds(text, factor)
    return before + last


def _length_hold_ms(shown: int, factor: float) -> float:
    if shown == 0:
        return MIN_HOLD_MS
    return max(MIN_HOLD_MS, shown * MS_PER_CHAR * factor / READING_SPEED)


def part_hold_list(text: str, factor: float = 1.0) -> list[float]:
    """The hold of each part of a line shown in parts (docs/content-
    format.md, "Text tags" and "Timing"), in order, as the player's
    auto-forward holds them: a part timed by `{w=N}` or `{p=N}` its N
    seconds, any other its text hold, of the code points no hold before
    it counted (`text_tags.held_length`). docs/part-holds.json holds this
    and the player's machine to the same cases."""
    line = text_tags.parts(text)
    return [part.wait * 1000 if isinstance(part.wait, float)
            else _length_hold_ms(text_tags.held_length(line, k), factor)
            for k, part in enumerate(line)]


def part_holds(text: Any, factor: float = 1.0) -> tuple[float, float]:
    """The holds of a line shown in parts (`part_hold_list`): the parts
    before the last together, and the last. A line of one part is (0, its
    text hold)."""
    if not isinstance(text, str):
        return 0.0, MIN_HOLD_MS
    holds = part_hold_list(text, factor)
    return sum(holds[:-1]), holds[-1]


def animation_loop_ms(item: dict[str, Any]) -> float:
    """An animation's loops in ms: the sum of its `frameSeconds` when
    they fit its frames (one number above 0 each, as the player reads
    them), else len(frames) / fps, times `loopCount`
    (docs/content-format.md, "Timing")."""
    frames = item.get("frames")
    fps = _num(item, "fps", 0) or 0
    loops = _num(item, "loopCount", 1) or 1
    count = len(frames) if isinstance(frames, list) else 0
    seconds = item.get("frameSeconds")
    if isinstance(seconds, list) and seconds and len(seconds) == count \
            and all(_positive(s) for s in seconds):
        return sum(seconds) * 1000 * loops
    return count * loops * 1000 / fps if fps > 0 else 0


def _positive(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) \
        and math.isfinite(value) and value > 0


def video_gate_ms(item: dict[str, Any]) -> float:
    """`holdSeconds`, else the passes: firstPass + (loopCount - 1) *
    loopPass (docs/content-format.md, "Video playback ranges")."""
    hold = _num(item, "holdSeconds", None)
    if hold is not None:
        return hold * 1000
    duration = _num(item, "durationSeconds", 0) or 0
    start = _num(item, "startSeconds", 0) or 0
    end = _num(item, "endSeconds", duration)
    loop_start = _num(item, "loopStartSeconds", start)
    loops = _num(item, "loopCount", 1) or 1
    return max(0.0, ((end - start) + (loops - 1) * (end - loop_start))
               * 1000)


def _voice_ms(item: dict[str, Any], tracks: dict[str, Any]) -> float:
    audio = item.get("audio")
    track_id = audio.get("voice") if isinstance(audio, dict) else None
    track = tracks.get(track_id) if isinstance(track_id, str) else None
    if not isinstance(track, dict):
        return 0
    duration = _num(track, "durationSeconds", 0) or 0
    return max(0.0, (duration - (_num(track, "startSeconds", 0) or 0))
               * 1000)


def timed_ms(item: Any) -> float | None:
    """A timed item's own time in ms (`moveOn`, docs/content-format.md
    "Timing"): its seconds, or with `"media"` an animation's loops or a
    video's gate; None for an item that waits for the reader."""
    value = move_on(item)
    if value is None:
        return None
    if value != "media":
        return float(value) * 1000
    return animation_loop_ms(item) if item.get("type") == "animation" \
        else video_gate_ms(item)


def item_holds(manifest: dict[str, Any]) -> list[float]:
    """Each item's auto-forward hold in ms at the default settings,
    the next item taken in array order as the player takes it; a timed
    item's is its own time (`timed_ms`), with no text hold."""
    items = _items(manifest)
    language = _str(manifest.get("language")) \
        or language_file.DEFAULT_LANGUAGE
    factor = reading_factor(language)
    tracks = audio_tracks(manifest)
    holds: list[float] = []
    head = -1  # the media item the current chain's lines show
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            holds.append(MIN_HOLD_MS)
            continue
        kind = item.get("type")
        following = items[i + 1] if i + 1 < len(items) else None
        # A picture that does not carry on starts no chain: the line after
        # it shows another picture (docs/content-format.md, "Text items").
        next_is_text = isinstance(following, dict) \
            and following.get("type") == "text" \
            and item.get("carries") is not False
        timed = timed_ms(item)
        if timed is not None:
            if kind != "text":
                head = i if item.get("carries") is not False else -1
            holds.append(timed)
            continue
        # A line in parts: the parts before the last hold first, and the
        # media, the voice (which started with the first part) and the
        # chain's floor hold its last part, as in the player.
        before, hold = part_holds(item.get("text"), factor)
        timed_end = isinstance(item.get("text"), str) and isinstance(
            text_tags.parts(item["text"])[-1].wait, float)
        if not next_is_text and not timed_end:
            if kind == "animation":
                hold = max(hold, animation_loop_ms(item))
            elif kind == "video":
                hold = max(hold, video_gate_ms(item))
        if not timed_end:
            hold = max(hold, _voice_ms(item, tracks) - before)
        if kind != "text":
            head = i if item.get("carries") is not False else -1
        elif not next_is_text and head >= 0:
            chain_head = items[head]
            floor = _num(chain_head, "minPlaySeconds", None) \
                if chain_head.get("type") == "video" else None
            if floor is not None and not timed_end:
                hold = max(hold, floor * 1000 - sum(holds[head:i]) - before)
        holds.append(before + hold)
    return holds


def _shortest_ms(holds: list[float], decisions: list[Decision]) -> float:
    """The shortest reading from the opening to an ending: at each
    decision with a continuing route, the quicker of its ways that lead
    on (the continuing route, a `"continue"` route) or one whose end is an
    ending; at a pure choice, every route, or one whose end is an ending.
    A route with `then` goes on through its shared span, whose `result`
    then acts (docs/content-format.md, "Branches"): a span of its own
    decision makes the route and the span one way through that decision;
    one of an enclosing decision is a way through that decision, from its
    route's start to the nested route's end, then the span. A span is
    walked as a route is (a decision it holds included), and one with
    `then` goes on into the span it names. A pure choice reads each of
    its spans once, a between-only one (`SharedSpan.between`) once
    between each two of its routes: one time fewer than it has routes.
    A route going back to an enclosing decision (`returnTo`) is never
    taken: it leads on nowhere, and a pure choice closes without it.
    The manifest's last item is an ending.

    Malformed branches (`span_problems`) cannot hang it: a decision
    whose line carries on at or before its own `after` item ends the span
    there, and one already being walked further up plays as a plain
    item."""
    by_after = {(d.after, d.parent): d for d in reversed(decisions)}
    infinity = float("inf")
    active: set[int] = set()  # the decisions being walked

    Exits = dict[tuple[int, int], float]

    def walk(lo: int, hi: int, parent: int) -> tuple[float, float, Exits]:
        """(through, stop, exits) of the span lo..hi: the time to step off
        its end, the shortest time to an ending inside it, and for each
        shared span of an enclosing decision a route or span in it goes
        on to, the shortest time from lo to that route's end."""
        acc, stop, i = 0.0, infinity, lo
        exits: Exits = {}

        def exit_to(ref: tuple[int, int], ms: float) -> None:
            exits[ref] = min(exits.get(ref, infinity), ms)

        while i <= hi:
            acc += holds[i]
            decision = by_after.get((i, parent))
            if decision is None or decision.index in active:
                i += 1
                continue
            active.add(decision.index)
            # Its ways through: (time from its first route item on,
            # result), the routes' and the spans' they go on to.
            ways: list[tuple[float, str]] = []
            reached: set[int] = set()
            span_through: dict[int, float] = {}
            span_walks: dict[int, tuple[float, float, Exits]] = {}
            throughs = 0.0

            def deliver(ref: tuple[int, int], ms: float,
                        decision: Decision = decision) -> None:
                """A route or span going on to span `ref` after `ms`: a
                span of this decision is read (a decision it holds
                walked, its own `then` followed); one of an enclosing
                decision is an exit."""
                nonlocal stop
                if ref[0] != decision.index:
                    exit_to(ref, acc + ms)
                    return
                reached.add(ref[1])
                span = decision.shared[ref[1]]
                if ref[1] not in span_walks:
                    span_walks[ref[1]] = walk(span.start, span.end,
                                              decision.index)
                through, inner, inner_exits = span_walks[ref[1]]
                span_through[ref[1]] = through
                stop = min(stop, acc + ms + inner)
                for out, at in inner_exits.items():
                    deliver(out, ms + at)
                onward = decision.span_thens[ref[1]]
                if onward is None:
                    # A between-only span's end offers the choice again:
                    # never where a reading stops.
                    ways.append((ms + through, "return" if span.between
                                 else span.result))
                else:
                    deliver(onward, ms + through)

            for ri, (start, end, result) in enumerate(decision.routes):
                if decision.returns[ri] >= 0:
                    continue  # going back: never a way on, nor played
                through, inner, inner_exits = walk(start, end,
                                                   decision.index)
                throughs += through
                stop = min(stop, acc + inner)
                own = "continuing" if ri == decision.continuing else result
                outs = [(ref, ms) for ref, ms in inner_exits.items()]
                then = decision.thens[ri]
                if then is None:
                    ways.append((through, own))
                else:
                    outs.append((then, through))
                for ref, ms in outs:
                    deliver(ref, ms)
            active.discard(decision.index)
            for ms, result in ways:
                if result == "ending":
                    stop = min(stop, acc + ms)
            if decision.continuing >= 0:
                acc += min((ms for ms, result in ways
                            if result in ("continuing", "continue")),
                           default=infinity)
                nxt = decision.continue_at
            else:
                played = sum(1 for at in decision.returns if at < 0)
                acc += throughs + sum(
                    ms * (played - 1
                          if decision.shared[k].between else 1)
                    for k, ms in span_through.items())
                nxt = decision.menu_end + 1
            if nxt <= i:
                break  # a backward join: the span ends here
            i = nxt
        return acc, stop, exits

    if not holds:
        return 0.0
    through, stop, _exits = walk(0, len(holds) - 1, -1)
    return min(through, stop)


def timing_section(manifest: dict[str, Any]) -> dict[str, Any]:
    """The `timing` section. Where a decision breaks the span rules
    (`span_problems`), its `branchProblems` lists how and the figures
    are None and its lists empty: no reading is worked out."""
    language = _str(manifest.get("language")) \
        or language_file.DEFAULT_LANGUAGE
    rule = {"minHoldMs": MIN_HOLD_MS, "msPerChar": MS_PER_CHAR,
            "readingSpeed": READING_SPEED, "language": language,
            "factor": reading_factor(language)}
    items = _items(manifest)
    branches = manifest.get("branches")
    decisions = resolve_decisions(items, branches) \
        if items and isinstance(branches, list) else []
    problems = span_problems(decisions)
    chapters = resolve_chapters(manifest)
    if problems:
        return {"rule": rule, "branchProblems": problems,
                "everything": None, "shortestMs": None, "mainLine": None,
                "decisions": [], "unreachable": [],
                "chapters": [{"id": c.id, "label": c.label,
                              "start": _item_id(items[c.start], c.start),
                              "items": None, "ms": None} for c in chapters],
                "beforeChapters": None}
    holds = item_holds(manifest)
    shown = shown_by_play_all(items, decisions) if decisions \
        else set(range(len(items)))
    # Play all routes never picks a filler route going back (`returnTo`
    # with `filler`): its items count for its route, never as unreached,
    # and not in the Play all routes total.
    reached = shown | filler_items(decisions)
    in_routes = {k for d in decisions for start, end, _ in d.routes
                 for k in range(start, end + 1)}
    in_routes |= {k for d in decisions for span in d.shared
                  for k in range(span.start, span.end + 1)}
    # The routes whose `then` reaches each shared span, by (decision
    # index, place in its `shared`), as DECISION/ROUTE.
    reached_from: dict[tuple[int, int], list[str]] = {}

    timed = {k for k, item in enumerate(items) if move_on(item) is not None}

    def figure(indices: list[int]) -> dict[str, Any]:
        moving = [k for k in indices if k in timed]
        fig = {"items": len(indices),
               "ms": round(sum(holds[k] for k in indices))}
        if moving:
            fig |= {"timedItems": len(moving),
                    "timedMs": round(sum(holds[k] for k in moving))}
        return fig

    branch_list = branches if isinstance(branches, list) else []
    by_id: dict[str, dict[str, Any]] = {}
    for b in branch_list:
        if isinstance(b, dict) and isinstance(b.get("id"), str):
            by_id.setdefault(b["id"], b)
    children: dict[int, list[Decision]] = {}
    for n in decisions:
        children.setdefault(n.parent, []).append(n)

    def branch_of(d: Decision) -> dict[str, Any]:
        return by_id.get(d.id, {}) if isinstance(d.id, str) else next(
            (b for b in branch_list if isinstance(b, dict)
             and b.get("id") == d.id), {})

    def route_defs_of(d: Decision) -> list[Any]:
        branch = branch_of(d)
        return branch.get("routes") if isinstance(
            branch.get("routes"), list) else []

    # A route reaches its span and, through a span's `then`, the spans
    # read after it; a route inside a span reaches those of the spans
    # leading into its own as well.
    def chain_from(then: tuple[int, int]) -> list[tuple[int, int]]:
        return span_chain(decisions, then)

    for d in decisions:
        defs = route_defs_of(d)
        for ri, then in enumerate(d.thens):
            if then is not None:
                route = defs[ri] if ri < len(defs) else {}
                for ref in chain_from(then):
                    names = reached_from.setdefault(ref, [])
                    name = f"{d.id}/{route.get('id')}"
                    if name not in names:
                        names.append(name)

    def span_items(ref: tuple[int, int]) -> range:
        span = decisions[ref[0]].shared[ref[1]]
        return range(span.start, span.end + 1)

    def chain_items(then: tuple[int, int]) -> list[int]:
        return [k for ref in chain_from(then) for k in span_items(ref)]

    decision_rows = []
    for d in sorted(decisions, key=lambda d: (d.after, d.index)):
        branch = branch_of(d)
        route_defs = route_defs_of(d)
        routes = []
        for ri, (start, end, result) in enumerate(d.routes):
            route = route_defs[ri] if ri < len(route_defs) else {}
            label = _str(route.get("label")) or ""
            then = d.thens[ri]
            own = [k for k in range(start, end + 1) if k in reached]
            if then is not None:
                own += [k for k in chain_items(then) if k in reached]
            routes.append({
                "id": _str(route.get("id")),
                "label": text_tags.plain_text(label),
                "start": _item_id(items[start], start),
                "end": _item_id(items[end], end),
                "result": "continuing" if ri == d.continuing else result,
                "then": (decisions[then[0]].shared[then[1]].id
                         if then is not None else None),
                "returnTo": (decisions[d.returns[ri]].id
                             if d.returns[ri] >= 0 else None),
                "filler": d.fillers[ri],
                "picture": _str(route.get("picture")),
                "nested": [n.id for n in children.get(d.index, [])
                           if start <= n.after <= end],
                **figure(own),
            })
        decision_rows.append({
            "id": d.id,
            "prompt": text_tags.plain_text(_str(branch.get("prompt")) or ""),
            "after": _item_id(items[d.after], d.after),
            "continueAt": (_item_id(items[d.continue_at], d.continue_at)
                           if d.continue_at >= 0 else None),
            "routes": routes,
            "shared": [{
                "id": span.id,
                "start": _item_id(items[span.start], span.start),
                "end": _item_id(items[span.end], span.end),
                "result": span.result,
                "between": span.between,
                "then": (decisions[d.span_thens[k][0]]
                         .shared[d.span_thens[k][1]].id
                         if d.span_thens[k] is not None else None),
                "nested": [n.id for n in children.get(d.index, [])
                           if span.start <= n.after <= span.end],
                "reachedFrom": reached_from.get((d.index, k), []),
                **figure([i for i in span_items((d.index, k))
                          if i in reached]),
            } for k, span in enumerate(d.shared)],
        })
    # Each chapter runs from its start to the next one's in array order
    # (Chapters; resolve_chapters sorts them by start): the shown items in
    # that range of the array, routes included.
    ordered = sorted(shown)
    bounds = [c.start for c in chapters] + [len(items)]

    def shown_in(lo: int, hi: int) -> list[int]:
        return [k for k in ordered if lo <= k < hi]

    chapter_rows = [{
        "id": c.id, "label": c.label,
        "start": _item_id(items[c.start], c.start),
        **figure(shown_in(c.start, bounds[i + 1])),
    } for i, c in enumerate(chapters)]
    return {
        "rule": rule,
        "branchProblems": [],
        "chapters": chapter_rows,
        "beforeChapters": (figure(shown_in(0, chapters[0].start))
                           if chapters else None),
        "everything": figure(sorted(shown)),
        "shortestMs": round(_shortest_ms(holds, decisions)),
        "mainLine": figure([k for k in sorted(shown) if k not in in_routes]),
        "decisions": decision_rows,
        "unreachable": [_item_id(items[k], k) for k in range(len(items))
                        if k not in reached],
    }


# ---------------------------------------------------------------------------
# Stops with no line
# ---------------------------------------------------------------------------

def _paths_back(items: list[Any], decisions: list[Decision]) -> list[int]:
    """For each item, the item before it on the report's path back (-1
    for none): a route's first item goes back to its decision's `after`
    item; a shared span's first item to the last item of the first route
    (in decision and route order), else of the first span, whose `then`
    names it; a decision's `continueAt` item to its continuing route's
    last item; any other item, and any whose way back would not lie
    before it (malformed branches), to the item before it in the
    array."""
    back = [i - 1 for i in range(len(items))]

    def go_back(index: int, to: int) -> None:
        if 0 <= to < index and back[index] == index - 1:
            back[index] = to

    for d in decisions:
        for start, _end, _result in d.routes:
            go_back(start, d.after)
    for d in decisions:
        for ri, then in enumerate(d.thens):
            if then is not None:
                go_back(decisions[then[0]].shared[then[1]].start,
                        d.routes[ri][1])
    for d in decisions:
        for k, then in enumerate(d.span_thens):
            if then is not None:
                go_back(decisions[then[0]].shared[then[1]].start,
                        d.shared[k].end)
    for d in decisions:
        if d.continuing >= 0:
            go_back(d.continue_at, d.routes[d.continuing][1])
    return back


def stops_section(manifest: dict[str, Any]) -> dict[str, Any]:
    """The `stopsWithNoLine` section: each item the reader stops on with
    no line on screen, an item of any type with no non-empty `text` and
    no `moveOn` (`move_on`), in item order, with the decision and the
    route or shared span holding it (the narrowest; all None on the main
    line) and the nearest line before it on the path back
    (`_paths_back`; None at the start), counted per type."""
    items = _items(manifest)
    branches = manifest.get("branches")
    branch_list = branches if isinstance(branches, list) else []
    decisions = resolve_decisions(items, branch_list) \
        if items and branch_list else []
    # The narrowest route or shared span holding each item: wider ones
    # are painted first and narrower ones over them.
    holders: list[tuple[int, int, int, Any, Any, Any]] = []
    for d in decisions:
        branch = branch_list[d.branch]
        defs = branch.get("routes") if isinstance(branch, dict) else []
        for ri, (start, end, _result) in enumerate(d.routes):
            route = defs[ri] if isinstance(defs, list) \
                and ri < len(defs) and isinstance(defs[ri], dict) else {}
            holders.append((end - start, start, end, d.id,
                            _str(route.get("id")), None))
        for span in d.shared:
            holders.append((span.end - span.start, span.start, span.end,
                            d.id, None, span.id))
    held: dict[int, tuple[Any, Any, Any]] = {}
    for _size, start, end, decision, route, span in sorted(
            holders, key=lambda h: -h[0]):
        for k in range(start, end + 1):
            held[k] = (decision, route, span)
    back = _paths_back(items, decisions)
    line_before: list[int] = []
    for i in range(len(items)):
        j = back[i]
        line_before.append(j if j < 0 or _has_text(items[j])
                           else line_before[j])
    counts = {kind: 0 for kind in (*PICTURE_TYPES, "text")}
    stops = []
    for i, item in enumerate(items):
        if not isinstance(item, dict) or item.get("type") not in counts \
                or _has_text(item) or move_on(item) is not None:
            continue
        counts[item["type"]] += 1
        decision, route, span = held.get(i, (None, None, None))
        j = line_before[i]
        stops.append({
            "id": _item_id(item, i), "type": item["type"],
            "decision": decision, "route": route, "span": span,
            "lineBefore": None if j < 0 else {
                "id": _item_id(items[j], j),
                "speaker": _str(items[j].get("speaker")) or None,
                "text": _one_line(text_tags.plain_text(items[j]["text"])),
            },
        })
    return {"counts": counts, "stops": stops}


# ---------------------------------------------------------------------------
# Speakers, characters, transitions
# ---------------------------------------------------------------------------

_SPACE = re.compile(r"\s+")


def _one_edit(a: str, b: str) -> bool:
    """True when one insertion, deletion or substitution turns a into b,
    a digit for a digit excepted (numbered names are meant)."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diffs = [(x, y) for x, y in zip(a, b) if x != y]
        return len(diffs) == 1 and not (diffs[0][0].isdigit()
                                        and diffs[0][1].isdigit())
    short, long = (a, b) if len(a) < len(b) else (b, a)
    i = 0
    while i < len(short) and short[i] == long[i]:
        i += 1
    return short[i:] == long[i + 1:]


def look_alike(a: str, b: str) -> str | None:
    """How two speaker names look alike, or None: "text tags" (the same
    name shown, `{color=#f00}Eve{/color}` and `Eve`: the player draws a
    speaker's tags as written), "case", "spacing", "case and spacing" or
    "one letter", the last three read on the names as shown."""
    if a == b:
        return None
    a, b = text_tags.plain_text(a), text_tags.plain_text(b)
    if a == b:
        return "text tags"
    a_bare, b_bare = _SPACE.sub("", a), _SPACE.sub("", b)
    if a_bare.casefold() == b_bare.casefold():
        if a.casefold() == b.casefold():
            return "case"
        return "spacing" if a_bare == b_bare else "case and spacing"
    return "one letter" if _one_edit(a, b) else None


def speakers_section(manifest: dict[str, Any]) -> dict[str, Any]:
    counts: dict[str, int] = {}
    narration = 0
    for item in _items(manifest):
        if not _has_text(item):
            continue
        speaker = _str(item.get("speaker"))
        if speaker:
            counts[speaker] = counts.get(speaker, 0) + 1
        else:
            narration += 1
    names = sorted(counts, key=lambda name: (-counts[name], name))
    pairs = []
    ordered = sorted(counts)
    for i, a in enumerate(ordered):
        for b in ordered[i + 1:]:
            how = look_alike(a, b)
            if how is not None:
                pairs.append({"names": [a, b],
                              "lines": [counts[a], counts[b]],
                              "differ": how})
    return {"speakers": [{"name": name, "lines": counts[name]}
                         for name in names],
            "narration": narration,
            "lookAlikes": pairs}


def characters_section(manifest: dict[str, Any]) -> dict[str, Any]:
    characters = manifest.get("characters")
    characters = characters if isinstance(characters, dict) else {}
    speakers = {item["speaker"] for item in _items(manifest)
                if _has_text(item) and _str(item.get("speaker"))}

    def setting(key: str) -> int:
        return sum(1 for entry in characters.values()
                   if isinstance(entry, dict) and isinstance(entry.get(key),
                                                             str))
    return {"entries": len(characters),
            "nameColor": setting("nameColor"),
            "textColor": setting("textColor"),
            "unused": sorted(name for name in characters
                             if name not in speakers),
            "uncoloured": sorted(name for name in speakers
                                 if name not in characters)}


def transitions_section(manifest: dict[str, Any]) -> dict[str, Any]:
    """Picture items by transition: a dissolve, a fade, another kind or
    an array of transitions (`other`, since 1.20.0), or none (`cut`)."""
    counts = {"pictures": 0, "dissolve": 0, "fade": 0, "other": 0,
              "cut": 0, "noCarry": 0}
    for item in _items(manifest):
        if not isinstance(item, dict) or item.get("type") not in PICTURE_TYPES:
            continue
        counts["pictures"] += 1
        if item.get("carries") is False:
            counts["noCarry"] += 1
        transition = item.get("transition")
        kind = transition.get("kind") if isinstance(transition, dict) \
            else "other" if isinstance(transition, list) and transition \
            else None
        counts[kind if kind in ("dissolve", "fade") else "other"
               if isinstance(kind, str) else "cut"] += 1
    return counts


def layers_section(manifest: dict[str, Any]) -> dict[str, int]:
    """The `layers` section: image, animation and video items with
    layers, the text items with sprites over the reader's picture
    (`lines`), their layers at every depth (`layers`), of those the
    animated layers (`animated`) and the layers holding layers
    (`holding`, docs/content-format.md, "Layered pictures"), and the
    distinct pictures they name, frames included (`files`)."""
    items = lines = layers = animated = holding = 0
    files: set[str] = set()
    for i, item in enumerate(_items(manifest)):
        kind = item.get("type") if isinstance(item, dict) else None
        found = item.get("layers") if kind in LAYERED_TYPES \
            or kind == "text" else None
        if not isinstance(found, list) or not found:
            continue
        if kind == "text":
            lines += 1
        else:
            items += 1
        for loc, layer, _depth in walk_layers(found, f"items[{i}]"):
            layers += 1
            animated += isinstance(layer.get("frames"), list)
            holding += isinstance(layer.get("layers"), list) \
                and bool(layer["layers"])
            files.update(value for _loc, value in layer_pictures(layer, loc)
                         if isinstance(value, str))
    return {"items": items, "lines": lines, "layers": layers,
            "animated": animated, "holding": holding, "files": len(files)}


def motion_section(manifest: dict[str, Any]) -> dict[str, int]:
    """The `motion` section: picture items and layers with a `motion`,
    those going on for ever and those with a leave."""
    counts = {"items": 0, "layers": 0, "forever": 0, "leave": 0}

    def count(motion: Any, key: str) -> None:
        if not isinstance(motion, dict):
            return
        counts[key] += 1
        tracks = motion.get("tracks")
        if isinstance(tracks, dict) and any(
                isinstance(t, dict) and t.get("repeat") is True
                for t in tracks.values()):
            counts["forever"] += 1
        if isinstance(motion.get("leave"), dict):
            counts["leave"] += 1

    for item in _items(manifest):
        if not isinstance(item, dict):
            continue
        if item.get("type") in PICTURE_TYPES:
            count(item.get("motion"), "items")
        for _loc, layer, _depth in walk_layers(item.get("layers"), ""):
            count(layer.get("motion"), "layers")
    return counts


def shakes_section(manifest: dict[str, Any]) -> dict[str, int]:
    """The `shakes` section: items with a `shake`, the text items among
    them, and those shaking along a wave or a path."""
    counts = {"items": 0, "lines": 0, "wave": 0, "path": 0}
    for item in _items(manifest):
        shake = item.get("shake") if isinstance(item, dict) else None
        if not isinstance(shake, dict):
            continue
        counts["items"] += 1
        if item.get("type") == "text":
            counts["lines"] += 1
        counts["path" if "path" in shake else "wave"] += 1
    return counts


# ---------------------------------------------------------------------------
# Text tags and the longest lines
# ---------------------------------------------------------------------------

def _tagged_texts(manifest: dict[str, Any], languages: list[
        tuple[str, dict[str, Any]]]) -> list[tuple[str, str | None, str]]:
    """(file, where, text) for every text the player reads tags in; where
    is `item ID`, `decision ID prompt` or `decision ID route ID label`."""
    out: list[tuple[str, str | None, str]] = []
    for i, item in enumerate(_items(manifest)):
        if isinstance(item, dict) and isinstance(item.get("text"), str):
            out.append((MANIFEST_NAME, f"item {_item_id(item, i)}",
                        item["text"]))
    branches = manifest.get("branches")
    for b, branch in enumerate(branches if isinstance(branches, list)
                               else []):
        if not isinstance(branch, dict):
            continue
        name = _str(branch.get("id")) or f"branches[{b}]"
        if isinstance(branch.get("prompt"), str):
            out.append((MANIFEST_NAME, f"decision {name} prompt",
                        branch["prompt"]))
        routes = branch.get("routes")
        for r, route in enumerate(routes if isinstance(routes, list)
                                  else []):
            if isinstance(route, dict) and isinstance(route.get("label"),
                                                      str):
                route_name = _str(route.get("id")) or f"routes[{r}]"
                out.append((MANIFEST_NAME,
                            f"decision {name} route {route_name} label",
                            route["label"]))
    for tag, data in languages:
        file = language_file.json_path(tag)
        entries = data.get("items")
        for item_id, entry in (entries.items()
                               if isinstance(entries, dict) else ()):
            text = entry.get("text") if isinstance(entry, dict) else None
            if isinstance(text, str):
                out.append((file, f"item {item_id}", text))
        decisions = data.get("decisions")
        for decision_id, entry in (decisions.items()
                                   if isinstance(decisions, dict) else ()):
            if not isinstance(entry, dict):
                continue
            prompt = entry.get("prompt")
            if isinstance(prompt, dict) and isinstance(prompt.get("text"),
                                                       str):
                out.append((file, f"decision {decision_id} prompt",
                            prompt["text"]))
            routes = entry.get("routes")
            for route_id, route in (routes.items()
                                    if isinstance(routes, dict) else ()):
                if isinstance(route, dict) and isinstance(route.get("text"),
                                                          str):
                    out.append((file, f"decision {decision_id} route "
                                      f"{route_id} label", route["text"]))
    return out


# A pause tag in a prompt or a route label (text_tags_section).
WHOLE_PAUSE = "whole-pause"


def text_tags_section(manifest: dict[str, Any], languages: list[
        tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    problems = []
    for file, where, text in _tagged_texts(manifest, languages):
        for problem in text_tags.parse(text).problems:
            problems.append({"file": file, "where": where,
                             "kind": problem.kind, "tag": problem.tag,
                             "message": problem.message()})
        if where.startswith("decision "):
            # A prompt or a route label shows whole: its pauses are lost.
            for tag, _offset in text_tags.pause_tags(text):
                problems.append({"file": file, "where": where,
                                 "kind": WHOLE_PAUSE, "tag": tag,
                                 "message": text_tags.whole_pause_message(
                                     tag)})
    return problems


def unknown_text_tags_section(manifest: dict[str, Any], languages: list[
        tuple[str, dict[str, Any]]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for _file, _where, text in _tagged_texts(manifest, languages):
        for name in text_tags.unknown_names(text):
            counts[name] = counts.get(name, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))


def _one_line(text: str) -> str:
    return _SPACE.sub(" ", text).strip()


def longest_section(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    lines = []
    for i, item in enumerate(_items(manifest)):
        if not _has_text(item):
            continue
        shown = text_tags.plain_text(item["text"])
        lines.append((len(shown), i, item, shown))
    lines.sort(key=lambda line: (-line[0], line[1]))
    out = []
    for length, i, item, shown in lines[:LONGEST_COUNT]:
        flat = _one_line(shown)
        out.append({"id": _item_id(item, i),
                    "speaker": _str(item.get("speaker")) or None,
                    "length": length,
                    "start": flat[:LONGEST_START],
                    "cut": len(flat) > LONGEST_START})
    return out


# ---------------------------------------------------------------------------
# Unused files
# ---------------------------------------------------------------------------

def referenced_files(folder: Path, manifest: dict[str, Any],
                     languages: list[tuple[str, dict[str, Any]]]
                     ) -> set[str]:
    """Every folder path (POSIX, relative) the manifest and its listed
    language files reference (their recorded lines and per-language
    pictures too), with each audio file's script."""
    refs = {value for _loc, value in iter_media_paths(manifest)
            if isinstance(value, str)}
    audio = {value for _loc, value in scripted_files(manifest)
             if isinstance(value, str)}
    for tag in _listed_languages(manifest):
        refs.add(language_file.json_path(tag))
        refs.add(language_file.script_path(tag))
    for _tag, data in languages:
        refs.update(folder_model.language_pictures(data).values())
        voice = data.get("voice")
        tracks = voice.get("tracks") if isinstance(voice, dict) else None
        for track in (tracks.values() if isinstance(tracks, dict) else ()):
            if isinstance(track, dict) and isinstance(track.get("file"),
                                                      str):
                audio.add(track["file"])
    refs |= audio
    refs |= {file + audio_format.SUFFIX for file in audio}
    return refs


def media_files(folder: Path, manifest: dict[str, Any]) -> set[str]:
    """The media files (pictures, videos, posters, sound and voice tracks
    with their scripts) the manifest and its listed language files
    reference: referenced_files without the language files themselves."""
    listed = {path for tag in _listed_languages(manifest)
              for path in (language_file.json_path(tag),
                           language_file.script_path(tag))}
    return referenced_files(folder, manifest,
                            _language_files(folder, manifest)) - listed


def _own_top_file(name: str) -> bool:
    lowered = name.lower()
    return name in OWN_FILES or lowered.endswith(".exe") \
        or lowered.startswith(OWN_PREFIXES)


def unused_files(folder: Path, manifest: dict[str, Any],
                 languages: list[tuple[str, dict[str, Any]]]) -> list[str]:
    refs = referenced_files(folder, manifest, languages)
    unused = []
    for root, dirs, files in os.walk(folder):
        rel_root = Path(root).relative_to(folder)
        top = rel_root == Path(".")
        dirs[:] = sorted(d for d in dirs if not d.startswith(".")
                         and not (top and d.lower().endswith(".app")))
        for name in sorted(files):
            if name.startswith(".") or name.lower() in SYSTEM_FILES:
                continue
            if top and _own_top_file(name):
                continue
            rel = (rel_root / name).as_posix()
            if rel not in refs:
                unused.append(rel)
    return sorted(unused)


# ---------------------------------------------------------------------------
# The report
# ---------------------------------------------------------------------------

def _ledger_records(folder: Path, key: str) -> list[dict[str, Any]]:
    """The build ledger's ``key`` records ([] for a folder without a
    readable ledger)."""
    try:
        ledger = json.loads((folder / "build-ledger.json").read_text(
            encoding="utf-8"))
    except (OSError, ValueError):
        return []
    records = ledger.get(key) if isinstance(ledger, dict) else None
    return [record for record in records if isinstance(record, dict)] \
        if isinstance(records, list) else []


def _ids(entries: Any) -> set[str]:
    """The string ids of a manifest list's entries (a malformed one
    has none)."""
    return {e["id"] for e in entries if isinstance(e, dict)
            and isinstance(e.get("id"), str)} \
        if isinstance(entries, list) else set()


def _decision_ids(manifest: dict[str, Any]) -> set[str]:
    return _ids(manifest.get("branches"))


def _ledger_decisions(folder: Path, manifest: dict[str, Any], key: str
                      ) -> list[dict[str, Any]]:
    """The build ledger's ``key`` records for the decisions the manifest
    still has ([] for a folder without a readable ledger)."""
    ids = _decision_ids(manifest)
    return [record for record in _ledger_records(folder, key)
            if record.get("decision") in ids]


def auto_voice_section(folder: Path) -> dict[str, Any] | None:
    """The build ledger's ``autoVoice`` record without the languages'
    track tables, None for a folder whose ledger has none."""
    try:
        ledger = json.loads((folder / "build-ledger.json").read_text(
            encoding="utf-8"))
    except (OSError, ValueError):
        return None
    record = ledger.get("autoVoice") if isinstance(ledger, dict) else None
    if not isinstance(record, dict):
        return None
    out = {k: v for k, v in record.items() if k != "languages"}
    languages = record.get("languages")
    if isinstance(languages, dict):
        out["languages"] = {
            tag: {k: v for k, v in entry.items() if k != "tracks"}
            for tag, entry in languages.items() if isinstance(entry, dict)}
    return out


def conditions_section(folder: Path, manifest: dict[str, Any]
                       ) -> list[dict[str, Any]]:
    """The build ledger's decisions made from conditions that the
    manifest still has, as the ledger records them."""
    keys = ("decision", "source", "condition", "kind", "follows", "labels",
            "englishFor", "startingValue")
    return [{**{key: record.get(key) for key in keys},
             "followsThrough": list(record.get("followsThrough") or []),
             **({"readerPicks": record["readerPicks"]}
                if isinstance(record.get("readerPicks"), str) else {})}
            for record in _ledger_decisions(folder, manifest, "conditions")]


def dead_ends_section(folder: Path, manifest: dict[str, Any]
                      ) -> list[dict[str, Any]]:
    """The build ledger's likely dead ends in decisions the manifest still
    has (docs/plan.md Phase 69 item 5c), as the ledger records them."""
    keys = ("decision", "route", "label", "source", "condition", "why")
    return [{key: record.get(key) for key in keys}
            for record in _ledger_decisions(folder, manifest,
                                            "likelyDeadEnds")]


def screen_choices_section(folder: Path, manifest: dict[str, Any]
                           ) -> list[dict[str, Any]]:
    """The build ledger's decisions made from choices on a screen that
    the manifest still has (docs/plan.md Phase 61 item 8), as the ledger
    records them."""
    keys = ("decision", "source", "screen", "screenSource", "chain",
            "prompt", "routes")
    return [{key: record.get(key) for key in keys}
            for record in _ledger_decisions(folder, manifest,
                                            "screenChoices")]


def follow_first_section(folder: Path, manifest: dict[str, Any]
                         ) -> list[dict[str, Any]]:
    """The build ledger's 'which path to follow first' menus made pure
    choices that the manifest still has (docs/plan.md Phase 61 item 10),
    as the ledger records them."""
    keys = ("decision", "source", "routes", "chains", "join", "joinItem",
            "between")
    return [{key: record.get(key) for key in keys}
            for record in _ledger_decisions(folder, manifest,
                                            "followFirst")]


def follow_first_near_misses_section(folder: Path,
                                     manifest: dict[str, Any]
                                     ) -> list[dict[str, Any]]:
    """The build ledger's menus that looked like 'which path to follow
    first' menus but failed a later condition (docs/plan.md Phase 63
    item 4), as the ledger records them, a decision the manifest no
    longer has given as None."""
    ids = _decision_ids(manifest)
    return [{"decision": record.get("decision")
             if record.get("decision") in ids else None,
             **{key: record.get(key) for key in ("source", "condition",
                                                 "at")}}
            for record in _ledger_records(folder, "followFirstNearMisses")]


def timer_loops_section(folder: Path) -> list[dict[str, Any]]:
    """The build ledger's loops only a shown screen's `timer` ends
    (docs/plan.md Phase 68 item 1), as the ledger records them."""
    keys = ("source", "statement", "loop", "screen", "shown", "timer",
            "timerStatement", "goesTo", "menus", "notConverted")
    return [{key: record.get(key) for key in keys}
            for record in _ledger_records(folder, "timerLoops")]


def timed_choices_section(folder: Path) -> list[dict[str, Any]]:
    """The build ledger's menus that gained a timed choice's time-out
    route (docs/plan.md Phase 68 item 1b), as the ledger records them."""
    keys = ("source", "decision", "screen", "shown", "timer",
            "timerStatement", "goesTo", "variable", "notConverted")
    return [{key: record.get(key) for key in keys}
            for record in _ledger_records(folder, "timedChoices")]


# How many places of a setting the text report names.
SETTING_PLACES_NAMED = 5


def settings_section(folder: Path) -> list[dict[str, Any]]:
    """The build ledger's settings (docs/plan.md Phase 68 items 12 and
    13): each one's name, value, kind, why and what it hid (the say lines
    left out for it, ``hid``, and the places it changed, ``places``)."""
    keys = ("name", "value", "kind", "why", "hid", "places")
    return [{key: record.get(key) for key in keys}
            for record in _ledger_records(folder, "settings")]


def hints_section(folder: Path) -> dict[str, Any] | None:
    """The build ledger's `hints` (docs/plan.md Phase 68 item 13): the
    keys the hints file gave and what the run did with each (None for a
    run without one)."""
    try:
        ledger = json.loads((folder / "build-ledger.json").read_text(
            encoding="utf-8"))
    except (OSError, ValueError):
        return None
    record = ledger.get("hints") if isinstance(ledger, dict) else None
    return record if isinstance(record, dict) else None


def script_coverage_section(folder: Path) -> dict[str, Any] | None:
    """Where the converter left every say line of the game's scripts
    (docs/plan.md Phase 68 item 5; docs/extracting.md, "Coverage of the
    script"), from the build ledger's `coverage`: the counts per class
    and per reason, and each label with lines the walk did not reach,
    the most lines first (None for a folder whose ledger has none)."""
    try:
        ledger = json.loads((folder / "build-ledger.json").read_text(
            encoding="utf-8"))
    except (OSError, ValueError):
        return None
    record = ledger.get("coverage") if isinstance(ledger, dict) else None
    if not isinstance(record, dict):
        return None
    labels: dict[tuple[Any, Any, Any, Any], int] = {}
    for entry in record.get("unreachedLines") or []:
        if not isinstance(entry, dict):
            continue
        key = (entry.get("label"), entry.get("source"), entry.get("reason"),
               entry.get("entry"))
        labels[key] = labels.get(key, 0) + (entry.get("count") or 0)
    return {
        **{key: record.get(key, 0) for key in ("sayLines", "placed",
                                               "dropped", "unreached")},
        **{key: dict(record.get(key) or {}) for key in ("droppedBy",
                                                        "unreachedBy")},
        "unreachedLabels": [
            {"label": label, "source": source, "reason": reason,
             "entry": entry, "lines": count}
            for (label, source, reason, entry), count in sorted(
                labels.items(), key=lambda kv: -kv[1])],
    }


def converter_words_section(folder: Path, manifest: dict[str, Any]
                            ) -> list[dict[str, Any]]:
    """The build ledger's places the converter's words show that the
    manifest still has (items 9o3b, 9o3d): each one's kind, decision or
    item id, source and the languages whose words are English, a
    label's routes and a line's text."""
    items = _ids(manifest.get("items"))
    decisions = _decision_ids(manifest)
    keys = ("kind", "decision", "item", "source", "routes", "text",
            "englishFor")
    return [{key: record[key] for key in keys if key in record}
            for record in _ledger_records(folder, "converterWords")
            if record.get("item") in items or (
                "item" not in record
                and record.get("decision") in decisions)]


def interpolations_section(folder: Path, manifest: dict[str, Any]
                           ) -> dict[str, Any]:
    """The build ledger's interpolations kept as written, for the items
    and decisions the manifest still has, counted per expression."""
    try:
        ledger = json.loads((folder / "build-ledger.json").read_text(
            encoding="utf-8"))
    except (OSError, ValueError):
        ledger = {}
    got = ledger.get("interpolations") if isinstance(ledger, dict) else None
    entries = got.get("kept") if isinstance(got, dict) else None
    if not isinstance(entries, list):
        return {"kept": 0, "expressions": []}
    items = _ids(manifest.get("items"))
    decisions = _decision_ids(manifest)
    still = [e for e in entries if isinstance(e, dict)
             and isinstance(e.get("fields"), list)
             and (e.get("item") in items
                  or ("item" not in e and e.get("decision") in decisions))]
    expressions = fill.by_variable(still)
    return {"kept": sum(e["count"] for e in expressions),
            "expressions": expressions}


def pictures_section(manifest: dict[str, Any],
                     languages: list[tuple[str, dict[str, Any]]]
                     ) -> dict[str, dict[str, int]]:
    """Each listed language whose file reads: how many of the manifest's
    picture paths its `files` replaces (docs/content-format.md,
    "Per-language pictures"), of how many. Only replacements of a picture
    the manifest uses count; the validator reports the others."""
    pictures = folder_model.picture_paths(manifest)
    return {tag: {"replaced": len(set(folder_model.language_pictures(data))
                                  & pictures),
                  "pictures": len(pictures)}
            for tag, data in languages}


def pictured_decisions(manifest: dict[str, Any]) -> int:
    """How many decisions have a route with a `picture` on its choice row
    (docs/content-format.md, "Branches")."""
    pictured = {loc.split(".", 1)[0] for loc, value
                in folder_model.route_pictures(manifest)
                if isinstance(value, str)}
    return len(pictured)


def build_report(folder: Path) -> dict[str, Any]:
    """The whole report as JSON-ready data. Raises ReportError."""
    manifest = read_manifest(folder)
    languages = _language_files(folder, manifest)
    items = _items(manifest)
    branches = manifest.get("branches")
    return {
        "folder": str(folder),
        "kinetic": kinetic_version(),
        "title": _str(manifest.get("title")),
        "width": manifest.get("width"),
        "height": manifest.get("height"),
        "items": len(items),
        "decisions": len(branches) if isinstance(branches, list) else 0,
        "picturedDecisions": pictured_decisions(manifest),
        "language": _str(manifest.get("language"))
        or language_file.DEFAULT_LANGUAGE,
        "languages": list(dict.fromkeys(_listed_languages(manifest))),
        "timing": timing_section(manifest),
        "stopsWithNoLine": stops_section(manifest),
        "speakers": speakers_section(manifest),
        "characters": characters_section(manifest),
        "transitions": transitions_section(manifest),
        "layers": layers_section(manifest),
        "motion": motion_section(manifest),
        "shakes": shakes_section(manifest),
        "textTags": text_tags_section(manifest, languages),
        "unknownTextTags": unknown_text_tags_section(manifest, languages),
        "unusedFiles": unused_files(folder, manifest, languages),
        "longestLines": longest_section(manifest),
        "coverage": validate_content.language_coverage(manifest, folder),
        "pictures": pictures_section(manifest, languages),
        "conditions": conditions_section(folder, manifest),
        "likelyDeadEnds": dead_ends_section(folder, manifest),
        "screenChoices": screen_choices_section(folder, manifest),
        "followFirst": follow_first_section(folder, manifest),
        "followFirstNearMisses": follow_first_near_misses_section(
            folder, manifest),
        "timerLoops": timer_loops_section(folder),
        "timedChoices": timed_choices_section(folder),
        "settings": settings_section(folder),
        "hints": hints_section(folder),
        "scriptCoverage": script_coverage_section(folder),
        "converterWords": converter_words_section(folder, manifest),
        "interpolations": interpolations_section(folder, manifest),
        "autoVoice": auto_voice_section(folder),
    }


def duration(ms: float) -> str:
    """`1 h 02 min`, `4 min 05 s` or `12 s`."""
    seconds = round(ms / 1000)
    if seconds >= 3600:
        return f"{seconds // 3600} h {seconds % 3600 // 60:02d} min"
    if seconds >= 60:
        return f"{seconds // 60} min {seconds % 60:02d} s"
    return f"{seconds} s"


def _plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else (many or one + 's')}"


def _figure(fig: dict[str, Any]) -> str:
    timed = fig.get("timedItems", 0)
    moving = (f" ({timed} timed, {_seconds(fig.get('timedMs', 0))})"
              if timed else "")
    return f"{duration(fig['ms'])}, {_plural(fig['items'], 'item')}{moving}"


def _seconds(ms: float) -> str:
    """`3.2 s`: a timed run's time, to a tenth of a second."""
    return f"{ms / 1000:.1f} s"


def format_text(report: dict[str, Any]) -> str:
    out: list[str] = []
    add = out.append
    add(f"kinetic report: {report['folder']} (Kinetic {report['kinetic']})")
    size = (f"{report['width']} x {report['height']}"
            if report["width"] is not None else "no size")
    pictured = report.get("picturedDecisions", 0)
    add(f"{report['title'] or '(no title)'}: "
        f"{_plural(report['items'], 'item')}, "
        f"{_plural(report['decisions'], 'decision')}"
        + (f" ({pictured} with route pictures)" if pictured else "")
        + f", {size}")

    timing = report["timing"]
    rule = timing["rule"]
    add("")
    add("Reading time, auto-forward at the player's defaults:")
    out.extend(textwrap.wrap(
        f"(each item holds max({rule['minHoldMs'] / 1000:g} s, "
        f"{rule['msPerChar']} ms x {rule['factor']:g} per shown code point, "
        f"tags not counted; language {rule['language']}); an animation or "
        "video not followed by a text item holds for its loops or passes; "
        "a timed item (moveOn) holds its own time, counted apart in "
        "brackets; "
        "recorded voice lines hold while they play; choice screens and "
        "transitions are not counted)",
        width=78, initial_indent="  ", subsequent_indent="   "))
    if timing["branchProblems"]:
        add("  not worked out: the branches are malformed (kinetic validate "
            "says the same):")
        for problem in timing["branchProblems"]:
            add(f"    {problem}")
    else:
        add(f"  every item once (what Play all routes reads): "
            f"{_figure(timing['everything'])}")
        add(f"  shortest reading to an ending: "
            f"{duration(timing['shortestMs'])}")
    if timing["chapters"]:
        add("  chapters:")
        before = timing["beforeChapters"]
        if before is not None and before["items"] > 0:
            add(f"    before the first chapter: {_figure(before)}")
        for chapter in timing["chapters"]:
            line = (f"    chapter {chapter['id']} "
                    f"\"{_one_line(chapter['label'])}\" "
                    f"(from {chapter['start']})")
            add(line if chapter["items"] is None
                else f"{line}: {_figure(chapter)}")
    if timing["decisions"]:
        add(f"  main line (in no route): {_figure(timing['mainLine'])}")
    for decision in timing["decisions"]:
        join = (f", joins at {decision['continueAt']}"
                if decision["continueAt"] else ", a pure choice")
        add(f"  decision {decision['id']} after {decision['after']}"
            f"{join}: \"{_one_line(decision['prompt'])}\"")
        for route in decision["routes"]:
            nested = (f"; holds decision{'s' if len(route['nested']) > 1 else ''} "
                      f"{', '.join(map(str, route['nested']))}"
                      if route["nested"] else "")
            then = f", then {route['then']}" if route["then"] else ""
            back = (f", goes back to {route['returnTo']}"
                    f"{' (filler)' if route.get('filler') else ''}"
                    if route.get("returnTo") is not None else "")
            picture = (f", picture {route['picture']}"
                       if route.get("picture") else "")
            add(f"    route {route['id']} \"{_one_line(route['label'])}\" "
                f"({route['start']}..{route['end']}, {route['result']}"
                f"{then}{back}{picture}): {_figure(route)}{nested}")
        for span in decision["shared"]:
            reached = ", ".join(span["reachedFrom"]) or "none"
            nested = (f"; holds decision{'s' if len(span['nested']) > 1 else ''} "
                      f"{', '.join(map(str, span['nested']))}"
                      if span["nested"] else "")
            then = f", then {span['then']}" if span["then"] else ""
            between = (", between routes, not after the last"
                       if span.get("between") else "")
            add(f"    shared span {span['id']} ({span['start']}.."
                f"{span['end']}, {span['result']}{then}{between}): "
                f"{_figure(span)}; "
                f"reached from routes {reached}{nested}")
    if timing["unreachable"]:
        ids = timing["unreachable"]
        add(f"  never reached from the opening, not counted: "
            f"{_plural(len(ids), 'item')} ({', '.join(ids[:10])}"
            f"{f' and {len(ids) - 10} more' if len(ids) > 10 else ''})")

    out.extend(_stops_lines(report["stopsWithNoLine"]))

    speakers = report["speakers"]
    lines = sum(s["lines"] for s in speakers["speakers"])
    add("")
    add(f"Speakers: {_plural(len(speakers['speakers']), 'speaker')}, "
        f"{_plural(lines, 'line')}; narration "
        f"{_plural(speakers['narration'], 'line')}")
    width = max((len(s["name"]) for s in speakers["speakers"]), default=0)
    for s in speakers["speakers"]:
        add(f"  {s['name']:<{width}}  {s['lines']}")
    if speakers["lookAlikes"]:
        add("  look-alike names (a typo or a mis-extracted speaker?):")
        for pair in speakers["lookAlikes"]:
            a, b = pair["names"]
            na, nb = pair["lines"]
            add(f"    \"{a}\" ({na}) and \"{b}\" ({nb}): differ "
                f"{'only in ' if pair['differ'] != 'one letter' else 'by '}"
                f"{pair['differ']}")
    else:
        add("  no look-alike names")

    chars = report["characters"]
    add("")
    add(f"Characters: {_plural(chars['entries'], 'entry', 'entries')} "
        f"({chars['nameColor']} with nameColor, {chars['textColor']} with "
        "textColor)")
    if chars["unused"]:
        add(f"  no speaker uses: {', '.join(chars['unused'])}")
    if chars["entries"] and chars["uncoloured"]:
        add(f"  speakers with no entry: {', '.join(chars['uncoloured'])}")

    tr = report["transitions"]
    add("")
    no_carry = tr.get("noCarry", 0)
    verb = "does" if no_carry == 1 else "do"
    other = tr.get("other", 0)
    add(f"Transitions: {tr['pictures']} picture items: {tr['dissolve']} "
        f"dissolve, {tr['fade']} fade"
        + (f", {other} other" if other else "") + f", {tr['cut']} cut"
        + (f"; {no_carry} {verb} not carry on" if no_carry else ""))
    layered = report.get("layers") or {}
    if layered.get("items") or layered.get("lines"):
        kinds = [f"{layered[k]} {what}" for k, what in
                 (("animated", "animated"), ("holding", "holding layers"))
                 if layered.get(k)]
        add(f"Layered pictures: {layered['items']} items with "
            f"{layered['layers']} layers ({layered['files']} files"
            + "".join(f", {k}" for k in kinds) + ")"
            + (f"; {layered['lines']} "
               f"line{'' if layered['lines'] == 1 else 's'} with sprites "
               "over the reader's picture" if layered.get("lines") else ""))
    moving = report.get("motion") or {}
    if moving.get("items") or moving.get("layers"):
        extra = [f"{moving[k]} {what}" for k, what in
                 (("forever", "for ever"), ("leave", "with a leave"))
                 if moving.get(k)]
        add(f"Motion: {moving['items']} "
            f"item{'' if moving['items'] == 1 else 's'}, "
            f"{moving['layers']} layer{'' if moving['layers'] == 1 else 's'}"
            + (f" ({', '.join(extra)})" if extra else ""))
    shakes = report.get("shakes") or {}
    if shakes.get("items"):
        add(f"Shakes: {shakes['items']} "
            f"item{'' if shakes['items'] == 1 else 's'}"
            + (f" ({shakes['lines']} on lines with no picture change)"
               if shakes.get("lines") else "")
            + (f"; {shakes['path']} along a path" if shakes.get("path")
               else ""))

    problems = report["textTags"]
    add("")
    add(f"Text tag problems: {len(problems) or 'none'}")
    for p in problems:
        add(f"  {p['file']}: {p['where']}: {p['message']}")
    unknown = report.get("unknownTextTags") or {}
    if unknown:
        add(f"Unknown text tags by name: {len(unknown)}")
        for name, count in unknown.items():
            add(f"  {{{name}}}: {count} text{'' if count == 1 else 's'}")

    unused = report["unusedFiles"]
    add("")
    add(f"Unused files (nothing references them): {len(unused) or 'none'}")
    for name in unused:
        add(f"  {name}")

    longest = report["longestLines"]
    add("")
    add(f"Longest lines (shown code points): "
        f"{'top ' + str(len(longest)) if longest else 'none'}")
    id_width = max((len(line["id"]) for line in longest), default=0)
    sp_width = max((len(line["speaker"] or "-") for line in longest),
                   default=0)
    for line in longest:
        start = line["start"] + ("..." if line["cut"] else "")
        add(f"  {line['length']:>5}  {line['id']:<{id_width}}  "
            f"{line['speaker'] or '-':<{sp_width}}  \"{start}\"")

    made = report["conditions"]
    add("")
    add(f"Decisions made from conditions: {len(made) or 'none'}")
    for c in made:
        kind = f"follows {c['follows']}" if c["follows"] else c["kind"]
        if c["follows"] and c.get("followsThrough"):
            kind += " through " + ", ".join(c["followsThrough"])
        add(f"  {c['decision']} ({kind}) at {c['source']}: "
            + " / ".join(c["condition"] or []))
        add("    labels: " + "; ".join(
            f"\"{_one_line(label)}\"" for label in c["labels"] or []))
        start = c["startingValue"]
        if isinstance(start, dict) and start.get("resets"):
            add("    the choices that set nothing start as "
                f"{json.dumps(start.get('value'), ensure_ascii=False)} from "
                + conditions.start_sources(start))
        if c.get("readerPicks"):
            add(f"    {c['readerPicks']}: the reader picks")
        if c["englishFor"]:
            add(f"    English words for: {', '.join(c['englishFor'])}")

    dead_ends = report.get("likelyDeadEnds") or []
    if dead_ends:
        add("")
        add(f"Likely dead ends: {len(dead_ends)}")
    for c in dead_ends:
        add(f"  {c['decision']} at {c['source']}: route {c['route']} "
            f"\"{_one_line(c['label'] or '')}\" ends the story with no line "
            "of its own")
        add("    no else after: " + " / ".join(c["condition"] or []))
        add(f"    {c['why']}")

    screens = report.get("screenChoices") or []
    add("")
    add(f"Choices made on a screen: {len(screens) or 'none'}")
    for c in screens:
        add(f"  {c['decision']} at {c['source']}: screen {c['screen']} "
            f"({c['screenSource']}), if chain at {c['chain']}")
        add("    prompt: " + (f"the line at {c['prompt']}" if c["prompt"]
                              else "the converter's words"))
        for route in c["routes"] or []:
            values = ", ".join(json.dumps(v, ensure_ascii=False)
                               for v in route.get("values") or [])
            picture = route.get("picture")
            add(f"    {values} -> \"{_one_line(route.get('label') or '')}\""
                f" ({route.get('labelFrom')})"
                + (f", picture {picture}" if picture else ""))

    first = report.get("followFirst") or []
    near = report.get("followFirstNearMisses") or []
    add("")
    add(f"Which path to follow first: {len(first) or 'none'}"
        + (f", near misses {len(near)}" if near else ""))
    for c in first:
        add(f"  {c['decision']} at {c['source']}: a pure choice of "
            f"{len(c['routes'] or [])} storylines, read every route in "
            "the reader's order, then the join at "
            f"{c['joinItem']} (label {c['join']})")
        add(f"    the if chains the storylines ended in: "
            f"{', '.join(c['chains'] or [])}")
        if c.get("between"):
            add(f"    the scene between storylines: shared span "
                f"{c['between']}, played between one storyline and the "
                "next, never after the last")
    for c in near:
        became = f" (decision {c['decision']})" if c["decision"] else \
            " (stays linear)"
        add(f"  near miss at {c['source']}{became}: not a 'which path to "
            f"follow first' menu: {c['condition']} at {c['at']}")

    loops = report.get("timerLoops") or []
    if loops:
        add("")
        add(f"Loops a screen's timer ends: {len(loops)}")
    for c in loops:
        add(f"  label {c['loop']} at {c['source']}: read once, then on at "
            f"label {c['goesTo']}, where the timer of screen {c['screen']} "
            f"(shown at {c['shown']}) jumps"
            + (f"; routes of the menus at {', '.join(c['menus'])}"
               if c.get("menus") else ""))
        for line in c.get("notConverted") or []:
            add(f"    not converted: {line.get('source')}: "
                f"{_one_line(line.get('statement') or '')}")

    timed = report.get("timedChoices") or []
    if timed:
        add("")
        add(f"Timed choices' time-outs: {len(timed)}")
    for c in timed:
        add(f"  menu at {c['source']}"
            + (f" (decision {c['decision']})" if c.get("decision")
               else " (linear)")
            + f": a time-out route to label {c['goesTo']}"
            + (f" (the value of {c['variable']})" if c.get("variable")
               else "")
            + f", where the timer of screen {c['screen']} (shown at "
            f"{c['shown']}) jumps")
        for line in c.get("notConverted") or []:
            add(f"    not converted: {line.get('source')}: "
                f"{_one_line(line.get('statement') or '')}")

    if report.get("settings"):
        add("")
        out.extend(_settings_lines(report["settings"]))
    if report.get("hints"):
        add("")
        out.extend(_hints_lines(report["hints"]))

    covered = report.get("scriptCoverage")
    if covered:
        add("")
        out.extend(_script_coverage_lines(covered))

    words = report["converterWords"] + [
        {"kind": "condition", "decision": c["decision"],
         "englishFor": c["englishFor"]} for c in made]
    add("")
    counts = [f"{name} {sum(w['kind'] == kind for w in words)}"
              for kind, name in WORD_KINDS
              if any(w["kind"] == kind for w in words)]
    add(f"Converter words: {', '.join(counts) or 'none'}")
    english: dict[str, dict[str, list[str]]] = {}
    for w in words:
        for tag in w["englishFor"] or []:
            english.setdefault(tag, {}).setdefault(w["kind"], []).append(
                w.get("item") or w.get("decision") or "?")
    if words:
        add("Converter words in English (the catalogue lacks the "
            f"language): {'' if english else 'none'}".rstrip())
    for tag in sorted(english):
        for kind, name in WORD_KINDS:
            ids = english[tag].get(kind, [])
            if not ids:
                continue
            more = len(ids) - ENGLISH_NAMED
            add(f"  {tag} {name}: " + ", ".join(ids[:ENGLISH_NAMED])
                + (f" and {more} more" if more > 0 else ""))

    kept = report["interpolations"]
    add("")
    add(f"Interpolations kept as written: {kept['kept'] or 'none'}"
        + (f" ({_plural(len(kept['expressions']), 'expression')}; "
           "kinetic extract --values FILE gives their values)"
           if kept["kept"] else ""))
    for e in kept["expressions"][:INTERPOLATIONS_NAMED]:
        kinds = ", ".join(f"{name} {e['kinds'][kind]}"
                          for kind, name in INTERPOLATION_KINDS
                          if kind in e["kinds"])
        add(f"  [{e['expression']}]: {e['count']} ({kinds}); "
            f"{e['expression']} {e['why']}; e.g. "
            + ", ".join(e["examples"]))
    more = len(kept["expressions"]) - INTERPOLATIONS_NAMED
    if more > 0:
        add(f"  and {_plural(more, 'expression')} more (--json lists "
            "them all)")

    auto = report.get("autoVoice")
    if auto:
        add("")
        out.extend(_auto_voice_lines(auto))

    base = report["language"]
    listed = [tag for tag in report["languages"] if tag != base]
    if listed:
        add("")
        add(f"Translation coverage: {_plural(len(listed), 'language')}, "
            f"base {base}")
        for tag in listed:
            c = report["coverage"].get(tag)
            if c is None:
                add(f"  {tag}: no readable {language_file.json_path(tag)}")
                continue
            shown = validate_content.percent_text(c["translated"],
                                                  c["strings"])
            add(f"  {tag}: {c['translated']} of {c['strings']} strings "
                f"({shown}); {c['missing']} missing, {c['stale']} stale, "
                f"{c['unchecked']} unchecked, {c['long']} long")
            replaced = report["pictures"].get(tag)
            if replaced is not None and replaced["replaced"]:
                add(f"    pictures replaced: {replaced['replaced']} of "
                    f"{replaced['pictures']}")
    return "\n".join(out) + "\n"


def _settings_lines(settings: list[dict[str, Any]]) -> list[str]:
    """The text report's lines for `settings`: each setting, its value
    and why, and what it hid, its first places named."""
    out = [f"Settings: {len(settings)}"]
    for one in settings:
        hid = one.get("hid") or 0
        places = one.get("places") or []
        out.append(f"  {one.get('name')} = {one.get('value')!r} "
                   f"({one.get('kind')}: {one.get('why')}): hid "
                   f"{_plural(hid, 'line')}"
                   + (f" at {_plural(len(places), 'place')}" if places
                      else ""))
        for place in places[:SETTING_PLACES_NAMED]:
            out.append(f"    {place.get('source')}: {place.get('what')}: "
                       f"{_one_line(place.get('statement') or '')}")
        more = len(places) - SETTING_PLACES_NAMED
        if more > 0:
            out.append(f"    and {_plural(more, 'place')} more (--json "
                       "lists the first 20)")
    return out


def _hints_lines(hints: dict[str, Any]) -> list[str]:
    """The text report's lines for `hints`: the keys given and, per key,
    how many things the run applied it to; then each world a hint keeps
    from being laid out."""
    applied = hints.get("applied") or {}
    out = [f"Hints file: {', '.join(hints.get('keys') or []) or 'empty'}"]
    for key in hints.get("keys") or []:
        records = applied.get(key) or []
        if records:
            out.append(f"  {key}: applied {len(records)} "
                       f"{'time' if len(records) == 1 else 'times'}")
    out.extend(f"  {hints_mod.kept_line(one)}"
               for one in hints.get("keptWorlds") or [])
    return out


def _script_coverage_lines(c: dict[str, Any]) -> list[str]:
    """The text report's lines for `scriptCoverage`."""
    def by(reasons: dict[str, int]) -> str:
        return ", ".join(f"{reason} {n}" for reason, n in reasons.items())

    total = c["sayLines"]
    out = [f"Script coverage: {_plural(total, 'say line')}: placed "
           f"{c['placed']} ({validate_content.percent_text(c['placed'], total)}"
           f"), dropped {c['dropped']}, unreached {c['unreached']}"]
    if c["droppedBy"]:
        out.append(f"  dropped: {by(c['droppedBy'])}")
    if c["unreachedBy"]:
        out.append(f"  unreached: {by(c['unreachedBy'])}")
    labels = c["unreachedLabels"]
    for entry in labels[:COVERAGE_LABELS_NAMED]:
        out.append(
            f"  label {entry['label']} at {entry['source']}: "
            f"{_plural(entry['lines'], 'line')} not reached, "
            f"{entry['reason']}"
            + (f" (through label {entry['entry']})" if entry.get("entry")
               else ""))
    more = len(labels) - COVERAGE_LABELS_NAMED
    if more > 0:
        out.append(f"  and {_plural(more, 'label')} more (--json lists "
                   "them all)")
    return out


def _stops_lines(section: dict[str, Any]) -> list[str]:
    """The text report's stops with no line: the count per type, then the
    first STOPS_NAMED with their type, where they are and the line
    before."""
    stops = section["stops"]
    counts = ", ".join(f"{kind} {n}" for kind, n in section["counts"].items()
                       if n)
    lines = ["", "Stops with no line (no text, no moveOn): "
             + (f"{len(stops)} ({counts})" if stops else "none")]
    for stop in stops[:STOPS_NAMED]:
        if stop["decision"] is None:
            where = "main line"
        elif stop["span"] is not None:
            where = f"shared span {stop['decision']}/{stop['span']}"
        else:
            where = f"route {stop['decision']}/{stop['route']}"
        before = stop["lineBefore"]
        if before is None:
            said = "none"
        else:
            text = before["text"]
            cut = text[:LONGEST_START] + ("..." if len(text) > LONGEST_START
                                          else "")
            speaker = f"{before['speaker']}: " if before["speaker"] else ""
            said = f"{before['id']}, {speaker}\"{cut}\""
        lines.append(f"  {stop['id']} ({stop['type']}, {where}); "
                     f"line before: {said}")
    more = len(stops) - STOPS_NAMED
    if more > 0:
        lines.append(f"  and {more} more {'stop' if more == 1 else 'stops'} "
                     "(--json lists them all)")
    return lines


_AUTO_VOICE_UNUSED = {
    "off": "off (--no-auto-voice)",
    "notLiteral": "not used (config.auto_voice at {source} is not a literal "
                  "string)",
    "notFilled": "not used (config.auto_voice at {source} cannot be filled "
                 "with a line's identifier)",
}


def _auto_voice_lines(auto: dict[str, Any]) -> list[str]:
    """The text report's auto-voice lines: the pattern, and matched and
    missing lines for the base and each language."""
    used = auto.get("used")
    if used is not True:
        why = _AUTO_VOICE_UNUSED.get(str(used), "not used")
        return [f"Auto-voice files: {why.format(source=auto.get('source'))}"]
    base = auto.get("base") or {}
    pattern = json.dumps(auto.get("pattern"), ensure_ascii=False)
    lines = [f"Auto-voice files ({pattern}, "
             f"{auto.get('source')}): base {base.get('matched', 0)} of "
             f"{base.get('lines', 0)} lines matched, "
             f"{base.get('missing', 0)} missing"
             + (f", {base['notShipped']} not shipped"
                if base.get("notShipped") else "")
             + f"; {base.get('explicit', 0)} with a voice statement of "
             "their own"]
    for tag, c in sorted((auto.get("languages") or {}).items()):
        lines.append(f"  {tag}: {c.get('matched', 0)} of "
                     f"{c.get('lines', 0)} lines matched "
                     f"({c.get('own', 0)} own recordings), "
                     f"{c.get('missing', 0)} missing"
                     + (f", {c['notShipped']} not shipped"
                        if c.get("notShipped") else ""))
    return lines


def malformed_branches(command: str, folder: Path,
                       manifest: dict[str, Any]) -> bool:
    """For `kinetic routes` and `export`, which lay out the branches:
    True, with the problems on stderr, when a decision breaks the span
    rules (`span_problems`)."""
    items = _items(manifest)
    branches = manifest.get("branches")
    problems = span_problems(resolve_decisions(items, branches)) \
        if items and isinstance(branches, list) else []
    if not problems:
        return False
    print(f"kinetic {command}: {folder}: the branches are malformed "
          f"(kinetic validate says the same):", file=sys.stderr)
    for problem in problems:
        print(f"  {problem}", file=sys.stderr)
    return True


def run(args: argparse.Namespace) -> int:
    try:
        report = build_report(Path(args.folder))
    except ReportError as exc:
        print(f"kinetic report: {exc}", file=sys.stderr)
        return 2
    if args.json:
        sys.stdout.write(json.dumps(report, indent=2, ensure_ascii=False)
                         + "\n")
    else:
        sys.stdout.write(format_text(report))
    if report["timing"]["branchProblems"]:
        print(f"kinetic report: {args.folder}: the branches are malformed, "
              "so the reading times are not worked out (kinetic validate "
              "says why)", file=sys.stderr)
        return 1
    return 0


def register(subcommands: Any) -> None:
    """Add `report` to the `kinetic` command (kinetic_cli)."""
    argp = subcommands.add_parser(
        "report", help="what a game folder holds: reading time, speakers, "
                       "unused files, long lines, text tag problems, "
                       "translation coverage",
        description="Report what a game folder holds, as text an agent "
                    "can read in place of looking at the screen "
                    "(CREATE.md, \"Checking a conversion: kinetic "
                    "report\").")
    argp.add_argument("folder", help="the game folder (its manifest.json)")
    argp.add_argument("--json", action="store_true",
                      help="print the same report as one JSON object")
    argp.set_defaults(run=run)
