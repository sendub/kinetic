"""Validate a Kinetic content folder against the content format.

Usage:

    kinetic validate <content-dir> [--schema docs/content-schema.json]
        [--ledger FILE] [--strict] [--json]
    python tools/validate_content.py ...   (the same, from a checkout)

A clean folder prints nothing at all and exits 0, so a gate can rely on
silence. Each problem is printed as one line on stdout: `<file>:
<location>: <reason>`, where the location is a manifest JSON path such as
`items[2].frames[1]`, then a count on stderr. Each warning kind below
prints its lines on stderr, then a count, and only when it has warnings.
Each language's coverage is not printed: `--json` and `kinetic report`
give it.

Exit status: 0 when the folder is valid, 1 when it has problems, 2 when
the arguments, the schema file or the `--ledger` file are unusable.
Warnings, of every kind below, leave it 0 unless `--strict` is given:
then a folder with warnings and no problems exits 3 (problems still
exit 1).

`--json` prints one JSON object on stdout and nothing else, and nothing
on stderr unless the folder cannot be read (exit 2, as above):

    {
      "problems": ["manifest.json: items[1].fps: must be ..."],
      "warnings": {"unreachable": [], "backdrop": [], "filler": [],
                   "continues": [], "audio": [],
                   "voice": [], "character": [], "textTag": [],
                   "translation": [
                     "warning: lang/de.json: items.floor-2: no ..."],
                   "poster": []},
      "coverage": {"de": {"strings": 44, "translated": 43, "missing": 1,
                          "stale": 1, "unchecked": 0, "long": 0,
                          "percent": 97.7}},
      "exitStatus": 0
    }

`problems` holds the stdout lines; `warnings` every kind of
WARNING_KINDS, in that order, each a list (empty when none; `poster` is
empty without `--ledger`) of the lines a plain run prints, count lines
left out; `coverage` maps each listed language whose file loads, the base
language left out, to its base strings, the translated ones, the missing
rest, and the stale, unchecked (no `from`) and long ones among the
translated, with the percentage rounded down to 0.1 so that only a
complete language reads 100 (`{}` without languages); `exitStatus` is
the status the run exits with, `--strict` respected.

`--ledger FILE` (a build-ledger.json or media-ledger.json) adds poster
warnings, `poster_warnings`: one `warning: <file>: <location>: <reason>` line
on stderr per video item whose poster the ledger does not record as made at
the item's `startSeconds` from the item's video source, then a count,
printed last. It reads JSON only and decodes nothing. Without `--ledger`
the output is as before. See docs/extracting.md, "The validator's cheap
check".

Unreachable item warnings, `reach_warnings`, need no flag: one `warning:
manifest.json: items[N]: item '<id>' is never shown: <why>` line on stderr
per item that no reading from the opening shows, Play all routes included,
then a count, printed before any audio warnings. The walk is the player's
own forward flow (player/src/machine/machine.ts), so it catches an item
inside a decision's region (after its `after` item, before its
`continueAt` or, for a pure choice, up to its last route or shared span
end) in none of its routes, a shared span no route reaches, a decision that never fires, and what lies past a route end
the walk reaches with no decision open. A manifest without branches
prints none, nor does one whose decisions break the span rules
(`folder_model.span_problems`: a route not after its `after` item,
overlapping routes, a `continueAt` not past every route end, a shared
span breaking the same rules), which are problems and leave no reading
to walk.

Backdrop warnings, `backdrop_warnings`, need no flag and follow the
unreachable item warnings: one `warning: manifest.json: items[N]: text
item '<id>' follows '<card>' directly, which does not carry on (carries
false): it shows the picture before '<card>'` line on stderr per `text`
item directly after a picture with `carries: false` in the same route
spans and shared spans (docs/content-format.md, "Text items"), then a
count. A card ending a route whose join opens with a line draws none,
nor does a line whose path back past the card reaches different
pictures (a covering picture at a join of routes that left different
pictures, its `hide`'s line over each reader's own).

Filler warnings, `filler_warnings`, need no flag and follow the backdrop
warnings: one `warning: manifest.json: branches[B].routes[R].filler:
route '<id>' holds N items: ...` line on stderr per route marked
`filler` (a route going back that holds only its choice's text) holding
more than one item, then a count.

Continues warnings, `continues_warnings`, need no flag and follow the
filler warnings: one `warning: manifest.json: items[N].continues: <type>
item '<id>' plays on (continues) only from an item showing the same
media, and no item leading into it shows its file '<file>' (or frames):
it always starts from its start` line on stderr per video or animation
item with `continues: true` that no item a reading enters it from shows
the same media (docs/content-format.md, "Playing on"), then a count.

Audio warnings, `audio_warnings`, need no flag: one `warning: <file>:
<location>: <reason>` line on stderr per Ogg track file, per looping track
in a format whose decode shifts a loop's start (MP3, Opus in WebM, Vorbis
in Ogg), and per track no item uses, then a count, printed before any
poster warnings. A manifest without audio prints none.

Voice warnings, `voice_warnings`, need no flag: one such line per voice
in `voices` that no item's `speaker` names, and one for a `narrator`
when no item has text without a speaker, then a count, printed between
the audio and poster warnings. A manifest without voices prints none.

Character warnings, `character_warnings`, follow the voice warnings: one
such line per `characters` key no item's `speaker` names and per colour
whose WCAG contrast ratio with the text band (`BAND_BACKGROUND`) is below
4.5:1, then a count. Text tag warnings, `text_tag_warnings`, come next:
one line per unknown tag, unclosed or crossed `{i}`, `{b}`, `{u}`, `{s}` or
`{alt}`, closer with nothing open, `{` that never ends and pause with
no time in seconds, in item texts, prompts and labels and in those of
each listed language file, and one per tag that paces a line (`{w}`,
`{p}`, `{nw}`) in a prompt or a label, which shows whole, and per
speaker name holding a tag, which shows as text, at most 20 per file,
then a count (docs/content-format.md, Characters and Text tags).

Translation warnings, `language_warnings`, need no flag and follow the
voice warnings: one such line per lang/*.json the manifest's
`languages` does not list, then, per listed language, one per base
string its file lacks, per stale translation (its `from` is not the
hash of the base text now) and per item text over 1.5 times its base
or longer than the game's longest base text, each kind capped at 20
lines and a count of the rest; then a count. A language file's
recorded voice lines add the track warnings (an Ogg file, a track no
item names) and one per line for an item the file gives no text, which
never plays. A manifest without `languages` prints none. The coverage
counts come from the same pass (`language_coverage`, which `kinetic
report` shares).

Two layers of checking, per docs/content-format.md §Rules and validator
invariants:

1. `manifest.json` against `docs/content-schema.json` with the `jsonschema`
   library, which handles the schema's `$defs`, `allOf`, and `oneOf` natively.
   A `oneOf` failure is reported as the problems of the item type that matched
   the item's `type`, so each broken field gets its own line.
2. The invariants the schema cannot express: every referenced media file
   (an item's `layers` among them, docs/content-format.md § Layered
   pictures) exists, inside the folder, at a path that obeys the folder-layout rules;
   item ids are unique; the first item is not `text` and every `text` item
   has a media-bearing item (image, animation, or video) before it; an item
   that sets `thought` true has a non-empty `text`, and so does no item
   with `moveOn` (docs/content-format.md § Timing); a text item's
   `keepLayers` and `transition` come only with `layers`
   (docs/content-format.md § Sprites over the reader's picture); each
   text box of
   `boxes` lies inside the stage, an item's `box` names one of them and
   comes with a non-empty `text`, and `side` and `boxClear` come only
   with `box`, while each bubble's picture is a media file as above
   (docs/content-format.md § Text boxes); an animation's, or an
   animated layer's,
   `frameSeconds`, `frameDissolveSeconds` and `frameSounds` have one
   entry per frame and each dissolve is at most its frame's time; a
   layer has `file`, `frames` or `layers` (never `file` and `frames`
   both), its frame fields only with `frames` and `fps` or
   `frameSeconds` with them, and layers nest at most
   `folder_model.MAX_LAYER_DEPTH` deep (docs/content-format.md §
   Layered pictures); a
   video that holds its last
   frame has its `lastFrame` and no `segments`, and `lastFrame` comes
   only with `holdLastFrame`; a video item's playback
   range is sound (`startSeconds` not negative, `endSeconds` greater than
   `startSeconds` and no greater than `durationSeconds`); its optional
   `segments` are sound (each inside the file, with length and a loop
   point before its end, none starting before the one before ends,
   compared exactly; docs/content-format.md § Video segments); a fade
   `transition`, alone or in an array of transitions, has `out` or `in`
   above 0; each `motion`'s easings are
   Ren'Py's names or samples from 0 to 1, a pause takes no ease, a
   `repeat` is true or a count over steps taking time, a `loopFrom`
   comes with a `repeat` and names a step, and no leave track
   repeats for ever, and `motionContinues` comes only with `motion`
   (docs/content-format.md § Motion); each item's `shake` is a wave
   (`amplitude`, with `axis`, `wave` and a `random` wave's `seed`) or a
   `path`, never both (docs/content-format.md § Shakes); the optional
   `branches` table obeys its reference, span, continuingRoute/
   continueAt, `"continue"` result, `follows`/`when`, and `shared`/`then`
   rules, and a route's `picture` is a picture file of the folder
   (docs/content-format.md § Branches); the optional `chapters` have
   unique ids apart from item and decision ids, labels under 120
   characters and a start item each, one chapter per item
   (docs/content-format.md § Chapters); the optional audio obeys its track range, id, ambience
   and `videoSound` length rules, and each track file and each voice's
   reference clip has its script beside it holding the file's bytes, or
   ships as that script alone (docs/content-format.md § Audio,
   § Voices);
   a present `manifest.js` shim embeds JSON equal to `manifest.json`;
   and each language file the manifest's `languages` lists exists with
   its script, passes `docs/lang.schema.json`, and names only items,
   speakers, decisions, routes and chapters the manifest has, and its
   recorded
   voice lines (`voice`) check as the manifest's tracks do, each naming
   an item with text and a track of that file, and each of its
   per-language pictures (`files`) replaces a picture path the manifest
   uses (a route's `picture` among them) with a picture file under
   lang/<tag>/ (docs/content-format.md
   § Translations, § Per-language pictures).
"""

from __future__ import annotations

import argparse
import bisect
import heapq
import json
import re
import sys
from pathlib import Path
from typing import Any, Callable, Iterator

import jsonschema
from jsonschema import Draft202012Validator, validators

from . import audio_format, folder_model, language_file, paths, text_tags
from .folder_model import iter_media_paths
from .version import add_version_option

# docs/*.schema.json in a checkout, package data in an installed wheel.
DEFAULT_SCHEMA = paths.SCHEMA_FILE
DEFAULT_LANG_SCHEMA = paths.LANG_SCHEMA_FILE

# The folder model (media paths, tracks, voices, decisions and the
# reading walk) lives in the package, which `kinetic report` shares;
# these names are the validator's own for it.
_audio_tracks = folder_model.audio_tracks
_voice_entries = folder_model.voice_entries
_scripted_files = folder_model.scripted_files
_Decision = folder_model.Decision
_resolve_decisions = folder_model.resolve_decisions
_shown_by_play_all = folder_model.shown_by_play_all
_span_problems = folder_model.span_problems

MANIFEST_NAME = "manifest.json"
SHIM_NAME = "manifest.js"
SHIM_PREFIX = "window.KINETIC_MANIFEST = "

# Folder-layout grammar, in step with $defs/path in docs/content-schema.json:
# one path segment, and the flat file name that must be the last segment.
# `_path_rule` re-derives the same rules one clause at a time so a failure can
# name the clause it broke.
_SEGMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
# $defs/imagePath's extension list (both schemas): a browser picture.
IMAGE_EXT_PATTERN = "\\.(png|jpg|jpeg|webp|gif|jxl)$"
# $defs/color in docs/content-schema.json: a #rrggbb colour.
COLOR_PATTERN = "^#[0-9A-Fa-f]{6}$"
_BASENAME = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}"
    r"(?:\.(?:f[0-9]{3}|poster|last|thumb))?\.[A-Za-z0-9]+",
)


# ---------------------------------------------------------------------------
# Reporting helpers
# ---------------------------------------------------------------------------

def _loc(parts: Any) -> str:
    """Render an instance path as a manifest location, e.g. items[2].file."""
    out = ""
    for part in parts:
        if isinstance(part, int):
            out += f"[{part}]"
        elif out:
            out += f".{part}"
        else:
            out = str(part)
    return out or "<root>"


def _sort_key(parts: Any) -> list[tuple[int, int, str]]:
    """Order instance paths numerically by index: items[2] before items[10]."""
    return [(0, p, "") if isinstance(p, int) else (1, 0, str(p)) for p in parts]


def _line(loc: str, reason: str, file: str = MANIFEST_NAME) -> str:
    return f"{file}: {loc}: {reason}"


def _is_path_pattern(error: jsonschema.ValidationError,
                     path_pattern: str | None) -> bool:
    return (error.validator == "pattern" and path_pattern is not None
            and error.validator_value == path_pattern)


def _is_type_const(error: jsonschema.ValidationError) -> bool:
    path = list(error.relative_schema_path)
    return error.validator == "const" and len(path) >= 2 and path[-2] == "type"


def _path_rule(value: str) -> str | None:
    """Return why a media path breaks the folder-layout rules, or None.

    Mirrors `$defs/path` in docs/content-schema.json so the broken rule can be
    named in plain words: a POSIX path relative to the content folder root —
    subfolders allowed (a bucket like `media/ab/`), segments of
    `[A-Za-z0-9._-]` that each start with a letter or digit, so no empty or
    dot-leading segment, no `..`, no absolute path, no backslash, no drive
    letter or scheme, no whitespace — whose LAST segment is still a flat media
    file name: an id-shaped stem, at most one derivative suffix (`.fNNN`,
    `.poster`, `.last`, `.thumb`), then an extension. Image extensions are limited
    to browser image formats in the schema (`imagePath`); a video file
    takes any extension (`videoPath`, docs/plan.md Phase 26). See
    docs/content-format.md, "Naming conventions".
    """
    if value.startswith("/"):
        return 'path must be relative to the content folder (no leading "/")'
    if "\\" in value:
        return 'path must use POSIX "/" separators'
    if ".." in value:
        return 'path must contain no ".." segments'
    if ":" in value:
        return "path must contain no drive letter or URL scheme"
    if any(ch.isspace() for ch in value):
        return "path must contain no whitespace"
    segments = value.split("/")
    if any(_SEGMENT.fullmatch(segment) is None for segment in segments):
        return ("every path segment must be non-empty and start with a letter "
                "or digit")
    if _BASENAME.fullmatch(segments[-1]) is None:
        return ("file name must be an id-shaped name plus an extension "
                "(at most one derivative suffix: .fNNN, .poster, .last, .thumb)")
    return None


def _picture_field(path: list[Any]) -> bool:
    """A language file's `files` value, a route's `picture`, a layer's
    `file`, a text box's bubble `file` or a transition's `mask`."""
    return path[:1] == ["files"] or (path[:1] == ["branches"]
                                     and path[-1:] == ["picture"]) \
        or (path[:1] == ["items"] and len(path) in (4, 5)
            and path[2] == "transition" and path[-1] == "mask") \
        or (path[:1] == ["items"] and len(path) >= 5
            and path[2] == "layers"
            and (path[-1] == "file" or path[-2:-1] == ["frames"])) \
        or (path[:1] == ["boxes"] and len(path) == 5
            and path[2] == "bubbles" and path[-1] == "file")


def _decorate(error: jsonschema.ValidationError,
              path_pattern: str | None) -> str:
    """Plain-language reason for a schema violation."""
    kind, value = error.validator, error.instance
    if _is_path_pattern(error, path_pattern):
        rule = _path_rule(value) if isinstance(value, str) else None
        if rule:
            return f"invalid media path {value!r}: {rule}"
    if kind == "const":
        return f"must be {error.validator_value!r} (found {value!r})"
    if kind == "enum":
        return f"must be one of {list(error.validator_value)} (found {value!r})"
    if kind == "type":
        return f"must be of type {error.validator_value}"
    if kind == "minimum":
        return f"must be at least {error.validator_value} (found {value!r})"
    if kind == "exclusiveMinimum":
        return f"must be greater than {error.validator_value} (found {value!r})"
    if kind == "maximum":
        return f"must be at most {error.validator_value} (found {value!r})"
    if kind == "minItems" and isinstance(value, list):
        return f"must have at least {error.validator_value} entries (found {len(value)})"
    if kind == "maxItems" and isinstance(value, list):
        return f"must have at most {error.validator_value} entries (found {len(value)})"
    if kind == "pattern" and error.validator_value == IMAGE_EXT_PATTERN \
            and isinstance(value, str) \
            and _picture_field(list(error.absolute_path)):
        # A language file's picture replacement (Phase 61 item 6), a
        # route's picture (item 7), a layer's file (Phase 64 item 8) or a
        # bubble's file (item 10).
        return (f"must be a picture file: png, jpg, jpeg, webp, gif or jxl "
                f"(found {value!r})")
    if kind == "pattern" and error.validator_value == COLOR_PATTERN \
            and isinstance(value, str):
        return f"must be a colour written #rrggbb (found {value!r})"
    if kind == "pattern" and error.validator_value == \
            language_file.TAG_PATTERN and isinstance(value, str):
        return _tag_rule(value)
    if kind == "pattern" and error.validator_value == "\\S" \
            and isinstance(value, str):
        return f"must hold at least one non-space character (found {value!r})"
    if kind == "uniqueItems" and isinstance(value, list):
        repeated = next((v for i, v in enumerate(value) if v in value[:i]),
                        None)
        return f"must not repeat an entry (found {repeated!r} twice)"
    if kind == "pattern" and "propertyNames" in error.absolute_schema_path:
        # The error sits on the object; only the message can name the key.
        return (f"name {value!r} does not match pattern "
                f"{error.validator_value}")
    if kind == "pattern":
        return f"does not match pattern {error.validator_value}"
    return error.message


def _tag_rule(value: str) -> str:
    """Why a language tag fails $defs/languageTag, in plain words."""
    canonical = language_file.canonical_tag(value)
    if canonical is None:
        return (f"{value!r} is not a BCP 47 tag of the form "
                "language[-Script][-REGION][-variant] (de, zh-Hans, pt-BR, "
                "es-419)")
    return f"{value!r} must be written {canonical!r} (canonical casing)"


def _one_of_lines(
    error: jsonschema.ValidationError,
    path_pattern: str | None,
) -> Iterator[tuple[list[Any], str]]:
    """Problems of the branch(es) of a oneOf/anyOf that the instance matches.

    Context errors carry the branch index as the first element of their
    relative schema path. The branch whose `type` const matched is the item's
    declared type, so its errors are the real problems; the other branches only
    complain about fields that item type does not have.
    """
    branches: dict[Any, list[jsonschema.ValidationError]] = {}
    for branch_error in error.context:
        path = branch_error.relative_schema_path
        index = path[0] if path else None
        branches.setdefault(index, []).append(branch_error)

    type_errors = [e for errs in branches.values() for e in errs if _is_type_const(e)]
    matching = {i: errs for i, errs in branches.items()
                if not any(_is_type_const(e) for e in errs)}
    if not matching and type_errors:
        allowed = ", ".join(str(e.validator_value) for e in type_errors)
        yield list(error.absolute_path) + ["type"], (
            f"item type {type_errors[0].instance!r} is not one of {allowed}"
        )
        return
    if not matching:
        index = min(branches, key=lambda i: len(branches[i]))
        matching = {index: branches[index]}
    elif len(matching) > 1:
        index = min(matching, key=lambda i: len(matching[i]))
        matching = {index: matching[index]}

    for errs in matching.values():
        for branch_error in errs:
            yield (list(branch_error.absolute_path),
                   _decorate(branch_error, path_pattern))


def _path_pattern_of(schema: Any) -> str | None:
    """$defs/path's pattern, so media-path errors can name the broken rule."""
    if not isinstance(schema, dict):
        return None
    path_def = schema.get("$defs", {}).get("path", {})
    pattern = path_def.get("pattern") if isinstance(path_def, dict) else None
    return pattern if isinstance(pattern, str) else None


def schema_problems(manifest: Any, schema: Any) -> list[tuple[list[Any], str]]:
    """(instance path, reason) pairs for every schema violation."""
    try:
        validator_cls = validators.validator_for(
            schema, default=Draft202012Validator)
        validator_cls.check_schema(schema)
    except jsonschema.SchemaError as exc:
        return [[], f"schema is invalid: {exc.message}"]
    path_pattern = _path_pattern_of(schema)
    problems: list[tuple[list[Any], str]] = []
    for error in validator_cls(schema).iter_errors(manifest):
        if error.validator in ("oneOf", "anyOf") and error.context:
            problems.extend(_one_of_lines(error, path_pattern))
        else:
            problems.append(
                (list(error.absolute_path), _decorate(error, path_pattern)))
    return problems


# ---------------------------------------------------------------------------
# Filesystem invariants
# ---------------------------------------------------------------------------

def media_problems(content_dir: Path, manifest: Any,
                   schema_locs: set[str] = frozenset()) -> list[str]:
    """Invariant 2: every referenced path exists in the folder; plus path
    rules. An audio track's file, or a voice's, may be absent when its
    script is there: the player reads only the script
    (docs/content-format.md § Audio, § Voices)."""
    root = content_dir.resolve()
    scripted = {loc for loc, _value in _scripted_files(manifest)}
    problems: list[str] = []
    for loc, value in iter_media_paths(manifest):
        if not isinstance(value, str):
            continue  # the schema reports non-string media values
        rule = _path_rule(value)
        if rule:
            # The schema reports the same rule via $defs/path; say it once.
            if loc not in schema_locs:
                problems.append(_line(loc, rule))
            continue
        target = content_dir / value
        if not target.exists() and loc in scripted:
            # An assembled folder ships a track's or voice's script alone
            # (audio_script_problems checks it).
            script = audio_format.script_path(content_dir, value)
            if not script.is_file():
                problems.append(_line(loc, (
                    f"media file {value!r} does not exist in the folder, "
                    f"nor its script {value + audio_format.SUFFIX!r}")))
        elif not target.exists():
            problems.append(_line(loc, f"media file {value!r} does not exist "
                                       "in the folder"))
        elif not target.is_file():
            problems.append(_line(loc, f"{value!r} is a directory, not a file"))
        elif not target.resolve().is_relative_to(root):
            problems.append(_line(loc, f"media file {value!r} resolves outside "
                                       "the content folder"))
    return problems


def id_problems(manifest: Any) -> list[str]:
    """Invariant 3: item ids are unique."""
    items = manifest.get("items") if isinstance(manifest, dict) else None
    if not isinstance(items, list):
        return []
    seen: dict[str, int] = {}
    problems: list[str] = []
    for i, item in enumerate(items):
        if not isinstance(item, dict) or "id" not in item:
            continue
        item_id = item["id"]
        if not isinstance(item_id, str):
            continue  # the schema reports non-string ids
        if item_id in seen:
            problems.append(_line(f"items[{i}].id",
                                  f"duplicate id {item_id!r} (first used by "
                                  f"items[{seen[item_id]}])"))
        else:
            seen[item_id] = i
    return problems


MEDIA_ITEM_TYPES = frozenset({"image", "animation", "video"})


def text_item_problems(manifest: Any) -> list[str]:
    """Ordering invariants for `text` items (docs/content-format.md §Text items).

    The first item is not `text`, and every `text` item has some
    media-bearing item (image, animation, or video) before it. Item 0 is
    reported once, as a leading `text` item; a later `text` item with no
    media before it is reported as missing its visual.
    """
    items = manifest.get("items") if isinstance(manifest, dict) else None
    if not isinstance(items, list):
        return []
    problems: list[str] = []
    seen_media = False
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            continue  # the schema reports non-object items
        item_type = item.get("type")
        if item_type == "text":
            if i == 0:
                problems.append(_line("items[0]",
                                      'first item must not be type "text"'))
            elif not seen_media:
                problems.append(_line(f"items[{i}]",
                                      "text item has no media-bearing item "
                                      "(image, animation, or video) before it"))
        elif item_type in MEDIA_ITEM_TYPES:
            seen_media = True
    return problems


def thought_problems(manifest: Any) -> list[str]:
    """Cross-field rule: an item sets `thought` true only with a non-empty `text`.

    The schema allows `thought` on every item type that can carry text but
    cannot tie it to `text` being present, so this reports each item that
    marks its line as a thought with nothing to mark. `thought: false` and
    an absent `thought` are fine. A non-boolean `thought` is the schema's
    problem, not this one.
    """
    items = manifest.get("items") if isinstance(manifest, dict) else None
    if not isinstance(items, list):
        return []
    problems: list[str] = []
    for i, item in enumerate(items):
        if not isinstance(item, dict) or item.get("thought") is not True:
            continue  # false, absent, or non-boolean: nothing to check here
        text = item.get("text")
        if not isinstance(text, str) or not text.strip():
            problems.append(_line(f"items[{i}].thought",
                                  'must not be true without non-empty "text"'))
    return problems


def move_on_problems(manifest: Any) -> list[str]:
    """Cross-field rule: an item with `moveOn` has no non-empty `text`.

    A timed item (docs/content-format.md § Timing, since 1.21.0) moves on by
    itself and is never a place to stop, so it cannot carry a line the
    reader must read; the schema cannot tie the field to `text`. Its shape
    (seconds at least 0, or `"media"` on an animation or a video) is the
    schema's.
    """
    items = manifest.get("items") if isinstance(manifest, dict) else None
    if not isinstance(items, list):
        return []
    problems: list[str] = []
    for i, item in enumerate(items):
        if not isinstance(item, dict) or "moveOn" not in item:
            continue
        text = item.get("text")
        if isinstance(text, str) and text.strip():
            problems.append(_line(
                f"items[{i}].moveOn",
                'must not be set with a non-empty "text": a timed item '
                "moves on by itself, and a line waits for the reader"))
    return problems


def over_layers_problems(manifest: Any) -> list[str]:
    """A text item's sprites over the reader's picture (docs/content-format
    .md § Sprites over the reader's picture): `keepLayers`, which draws
    them over the picture's own, and a `transition`, which brings in the
    picture with them, come only with `layers`. The schema checks each
    field's own shape on text items (and keeps `keepLayers` off picture
    items); a malformed value is its problem, not this one."""
    items = manifest.get("items") if isinstance(manifest, dict) else None
    problems: list[str] = []
    for i, item in enumerate(items if isinstance(items, list) else []):
        if not isinstance(item, dict) or item.get("type") != "text":
            continue
        if "keepLayers" in item and "layers" not in item:
            problems.append(_line(f"items[{i}].keepLayers",
                                  'must not be set without "layers"'))
        if "transition" in item and "layers" not in item:
            problems.append(_line(
                f"items[{i}].transition",
                'must not be set on a text item without "layers": a line '
                'shows the picture already on screen'))
    return problems


def box_problems(manifest: Any) -> list[str]:
    """Text boxes (docs/content-format.md § Text boxes): each box of
    `boxes` lies inside the stage (the manifest's `width` x `height`) and
    its `padding` leaves it some room both ways; an
    item's `box` names a box of `boxes` and comes with a non-empty
    `text`; `side` and `boxClear` come only with `box`. The schema checks
    each field's own shape (areas above 0, sides `in` or `out`, bubble
    files pictures) and the media check that bubble files exist; a
    malformed value is the schema's problem, not this one."""
    if not isinstance(manifest, dict):
        return []
    problems: list[str] = []
    boxes = manifest.get("boxes")
    table = boxes if isinstance(boxes, dict) else {}
    width, height = manifest.get("width"), manifest.get("height")
    for name, box in table.items():
        if not isinstance(box, dict):
            continue
        nums = [_numeric_field(box, k) for k in ("x", "y", "width", "height")]
        if any(n is None for n in nums):
            continue
        x, y, w, h = nums
        for edge, limit, what in ((x + w, width, "width"),
                                  (y + h, height, "height")):
            if isinstance(limit, int) and not isinstance(limit, bool) \
                    and edge > limit:
                axis = "x + width" if what == "width" else "y + height"
                problems.append(_line(
                    f"boxes.{name}",
                    f"must lie inside the stage: {axis} is {edge:g}, past "
                    f"the manifest's {what} {limit}"))
        padding = box.get("padding")
        # An area not above 0 is the schema's problem, not this one.
        if isinstance(padding, dict) and w > 0 and h > 0:
            insets = [_numeric_field(padding, k)
                      for k in ("left", "right", "top", "bottom")]
            if all(n is not None for n in insets):
                left, right, top, bottom = insets
                for sides, room, what in ((left + right, w, "width"),
                                          (top + bottom, h, "height")):
                    if sides >= room:
                        pair = ("left + right" if what == "width"
                                else "top + bottom")
                        problems.append(_line(
                            f"boxes.{name}.padding",
                            f"must leave the box some room: {pair} is "
                            f"{sides:g}, not less than its {what} {room:g}"))
    items = manifest.get("items")
    for i, item in enumerate(items if isinstance(items, list) else []):
        if not isinstance(item, dict):
            continue
        base = f"items[{i}]"
        name = item.get("box")
        if "box" in item and isinstance(name, str):
            if name not in table:
                problems.append(_line(f"{base}.box",
                                      f"no box named {name!r} in boxes"))
            text = item.get("text")
            if not isinstance(text, str) or not text.strip():
                problems.append(_line(f"{base}.box",
                                      'must not be set without non-empty '
                                      '"text"'))
        for field in ("side", "boxClear"):
            if field in item and "box" not in item:
                problems.append(_line(f"{base}.{field}",
                                      'must not be set without "box"'))
    return problems


BRANCH_PROMPT_MAX = 200
BRANCH_LABEL_MAX = 120


def branches_problems(manifest: Any) -> list[str]:
    """Cross-field rules for the optional top-level `branches` table.

    Per docs/content-format.md § Branches: decision ids are unique across
    `branches` and distinct from every item id; route ids are unique within
    a decision; `after`, route `start`/`end`, and `continueAt` resolve to
    existing item ids; `continuingRoute` names a route of its own decision;
    a route's `start` is not after its `end` in array order; the route
    spans of one decision are disjoint and none contains that decision's
    `after` item; `after`'s item index precedes every route `start`;
    `continueAt` is required with `continuingRoute` and forbidden without
    it, and resolves to an item after every route `end`; a route whose
    `result` is `"continue"` needs that pair on its decision (a pure choice
    has no join to continue to); `prompt` is shorter than 200 characters
    and every route `label` shorter than 120; and the decision's own
    `shared` spans obey rule 28 (`_shared_span_rules`). An unresolvable or
    non-string reference is reported once, and the checks that would
    compare it are skipped.
    """
    if not isinstance(manifest, dict):
        return []
    branches = manifest.get("branches")
    if not isinstance(branches, list):
        return []  # absent, or the schema reports a non-array
    items = manifest.get("items")
    item_index: dict[str, int] = {}
    if isinstance(items, list):
        for i, item in enumerate(items):
            if isinstance(item, dict) and isinstance(item.get("id"), str):
                item_index.setdefault(item["id"], i)
    problems: list[str] = []
    branch_seen: dict[str, int] = {}

    def resolve(value: Any, loc: str) -> int | None:
        """Item index of a reference, reporting it when it does not resolve."""
        if not isinstance(value, str):
            return None  # absent, or the schema reports a non-string
        index = item_index.get(value)
        if index is None:
            problems.append(_line(loc, f"no item has id {value!r}"))
        return index

    for bi, branch in enumerate(branches):
        if not isinstance(branch, dict):
            continue  # the schema reports non-object decisions
        base = f"branches[{bi}]"
        branch_id = branch.get("id")
        if isinstance(branch_id, str):
            if branch_id in item_index:
                problems.append(_line(
                    f"{base}.id",
                    f"duplicate id {branch_id!r} (already used by an item)"))
            elif branch_id in branch_seen:
                problems.append(_line(
                    f"{base}.id",
                    f"duplicate id {branch_id!r} (first used by "
                    f"branches[{branch_seen[branch_id]}])"))
            else:
                branch_seen[branch_id] = bi
        prompt = branch.get("prompt")
        if isinstance(prompt, str) and len(prompt) >= BRANCH_PROMPT_MAX:
            problems.append(_line(
                f"{base}.prompt",
                f"must be shorter than {BRANCH_PROMPT_MAX} characters "
                f"(found {len(prompt)})"))
        after_loc = f"{base}.after"
        after_idx = resolve(branch.get("after"), after_loc)

        routes = branch.get("routes")
        routes = routes if isinstance(routes, list) else []
        route_ids: dict[str, int] = {}
        spans: list[tuple[int, int, str]] = []
        continue_routes: list[str] = []
        for ri, route in enumerate(routes):
            if not isinstance(route, dict):
                continue  # the schema reports non-object routes
            rbase = f"{base}.routes[{ri}]"
            route_id = route.get("id")
            if isinstance(route_id, str):
                if route_id in route_ids:
                    problems.append(_line(
                        f"{rbase}.id",
                        f"duplicate route id {route_id!r} (first used by "
                        f"{base}.routes[{route_ids[route_id]}])"))
                else:
                    route_ids[route_id] = ri
            if route.get("result") == "continue":
                continue_routes.append(rbase)
            label = route.get("label")
            if isinstance(label, str) and len(label) >= BRANCH_LABEL_MAX:
                problems.append(_line(
                    f"{rbase}.label",
                    f"must be shorter than {BRANCH_LABEL_MAX} characters "
                    f"(found {len(label)})"))
            start_idx = resolve(route.get("start"), f"{rbase}.start")
            end_idx = resolve(route.get("end"), f"{rbase}.end")
            if start_idx is not None and end_idx is not None \
                    and start_idx > end_idx:
                problems.append(_line(
                    f"{rbase}.start",
                    f"route start items[{start_idx}] must not come after its "
                    f"end items[{end_idx}] in array order"))
            if start_idx is not None and end_idx is not None:
                spans.append((start_idx, end_idx, rbase))
            if start_idx is not None and after_idx is not None \
                    and start_idx <= after_idx:
                if end_idx is not None and after_idx <= end_idx:
                    problems.append(_line(
                        f"{rbase}.start",
                        f"route span items[{start_idx}]..items[{end_idx}] "
                        f"contains the decision's after item "
                        f"items[{after_idx}]"))
                else:
                    problems.append(_line(
                        f"{rbase}.start",
                        f"route must start after the decision's after item "
                        f"items[{after_idx}] (found items[{start_idx}])"))
        for si in range(len(spans)):
            for sj in range(si):
                a_s, a_e, a_loc = spans[si]
                b_s, b_e, b_loc = spans[sj]
                if max(a_s, b_s) <= min(a_e, b_e):
                    problems.append(_line(
                        a_loc,
                        f"route span items[{a_s}]..items[{a_e}] overlaps the "
                        f"span items[{b_s}]..items[{b_e}] of "
                        f"{b_loc}"))
        continuing = branch.get("continuingRoute")
        continue_loc = f"{base}.continueAt"
        has_continue_at = "continueAt" in branch
        continue_idx = None
        if isinstance(continuing, str):
            if continuing not in route_ids:
                problems.append(_line(
                    f"{base}.continuingRoute",
                    f"names no route of this decision ({continuing!r})"))
            if not has_continue_at:
                problems.append(_line(
                    continue_loc,
                    "is required when continuingRoute is present"))
        elif continuing is not None:
            pass  # the schema reports a non-string continuingRoute
        if has_continue_at:
            continue_idx = resolve(branch.get("continueAt"), continue_loc)
            if not isinstance(continuing, str):
                problems.append(_line(
                    continue_loc,
                    "is allowed only with continuingRoute"))
            ends = [e for _s, e, _loc in spans]
            if continue_idx is not None and ends \
                    and continue_idx <= max(ends):
                problems.append(_line(
                    continue_loc,
                    f"must resolve to an item after every route end "
                    f"items[{max(ends)}] (found items[{continue_idx}])"))
        joins = isinstance(continuing, str) and has_continue_at
        if not joins:
            for rbase in continue_routes:
                problems.append(_line(
                    f"{rbase}.result", _CONTINUE_NEEDS_A_JOIN))
        problems += _shared_span_rules(
            branch, base, route_ids, spans, after_idx, continue_idx, joins,
            resolve)
    return problems


_CONTINUE_NEEDS_A_JOIN = (
    '"continue" needs the decision\'s continuingRoute and continueAt: '
    "without them there is no join to continue to")


def _shared_span_rules(branch: dict[str, Any], base: str,
                       route_ids: dict[str, int],
                       route_spans: list[tuple[int, int, str]],
                       after_idx: int | None, continue_idx: int | None,
                       joins: bool, resolve: Any) -> list[str]:
    """One decision's `shared` and `sharedHolding` spans
    (docs/content-format.md § Branches, rule 28): ids unique among its
    route and span ids, `start`/`end` resolving in order, each span after
    `after`, overlapping none of its routes or other spans, ending before
    `continueAt`, and a `"continue"` result only with the join. `resolve`
    reports a reference that does not resolve, once. A list that is not
    an array the schema reports."""
    problems: list[str] = []
    first_use = {route_id: f"{base}.routes[{ri}]"
                 for route_id, ri in route_ids.items()}
    laid: list[tuple[int, int, str]] = []
    for key, si, span in folder_model.span_entries(branch):
        if not isinstance(span, dict):
            continue  # the schema reports non-object spans
        sbase = f"{base}.{key}[{si}]"
        span_id = span.get("id")
        if isinstance(span_id, str):
            if span_id in first_use:
                problems.append(_line(
                    f"{sbase}.id",
                    f"duplicate span id {span_id!r} (first used by "
                    f"{first_use[span_id]})"))
            else:
                first_use[span_id] = sbase
        if span.get("result") == "continue" and not joins:
            problems.append(_line(f"{sbase}.result", _CONTINUE_NEEDS_A_JOIN))
        start_idx = resolve(span.get("start"), f"{sbase}.start")
        end_idx = resolve(span.get("end"), f"{sbase}.end")
        if start_idx is None or end_idx is None:
            continue
        if start_idx > end_idx:
            problems.append(_line(
                f"{sbase}.start",
                f"shared span start items[{start_idx}] must not come after "
                f"its end items[{end_idx}] in array order"))
        if after_idx is not None and start_idx <= after_idx:
            problems.append(_line(
                f"{sbase}.start",
                f"shared span items[{start_idx}]..items[{end_idx}] contains "
                f"the decision's after item items[{after_idx}]"
                if after_idx <= end_idx else
                f"shared span must start after the decision's after item "
                f"items[{after_idx}] (found items[{start_idx}])"))
        for other_s, other_e, other_loc in route_spans + laid:
            if max(start_idx, other_s) <= min(end_idx, other_e):
                problems.append(_line(
                    sbase,
                    f"shared span items[{start_idx}]..items[{end_idx}] "
                    f"overlaps the span items[{other_s}]..items[{other_e}] "
                    f"of {other_loc}"))
        laid.append((start_idx, end_idx, sbase))
        if continue_idx is not None and continue_idx <= end_idx:
            problems.append(_line(
                f"{sbase}.end",
                f"shared span must end before the decision's continueAt "
                f"items[{continue_idx}] (found items[{end_idx}])"))
    return problems


def shared_problems(manifest: Any) -> list[str]:
    """The rules on shared spans that look past one decision
    (docs/content-format.md § Branches, rules 29, 30, 34, 35 and 36): a
    decision a span holds lies inside it, and that span is a
    `sharedHolding` one; a between-only span is as `_between_problems`
    says, and a route going back as `_return_problems` does; a
    route's or a span's `then` names a span
    of its own decision or of one enclosing it (the nearest with that id,
    through routes and spans), a span's not itself, and on the continuing
    route a span of its own decision whose span `then`s, each its own
    decision's, lead to a `"continue"` one; and no `then` leads back into
    a span holding the route or span that names it. A span or `then` the
    schema or `branches_problems` reports for its own shape is passed over
    here."""
    if not isinstance(manifest, dict):
        return []
    branches = manifest.get("branches")
    items = manifest.get("items")
    if not isinstance(branches, list) or not isinstance(items, list):
        return []
    item_index: dict[str, int] = {}
    for i, item in enumerate(items):
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            item_index.setdefault(item["id"], i)

    def index_of(value: Any) -> int | None:
        return item_index.get(value) if isinstance(value, str) else None

    def spans_of(branch: Any) -> list[Any]:
        """Its span entries, `shared`'s then `sharedHolding`'s."""
        return [span for _k, _i, span in folder_model.span_entries(branch)]

    def span_at(branch: Any, where: tuple[str, int]) -> Any:
        return branch[where[0]][where[1]]

    def bounds(part: Any) -> tuple[int, int] | None:
        if not isinstance(part, dict):
            return None
        start, end = index_of(part.get("start")), index_of(part.get("end"))
        return None if start is None or end is None or start > end \
            else (start, end)

    problems: list[str] = []
    holders = folder_model.enclosing_holders(items, branches)
    # Rule 29: a decision a span holds lies inside it, and that span is a
    # `sharedHolding` one (an older player would enter a `shared` one).
    for bi, (outer, where) in sorted(holders.items()):
        if where is None:
            continue
        span = span_at(branches[outer], where)
        held = bounds(span)
        if held is None:
            continue
        branch = branches[bi]
        if where[0] != "sharedHolding":
            after = index_of(branch.get("after"))
            problems.append(_line(
                f"branches[{outer}].{where[0]}[{where[1]}]",
                f"shared span {span.get('id')!r} holds decision "
                f"{branch.get('id')!r} (after items[{after}]): a span "
                f"holding a decision goes in sharedHolding, which a player "
                f"older than 1.16.0 never enters"))
        routes = branch.get("routes")
        parts = [(f"routes[{ri}]", "route span", route) for ri, route
                 in enumerate(routes if isinstance(routes, list) else [])]
        parts += [(f"{key}[{sj}]", "shared span", other)
                  for key, sj, other in folder_model.span_entries(branch)]
        for where, what, part in parts:
            got = bounds(part)
            if got is None or (held[0] <= got[0] and got[1] <= held[1]):
                continue
            problems.append(_line(
                f"branches[{bi}].{where}",
                f"{what} items[{got[0]}]..items[{got[1]}] leaves shared "
                f"span {span.get('id')!r} of decision "
                f"{branches[outer].get('id')!r} (items[{held[0]}].."
                f"items[{held[1]}]), which holds this decision: a decision "
                f"inside a shared span lies inside it"))

    def lookup(bi: int, name: str) -> tuple[int, Any] | None:
        holder, depth = bi, 0
        while True:
            found = next((span for span in spans_of(branches[holder])
                          if isinstance(span, dict)
                          and span.get("id") == name), None)
            if found is not None:
                return holder, found
            if holder not in holders or depth >= len(branches):
                return None
            holder, depth = holders[holder][0], depth + 1

    def continues(bi: int, span: Any) -> str | None:
        """Why the continuing route's chain from ``span`` (its own
        decision's) does not end in a `"continue"` span; None when it
        does."""
        path = [span.get("id")]
        for _depth in range(len(spans_of(branches[bi])) + 1):
            name = span.get("then")
            through = "".join(f", which goes on to {step!r}"
                              for step in path[1:])
            if not isinstance(name, str):
                result = span.get("result", "ending")
                return None if result == "continue" else (
                    f"found {path[0]!r}{through}, whose result is "
                    f"{json.dumps(result)}")
            nxt = lookup(bi, name)
            if nxt is None or nxt[1] is span:
                return None  # reported at that span's then
            if nxt[0] != bi:
                return (f"found {path[0]!r}{through}, which goes on to "
                        f"{name!r} of decision "
                        f"{branches[nxt[0]].get('id')!r}")
            path.append(name)
            span = nxt[1]
        return None

    # Rule 30: a route's or a span's then names a span it can reach.
    for bi, branch in enumerate(branches):
        if not isinstance(branch, dict) \
                or not isinstance(branch.get("routes"), list):
            continue
        sites = [(f"routes[{ri}]", route) for ri, route
                 in enumerate(branch["routes"])]
        sites += [(f"{key}[{si}]", span)
                  for key, si, span in folder_model.span_entries(branch)]
        for where, site in sites:
            if not isinstance(site, dict) \
                    or not isinstance(site.get("then"), str):
                continue  # absent, or the schema reports a non-id
            name = site["then"]
            loc = f"branches[{bi}].{where}.then"
            found = lookup(bi, name)
            if found is None:
                problems.append(_line(
                    loc,
                    f"names no shared span of this decision or of one "
                    f"enclosing it ({name!r})"))
                continue
            if where.startswith("shared") and found == (bi, site):
                problems.append(_line(
                    loc, f"names its own span ({name!r}); it must name "
                    f"another"))
                continue
            if where.startswith("shared") \
                    or site.get("id") != branch.get("continuingRoute"):
                continue
            why = (f"found {name!r} of decision "
                   f"{branches[found[0]].get('id')!r}"
                   if found[0] != bi else continues(bi, found[1]))
            if why is None:
                continue
            problems.append(_line(
                loc,
                f"the continuing route's then must name a shared span of "
                f"its own decision whose result is \"continue\" ({why})"))

    problems += _between_problems(branches, lookup)
    problems += _return_problems(branches, holders)

    # Rule 34: no then leads back into a span holding what names it.
    for bi, kind, at, name, held, owner in folder_model.then_loops(
            items, branches):
        what = "route" if kind == "routes" else "span"
        own = kind != "routes" and \
            span_at(branches[bi], (kind, at)).get("id") == held \
            and branches[bi].get("id") == owner
        back = (f"this span" if own else
                f"shared span {held!r} of decision {owner!r}, which holds "
                f"this {what}")
        problems.append(_line(
            f"branches[{bi}].{kind}[{at}].then",
            f"names {name!r}, which leads back to {back}: a reading would "
            f"go round for ever"))
    return problems


def _return_problems(branches: list[Any],
                     holders: dict[int, tuple[int, Any]]) -> list[str]:
    """Rule 36 (docs/content-format.md § Branches, `returnTo`): a route's
    `returnTo` names a decision enclosing its own (one whose route or
    shared span holds it, at any depth: ``holders``, each entry's
    enclosing entry); the route's `result` is `"return"`, so an older
    player offers its own choice again; it is not the continuing route
    and has no `then`; and its decision keeps a route without one. Rule
    37: `filler` (since 1.19.0) lies only on a route with `returnTo`."""
    problems: list[str] = []
    for bi, branch in enumerate(branches):
        if not isinstance(branch, dict) \
                or not isinstance(branch.get("routes"), list):
            continue
        routes = branch["routes"]
        named = [route for route in routes if isinstance(route, dict)
                 and isinstance(route.get("returnTo"), str)]
        if named and len(named) == len(routes):
            problems.append(_line(
                f"branches[{bi}].routes",
                "every route has returnTo: a decision needs a route that "
                "does not go back, which Play all routes takes"))
        outer: list[Any] = []
        at, depth = bi, 0
        while at in holders and depth < len(branches):
            at, depth = holders[at][0], depth + 1
            if isinstance(branches[at], dict):
                outer.append(branches[at].get("id"))
        for ri, route in enumerate(routes):
            if isinstance(route, dict) and "filler" in route \
                    and not isinstance(route.get("returnTo"), str):
                problems.append(_line(
                    f"branches[{bi}].routes[{ri}].filler",
                    "is allowed only on a route with returnTo: it marks a "
                    "route going back that holds only its choice's text"))
            if not isinstance(route, dict) \
                    or not isinstance(route.get("returnTo"), str):
                continue
            name = route["returnTo"]
            loc = f"branches[{bi}].routes[{ri}].returnTo"
            if name not in outer:
                problems.append(_line(
                    loc, f"names no decision enclosing this one ({name!r}): "
                    f"it goes back to a decision whose route or shared "
                    f"span holds this decision"))
            if route.get("result", "ending") != "return":
                problems.append(_line(
                    loc, f"needs result \"return\" on its route (found "
                    f"{json.dumps(route.get('result', 'ending'))}), which a "
                    f"player older than 1.18.0 acts on"))
            if route.get("id") is not None \
                    and route.get("id") == branch.get("continuingRoute"):
                problems.append(_line(
                    loc, "is not allowed on the continuing route: its end "
                    "joins at continueAt"))
            if "then" in route:
                problems.append(_line(
                    loc, "is not allowed with then: the route either goes "
                    "on into a shared span or goes back"))
    return problems


def _between_problems(branches: list[Any], lookup: Any) -> list[str]:
    """Rule 35 (docs/content-format.md § Branches, `between`): a
    between-only span is a `shared` span (never `sharedHolding`) of a
    pure choice (no `continuingRoute`), with no `then` of its own; every
    route of its decision names it in `then`, and no route of another
    decision and no span does. ``lookup(bi, name)`` finds the span a
    `then` of decision ``bi`` names, as (decision index, entry), or
    None."""
    problems: list[str] = []
    for bi, branch in enumerate(branches):
        if not isinstance(branch, dict):
            continue
        routes = branch.get("routes")
        routes = routes if isinstance(routes, list) else []
        for key, si, span in folder_model.span_entries(branch):
            if not isinstance(span, dict) or span.get("between") is not True:
                continue
            loc = f"branches[{bi}].{key}[{si}].between"
            if key != "shared":
                problems.append(_line(
                    loc, "a between-only span goes in shared: it holds no "
                    "decision"))
            if "continuingRoute" in branch:
                problems.append(_line(
                    loc, "is allowed only on a pure choice (no "
                    "continuingRoute): with a continuing route the choice "
                    "is offered again after every other route already"))
            if "then" in span:
                problems.append(_line(
                    loc, "a between-only span has no then of its own: "
                    "after it the choice is offered again"))
            span_id = span.get("id")
            for ri, route in enumerate(routes):
                if isinstance(route, dict) and route.get("then") != span_id:
                    problems.append(_line(
                        f"branches[{bi}].routes[{ri}].then",
                        f"must name the between-only span {span_id!r}: "
                        f"every route of its decision goes on to it"))
    # A between-only span is named by its own decision's routes only.
    for bi, branch in enumerate(branches):
        if not isinstance(branch, dict):
            continue
        routes = branch.get("routes")
        sites = [(f"routes[{ri}]", route) for ri, route
                 in enumerate(routes if isinstance(routes, list) else [])]
        sites += [(f"{key}[{si}]", span)
                  for key, si, span in folder_model.span_entries(branch)]
        for where, site in sites:
            if not isinstance(site, dict) \
                    or not isinstance(site.get("then"), str):
                continue
            found = lookup(bi, site["then"])
            if found is None or not isinstance(found[1], dict) \
                    or found[1].get("between") is not True:
                continue
            if where.startswith("routes") and found[0] == bi:
                continue
            what = "a span" if not where.startswith("routes") else \
                "a route of another decision"
            problems.append(_line(
                f"branches[{bi}].{where}.then",
                f"names the between-only span {site['then']!r} of decision "
                f"{branches[found[0]].get('id')!r}: only routes of that "
                f"decision go on to it, not {what}"))
    return problems


CHAPTER_LABEL_MAX = folder_model.CHAPTER_LABEL_MAX


def chapter_problems(manifest: Any) -> list[str]:
    """The rules for the optional top-level `chapters`
    (docs/content-format.md, "Chapters", rule 32): a chapter id appears
    once in `chapters` and is distinct from every item id and every
    decision id; a label is shorter than 120 characters (labels may
    repeat); `start` names an existing item, anywhere (the main line, a
    route, a shared span), that no earlier chapter starts at. A start
    that does not resolve is reported once and not compared."""
    if not isinstance(manifest, dict):
        return []
    chapters = manifest.get("chapters")
    if not isinstance(chapters, list):
        return []  # absent, or the schema reports a non-array
    items = manifest.get("items")
    items = items if isinstance(items, list) else []
    branches = manifest.get("branches")
    branches = branches if isinstance(branches, list) else []
    item_index: dict[str, int] = {}
    for i, item in enumerate(items):
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            item_index.setdefault(item["id"], i)
    decision_ids = {branch["id"] for branch in branches
                    if isinstance(branch, dict)
                    and isinstance(branch.get("id"), str)}
    problems: list[str] = []
    seen: dict[str, int] = {}
    started: dict[int, int] = {}  # start item index -> its first chapter
    for ci, chapter in enumerate(chapters):
        if not isinstance(chapter, dict):
            continue  # the schema reports non-object chapters
        base = f"chapters[{ci}]"
        chapter_id = chapter.get("id")
        if isinstance(chapter_id, str):
            if chapter_id in item_index:
                problems.append(_line(
                    f"{base}.id",
                    f"duplicate id {chapter_id!r} (already used by an "
                    f"item)"))
            elif chapter_id in decision_ids:
                problems.append(_line(
                    f"{base}.id",
                    f"duplicate id {chapter_id!r} (already used by a "
                    f"decision)"))
            elif chapter_id in seen:
                problems.append(_line(
                    f"{base}.id",
                    f"duplicate id {chapter_id!r} (first used by "
                    f"chapters[{seen[chapter_id]}])"))
            else:
                seen[chapter_id] = ci
        label = chapter.get("label")
        if isinstance(label, str) and len(label) >= CHAPTER_LABEL_MAX:
            problems.append(_line(
                f"{base}.label",
                f"must be shorter than {CHAPTER_LABEL_MAX} characters "
                f"(found {len(label)})"))
        start_id = chapter.get("start")
        if not isinstance(start_id, str):
            continue  # absent, or the schema reports a non-string
        start = item_index.get(start_id)
        if start is None:
            problems.append(_line(f"{base}.start",
                                  f"no item has id {start_id!r}"))
            continue
        if start in started:
            problems.append(_line(
                f"{base}.start",
                f"items[{start}] {start_id!r} already starts "
                f"chapters[{started[start]}]: one chapter per item"))
        else:
            started[start] = ci
    return problems


def following_problems(manifest: Any) -> list[str]:
    """The rules for a decision that follows an earlier one
    (docs/content-format.md § Branches, rules 26 and 27).

    `follows` names another decision of `branches`, whose `after` item
    comes before this decision's `after` item in array order and which
    does not enclose this decision (its `after` item in one of that
    decision's route spans). A route's `when` is allowed only on a
    decision with `follows`; each entry names a route of the followed
    decision, or is a path (since 1.16.0): an array of an odd number of
    ids, a route id of the followed decision, then a decision whose
    `after` item lies in that route's span and one of its route ids, and
    so on. No outcome is named twice: not the same route or path in two
    places, not a route id and a path below it (a route id covers every
    outcome under it), and the paths through one route all name the same
    nested decision next. At most one route has no `when`. An outcome no
    `when` names (a route of the followed decision none names, or a route
    of a nested decision a path refines into that none names), with no
    route lacking `when` to take it, passes the decision on to
    `continueAt`, so the decision then needs `continuingRoute` and
    `continueAt`. A `follows` that does not resolve is reported once and
    its `when` entries are not compared; the shape of `when` (a non-empty
    array of distinct ids and paths of three ids or more) is the
    schema's.
    """
    if not isinstance(manifest, dict):
        return []
    branches = manifest.get("branches")
    if not isinstance(branches, list):
        return []
    items = manifest.get("items")
    item_index: dict[str, int] = {}
    if isinstance(items, list):
        for i, item in enumerate(items):
            if isinstance(item, dict) and isinstance(item.get("id"), str):
                item_index.setdefault(item["id"], i)
    by_id: dict[str, int] = {}
    for bi, branch in enumerate(branches):
        if isinstance(branch, dict) and isinstance(branch.get("id"), str):
            by_id.setdefault(branch["id"], bi)

    def after_of(branch: dict[str, Any]) -> int | None:
        after = branch.get("after")
        return item_index.get(after) if isinstance(after, str) else None

    def routes_of(branch: dict[str, Any]) -> list[dict[str, Any]]:
        routes = branch.get("routes")
        return [route for route in routes if isinstance(route, dict)] \
            if isinstance(routes, list) else []

    def span_of(route: dict[str, Any]) -> tuple[int, int] | None:
        start, end = route.get("start"), route.get("end")
        if not isinstance(start, str) or not isinstance(end, str):
            return None
        if start not in item_index or end not in item_index:
            return None
        return item_index[start], item_index[end]

    problems: list[str] = []
    for bi, branch in enumerate(branches):
        if not isinstance(branch, dict):
            continue
        base = f"branches[{bi}]"
        routes = branch.get("routes")
        routes = routes if isinstance(routes, list) else []
        if "follows" not in branch:
            for ri, route in enumerate(routes):
                if isinstance(route, dict) and "when" in route:
                    problems.append(_line(
                        f"{base}.routes[{ri}].when",
                        "is allowed only on a decision with follows"))
            continue
        named = branch.get("follows")
        if not isinstance(named, str):
            continue  # the schema reports a non-string follows
        followed = by_id.get(named)
        if followed is None:
            problems.append(_line(f"{base}.follows",
                                  f"names no decision ({named!r})"))
            continue
        if followed == bi or named == branch.get("id"):
            problems.append(_line(
                f"{base}.follows",
                "names its own decision; it must name another"))
            continue
        target = branches[followed]
        own_after, its_after = after_of(branch), after_of(target)
        if own_after is not None and its_after is not None:
            if its_after >= own_after:
                problems.append(_line(
                    f"{base}.follows",
                    f"must name a decision whose after item comes before "
                    f"this decision's after item items[{own_after}] (found "
                    f"{named!r}, after items[{its_after}])"))
                continue
            holder = next((route for route in routes_of(target)
                           if (span := span_of(route)) is not None
                           and span[0] <= own_after <= span[1]), None)
            if holder is not None:
                problems.append(_line(
                    f"{base}.follows",
                    f"names {named!r}, a decision enclosing this one (its "
                    f"after item items[{own_after}] lies in route "
                    f"{holder.get('id')!r})"))
                continue
        taken: dict[tuple[str, ...], int] = {}
        rest = -1
        shapely = True  # every `when` a non-empty array the gap check reads
        for ri, route in enumerate(routes):
            if not isinstance(route, dict):
                continue
            rbase = f"{base}.routes[{ri}]"
            if "when" not in route:
                if rest >= 0:
                    problems.append(_line(
                        rbase,
                        f"at most one route of a following decision may "
                        f"have no when ({base}.routes[{rest}] has none "
                        f"either)"))
                else:
                    rest = ri
                continue
            when = route.get("when")
            if not isinstance(when, list) or not when:
                shapely = False
                continue  # the schema reports it
            mine: list[Any] = []
            for wi, entry in enumerate(when):
                if entry in mine:
                    continue  # the schema reports it
                mine.append(entry)
                path = _when_path(entry)
                if path is None:
                    continue  # the schema reports it
                problem = _path_problem(path, named, target, branches,
                                        by_id, after_of, routes_of, span_of)
                if problem is not None:
                    where, why = problem
                    problems.append(_line(f"{rbase}.when[{wi}]{where}", why))
                    continue
                clash = _outcome_clash(path, taken)
                if clash is not None:
                    other, why = clash
                    problems.append(_line(
                        f"{rbase}.when[{wi}]",
                        f"{why} {base}.routes[{taken[other]}]"))
                    continue
                taken[path] = ri
        if rest >= 0 or not shapely:
            continue
        gaps = _untaken(target, taken, branches, by_id, routes_of)
        joins = isinstance(branch.get("continuingRoute"), str) \
            and "continueAt" in branch
        if gaps and not joins:
            plain = all(len(gap) == 1 for gap in gaps)
            names = ", ".join(_outcome_text(gap) for gap in gaps)
            kind = "route" if plain else "outcome"
            which = (f"{kind} {names}" if len(gaps) == 1
                     else f"{kind}s {names}")
            one = "it" if len(gaps) == 1 else "one"
            problems.append(_line(
                f"{base}.follows",
                f"no route takes {which} of decision {named!r}, so a "
                f"reader who picked {one} passes this decision on to its "
                f"continueAt: it needs continuingRoute and continueAt"))
    return problems


def _when_path(entry: Any) -> tuple[str, ...] | None:
    """A `when` entry as a path of ids (a route id alone is one id); None
    for a shape the schema reports (not an id or an array of ids, or a
    path of fewer than three)."""
    if isinstance(entry, str):
        return (entry,)
    if isinstance(entry, list) and len(entry) >= 3 \
            and all(isinstance(part, str) for part in entry):
        return tuple(entry)
    return None


def _outcome_text(path: tuple[str, ...]) -> str:
    """An outcome as the validator words it: a route id quoted, a path as
    its list of ids."""
    return repr(path[0]) if len(path) == 1 else repr(list(path))


def _path_problem(path: tuple[str, ...], named: str, target: dict[str, Any],
                  branches: list[Any], by_id: dict[str, int],
                  after_of: Callable[[dict[str, Any]], int | None],
                  routes_of: Callable[[dict[str, Any]],
                                      list[dict[str, Any]]],
                  span_of: Callable[[dict[str, Any]],
                                    tuple[int, int] | None],
                  ) -> tuple[str, str] | None:
    """Where (an index suffix, "" for the entry) and why a `when` entry
    does not name an outcome of the followed decision ``target``: a route
    it lacks, a path of an even length, a decision that is none or not
    nested in the route before it, a route that decision lacks; None
    when it names one."""
    if len(path) % 2 == 0:
        return "", (f"a path must end on a route id: a route, then a "
                    f"decision nested in it and one of its routes, and so "
                    f"on (found {len(path)} ids)")
    holder, holder_id = target, named
    for step in range(0, len(path), 2):
        where = "" if len(path) == 1 else f"[{step}]"
        route = next((r for r in routes_of(holder)
                      if r.get("id") == path[step]), None)
        if route is None:
            return where, (f"names no route of decision {holder_id!r} "
                           f"({path[step]!r})")
        if step + 1 == len(path):
            return None
        inner_id = path[step + 1]
        at = by_id.get(inner_id)
        if at is None or not isinstance(branches[at], dict):
            return f"[{step + 1}]", f"names no decision ({inner_id!r})"
        inner = branches[at]
        span, after = span_of(route), after_of(inner)
        if span is not None and after is not None \
                and not span[0] <= after <= span[1]:
            return f"[{step + 1}]", (
                f"decision {inner_id!r} is not nested in route "
                f"{path[step]!r} of decision {holder_id!r} (its after item "
                f"items[{after}] lies outside items[{span[0]}].."
                f"items[{span[1]}])")
        holder, holder_id = inner, inner_id
    return None


def _outcome_clash(path: tuple[str, ...], taken: dict[tuple[str, ...], int]
                   ) -> tuple[tuple[str, ...], str] | None:
    """The outcome already named that ``path`` names again, and the words
    for it ending before the route holding it: the same route or path, a
    route id and a path below it, or a route refined by another nested
    decision; None when it names a new outcome."""
    def said(outcome: tuple[str, ...]) -> str:
        kind = "route" if len(outcome) == 1 else "path"
        return f"{kind} {_outcome_text(outcome)}"

    if path in taken:
        return path, f"{said(path)} is already taken by"
    for other in taken:
        shorter, longer = sorted((path, other), key=len)
        if longer[:len(shorter)] == shorter:
            return other, (
                f"{said(path)} overlaps {said(other)} (a route id covers "
                f"every outcome under it), taken by")
        common = 0
        while common < min(len(path), len(other)) \
                and path[common] == other[common]:
            common += 1
        if common % 2 == 1:
            # They share a route, then name different decisions in it.
            return other, (
                f"{said(path)} refines route {path[common - 1]!r} by "
                f"decision {path[common]!r}, but {said(other)} refines it "
                f"by decision {other[common]!r} (one nested decision per "
                f"route), taken by")
    return None


def _untaken(target: dict[str, Any], taken: dict[tuple[str, ...], int],
             branches: list[Any], by_id: dict[str, int],
             routes_of: Callable[[dict[str, Any]], list[dict[str, Any]]],
             prefix: tuple[str, ...] = ()) -> list[tuple[str, ...]]:
    """The outcomes of ``target`` no path of ``taken`` names: each of its
    routes named neither whole nor through a nested decision, and, where
    paths refine a route by a nested decision, that decision's routes the
    same way, as paths from the followed decision."""
    gaps: list[tuple[str, ...]] = []
    for route in routes_of(target):
        route_id = route.get("id")
        if not isinstance(route_id, str):
            continue
        here = prefix + (route_id,)
        if here in taken:
            continue
        below = [path for path in taken
                 if len(path) > len(here) and path[:len(here)] == here]
        if not below:
            gaps.append(here)
            continue
        inner_id = below[0][len(here)]
        at = by_id.get(inner_id)
        if at is not None and isinstance(branches[at], dict):
            gaps += _untaken(branches[at], taken, branches, by_id,
                             routes_of, here + (inner_id,))
    return gaps


# ---------------------------------------------------------------------------
# Unreachable items (a warning, not a problem)
# ---------------------------------------------------------------------------

def reach_warnings(manifest: Any) -> list[str]:
    """One warning line per item no reading from the opening shows
    (`_shown_by_play_all`), in item order.

    An item inside a decision's region (after its `after` item and before
    its `continueAt`, or for a pure choice up to its last route or shared
    span end) that lies in none of its routes says so, naming the
    innermost such decision, or the shared span of it holding the item
    (which no route's `then` enters); any other says no reading reaches it (a decision that never
    fires, or what lies past a route end the walk reaches with no
    decision open, where the story ends). Warnings never change the exit
    status. The items of a filler route going back to an enclosing
    decision (`returnTo` with `filler`) are not warned on: Play all routes
    never picks such a route, and a reader's pick reaches it (one with
    content Play all routes takes, so the walk shows it). A manifest whose
    decisions
    break the span rules
    (`folder_model.span_problems`, each also a problem here) gets none:
    it has no well-defined reading to walk.
    """
    items = manifest.get("items") if isinstance(manifest, dict) else None
    branches = manifest.get("branches") if isinstance(manifest, dict) \
        else None
    if not isinstance(items, list) or not items \
            or not isinstance(branches, list):
        return []
    decisions = _resolve_decisions(items, branches)
    if not decisions:
        return []  # without decisions every item shows in turn
    if _span_problems(decisions):
        return []  # malformed: the problems say so, the walk is skipped
    shown = _shown_by_play_all(items, decisions)
    # A filler route going back to an enclosing decision (`returnTo` with
    # `filler`) is never picked by Play all routes, but a reader's pick
    # reads it.
    shown |= folder_model.filler_items(decisions)
    unshown = [i for i in range(len(items)) if i not in shown]
    innermost = _innermost_regions(decisions, unshown)
    warnings: list[str] = []
    for i in unshown:
        item = items[i]
        item_id = item.get("id") if isinstance(item, dict) else None
        why = "no reading from the opening reaches it"
        decision = innermost.get(i)
        if decision is not None:
            bound = (f"before {items[decision.continue_at]['id']!r}"
                     if decision.continue_at >= 0 else
                     f"to its last "
                     f"{'route' if decision.menu_end == decision.region_end else 'span'}"
                     f" end {items[decision.menu_end]['id']!r}")
            span = next((span for span in decision.shared
                         if span.start <= i <= span.end), None)
            why = (f"inside decision {decision.id!r} (after "
                   f"{items[decision.after]['id']!r}, {bound}) in none "
                   f"of its routes" if span is None else
                   f"inside shared span {span.id!r} of decision "
                   f"{decision.id!r} (after {items[decision.after]['id']!r}"
                   f", {bound}), which no reading enters")
        warnings.append(WARNING_PREFIX + _line(
            f"items[{i}]", f"item {item_id!r} is never shown: {why}"))
    return warnings


# ---------------------------------------------------------------------------
# A line straight after a picture that does not carry on (a warning)
# ---------------------------------------------------------------------------

def _pictures_shown(items: list[Any], ways: Any, index: int) -> set[int]:
    """The media items a `text` item at ``index`` may show
    (docs/content-format.md, "Text items"): found back along its ways in
    (``ways``, an index -> the indices it is entered from by reading on),
    past other `text` items and pictures with `carries: false`, each media
    item that carries on standing for its own picture. Generous as the
    ways in are: one listed may not apply on any reader's path."""
    def media(k: int) -> bool:
        item = items[k]
        return isinstance(item, dict) and item.get("type") in MEDIA_ITEM_TYPES

    shown: set[int] = set()
    queue = [index]
    seen = {index}
    while queue:
        for k in ways(queue.pop()):
            if k in seen:
                continue
            if media(k) and items[k].get("carries") is not False:
                shown.add(k)
            else:
                seen.add(k)
                queue.append(k)
    return shown


def _distinct_pictures(items: list[Any], indices: set[int]) -> int:
    """How many different pictures the media items at ``indices`` show:
    two the same when they show the same media (same_media) with the same
    `layers` over it."""
    kept: list[dict[str, Any]] = []
    for k in sorted(indices):
        item = items[k]
        if not any(same_media(item, other)
                   and item.get("layers") == other.get("layers")
                   for other in kept):
            kept.append(item)
    return len(kept)


def backdrop_warnings(manifest: Any) -> list[str]:
    """One warning line per `text` item that directly follows, in the same
    route, a picture item with `carries: false` (docs/content-format.md,
    "Text items"; docs/plan.md Phase 61 item 2), in item order.

    Such a line never shows the flagged picture: it shows the picture
    before it on the reader's path, which the author may not mean. The
    same route means the two items lie in exactly the same route spans
    and shared spans (the main line being none), so a card ending a route
    whose join, next route or shared span opens with a line is the
    intended use and is not warned on. Nor is a line whose path back,
    past the card, reaches different pictures (`_pictures_shown` along
    `folder_model.ways_in`): a covering picture shown at a join of routes
    that left different pictures, its `hide` a line over each reader's
    own (docs/plan.md Phase 67 item 8b; docs/extracting.md, "A covering
    picture keeps what is under it"). No picture item could show each
    reader theirs, so that is what the flag is for. Decisions that do not
    resolve (the problems report them) count as none; with decisions that
    break the span rules every such line warns. Warnings never change the
    exit status."""
    items = manifest.get("items") if isinstance(manifest, dict) else None
    if not isinstance(items, list):
        return []
    branches = manifest.get("branches")
    decisions = (_resolve_decisions(items, branches)
                 if isinstance(branches, list) else [])
    extra = (folder_model.ways_in(items, decisions)
             if decisions and not _span_problems(decisions) else {})

    def ways(index: int) -> set[int]:
        return extra.get(index, set()) | ({index - 1} if index > 0 else set())
    spans = [(start, end) for decision in decisions
             for start, end, _result in decision.routes]
    spans += [(span.start, span.end) for decision in decisions
              for span in decision.shared]

    def holders(index: int) -> set[tuple[int, int]]:
        return {span for span in spans if span[0] <= index <= span[1]}

    warnings: list[str] = []
    for i, item in enumerate(items[:-1]):
        following = items[i + 1]
        if not isinstance(item, dict) or not isinstance(following, dict) \
                or item.get("type") not in MEDIA_ITEM_TYPES \
                or item.get("carries") is not False \
                or following.get("type") != "text" \
                or holders(i) != holders(i + 1) \
                or _distinct_pictures(
                    items, _pictures_shown(items, ways, i + 1)) > 1:
            continue
        card = item.get("id")
        warnings.append(WARNING_PREFIX + _line(
            f"items[{i + 1}]",
            f"text item {following.get('id')!r} follows {card!r} directly, "
            f"which does not carry on (carries false): it shows the picture "
            f"before {card!r}"))
    return warnings


def filler_warnings(manifest: Any) -> list[str]:
    """One warning line per route marked `filler` (docs/content-format.md,
    "Branches"; docs/plan.md Phase 64 item 3) that holds more than one
    item, in branch and route order. A filler route going back holds only
    its choice's own text, so Play all routes never takes it and `u` and
    the end card leave it alone: a longer one hides content the author
    may mean to count. A route whose `start` or `end` does not resolve
    (the problems report it) is left out. Warnings never change the exit
    status."""
    items = manifest.get("items") if isinstance(manifest, dict) else None
    branches = manifest.get("branches") if isinstance(manifest, dict) \
        else None
    if not isinstance(items, list) or not isinstance(branches, list):
        return []
    index: dict[str, int] = {}
    for i, item in enumerate(items):
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            index.setdefault(item["id"], i)
    warnings: list[str] = []
    for bi, branch in enumerate(branches):
        routes = branch.get("routes") if isinstance(branch, dict) else None
        if not isinstance(routes, list):
            continue
        for ri, route in enumerate(routes):
            if not isinstance(route, dict) or route.get("filler") is not True:
                continue
            start = index.get(route.get("start"), -1) \
                if isinstance(route.get("start"), str) else -1
            end = index.get(route.get("end"), -1) \
                if isinstance(route.get("end"), str) else -1
            if start < 0 or end < start or end == start:
                continue
            warnings.append(WARNING_PREFIX + _line(
                f"branches[{bi}].routes[{ri}].filler",
                f"route {route.get('id')!r} holds {end - start + 1} items: "
                f"a filler route holds only its choice's text, and Play all "
                f"routes, u and the end card leave all of them out"))
    return warnings


# ---------------------------------------------------------------------------
# `continues` that can never apply (a warning)
# ---------------------------------------------------------------------------

def same_media(a: Any, b: Any) -> bool:
    """Whether two items show the same media, as the player's `sameMedia`
    (player/src/render/carryon.ts; docs/content-format.md, "Playing on"):
    two images the same `file`; two videos the same `file` and range
    (`startSeconds`, `endSeconds`, `loopStartSeconds`, each defaulted as
    the player plays it); two animations the same `frames` at the same
    pace (`fps`, `frameSeconds`)."""
    if not isinstance(a, dict) or not isinstance(b, dict) \
            or a.get("type") != b.get("type"):
        return False
    kind = a.get("type")
    if kind == "image":
        return a.get("file") == b.get("file")
    if kind == "video":
        def start(item: dict[str, Any]) -> Any:
            return item.get("startSeconds", 0)
        return (a.get("file") == b.get("file")
                and start(a) == start(b)
                and a.get("endSeconds", a.get("durationSeconds"))
                == b.get("endSeconds", b.get("durationSeconds"))
                and a.get("loopStartSeconds", start(a))
                == b.get("loopStartSeconds", start(b)))
    if kind == "animation":
        return (a.get("frames") == b.get("frames")
                and a.get("fps") == b.get("fps")
                and a.get("frameSeconds") == b.get("frameSeconds"))
    return False


def continues_warnings(manifest: Any) -> list[str]:
    """One warning line per video or animation item with `continues: true`
    (docs/content-format.md, "Playing on"; docs/plan.md Phase 65 item 3c)
    that no item leading into it shows the same media, in item order: it
    always starts from its start, as without the field.

    The items leading in are the ways a reading enters it by reading on
    (`folder_model.ways_in`, the item before and, through the branches, a
    decision's `after` item and the route and span ends of its region),
    each standing for the picture on screen there: a media item its own,
    a `text` item the picture it shows, found back along the same ways in
    and past pictures with `carries: false`. The ways in are generous, so
    a warning is never wrong; a few that cannot apply may go unwarned.
    Decisions that do not resolve count as none; a manifest whose
    decisions break the span rules (problems here) gets none. Warnings
    never change the exit status."""
    items = manifest.get("items") if isinstance(manifest, dict) else None
    if not isinstance(items, list):
        return []
    wanted = [i for i, item in enumerate(items)
              if isinstance(item, dict) and item.get("continues") is True
              and item.get("type") in ("video", "animation")]
    if not wanted:
        return []
    branches = manifest.get("branches")
    decisions = (_resolve_decisions(items, branches)
                 if isinstance(branches, list) else [])
    if decisions and _span_problems(decisions):
        return []
    extra = folder_model.ways_in(items, decisions)

    def ways(index: int) -> set[int]:
        return extra.get(index, set()) | ({index - 1} if index > 0 else set())

    def media(index: int) -> bool:
        item = items[index]
        return isinstance(item, dict) and item.get("type") in MEDIA_ITEM_TYPES

    warnings: list[str] = []
    for i in wanted:
        # The pictures on screen as a reading enters item i: a media item
        # leading in shows its own (a card that does not carry on too); a
        # `text` item the picture it shows, back along its own ways in.
        shown = {k for k in ways(i) if media(k)}
        for k in ways(i):
            if not media(k):
                shown |= _pictures_shown(items, ways, k)
        item = items[i]
        if any(same_media(items[k], item) for k in shown if k != i):
            continue
        what = (f"file {item.get('file')!r}" if item["type"] == "video"
                else "frames")
        warnings.append(WARNING_PREFIX + _line(
            f"items[{i}].continues",
            f"{item['type']} item {item.get('id')!r} plays on (continues) "
            f"only from an item showing the same media, and no item leading "
            f"into it shows its {what}: it always starts from its start"))
    return warnings


def _innermost_regions(decisions: list[_Decision], indices: list[int]
                       ) -> dict[int, _Decision]:
    """Item index -> the decision with the narrowest region (after its
    `after` item, up to the item before its `continueAt` or, for a pure
    choice, its last route or shared span end) holding it in none of its
    routes, the
    earliest decision on a tie; for each of the ascending `indices` that
    has one.

    One sweep in item order: regions join a heap keyed (width, decision)
    when the sweep reaches them and leave it once past them; a decision
    whose routes hold the item is set aside for that item only."""
    regions = []
    for decision in decisions:
        last = decision.continue_at - 1 if decision.continue_at >= 0 \
            else decision.menu_end
        if decision.holder_span >= 0:  # a join past its span ends there
            last = min(last, folder_model.holder_end(decisions, decision))
        if last > decision.after:
            regions.append((decision.after + 1, last, decision.index))
    regions.sort()
    open_regions: list[tuple[int, int, int]] = []  # (width, decision, last)
    next_region = 0
    found: dict[int, _Decision] = {}
    for i in indices:
        while next_region < len(regions) and regions[next_region][0] <= i:
            first, last, index = regions[next_region]
            heapq.heappush(open_regions, (last - first + 1, index, last))
            next_region += 1
        aside: list[tuple[int, int, int]] = []
        while open_regions:
            top = open_regions[0]
            decision = decisions[top[1]]
            if top[2] < i:
                heapq.heappop(open_regions)  # past it for good
            elif any(start <= i <= end
                     for start, end, _result in decision.routes):
                aside.append(heapq.heappop(open_regions))
            else:
                found[i] = decision
                break
        for region in aside:
            heapq.heappush(open_regions, region)
    return found


def _numeric_field(item: dict[str, Any], field: str) -> int | float | None:
    """The field's value as a number, or None when absent or not numeric."""
    value = item.get(field)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value


def animation_timing_problems(manifest: Any) -> list[str]:
    """An animation's `frameSeconds`, `frameDissolveSeconds` and
    `frameSounds` each have one entry per entry of `frames`, and each
    dissolve is at most its frame's own time, its `frameSeconds` entry or
    else `1 / fps` (docs/content-format.md § Items); the same of an
    animated layer's (§ Layered pictures). Each entry's own range, the
    list shapes and `holdLastFrame` a boolean are the schema's; a
    non-list field, a frame time that is no number above 0 and a
    `frameSeconds` of the wrong length (reported here) are passed over in
    the dissolve check. `frameSounds` ids resolve in `audio_problems`.
    """
    items = manifest.get("items") if isinstance(manifest, dict) else None
    if not isinstance(items, list):
        return []
    problems: list[str] = []
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        places = [(f"items[{i}]", item)] \
            if item.get("type") == "animation" else []
        places += [(loc, layer) for loc, layer, _depth
                   in folder_model.item_layers(item, f"items[{i}]")]
        for loc, place in places:
            frames = place.get("frames")
            if not isinstance(frames, list):
                continue
            for field in ("frameSeconds", "frameDissolveSeconds",
                          "frameSounds"):
                value = place.get(field)
                if isinstance(value, list) and len(value) != len(frames):
                    problems.append(_line(f"{loc}.{field}",
                                          f"must have one entry per frame, "
                                          f"{len(frames)} (found "
                                          f"{len(value)})"))
            problems += _dissolve_problems(place, loc, len(frames))
    return problems


# An animated layer's own fields (docs/content-format.md, "Layered
# pictures"), which come only with its `frames`.
_LAYER_FRAME_FIELDS = ("fps", "frameSeconds", "frameDissolveSeconds",
                       "frameSounds", "loopCount")


def layer_problems(manifest: Any) -> list[str]:
    """Each layer's rules the schema leaves to the validator
    (docs/content-format.md, "Layered pictures"): a picture, `file` or an
    animation's `frames` but never both, or else layers of its own; the
    frame fields only with `frames`, and `fps` or `frameSeconds` with
    them; and nesting at most `folder_model.MAX_LAYER_DEPTH` deep, the
    item's own layers depth 1."""
    items = manifest.get("items") if isinstance(manifest, dict) else None
    problems: list[str] = []
    deepest = folder_model.MAX_LAYER_DEPTH
    for i, item in enumerate(items if isinstance(items, list) else []):
        for loc, layer, depth in folder_model.item_layers(item,
                                                          f"items[{i}]"):
            if depth > deepest:
                problems.append(_line(loc, (
                    f"layers nest at most {deepest} deep: this one is "
                    f"{depth} deep")))
                continue
            has_frames = "frames" in layer
            if "file" in layer and has_frames:
                problems.append(_line(loc, (
                    'must not set both "file" and "frames": a layer is a '
                    "picture or an animation")))
            elif "file" not in layer and not has_frames \
                    and "layers" not in layer:
                problems.append(_line(loc, (
                    'needs "file", "frames" or "layers": a layer draws a '
                    "picture, an animation or layers of its own")))
            if has_frames:
                if "fps" not in layer and "frameSeconds" not in layer:
                    problems.append(_line(f"{loc}.frames", (
                        'needs "fps" or "frameSeconds": the frames\' '
                        "pace")))
                continue
            for field in _LAYER_FRAME_FIELDS:
                if field in layer:
                    problems.append(_line(f"{loc}.{field}", (
                        'must not be set without "frames": only an '
                        "animated layer has it")))
    return problems


def _frame_times(item: dict[str, Any], count: int) -> list[float] | None:
    """Each frame's display time in seconds: its `frameSeconds` when they
    fit the frames, else `1 / fps`; None when neither reads."""
    seconds = item.get("frameSeconds")
    if isinstance(seconds, list):
        if len(seconds) != count or not all(
                isinstance(s, (int, float)) and not isinstance(s, bool)
                and s > 0 for s in seconds):
            return None
        return [float(s) for s in seconds]
    fps = _numeric_field(item, "fps")
    return [1 / fps] * count if fps is not None and fps > 0 else None


def _dissolve_problems(item: dict[str, Any], loc: str,
                       count: int) -> list[str]:
    """Each `frameDissolveSeconds` entry is at most its frame's time."""
    dissolves = item.get("frameDissolveSeconds")
    if not isinstance(dissolves, list) or len(dissolves) != count:
        return []
    times = _frame_times(item, count)
    if times is None:
        return []
    problems: list[str] = []
    for k, (dissolve, time) in enumerate(zip(dissolves, times)):
        if isinstance(dissolve, bool) \
                or not isinstance(dissolve, (int, float)):
            continue  # the schema reports it
        if dissolve > time:
            problems.append(_line(
                f"{loc}.frameDissolveSeconds[{k}]",
                f"must be at most the frame's time {time!r} s "
                f"(found {dissolve!r})"))
    return problems


def video_hold_problems(manifest: Any) -> list[str]:
    """A video that holds its last frame (docs/content-format.md § Text
    items): `holdLastFrame` true takes no `segments` and needs its
    `lastFrame` still, and `lastFrame` comes only with `holdLastFrame`
    true. `holdLastFrame` a boolean and `lastFrame` an image path are the
    schema's; a non-boolean `holdLastFrame` is passed over here.
    """
    items = manifest.get("items") if isinstance(manifest, dict) else None
    if not isinstance(items, list):
        return []
    problems: list[str] = []
    for i, item in enumerate(items):
        if not isinstance(item, dict) or item.get("type") != "video":
            continue
        hold = item.get("holdLastFrame", False)
        if not isinstance(hold, bool):
            continue
        if hold and "segments" in item:
            problems.append(_line(f"items[{i}].holdLastFrame",
                                  "not allowed with segments"))
        if hold and "lastFrame" not in item:
            problems.append(_line(f"items[{i}].lastFrame",
                                  "required when holdLastFrame is true"))
        if not hold and "lastFrame" in item:
            problems.append(_line(f"items[{i}].lastFrame",
                                  "only with holdLastFrame true"))
    return problems


def video_range_problems(manifest: Any,
                         schema_locs: set[str] = frozenset()) -> list[str]:
    """Cross-field rules for a video item's playback range.

    `startSeconds` may not be negative, `endSeconds` must exceed
    `startSeconds`, and `endSeconds` may not exceed `durationSeconds`
    (docs/content-format.md § Video playback ranges). A
    `loopStartSeconds` must fall below the effective end, `endSeconds`
    or `durationSeconds` without one, or a looped pass has no length.
    Absent fields take their defaults and need no check; a non-numeric
    value is the schema's problem, not this one. A negative
    `startSeconds` is also a schema `minimum` violation, so when the
    schema already reported that location it is not repeated here.
    """
    items = manifest.get("items") if isinstance(manifest, dict) else None
    if not isinstance(items, list):
        return []
    problems: list[str] = []
    for i, item in enumerate(items):
        if not isinstance(item, dict) or item.get("type") != "video":
            continue
        start = _numeric_field(item, "startSeconds")
        end = _numeric_field(item, "endSeconds")
        duration = _numeric_field(item, "durationSeconds")
        loop_start = _numeric_field(item, "loopStartSeconds")
        if start is not None and start < 0:
            loc = f"items[{i}].startSeconds"
            if loc not in schema_locs:
                problems.append(_line(loc,
                                      f"must not be negative (found {start!r})"))
        if end is not None and start is not None and end <= start:
            problems.append(_line(f"items[{i}].endSeconds",
                                  f"must be greater than startSeconds "
                                  f"{start!r} (found {end!r})"))
        if end is not None and duration is not None and end > duration:
            problems.append(_line(f"items[{i}].endSeconds",
                                  f"must not exceed durationSeconds "
                                  f"{duration!r} (found {end!r})"))
        limit = end if end is not None else duration
        if loop_start is not None and limit is not None and loop_start >= limit:
            problems.append(_line(f"items[{i}].loopStartSeconds",
                                  f"must be less than the effective end "
                                  f"{limit!r} (found {loop_start!r})"))
    return problems


def video_segment_problems(manifest: Any,
                           schema_locs: set[str] = frozenset()) -> list[str]:
    """Cross-field rules for a video item's `segments`.

    Each segment's `startSeconds` is not negative, its `endSeconds`
    exceeds its `startSeconds` and does not exceed the item's
    `durationSeconds`, its `loopStartSeconds` is not negative and is
    less than its `endSeconds`, and it starts at or after the end of the
    segment before (docs/content-format.md § Video segments). Values are
    compared exactly, never rounded, so segments copied from one timing
    list touch. The item's own range plays no part. Malformed shapes (a
    non-list, a non-object entry, a non-numeric value, `segments` on
    another item type) are the schema's problems and are passed over
    here; a negative value the schema already reported at the same
    location is not repeated.
    """
    items = manifest.get("items") if isinstance(manifest, dict) else None
    if not isinstance(items, list):
        return []
    problems: list[str] = []
    for i, item in enumerate(items):
        if not isinstance(item, dict) or item.get("type") != "video":
            continue
        segments = item.get("segments")
        if not isinstance(segments, list):
            continue
        duration = _numeric_field(item, "durationSeconds")
        prev_end: int | float | None = None
        for j, seg in enumerate(segments):
            if not isinstance(seg, dict):
                prev_end = None
                continue
            problems += _segment_problems(
                seg, f"items[{i}].segments[{j}]", j, prev_end, duration,
                schema_locs)
            prev_end = _numeric_field(seg, "endSeconds")
    return problems


def _segment_problems(seg: dict[str, Any], loc: str, j: int,
                      prev_end: int | float | None,
                      duration: int | float | None,
                      schema_locs: set[str]) -> list[str]:
    """One segment's rules; `prev_end` is the segment before's end."""
    start = _numeric_field(seg, "startSeconds")
    end = _numeric_field(seg, "endSeconds")
    loop_start = _numeric_field(seg, "loopStartSeconds")
    problems: list[str] = []
    for field, value in (("startSeconds", start),
                         ("loopStartSeconds", loop_start)):
        if value is not None and value < 0 \
                and f"{loc}.{field}" not in schema_locs:
            problems.append(_line(f"{loc}.{field}",
                                  f"must not be negative (found {value!r})"))
    if start is not None and prev_end is not None and start < prev_end:
        problems.append(_line(f"{loc}.startSeconds",
                              f"must not be before segments[{j - 1}]."
                              f"endSeconds {prev_end!r} (found {start!r})"))
    if end is not None and start is not None and end <= start:
        problems.append(_line(f"{loc}.endSeconds",
                              f"must be greater than startSeconds "
                              f"{start!r} (found {end!r})"))
    if end is not None and duration is not None and end > duration:
        problems.append(_line(f"{loc}.endSeconds",
                              f"must not exceed durationSeconds "
                              f"{duration!r} (found {end!r})"))
    if loop_start is not None and end is not None and loop_start >= end:
        problems.append(_line(f"{loc}.loopStartSeconds",
                              f"must be less than endSeconds {end!r} "
                              f"(found {loop_start!r})"))
    return problems


# ---------------------------------------------------------------------------
# Audio (docs/content-format.md § Audio)
# ---------------------------------------------------------------------------

# How much shorter than a video item's range end its videoSound track may be.
VIDEO_SOUND_SLACK_SECONDS = 0.05
OGG_EXTENSIONS = (".ogg", ".oga", ".opus")
# Every track decodes with decodeAudioData, where Vorbis in Ogg loses its
# first 128 samples in WebKit and Opus in Ogg is exact in both engines
# (audio_format.LOOP_UNSAFE; docs/content-format.md § Tracks).
OGG_WARNING = ("Safari plays Ogg only from 18.4 (macOS 15.4) and WebKit's "
               "decode of Vorbis in Ogg loses its first 128 samples; "
               "kinetic-media copies Ogg into WebM, or re-encodes a looping "
               "Opus to AAC")


def _frame_sound_refs(item: dict[str, Any]) -> Iterator[tuple[str, Any]]:
    """(location, value) for every track id an animation's `frameSounds`
    names, and an animated layer's (docs/content-format.md, "Layered
    pictures"), the location from the item on (`.frameSounds[k][j]`,
    `.layers[0].frameSounds[k][j]`)."""
    places = [("", item)] if item.get("type") == "animation" else []
    places += [(loc, layer) for loc, layer, _depth
               in folder_model.item_layers(item, "")]
    for base, place in places:
        sounds = place.get("frameSounds")
        for k, entry in enumerate(sounds if isinstance(sounds, list)
                                  else []):
            for j, track_id in enumerate(entry if isinstance(entry, list)
                                         else []):
                yield f"{base}.frameSounds[{k}][{j}]", track_id


def _item_track_refs(audio: dict[str, Any]) -> Iterator[tuple[str, Any]]:
    """(location suffix, value) for every track id an item's `audio`
    names: music, ambience, one-shots, voice and video sound."""
    if audio.get("music") is not None:
        yield ".music", audio["music"]
    ambience = audio.get("ambience")
    for j, track_id in enumerate(ambience if isinstance(ambience, list)
                                 else []):
        yield f".ambience[{j}]", track_id
    sfx = audio.get("sfx")
    for j, shot in enumerate(sfx if isinstance(sfx, list) else []):
        if isinstance(shot, dict) and "track" in shot:
            yield f".sfx[{j}].track", shot["track"]
    if "voice" in audio:
        yield ".voice", audio["voice"]
    video_sound = audio.get("videoSound")
    if isinstance(video_sound, dict) and "track" in video_sound:
        yield ".videoSound.track", video_sound["track"]


def _track_range_problems(tracks: dict[str, Any]) -> list[str]:
    """A track's `startSeconds` and `loopStartSeconds` lie inside its
    `durationSeconds`."""
    problems: list[str] = []
    for track_id, track in tracks.items():
        if not isinstance(track, dict):
            continue  # the schema reports non-object tracks
        duration = _numeric_field(track, "durationSeconds")
        if duration is None or duration <= 0:
            continue  # the schema reports it; nothing to measure against
        for field in ("startSeconds", "loopStartSeconds"):
            value = _numeric_field(track, field)
            if value is not None and value >= duration:
                problems.append(_line(
                    f"audio.tracks.{track_id}.{field}",
                    f"must be less than durationSeconds {duration!r} "
                    f"(found {value!r})"))
    return problems


def _ambience_duplicates(audio: dict[str, Any], loc: str) -> list[str]:
    ambience = audio.get("ambience")
    first: dict[str, int] = {}
    problems: list[str] = []
    for j, track_id in enumerate(ambience if isinstance(ambience, list)
                                 else []):
        if not isinstance(track_id, str):
            continue  # the schema reports non-string ids
        if track_id in first:
            problems.append(_line(
                f"{loc}.ambience[{j}]",
                f"duplicate ambience id {track_id!r} (first at "
                f"ambience[{first[track_id]}])"))
        else:
            first[track_id] = j
    return problems


def _queued_problems(audio: dict[str, Any], loc: str) -> list[str]:
    """A queued one-shot names its channel in `after` alone, and each
    `ambienceAfter` key is a loop of the item's own `ambience`
    (docs/content-format.md § Item audio)."""
    problems: list[str] = []
    sfx = audio.get("sfx")
    for j, shot in enumerate(sfx if isinstance(sfx, list) else []):
        if isinstance(shot, dict) and "channel" in shot and "after" in shot:
            problems.append(_line(
                f"{loc}.sfx[{j}]",
                "gives both channel and after; a queued one-shot names its "
                "channel in after alone"))
    after = audio.get("ambienceAfter")
    ambience = audio.get("ambience")
    loops = set(t for t in ambience if isinstance(t, str)) \
        if isinstance(ambience, list) else set()
    for track_id in (after if isinstance(after, dict) else {}):
        if track_id not in loops:
            problems.append(_line(
                f"{loc}.ambienceAfter.{track_id}",
                f"{track_id!r} is not in this item's ambience"))
    return problems


def _video_sound_problems(item: dict[str, Any], audio: dict[str, Any],
                          tracks: dict[str, Any], loc: str) -> list[str]:
    """A video item's `videoSound` track lasts to the item's range end
    (`endSeconds`, else `durationSeconds`), within the slack."""
    video_sound = audio.get("videoSound")
    track_id = video_sound.get("track") if isinstance(video_sound,
                                                      dict) else None
    track = tracks.get(track_id) if isinstance(track_id, str) else None
    if not isinstance(track, dict):
        return []  # absent, or reported as an unknown id
    length = _numeric_field(track, "durationSeconds")
    end = _numeric_field(item, "endSeconds")
    end = end if end is not None else _numeric_field(item, "durationSeconds")
    if length is None or end is None \
            or length >= end - VIDEO_SOUND_SLACK_SECONDS:
        return []
    return [_line(f"{loc}.videoSound.track",
                  f"track {track_id!r} durationSeconds {length!r} is shorter "
                  f"than the item's range end {end!r} by more than "
                  f"{VIDEO_SOUND_SLACK_SECONDS} s")]


def audio_problems(manifest: Any) -> list[str]:
    """Cross-field rules for audio that the schema cannot express.

    Per docs/content-format.md § Audio: a track's `startSeconds` and
    `loopStartSeconds` are less than its `durationSeconds`; an item's
    `audio`, and an animation's `frameSounds`, need top-level tracks
    (said once per item, with no id checks); every track id an item
    names, in its `audio` or its `frameSounds`, resolves; an item's
    ambience ids are distinct; a one-shot gives `channel` or `after`, not
    both, and each `ambienceAfter` key is in the item's `ambience`; and a
    video item's `videoSound` track is at least as long as the item's
    range end, within 0.05 s. The schema keeps `videoSound` to video
    items. Track files go through `media_problems` with every other
    media path.
    """
    tracks = _audio_tracks(manifest)
    problems = _track_range_problems(tracks)
    items = manifest.get("items") if isinstance(manifest, dict) else None
    for i, item in enumerate(items if isinstance(items, list) else []):
        if not isinstance(item, dict):
            continue
        frame_refs = list(_frame_sound_refs(item))
        if frame_refs and not tracks:
            where = frame_refs[0][0].rsplit("[", 2)[0]
            problems.append(_line(f"items[{i}]{where}",
                                  "needs top-level audio.tracks to name "
                                  "its tracks"))
        for suffix, track_id in frame_refs if tracks else []:
            if isinstance(track_id, str) and track_id not in tracks:
                problems.append(_line(f"items[{i}]{suffix}",
                                      f"no track has id {track_id!r}"))
        if "audio" not in item:
            continue
        loc = f"items[{i}].audio"
        if not tracks:
            problems.append(_line(loc, "needs top-level audio.tracks to "
                                       "name its tracks"))
            continue
        audio = item["audio"]
        if not isinstance(audio, dict):
            continue  # the schema reports a non-object audio
        problems += _ambience_duplicates(audio, loc)
        problems += _queued_problems(audio, loc)
        for suffix, track_id in _item_track_refs(audio):
            if isinstance(track_id, str) and track_id not in tracks:
                problems.append(_line(loc + suffix,
                                      f"no track has id {track_id!r}"))
        if item.get("type") == "video":
            problems += _video_sound_problems(item, audio, tracks, loc)
    return problems


def audio_script_problems(content_dir: Path, manifest: Any,
                          schema_locs: set[str] = frozenset()) -> list[str]:
    """Each track file and voice file has its script beside it,
    `<file>.js`, holding the file's bytes (docs/content-format.md § Audio,
    § Voices). An assembled folder ships the script alone
    (tools/assemble_folder.py): it is then the one line for that file,
    naming it, inside the folder.

    Checked once per file, at the first track or voice naming it, tracks
    first. A file whose path the schema, the path rule or
    `media_problems` already reports is not checked again.
    """
    root = content_dir.resolve()
    problems: list[str] = []
    seen: set[str] = set()
    for loc, file in _scripted_files(manifest):
        if not isinstance(file, str) or file in seen \
                or loc in schema_locs or _path_rule(file):
            continue
        seen.add(file)
        audio = content_dir / file
        name = f"{file}{audio_format.SUFFIX}"
        script = audio_format.script_path(content_dir, file)
        if audio.is_file():
            if not audio.resolve().is_relative_to(root):
                continue  # media_problems reports it
            if not script.is_file():
                problems.append(_line(loc, (
                    f"no script {name!r} beside it: the player reads the "
                    "audio from it (tools/assemble_folder.py writes a "
                    "missing one)")))
                continue
            why = audio_format.script_problem(file, script.read_bytes(),
                                              audio.read_bytes())
            if why is not None:
                problems.append(_line(loc, f"script {name!r} does not match "
                                           f"it: {why}"))
            continue
        if not script.is_file():
            continue  # neither: media_problems reports it
        if not script.resolve().is_relative_to(root):
            problems.append(_line(loc, f"script {name!r} resolves outside "
                                       "the content folder"))
            continue
        why = _script_alone_problem(file, script.read_bytes())
        if why is not None:
            problems.append(_line(loc, f"script {name!r}, shipped without "
                                       f"the file, is not its script: {why}"))
    return problems


def _script_alone_problem(file: str, script: bytes) -> str | None:
    """Why `script`, shipped without its file, is not the script of
    `file`, or None: it must be the one line, naming `file`, written the
    one way every writer writes it."""
    found = audio_format.read_script(script)
    if found is None:
        return (f'it is not one {audio_format.FUNCTION}("<file>","<base64>"); '
                "line")
    return audio_format.script_problem(file, script, found[1])


def _track_head(content_dir: Path, file: str, size: int) -> bytes | None:
    """The first `size` bytes of a track: from its file, else from the
    bytes its script holds (an assembled folder ships the script alone);
    None when neither reads."""
    path = content_dir / file
    try:
        if path.is_file():
            with path.open("rb") as handle:
                return handle.read(size)
        script = audio_format.script_path(content_dir, file)
        found = audio_format.read_script(script.read_bytes())
    except OSError:
        return None
    return None if found is None else found[1][:size]


LOOP_FIX = ("so it may click at each loop; ship it as AAC (M4A), Vorbis in "
            "WebM, WAV or FLAC (kinetic-media does so for an audio request "
            'with "loops": true)')
# Where the codec of a WebM or Ogg file shows: a WebM's CodecID (in the
# Tracks element, before any media data) and an Ogg stream's first packet.
_HEAD_BYTES = {"webm": 65536, "ogg": 512}
_CODEC_MARKS = {"webm": ((b"A_OPUS", "opus"), (b"A_VORBIS", "vorbis")),
                "ogg": ((b"OpusHead", "opus"), (b"\x01vorbis", "vorbis"))}


def _track_format(content_dir: Path, file: str) -> tuple[str, str] | None:
    """(extension, codec) of a track file, as far as the validator tells
    them without decoding: MP3 by its name, a WebM's or Ogg's codec by
    the mark in its head, read from the file or else its script (the Ogg
    family's extension as `ogg`); None otherwise."""
    ext = file.rsplit(".", 1)[-1].lower()
    ext = "ogg" if f".{ext}" in OGG_EXTENSIONS else ext
    if ext == "mp3":
        return ext, "mp3"
    if ext not in _CODEC_MARKS:
        return None
    head = _track_head(content_dir, file, _HEAD_BYTES[ext])
    if head is None:
        return None
    return next(((ext, codec) for mark, codec in _CODEC_MARKS[ext]
                 if mark in head), None)


def _looping_tracks(manifest: Any, tracks: dict[str, Any]) -> set[str]:
    """Ids of the tracks some item plays as a loop: as music or ambience,
    unless the track sets `loop` false, and as a video's sound."""
    items = manifest.get("items") if isinstance(manifest, dict) else None
    ids: set[str] = set()
    for item in items if isinstance(items, list) else []:
        audio = item.get("audio") if isinstance(item, dict) else None
        if not isinstance(audio, dict):
            continue
        for suffix, track_id in _item_track_refs(audio):
            track = tracks.get(track_id) if isinstance(track_id, str) \
                else None
            if not isinstance(track, dict):
                continue
            bed = suffix == ".music" or suffix.startswith(".ambience")
            if suffix == ".videoSound.track" \
                    or (bed and track.get("loop") is not False):
                ids.add(track_id)
    return ids


def audio_warnings(manifest: Any, content_dir: Path) -> list[str]:
    """One warning line per Ogg track file, per looping track in a format
    that is not loop-safe, and per track no item uses.

    Ogg passes the schema, but Safari plays it only from 18.4 (macOS
    15.4) and WebKit's decode of Vorbis in Ogg loses its first 128
    samples. MP3, Opus in WebM and Vorbis in Ogg decode with their start
    shifted in Chrome or WebKit, which moves a loop's restart
    (docs/content-format.md § Audio). A manifest without audio gets none.
    """
    tracks = _audio_tracks(manifest)
    items = manifest.get("items") if isinstance(manifest, dict) else None
    used = {track_id
            for item in (items if isinstance(items, list) else [])
            if isinstance(item, dict) and isinstance(item.get("audio"), dict)
            for _suffix, track_id in _item_track_refs(item["audio"])
            if isinstance(track_id, str)}
    used |= {track_id
             for item in (items if isinstance(items, list) else [])
             if isinstance(item, dict)
             for _loc, track_id in _frame_sound_refs(item)
             if isinstance(track_id, str)}
    looping = _looping_tracks(manifest, tracks)
    warnings: list[str] = []
    for track_id, track in tracks.items():
        file = track.get("file") if isinstance(track, dict) else None
        loc = f"audio.tracks.{track_id}.file"
        if isinstance(file, str) and file.endswith(OGG_EXTENSIONS):
            warnings.append(WARNING_PREFIX + _line(
                loc, f"Ogg audio {file!r}: {OGG_WARNING}"))
        unsafe = audio_format.LOOP_UNSAFE.get(
            _track_format(content_dir, file)) \
            if track_id in looping and isinstance(file, str) else None
        if unsafe is not None:
            warnings.append(WARNING_PREFIX + _line(
                loc, f"a looping track in {unsafe[0]}: {unsafe[1]}, "
                     f"{LOOP_FIX}"))
        if track_id not in used:
            warnings.append(WARNING_PREFIX + _line(
                f"audio.tracks.{track_id}", "no item uses this track"))
    return warnings


# ---------------------------------------------------------------------------
# Voices (docs/content-format.md § Voices)
# ---------------------------------------------------------------------------

def voice_warnings(manifest: Any) -> list[str]:
    """One warning line per voice no item's `speaker` names, and one for
    a `narrator` when no item has text without a speaker.

    An item speaks with the narrator when its `text` is not blank and its
    `speaker` is absent or empty, as the overlay reads them. Neither is a
    problem: a speaker with no voice is fine, and a voice nobody uses
    only weighs the folder down. A manifest without voices gets none.
    """
    if not isinstance(manifest, dict):
        return []
    items = manifest.get("items")
    items = [item for item in (items if isinstance(items, list) else [])
             if isinstance(item, dict)]
    speakers = {item["speaker"] for item in items
                if isinstance(item.get("speaker"), str)}
    warnings: list[str] = []
    voices = manifest.get("voices")
    for speaker in voices if isinstance(voices, dict) else {}:
        if speaker not in speakers:
            warnings.append(WARNING_PREFIX + _line(
                f"voices.{speaker}", f"no item's speaker is {speaker!r}"))
    if "narrator" in manifest and not any(
            isinstance(item.get("text"), str) and item["text"].strip()
            and not item.get("speaker") for item in items):
        warnings.append(WARNING_PREFIX + _line(
            "narrator", "no item has text without a speaker"))
    return warnings


# ---------------------------------------------------------------------------
# Presentation: transitions, characters and text tags (docs/content-format.md,
# Transitions, Characters and Text tags)
# ---------------------------------------------------------------------------

def transition_problems(manifest: Any) -> list[str]:
    """Each fade's `out` or `in` is above 0: with both 0 nothing would
    change over time; a fade in an array of transitions is checked as
    one alone (`items[i].transition[k]`). The schema keeps each kind's
    fields and each time in its range, and an array to 1 to 16
    transitions (``over_layers_problems`` keeps `transition` off a text
    item without `layers`); a non-numeric time is the schema's problem,
    not this one."""
    items = manifest.get("items") if isinstance(manifest, dict) else None
    problems: list[str] = []
    for i, item in enumerate(items if isinstance(items, list) else []):
        transition = item.get("transition") if isinstance(item, dict) \
            else None
        steps = (list(enumerate(transition)) if isinstance(transition, list)
                 else [(None, transition)])
        for k, step in steps:
            if not isinstance(step, dict) or step.get("kind") != "fade":
                continue
            out = _numeric_field(step, "out")
            fade_in = _numeric_field(step, "in")
            if out == 0 and fade_in == 0:
                where = f"items[{i}].transition" + (
                    "" if k is None else f"[{k}]")
                problems.append(_line(where,
                                      'a fade needs "out" or "in" above 0'))
    return problems


# Motion (docs/content-format.md, "Motion"): the schema checks each
# track's shape, its property names and its values' ranges; these are the
# rules it leaves to the validator.
_EASE_NAMES = ("linear", "ease", "easein", "easeout")
_MOTION_TYPES = ("image", "animation", "video")


def _motion_places(manifest: Any) -> Iterator[tuple[str, Any]]:
    """(location, motion) for every `motion` in the manifest: an image's,
    an animation's or a video's own, and each layer's, a text item's
    sprites among them."""
    items = manifest.get("items") if isinstance(manifest, dict) else None
    for i, item in enumerate(items if isinstance(items, list) else []):
        if not isinstance(item, dict):
            continue
        if item.get("type") in _MOTION_TYPES and "motion" in item:
            yield f"items[{i}].motion", item["motion"]
        for loc, layer, _depth in folder_model.item_layers(item,
                                                           f"items[{i}]"):
            if "motion" in layer:
                yield f"{loc}.motion", layer["motion"]


def _ease_problem(ease: Any) -> str | None:
    """Why `ease` is no easing the player knows, or None."""
    if isinstance(ease, str):
        return None if ease in _EASE_NAMES else (
            f"must be one of {list(_EASE_NAMES)} or an array of samples "
            f"(found {ease!r})")
    if isinstance(ease, list):
        numbers = [v for v in ease
                   if isinstance(v, (int, float)) and not isinstance(v, bool)]
        if len(numbers) != len(ease) or len(ease) < 2:
            return "samples must be at least two numbers"
        if ease[0] != 0 or ease[-1] != 1:
            return ("samples must run from 0 to 1: the first 0 and the last 1 "
                    f"(found {ease[0]!r} .. {ease[-1]!r})")
    return None


def _track_problems(track: Any, loc: str, leave: bool) -> list[str]:
    """A track's rules beyond the schema: its easings, a pause with no
    ease, its repeat (true or a count of at least 1, over steps taking
    some time: from `loopFrom` on when set), `loopFrom` only with a
    repeat and naming one of its steps, and no leave track repeating for
    ever."""
    if not isinstance(track, dict):
        return []
    problems: list[str] = []
    steps = track.get("steps")
    steps = steps if isinstance(steps, list) else []
    loop_from = track.get("loopFrom")
    first = loop_from if isinstance(loop_from, int) \
        and not isinstance(loop_from, bool) and 0 <= loop_from < len(steps) \
        else 0
    if "loopFrom" in track and isinstance(loop_from, int) \
            and not isinstance(loop_from, bool) and loop_from >= 0:
        if "repeat" not in track:
            problems.append(_line(
                f"{loc}.loopFrom", 'must not be set without "repeat"'))
        elif loop_from >= len(steps):
            problems.append(_line(
                f"{loc}.loopFrom",
                f"must name a step: an index below {len(steps)} "
                f"(found {loop_from})"))
    total = 0.0
    for k, step in enumerate(steps):
        if not isinstance(step, dict):
            continue
        seconds = step.get("seconds")
        if k >= first and isinstance(seconds, (int, float)) \
                and not isinstance(seconds, bool):
            total += max(0.0, float(seconds))
        if "ease" not in step:
            continue
        if "to" not in step:
            problems.append(_line(
                f"{loc}.steps[{k}].ease",
                'a pause (a step with no "to") takes no ease'))
            continue
        why = _ease_problem(step["ease"])
        if why is not None:
            problems.append(_line(f"{loc}.steps[{k}].ease", why))
    if "repeat" in track:
        repeat = track["repeat"]
        if repeat is False or (isinstance(repeat, int)
                               and not isinstance(repeat, bool)
                               and repeat < 1):
            problems.append(_line(
                f"{loc}.repeat",
                f"must be true or a count of at least 1 (found {repeat!r})"))
        elif not total > 0:
            problems.append(_line(
                f"{loc}.repeat", "needs steps taking more than 0 seconds"
                + (" from loopFrom on" if first else "")))
        elif leave and repeat is True:
            problems.append(_line(
                f"{loc}.repeat",
                "a leave track must end: it never repeats for ever"))
    return problems


def _motion_continues_problems(manifest: Any) -> list[str]:
    """A `motionContinues` on an item or a layer with no `motion`
    (docs/content-format.md, "Motion")."""
    problems: list[str] = []
    items = manifest.get("items") if isinstance(manifest, dict) else None
    for i, item in enumerate(items if isinstance(items, list) else []):
        if not isinstance(item, dict):
            continue
        own = [(f"items[{i}]", item)] \
            if item.get("type") in _MOTION_TYPES else []
        places = own + [(loc, layer) for loc, layer, _depth
                        in folder_model.item_layers(item, f"items[{i}]")]
        for loc, place in places:
            if isinstance(place, dict) and "motionContinues" in place \
                    and "motion" not in place:
                problems.append(_line(f"{loc}.motionContinues",
                                      'must not be set without "motion"'))
    return problems


def motion_problems(manifest: Any) -> list[str]:
    """Each `motion`'s rules the schema cannot state (docs/content-format.md,
    "Motion"): every track's easings, pauses and repeat, on an item and on
    its layers, its leave tracks ending, and `motionContinues` only with a
    `motion`."""
    problems: list[str] = _motion_continues_problems(manifest)
    for loc, motion in _motion_places(manifest):
        if not isinstance(motion, dict):
            continue
        for part, leave in (("tracks", False), ("leave", True)):
            block = motion.get(part)
            tracks = block.get("tracks") if leave and isinstance(block, dict) \
                else block
            if not isinstance(tracks, dict):
                continue
            where = f"{loc}.leave.tracks" if leave else f"{loc}.tracks"
            for name, track in tracks.items():
                problems += _track_problems(track, f"{where}.{name}", leave)
    return problems


# Shakes (docs/content-format.md, "Shakes"): the schema checks each
# field's type and range; these are the rules it leaves to the validator.
_WAVE_FIELDS = ("axis", "wave", "seed")


def shake_problems(manifest: Any) -> list[str]:
    """Each `shake` is a wave or a path: exactly one of `amplitude` and
    `path`, `axis`, `wave` and `seed` only with `amplitude`, and `seed`
    only on a `random` wave."""
    problems: list[str] = []
    for loc, shake in folder_model.item_shakes(manifest):
        has_amplitude = "amplitude" in shake
        has_path = "path" in shake
        if has_amplitude and has_path:
            problems.append(_line(
                loc, 'takes "amplitude" or "path", not both'))
        elif not has_amplitude and not has_path:
            problems.append(_line(
                loc, 'needs "amplitude" (a wave) or "path" (offsets)'))
        if has_path:
            for field in _WAVE_FIELDS:
                if field in shake:
                    problems.append(_line(
                        f"{loc}.{field}",
                        'must not be set with "path": it shapes a wave '
                        'of "amplitude"'))
        elif "seed" in shake and shake.get("wave") != "random":
            problems.append(_line(
                f"{loc}.seed", 'is allowed only with "wave": "random"'))
    return problems


# The text band's background where a line is drawn, for the contrast
# warning: the band's 84% black (player/index.html, `.overlay`) over a
# white picture, the lightest it gets behind text.
BAND_BACKGROUND = "#292929"
MIN_CONTRAST = 4.5


def _luminance(color: str) -> float:
    """WCAG 2 relative luminance of a #rrggbb colour."""
    def channel(hex2: str) -> float:
        c = int(hex2, 16) / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (channel(color[k:k + 2]) for k in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: str, b: str) -> float:
    """WCAG 2 contrast ratio of two #rrggbb colours, 1 to 21."""
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")


def character_warnings(manifest: Any) -> list[str]:
    """One warning line per `characters` key no item's `speaker` names,
    and one per colour whose contrast with the text band
    (BAND_BACKGROUND) is below 4.5:1. Neither is a problem: an unused
    entry only weighs the folder, and a pale colour is the author's
    call. Malformed values are the schema's to report."""
    if not isinstance(manifest, dict):
        return []
    characters = manifest.get("characters")
    if not isinstance(characters, dict):
        return []
    items = manifest.get("items")
    speakers = {item["speaker"]
                for item in (items if isinstance(items, list) else [])
                if isinstance(item, dict)
                and isinstance(item.get("speaker"), str)}
    warnings: list[str] = []
    for speaker, entry in characters.items():
        loc = f"characters.{speaker}"
        if speaker not in speakers:
            warnings.append(WARNING_PREFIX + _line(
                loc, f"no item's speaker is {speaker!r}"))
        if not isinstance(entry, dict):
            continue
        for key in ("nameColor", "textColor"):
            color = entry.get(key)
            if not isinstance(color, str) or not _COLOR.fullmatch(color):
                continue
            ratio = contrast_ratio(color, BAND_BACKGROUND)
            if ratio < MIN_CONTRAST:
                shown = int(ratio * 100) / 100
                warnings.append(WARNING_PREFIX + _line(
                    f"{loc}.{key}",
                    f"{color!r} has a contrast ratio of {shown:.2f}:1 with "
                    f"the text band ({BAND_BACKGROUND}), below "
                    f"{MIN_CONTRAST:g}:1, so it may be hard to read"))
    return warnings


def _tagged_manifest_texts(manifest: Any) -> Iterator[tuple[str, str]]:
    """(location, text) for every manifest string the player reads text
    tags in: item `text`, decision `prompt`, route `label`."""
    if not isinstance(manifest, dict):
        return
    items = manifest.get("items")
    for i, item in enumerate(items if isinstance(items, list) else []):
        if isinstance(item, dict) and isinstance(item.get("text"), str):
            yield f"items[{i}].text", item["text"]
    branches = manifest.get("branches")
    for b, branch in enumerate(branches if isinstance(branches, list)
                               else []):
        if not isinstance(branch, dict):
            continue
        if isinstance(branch.get("prompt"), str):
            yield f"branches[{b}].prompt", branch["prompt"]
        routes = branch.get("routes")
        for r, route in enumerate(routes if isinstance(routes, list)
                                  else []):
            if isinstance(route, dict) and isinstance(route.get("label"),
                                                      str):
                yield f"branches[{b}].routes[{r}].label", route["label"]


def _tagged_language_texts(data: Any) -> Iterator[tuple[str, str]]:
    """(location, text) for every language file string the player reads
    text tags in: item texts, prompts and route labels."""
    if not isinstance(data, dict):
        return
    items = data.get("items")
    for item_id, entry in (items.items() if isinstance(items, dict) else ()):
        text = _entry_text(entry)
        if text is not None:
            yield f"items.{item_id}.text", text
    decisions = data.get("decisions")
    for decision_id, entry in (decisions.items()
                               if isinstance(decisions, dict) else ()):
        if not isinstance(entry, dict):
            continue
        loc = f"decisions.{decision_id}"
        prompt = _entry_text(entry.get("prompt"))
        if prompt is not None:
            yield f"{loc}.prompt.text", prompt
        routes = entry.get("routes")
        for route_id, route in (routes.items()
                                if isinstance(routes, dict) else ()):
            label = _entry_text(route)
            if label is not None:
                yield f"{loc}.routes.{route_id}.text", label


def _tag_lines(texts: Iterator[tuple[str, str]], file: str) -> list[str]:
    """One warning line per tag problem in `texts`, uncapped."""
    lines: list[str] = []
    for loc, text in texts:
        for problem in text_tags.parse(text).problems:
            lines.append(WARNING_PREFIX + _line(loc, problem.message(), file))
        if not loc.startswith("items"):
            # A prompt or a route label: the player shows it whole.
            for tag, _offset in text_tags.pause_tags(text):
                lines.append(WARNING_PREFIX + _line(
                    loc, text_tags.whole_pause_message(tag), file))
    return lines


def _tagged_speakers(manifest: Any) -> Iterator[tuple[str, str]]:
    """(location, name) for each speaker name holding a text tag, at its
    first item: a speaker name is drawn as written, so its tags show."""
    if not isinstance(manifest, dict):
        return
    items = manifest.get("items")
    seen: set[str] = set()
    for i, item in enumerate(items if isinstance(items, list) else []):
        if not isinstance(item, dict):
            continue
        name = item.get("speaker")
        if isinstance(name, str) and name not in seen:
            seen.add(name)
            if text_tags.plain_text(name) != name:
                yield f"items[{i}].speaker", name


def _tagged_language_speakers(data: Any) -> Iterator[tuple[str, str]]:
    """(location, name) for each translated speaker name holding a text
    tag (`_tagged_speakers`)."""
    speakers = data.get("speakers") if isinstance(data, dict) else None
    for key, name in (speakers.items() if isinstance(speakers, dict)
                      else ()):
        if isinstance(name, str) and text_tags.plain_text(name) != name:
            yield f"speakers.{key}", name


def _speaker_lines(names: Iterator[tuple[str, str]],
                   file: str) -> list[str]:
    return [WARNING_PREFIX + _line(
        loc, f"speaker name {name!r} holds text tags: a speaker name is "
        "drawn as written, so the player shows them as text", file)
        for loc, name in names]


def text_tag_warnings(manifest: Any, content_dir: Path) -> list[str]:
    """One warning line per unknown tag, unclosed or crossed honoured
    or `{alt}` tag, closer with nothing open, `{` that starts no tag and
    pause with no time in seconds, in the manifest's item texts, prompts
    and labels, per tag that paces a line in a prompt or a label (shown
    whole, so the pause is lost), and per speaker name holding a tag
    (drawn as written, so the tag shows), then in those of each listed
    language file that loads; at most LIST_MAX lines per file, then one
    counting the rest. A tag never makes a text invalid
    (docs/content-format.md, Text tags)."""
    warnings = _capped(
        _tag_lines(_tagged_manifest_texts(manifest), MANIFEST_NAME)
        + _speaker_lines(_tagged_speakers(manifest), MANIFEST_NAME),
        MANIFEST_NAME, "text tag warnings")
    base_tag, listed = _languages(manifest)
    names = _lang_names(content_dir)
    for _i, tag in listed:
        file = language_file.json_path(tag)
        if tag == base_tag or f"{tag}.json" not in names:
            continue
        try:
            data = json.loads((content_dir / file).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue  # language_problems reports it
        warnings += _capped(
            _tag_lines(_tagged_language_texts(data), file)
            + _speaker_lines(_tagged_language_speakers(data), file),
            file, "text tag warnings")
    return warnings


def _first_difference(a: Any, b: Any, path: str = "") -> str | None:
    """Manifest location of the first structural difference, or None if equal."""
    where = path or "<root>"
    if isinstance(a, dict) and isinstance(b, dict):
        for key in a:
            if key not in b:
                return _join(path, key)
            found = _first_difference(a[key], b[key], _join(path, key))
            if found is not None:
                return found
        for key in b:
            if key not in a:
                return _join(path, key)
        return None
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return f"{where} (length {len(a)} vs {len(b)})"
        for i in range(len(a)):
            found = _first_difference(a[i], b[i], f"{path}[{i}]")
            if found is not None:
                return found
        return None
    if a == b and type(a) is type(b):
        return None
    return where


def _join(path: str, key: str) -> str:
    return f"{path}.{key}" if path else key


def shim_problems(content_dir: Path, manifest: Any) -> list[str]:
    """Invariant 5: a present manifest.js embeds JSON equal to manifest.json."""
    return _script_problems(content_dir / SHIM_NAME, SHIM_NAME, SHIM_PREFIX,
                            manifest, MANIFEST_NAME, "manifest JSON")


def _script_problems(path: Path, label: str, prefix: str, expected: Any,
                     expected_label: str, what: str) -> list[str]:
    """A script `<prefix><JSON>;` (manifest.js, a language file's script)
    whose JSON parses equal to `expected`, the parsed `expected_label`
    (None: that file already reported its own problem)."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return [f"{label}: cannot read: {exc.strerror or exc}"]
    except UnicodeDecodeError as exc:
        return [f"{label}: not UTF-8 text: {exc.reason}"]
    if not text.startswith(prefix):
        return [f"{label}: must start with {prefix!r}"]
    body = text[len(prefix):].rstrip("\r\n")
    if not body.endswith(";"):
        return [f"{label}: must be {prefix}<{what}>; with nothing after the "
                "semicolon"]
    try:
        embedded = json.loads(body[:-1])
    except json.JSONDecodeError as exc:
        return [f"{label}: embedded JSON is invalid at line {exc.lineno} "
                f"column {exc.colno}: {exc.msg}"]
    if expected is None:
        return []
    if embedded != expected:
        where = _first_difference(embedded, expected) or "<root>"
        return [f"{label}: embedded JSON does not equal {expected_label} "
                f"(first difference at {where})"]
    return []


# ---------------------------------------------------------------------------
# Translations (docs/content-format.md § Translations)
# ---------------------------------------------------------------------------

LENGTH_FACTOR = 1.5   # a translated text over this times its base warns
LIST_MAX = 20         # warnings of one kind listed per language


class _Base:
    """The manifest's translatable strings, as a language file keys them."""

    def __init__(self, manifest: Any) -> None:
        manifest = manifest if isinstance(manifest, dict) else {}
        items = manifest.get("items")
        items = [item for item in (items if isinstance(items, list) else [])
                 if isinstance(item, dict) and isinstance(item.get("id"), str)]
        self.item_ids = {item["id"] for item in items}
        # Item id -> its text, for the items that draw one.
        self.texts: dict[str, str] = {}
        # Speakers of items that draw text, in order of first use.
        self.speakers: dict[str, None] = {}
        for item in items:
            text = item.get("text")
            if isinstance(text, str) and text.strip():
                self.texts.setdefault(item["id"], text)
                speaker = item.get("speaker")
                if isinstance(speaker, str) and speaker:
                    self.speakers.setdefault(speaker, None)
        # Decision id -> (prompt, route id -> label).
        self.decisions: dict[str, tuple[Any, dict[str, Any]]] = {}
        branches = manifest.get("branches")
        for branch in branches if isinstance(branches, list) else []:
            if not isinstance(branch, dict) \
                    or not isinstance(branch.get("id"), str):
                continue
            routes = branch.get("routes")
            labels = {route["id"]: route.get("label")
                      for route in (routes if isinstance(routes, list) else [])
                      if isinstance(route, dict)
                      and isinstance(route.get("id"), str)}
            self.decisions.setdefault(branch["id"],
                                      (branch.get("prompt"), labels))
        # Chapter id -> its label (docs/content-format.md, "Chapters").
        self.chapters: dict[str, Any] = {}
        chapters = manifest.get("chapters")
        for chapter in chapters if isinstance(chapters, list) else []:
            if isinstance(chapter, dict) \
                    and isinstance(chapter.get("id"), str):
                self.chapters.setdefault(chapter["id"], chapter.get("label"))
        self.title = manifest.get("title")
        self.version = manifest.get("version")
        self.longest = max((len(t) for t in self.texts.values()), default=0)

    def strings(self) -> Iterator[tuple[str, str, Any]]:
        """(location in a language file, kind, base string) for every
        translatable string: title, version, speakers, item texts, each
        decision's prompt and route labels, then each chapter's label. A
        speaker's base is its name; a speaker entry is a plain string, not
        a translation."""
        for key in ("title", "version"):
            value = getattr(self, key)
            if isinstance(value, str):
                yield key, "text", value
        for speaker in self.speakers:
            yield f"speakers.{speaker}", "speaker", speaker
        for item_id, text in self.texts.items():
            yield f"items.{item_id}", "item", text
        for decision_id, (prompt, labels) in self.decisions.items():
            if isinstance(prompt, str):
                yield f"decisions.{decision_id}.prompt", "text", prompt
            for route_id, label in labels.items():
                if isinstance(label, str):
                    yield (f"decisions.{decision_id}.routes.{route_id}",
                           "text", label)
        for chapter_id, label in self.chapters.items():
            if isinstance(label, str):
                yield f"chapters.{chapter_id}", "text", label


def _languages(manifest: Any) -> tuple[str, list[tuple[int, str]]]:
    """(the base language, (index, tag) of each well-formed, canonical
    `languages` entry, first occurrence only). Malformed values are the
    schema's to report."""
    if not isinstance(manifest, dict):
        return language_file.DEFAULT_LANGUAGE, []
    base = manifest.get("language")
    if not isinstance(base, str):
        base = language_file.DEFAULT_LANGUAGE
    tags = manifest.get("languages")
    listed: list[tuple[int, str]] = []
    seen: set[str] = set()
    for i, tag in enumerate(tags if isinstance(tags, list) else []):
        if isinstance(tag, str) and language_file.canonical_tag(tag) == tag \
                and tag not in seen:
            seen.add(tag)
            listed.append((i, tag))
    return base, listed


def _lang_names(content_dir: Path) -> set[str]:
    """The exact names in the folder's lang/ (a case-insensitive file
    system would otherwise find lang/DE.json for de)."""
    try:
        return {p.name for p in (content_dir / language_file.LANG_DIR).iterdir()
                if p.is_file()}
    except OSError:
        return set()


def _entry_text(entry: Any) -> str | None:
    """A translation's non-blank text, or None."""
    text = entry.get("text") if isinstance(entry, dict) else None
    return text if isinstance(text, str) and text.strip() else None


def _lookup(data: dict[str, Any], loc: str) -> Any:
    """The entry at a `_Base.strings` location in a language file, or
    None. A speaker name may hold dots, so `speakers.` is split once."""
    if loc in ("title", "version"):
        return data.get(loc)
    table, _, rest = loc.partition(".")
    container = data.get(table)
    if not isinstance(container, dict):
        return None
    if table in ("speakers", "items", "chapters"):
        return container.get(rest)
    decision_id, _, tail = rest.partition(".")
    decision = container.get(decision_id)
    if not isinstance(decision, dict):
        return None
    if tail == "prompt":
        return decision.get("prompt")
    routes = decision.get("routes")
    return routes.get(tail[len("routes."):]) if isinstance(routes, dict) \
        else None


def language_problems(content_dir: Path, manifest: Any,
                      lang_schema_path: Path = DEFAULT_LANG_SCHEMA
                      ) -> list[str]:
    """Problems of the manifest's `languages` and its language files:
    no tag is the base language; each listed tag has its lang/<tag>.json
    and lang/<tag>.js, the script's JSON equals the file's, the file
    passes docs/lang.schema.json, its `language` is its own tag, every
    item, speaker, decision, route and chapter it names exists (an item
    with text, a speaker of one, a route of that decision), and
    translated prompts and labels keep the branch and chapter length
    limits."""
    base_tag, listed = _languages(manifest)
    problems: list[str] = []
    tags = manifest.get("languages") if isinstance(manifest, dict) else None
    for i, tag in enumerate(tags if isinstance(tags, list) else []):
        if tag == base_tag:
            problems.append(_line(
                f"languages[{i}]",
                f"{tag!r} is the manifest's own language, which has no "
                "language file"))
    if not listed:
        return problems
    lang_schema, schema_read = _read_json(Path(lang_schema_path),
                                          str(lang_schema_path))
    problems += schema_read
    names = _lang_names(content_dir)
    base = _Base(manifest)
    for i, tag in listed:
        if tag == base_tag:
            continue
        json_rel = language_file.json_path(tag)
        script_rel = language_file.script_path(tag)
        data = None
        if f"{tag}.json" not in names:
            problems.append(_line(f"languages[{i}]",
                                  f"language file {json_rel!r} does not "
                                  "exist in the folder"))
        else:
            data, read = _read_json(content_dir / json_rel, json_rel)
            problems += read
        if f"{tag}.js" not in names:
            problems.append(_line(f"languages[{i}]",
                                  f"language script {script_rel!r} does not "
                                  "exist in the folder"))
        else:
            problems += _script_problems(
                content_dir / script_rel, script_rel,
                language_file.script_prefix(tag), data, json_rel,
                "language file JSON")
        if data is None:
            continue
        schema_locs: set[str] = set()
        if lang_schema is not None:
            pairs = schema_problems(data, lang_schema)
            pairs.sort(key=lambda pair: (_sort_key(pair[0]), pair[1]))
            problems += [_line(_loc(parts), reason, json_rel)
                         for parts, reason in pairs]
            schema_locs = {_loc(parts) for parts, _reason in pairs}
        if isinstance(data, dict):
            problems += _language_file_problems(data, tag, base, json_rel)
            problems += _language_voice_problems(content_dir, data, base,
                                                 json_rel, schema_locs)
            problems += language_picture_problems(content_dir, manifest,
                                                  data, tag, json_rel,
                                                  schema_locs)
    return problems


def language_picture_problems(content_dir: Path, manifest: Any,
                              data: dict[str, Any], tag: str, file: str,
                              schema_locs: set[str] = frozenset()
                              ) -> list[str]:
    """A language file's per-language pictures (`files`,
    docs/content-format.md "Per-language pictures"): each key is a
    picture path the manifest uses (an image item's file, an animation
    frame, a video's poster or lastFrame, a route's picture; never a
    video's file or an audio file), and each replacement is a file in the folder under
    lang/<tag>/. Its picture extension and path rules are the schema's.
    The pixel size is free: the stage fits any picture."""
    problems: list[str] = []
    pictures = folder_model.picture_paths(manifest)
    items = manifest.get("items") if isinstance(manifest, dict) else None
    videos = {item.get("file") for item in
              (items if isinstance(items, list) else [])
              if isinstance(item, dict) and item.get("type") == "video"}
    audio = {value for _loc, value in _scripted_files(manifest)}
    root = content_dir.resolve()
    under = f"{language_file.LANG_DIR}/{tag}/"
    for key, value in folder_model.language_pictures(data).items():
        loc = f"files.{key}"
        if key not in pictures:
            if key in videos:
                why = (f"{key!r} is a video's file: only pictures are "
                       "replaced (its poster and lastFrame may be)")
            elif key in audio:
                why = f"{key!r} is an audio file: only pictures are replaced"
            else:
                why = (f"no item uses the picture {key!r} (an image's "
                       "file, an animation frame, a video's poster or "
                       "lastFrame, an item's layer, a route's picture or a "
                       "text box's bubble)")
            problems.append(_line(loc, why, file))
        if loc in schema_locs or _path_rule(value):
            continue  # the schema reports a malformed path
        target = content_dir / value
        if not value.startswith(under):
            problems.append(_line(loc, f"replacement {value!r} must be under "
                                       f"{under}", file))
        elif not target.exists():
            problems.append(_line(loc, f"replacement {value!r} does not "
                                       "exist in the folder", file))
        elif not target.is_file():
            problems.append(_line(loc, f"{value!r} is a directory, not a "
                                       "file", file))
        elif not target.resolve().is_relative_to(root):
            problems.append(_line(loc, f"replacement {value!r} resolves "
                                       "outside the content folder", file))
    return problems


# A language file's recorded lines (`voice`) are tracks under a
# manifest's track rules: the manifest's checks run on them as they stand
# in a stand-in manifest, and their lines are moved to the language file.
_AUDIO_TRACKS_LOC = "audio.tracks."
_VOICE_TRACKS_LOC = "voice.tracks."


def _voice_block(data: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    """(tracks, items) of a language file's `voice`; {} for each part that
    is absent or malformed (the schema reports a malformed one)."""
    voice = data.get("voice") if isinstance(data, dict) else None
    if not isinstance(voice, dict):
        return {}, {}
    tracks, items = voice.get("tracks"), voice.get("items")
    return (tracks if isinstance(tracks, dict) else {},
            items if isinstance(items, dict) else {})


def _voice_stand_in(tracks: dict[str, Any],
                    items: dict[str, Any]) -> dict[str, Any]:
    """A manifest holding a language file's voice tracks as its own, each
    item entry an item whose voice is its track."""
    return {"audio": {"tracks": tracks},
            "items": [{"audio": {"voice": track_id}}
                      for track_id in items.values()]}


def _relocated(lines: list[str], file: str) -> list[str]:
    """Lines the manifest's checks gave for the stand-in, as lines of the
    language file `file`: `manifest.json: audio.tracks.X...` becomes
    `<file>: voice.tracks.X...`, a warning's prefix kept."""
    out = []
    head = _line(_AUDIO_TRACKS_LOC, "")[:-len(": ")]
    for line in lines:
        prefix = WARNING_PREFIX if line.startswith(WARNING_PREFIX) else ""
        body = line[len(prefix):]
        if body.startswith(head):
            body = (f"{file}: {_VOICE_TRACKS_LOC}"
                    f"{body[len(head):]}")
        out.append(prefix + body)
    return out


def _language_voice_problems(content_dir: Path, data: dict[str, Any],
                             base: _Base, file: str,
                             schema_locs: set[str]) -> list[str]:
    """A language file's recorded lines: each track checks as a manifest
    track does (its range, its file's path and existence, its script
    beside it), and each `voice.items` entry names an item with text and
    a track of this file (docs/content-format.md § Translations)."""
    tracks, items = _voice_block(data)
    voice = data.get("voice")
    # Malformed tracks are the schema's to report, not every item's.
    tracks_named = not isinstance(voice, dict) or isinstance(
        voice.get("tracks", {}), dict)
    problems: list[str] = []
    stand_in = _voice_stand_in(tracks, {})
    locs = {_AUDIO_TRACKS_LOC + loc[len(_VOICE_TRACKS_LOC):]
            for loc in schema_locs if loc.startswith(_VOICE_TRACKS_LOC)}
    problems += _relocated(_track_range_problems(tracks), file)
    problems += _relocated(media_problems(content_dir, stand_in, locs), file)
    problems += _relocated(audio_script_problems(content_dir, stand_in, locs),
                           file)
    for item_id, track_id in items.items():
        loc = f"voice.items.{item_id}"
        if item_id not in base.item_ids:
            problems.append(_line(loc, f"no item has id {item_id!r}", file))
        elif item_id not in base.texts:
            problems.append(_line(loc, f"item {item_id!r} has no text to "
                                       "speak", file))
        if isinstance(track_id, str) and track_id not in tracks \
                and tracks_named:
            problems.append(_line(loc, f"no track in voice.tracks has id "
                                       f"{track_id!r}", file))
    return problems


def _language_voice_warnings(content_dir: Path, data: dict[str, Any],
                             base: _Base, file: str) -> list[str]:
    """A language file's recorded lines: the manifest's track warnings
    (an Ogg file, a track no item uses), and a line for an item this file
    gives no text, which would never play: the item shows the base text
    then, and the base's voice."""
    tracks, items = _voice_block(data)
    warnings = _relocated(audio_warnings(_voice_stand_in(tracks, items),
                                         content_dir), file)
    texts = data.get("items")
    texts = texts if isinstance(texts, dict) else {}
    for item_id in items:
        if item_id in base.texts and _entry_text(texts.get(item_id)) is None:
            warnings.append(WARNING_PREFIX + _line(
                f"voice.items.{item_id}",
                "this file has no text for the item, so its voice line "
                "never plays (the item shows the base text)", file))
    return warnings


def _language_file_problems(data: dict[str, Any], tag: str, base: _Base,
                            file: str) -> list[str]:
    """The cross-field rules of one language file the schema cannot
    express."""
    problems: list[str] = []
    language = data.get("language")
    if isinstance(language, str) and language != tag:
        problems.append(_line("language", f"must be {tag!r}, the file's name "
                                          f"(found {language!r})", file))
    items = data.get("items")
    for item_id in items if isinstance(items, dict) else {}:
        if item_id not in base.item_ids:
            problems.append(_line(f"items.{item_id}",
                                  f"no item has id {item_id!r}", file))
        elif item_id not in base.texts:
            problems.append(_line(f"items.{item_id}",
                                  f"item {item_id!r} has no text to "
                                  "translate", file))
    speakers = data.get("speakers")
    for speaker in speakers if isinstance(speakers, dict) else {}:
        if speaker not in base.speakers:
            problems.append(_line(f"speakers.{speaker}",
                                  f"no item with text has speaker "
                                  f"{speaker!r}", file))
    decisions = data.get("decisions")
    for decision_id, entry in (decisions.items()
                               if isinstance(decisions, dict) else ()):
        loc = f"decisions.{decision_id}"
        if decision_id not in base.decisions:
            problems.append(_line(loc, f"no decision has id {decision_id!r}",
                                  file))
            continue
        if not isinstance(entry, dict):
            continue  # the schema reports it
        prompt = _entry_text(entry.get("prompt"))
        if prompt is not None and len(prompt) >= BRANCH_PROMPT_MAX:
            problems.append(_line(
                f"{loc}.prompt.text",
                f"must be shorter than {BRANCH_PROMPT_MAX} characters "
                f"(found {len(prompt)})", file))
        routes = entry.get("routes")
        labels = base.decisions[decision_id][1]
        for route_id, route in (routes.items()
                                if isinstance(routes, dict) else ()):
            rloc = f"{loc}.routes.{route_id}"
            if route_id not in labels:
                problems.append(_line(rloc, f"decision {decision_id!r} has "
                                            f"no route {route_id!r}", file))
                continue
            label = _entry_text(route)
            if label is not None and len(label) >= BRANCH_LABEL_MAX:
                problems.append(_line(
                    f"{rloc}.text",
                    f"must be shorter than {BRANCH_LABEL_MAX} characters "
                    f"(found {len(label)})", file))
    chapters = data.get("chapters")
    for chapter_id, entry in (chapters.items()
                              if isinstance(chapters, dict) else ()):
        loc = f"chapters.{chapter_id}"
        if chapter_id not in base.chapters:
            problems.append(_line(loc, f"no chapter has id {chapter_id!r}",
                                  file))
            continue
        label = _entry_text(entry)
        if label is not None and len(label) >= CHAPTER_LABEL_MAX:
            problems.append(_line(
                f"{loc}.text",
                f"must be shorter than {CHAPTER_LABEL_MAX} characters "
                f"(found {len(label)})", file))
    return problems


def _shorten(text: str, limit: int = 60) -> str:
    return text if len(text) <= limit else text[:limit - 1] + "…"


def _capped(lines: list[str], file: str, what: str) -> list[str]:
    """`lines`, at most LIST_MAX of them, then one line counting the rest."""
    if len(lines) <= LIST_MAX:
        return lines
    rest = len(lines) - LIST_MAX
    return lines[:LIST_MAX] + [WARNING_PREFIX + _line(
        "<root>", f"and {rest} more {what}", file)]


def percent(done: int, total: int) -> float:
    """Coverage as a percentage, rounded down to 0.1 so that only a
    complete language reads 100."""
    if total == 0 or done == total:
        return 100.0
    return done * 1000 // total / 10


def percent_text(done: int, total: int) -> str:
    """`percent` as text: `100%` or `97.7%`."""
    value = percent(done, total)
    return "100%" if value == 100 else f"{value:.1f}%"


class LanguageReport:
    """One listed language's translation warnings and coverage counts
    (language_reports): `total` base strings, `done` of them translated,
    `stale` and `unchecked` among those, `long` item texts among those,
    `missing` the rest."""

    def __init__(self, tag: str) -> None:
        self.tag = tag
        self.warnings: list[str] = []
        self.total = self.done = self.stale = self.unchecked = 0
        self.long = 0

    @property
    def missing(self) -> int:
        return self.total - self.done

    def coverage(self) -> str:
        """The coverage line tools/translations.py prints."""
        return (f"{self.tag}: {self.done} of {self.total} strings "
                f"({percent_text(self.done, self.total)}), {self.stale} stale, "
                f"{self.unchecked} unchecked")

    def counts(self) -> dict[str, Any]:
        """The coverage as `validate --json` and `kinetic report` give
        it: strings, translated, missing, stale, unchecked, long and
        percent (rounded down to 0.1, 100 only when complete)."""
        return {"strings": self.total, "translated": self.done,
                "missing": self.missing, "stale": self.stale,
                "unchecked": self.unchecked, "long": self.long,
                "percent": percent(self.done, self.total)}


def language_reports(manifest: Any, content_dir: Path
                     ) -> tuple[list[str], list[LanguageReport]]:
    """(warnings for lang/*.json files the manifest does not list, a
    LanguageReport per listed language whose file loads), in the order
    `languages` lists them. language_warnings prints them; the
    translator tools (tools/translations.py) count with them."""
    base_tag, listed = _languages(manifest)
    names = _lang_names(content_dir)
    listed_tags = {tag for _i, tag in listed}
    unlisted: list[str] = []
    for name in sorted(names):
        if name.endswith(".json") and name[:-len(".json")] not in listed_tags:
            unlisted.append(WARNING_PREFIX + _line(
                "<root>", f"not listed in {MANIFEST_NAME} languages, so the "
                          "player never loads it",
                f"{language_file.LANG_DIR}/{name}"))
    reports: list[LanguageReport] = []
    base = _Base(manifest)
    for _i, tag in listed:
        file = language_file.json_path(tag)
        if tag == base_tag or f"{tag}.json" not in names:
            continue
        try:
            data = json.loads((content_dir / file).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue  # language_problems reports it
        if not isinstance(data, dict):
            continue
        report = LanguageReport(tag)
        missing: list[str] = []
        stale: list[str] = []
        long: list[str] = []
        for loc, kind, text in base.strings():
            report.total += 1
            entry = _lookup(data, loc)
            if kind == "speaker":
                if isinstance(entry, str) and entry.strip():
                    report.done += 1
                else:
                    missing.append(WARNING_PREFIX + _line(
                        loc, f"no translation of speaker {text!r}", file))
                continue
            translated = _entry_text(entry)
            if translated is None:
                missing.append(WARNING_PREFIX + _line(
                    loc, f"no translation (base: {_shorten(text)!r})", file))
                continue
            report.done += 1
            made_from = entry.get("from")
            if not isinstance(made_from, str):
                report.unchecked += 1
            elif made_from != language_file.base_hash(text):
                report.stale += 1
                stale.append(WARNING_PREFIX + _line(
                    f"{loc}.from",
                    f"stale: translated from a text hashing to {made_from!r}, "
                    f"the base now hashes to {language_file.base_hash(text)!r} "
                    f"(base: {_shorten(text)!r})", file))
            if kind == "item":
                reasons = []
                if len(translated) > LENGTH_FACTOR * len(text):
                    reasons.append(f"over {LENGTH_FACTOR:g} times its base "
                                   f"text's {len(text)}")
                if len(translated) > base.longest:
                    reasons.append("longer than the game's longest base "
                                   f"text ({base.longest})")
                if reasons:
                    report.long += 1
                    long.append(WARNING_PREFIX + _line(
                        f"{loc}.text",
                        f"{len(translated)} characters, "
                        + " and ".join(reasons), file))
        report.warnings += _language_voice_warnings(content_dir, data, base,
                                                    file)
        report.warnings += _capped(missing, file,
                                   "strings without a translation")
        report.warnings += _capped(stale, file, "stale translations")
        report.warnings += _capped(long, file, "long translations")
        reports.append(report)
    return unlisted, reports


def language_warnings(manifest: Any, content_dir: Path) -> list[str]:
    """The warning lines for the folder's language files.

    Per listed language whose file loads: each base string it lacks
    (title, version, speaker, item text, prompt, route label); each
    translation whose `from` is not the hash of the base text now
    (stale); each item text longer than 1.5 times its base text or than
    the game's longest base text, in code points. Each kind lists at most
    LIST_MAX lines per language and then counts the rest. Before them,
    one line per lang/*.json the manifest does not list. A manifest
    without `languages` and without language files gets none."""
    return _language_lines(*language_reports(manifest, content_dir))


def _language_lines(unlisted: list[str], reports: list[LanguageReport]
                    ) -> list[str]:
    warnings = list(unlisted)
    for report in reports:
        warnings += report.warnings
    return warnings


def coverage_of(reports: list[LanguageReport]) -> dict[str, dict[str, Any]]:
    """Tag -> LanguageReport.counts(), in `languages` order."""
    return {report.tag: report.counts() for report in reports}


def language_coverage(manifest: Any, content_dir: Path
                      ) -> dict[str, dict[str, Any]]:
    """Each listed language's coverage (LanguageReport.counts()), for
    each whose file loads, other than the base language: what
    `validate --json` and `kinetic report` print. Empty for a folder
    without languages."""
    return coverage_of(language_reports(manifest, content_dir)[1])


# ---------------------------------------------------------------------------
# Folder validation
# ---------------------------------------------------------------------------

def _read_json(path: Path, label: str) -> tuple[Any, list[str]]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, [f"{label}: cannot read: {exc.strerror or exc}"]
    try:
        return json.loads(text), []
    except json.JSONDecodeError as exc:
        return None, [f"{label}: invalid JSON at line {exc.lineno} column "
                      f"{exc.colno}: {exc.msg}"]


def validate_folder(content_dir: Path, schema_path: Path = DEFAULT_SCHEMA,
                    lang_schema_path: Path = DEFAULT_LANG_SCHEMA) -> list[str]:
    """Return one problem line per violation; an empty list means valid."""
    return _validate(content_dir, schema_path, lang_schema_path)[1]


def _validate(content_dir: Path, schema_path: Path,
              lang_schema_path: Path = DEFAULT_LANG_SCHEMA
              ) -> tuple[Any, list[str]]:
    """(the parsed manifest or None, validate_folder's problem lines)."""
    content_dir = Path(content_dir)
    schema_path = Path(schema_path)

    manifest, problems = _read_json(content_dir / MANIFEST_NAME, MANIFEST_NAME)
    schema, schema_read_problems = _read_json(schema_path, str(schema_path))
    problems += schema_read_problems

    if manifest is not None and schema is not None:
        pairs = schema_problems(manifest, schema)
        pairs.sort(key=lambda pair: (_sort_key(pair[0]), pair[1]))
        schema_lines = [(_loc(parts), reason) for parts, reason in pairs]
        schema_locs = {loc for loc, _ in schema_lines}
        problems += [_line(loc, reason) for loc, reason in schema_lines]
    else:
        schema_locs = set()

    if manifest is not None:
        problems += id_problems(manifest)
        problems += media_problems(content_dir, manifest, schema_locs)
        problems += text_item_problems(manifest)
        problems += thought_problems(manifest)
        problems += move_on_problems(manifest)
        problems += over_layers_problems(manifest)
        problems += box_problems(manifest)
        problems += animation_timing_problems(manifest)
        problems += layer_problems(manifest)
        problems += video_hold_problems(manifest)
        problems += video_range_problems(manifest, schema_locs)
        problems += video_segment_problems(manifest, schema_locs)
        problems += transition_problems(manifest)
        problems += motion_problems(manifest)
        problems += shake_problems(manifest)
        problems += branches_problems(manifest)
        problems += following_problems(manifest)
        problems += shared_problems(manifest)
        problems += chapter_problems(manifest)
        problems += audio_problems(manifest)
        problems += audio_script_problems(content_dir, manifest, schema_locs)

    if (content_dir / SHIM_NAME).exists():
        problems += shim_problems(content_dir, manifest)

    if manifest is not None:
        problems += language_problems(content_dir, manifest, lang_schema_path)

    return manifest, list(dict.fromkeys(problems))


# ---------------------------------------------------------------------------
# Poster warnings (--ledger)
# ---------------------------------------------------------------------------

WARNING_PREFIX = "warning: "


def read_ledger_media(path: Path) -> tuple[dict[str, Any] | None, str]:
    """A ledger's `media` object, or None and one line saying why not.

    Any ledger with a `media` object will do: a build-ledger.json or a
    media-ledger.json (docs/extracting.md, "Build ledger")."""
    ledger, problems = _read_json(path, str(path))
    if problems:
        return None, problems[0]
    media = ledger.get("media") if isinstance(ledger, dict) else None
    if not isinstance(media, dict):
        return None, f'{path}: no "media" object (not a build or media ledger)'
    return media, ""


def _ledger_records(media: dict[str, Any], path: Any) -> list[dict[str, Any]]:
    """Every ledger record that made the media file at `path`: its entry,
    then its `alsoFrom` records. One dict lookup, whatever the ledger's
    size."""
    entry = media.get(path) if isinstance(path, str) else None
    if not isinstance(entry, dict):
        return []
    also = entry.get("alsoFrom")
    return [entry, *(record for record in (also if isinstance(also, list)
                                           else [])
                     if isinstance(record, dict))]


def _source_sha(record: dict[str, Any]) -> str | None:
    source = record.get("source")
    sha = source.get("sha256") if isinstance(source, dict) else None
    return sha if isinstance(sha, str) else None


def _poster_start(record: dict[str, Any]) -> tuple[bool, int | float | None]:
    """(the record has a `poster` step, that step's startSeconds or None)."""
    steps = record.get("steps")
    for step in steps if isinstance(steps, list) else []:
        if isinstance(step, dict) and step.get("step") == "poster":
            return True, _numeric_field(step, "startSeconds")
    return False, None


def _start_key(value: int | float) -> str:
    """A start as the poster recipe takes it, to six decimals (the rule
    `kinetic-media posters` applies)."""
    return f"{float(value):.6f}"


def poster_warnings(manifest: Any, media: dict[str, Any]) -> list[str]:
    """One warning line per video item whose poster the ledger does not
    show made at the item's start.

    `media` is a ledger's `media` object. Reads JSON only, decodes
    nothing. The item's start is its `startSeconds`, 0 when absent. The
    poster passes when one of its ledger records (the entry or an
    `alsoFrom`) has a `poster` step at that start, compared to six
    decimals, made from a source whose sha256 also made the item's video
    file: the ledger rule of `kinetic-media posters`
    (docs/extracting.md). Records naming only other starts, or the start
    from another source, warn whatever the start. When the ledger cannot
    say (no entry for the poster or the video, or no poster
    `startSeconds`), only an item starting after 0 warns: a start-0 item
    may carry a hand-made first-frame poster.
    """
    items = manifest.get("items") if isinstance(manifest, dict) else None
    if not isinstance(items, list):
        return []
    warnings: list[str] = []
    for i, item in enumerate(items):
        if not isinstance(item, dict) or item.get("type") != "video":
            continue
        poster = item.get("poster")
        if not isinstance(poster, str):
            continue  # the schema reports a missing or non-string poster
        start = _numeric_field(item, "startSeconds") or 0
        key = _start_key(start)
        sources = {sha for record in _ledger_records(media, item.get("file"))
                   if (sha := _source_sha(record))}
        poster_records = _ledger_records(media, poster)
        recorded: list[int | float] = []
        unknown = other_source = passed = False
        for record in poster_records:
            is_poster, made_at = _poster_start(record)
            if not is_poster:
                continue
            if made_at is None:
                unknown = True
                continue
            recorded.append(made_at)
            if _start_key(made_at) == key:
                if _source_sha(record) in sources:
                    passed = True
                    break
                other_source = True
        if passed:
            continue
        if not poster_records:
            why = "poster not in the ledger"
        elif not sources:
            why = "video not in the ledger"
        elif unknown or not recorded:
            why = "the ledger records no poster startSeconds"
        else:
            why = ("poster made from another source" if other_source
                   else "poster made at another start")
        cannot_say = not (poster_records and sources and recorded) or unknown
        if cannot_say and not start > 0:
            continue
        starts = ", ".join(dict.fromkeys(json.dumps(v) for v in recorded))
        warnings.append(WARNING_PREFIX + _line(
            f"items[{i}].poster",
            f"startSeconds {json.dumps(start)}, poster startSeconds "
            f"{starts or 'none'} ({why})"))
    return warnings


# Warning kinds, in the order the validator prints them, each with the
# words of its count line; `--json` groups its warnings under these names.
WARNING_KINDS = {
    "unreachable": "unreachable item warning",
    "backdrop": "backdrop warning",
    "filler": "filler warning",
    "continues": "continues warning",
    "audio": "audio warning",
    "voice": "voice warning",
    "character": "character warning",
    "textTag": "text tag warning",
    "translation": "translation warning",
    "poster": "poster warning",
}

EXIT_PROBLEMS = 1
EXIT_USAGE = 2
EXIT_WARNINGS = 3   # --strict: warnings and no problems


def warnings_by_kind(manifest: Any, content_dir: Path,
                     media: dict[str, Any] | None = None,
                     reports: list[LanguageReport] | None = None,
                     unlisted: list[str] | None = None
                     ) -> dict[str, list[str]]:
    """Every warning line, grouped under WARNING_KINDS in their order.
    `poster` is empty without a ledger's `media`; `reports` and
    `unlisted`, language_reports' result, spare reading the language
    files again."""
    if reports is None or unlisted is None:
        unlisted, reports = language_reports(manifest, content_dir)
    return {
        "unreachable": reach_warnings(manifest),
        "backdrop": backdrop_warnings(manifest),
        "filler": filler_warnings(manifest),
        "continues": continues_warnings(manifest),
        "audio": audio_warnings(manifest, content_dir),
        "voice": voice_warnings(manifest),
        "character": character_warnings(manifest),
        "textTag": text_tag_warnings(manifest, content_dir),
        "translation": _language_lines(unlisted, reports),
        "poster": (poster_warnings(manifest, media)
                   if media is not None else []),
    }


def main(argv: list[str] | None = None, prog: str | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog=prog,
        description="Validate a Kinetic content folder against the content "
                    "format. A clean folder prints nothing and exits 0.")
    parser.add_argument("content_dir", type=Path,
                        help="folder holding manifest.json and its media")
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA,
                        help=f"manifest JSON Schema (default: {DEFAULT_SCHEMA})")
    parser.add_argument("--ledger", type=Path, metavar="FILE",
                        help="also warn, on stderr, about video items whose "
                             "poster this build or media ledger does not "
                             "record as made at the item's startSeconds")
    parser.add_argument("--strict", action="store_true",
                        help="exit 3 when there are warnings but no problems "
                             "(0 clean, 1 problems)")
    parser.add_argument("--json", action="store_true",
                        help="print problems, warnings by kind, each "
                             "language's coverage and the exit status as "
                             "one JSON object on stdout")
    add_version_option(parser)
    args = parser.parse_args(argv)

    if not args.content_dir.is_dir():
        print(f"{args.content_dir}: not a directory", file=sys.stderr)
        return EXIT_USAGE
    if not args.schema.is_file():
        print(f"{args.schema}: no such schema file", file=sys.stderr)
        return EXIT_USAGE
    media = None
    if args.ledger is not None:
        media, why = read_ledger_media(args.ledger)
        if media is None:
            print(why, file=sys.stderr)
            return EXIT_USAGE

    manifest, problems = _validate(args.content_dir, args.schema)
    unlisted, reports = language_reports(manifest, args.content_dir)
    warnings = warnings_by_kind(manifest, args.content_dir, media,
                                reports, unlisted)
    if problems:
        status = EXIT_PROBLEMS
    elif args.strict and any(warnings.values()):
        status = EXIT_WARNINGS
    else:
        status = 0

    if args.json:
        sys.stdout.write(json.dumps({
            "problems": problems,
            "warnings": warnings,
            "coverage": coverage_of(reports),
            "exitStatus": status,
        }, indent=2, ensure_ascii=False) + "\n")
        return status

    for problem in problems:
        print(problem)
    if problems:
        print(f"{args.content_dir}: {len(problems)} problem"
              f"{'s' if len(problems) != 1 else ''}", file=sys.stderr)
    for kind, words in WARNING_KINDS.items():
        lines = warnings[kind]
        for warning in lines:
            print(warning, file=sys.stderr)
        if lines:
            print(f"{args.content_dir}: {len(lines)} {words}"
                  f"{'s' if len(lines) != 1 else ''}", file=sys.stderr)
    return status
