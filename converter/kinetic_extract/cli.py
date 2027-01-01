"""kinetic-extract CLI: Ren'Py project in, Kinetic content folder out.

Usage:

    kinetic-extract <renpy_project> [<renpy_project> ...] <out_dir>
                    [--width N] [--height N]
                    [--label NAME] [--max-items N] [--files GLOB]
                    [--also-label NAME ...] [--include-unreached]
                    [--title TEXT] [--game-version TEXT] [--story-id ID]
                    [--decoder MODULE:FUNC ...]
                    [--statement-hook MODULE:FUNC]
                    [--no-translations] [--language-map NAME=TAG ...]
                    [--base-language TAG] [--condition-names FILE]
                    [--values FILE] [--previous FOLDER]

<renpy_project> may be a directory containing ``game/``, a ``game/``
directory itself, or a macOS ``.app`` bundle (the ``game`` dir is resolved
under ``Contents/Resources/autorun``). Writes ``manifest.json``, the
``manifest.js`` shim, ``manifest.schema.json`` (a copy of
docs/content-schema.json the manifest's ``$schema`` names, for editors),
``build-ledger.json``, and every shipped media file (including posters)
into ``out_dir`` and prints the skipped/notes summary.
Every shipped media file is content-addressed (docs/plan.md Phase 25):
``media/<h[:2]>/<h>.<ext>``, ``h`` the sha256 of the bytes shipped, so the
same bytes get the same path on every run and identical outputs are one
file; the two-hex-digit bucket keeps any one directory small. The output
folder is playable as-is (copy the
player bundle in to open it offline).

Compiled-only projects (``*.rpyc`` with no ``*.rpy``) are supported: a
``.rpyc`` with no same-stem ``.rpy`` is decompiled in memory through the
vendored unrpyc (docs/stack.md, ``converter/vendor/SOURCES.md``) and its
text is cached under ``.tmp/kinetic-decompile/``; the corpus is never
written to, and a ``.rpy`` twin always wins over a stale ``.rpyc``.

Archive games (game E and the other archive releases surveyed) keep
their scripts and media inside ``game/*.rpa``: script members feed the
parse stream (ledger source ``game/<archive>!<key>``) and asset
references that are not on disk fall back to the archives, extracting
single members into ``.tmp/kinetic-extract-cache/`` (the item's ledger
asset reads ``game/<archive>!<key>`` and its ``media`` source names the
archive and member; see kinetic_extract.rpa).

``--decoder MODULE:FUNC`` (repeatable; docs/extracting.md, "Decoder
hooks") runs a game's own unwrapping hook over the complete bytes of every
media source, loose file or archive member, before format detection;
hooks chain in the order given. A hook that raises stops the run with a
non-zero exit naming the hook, the source and the error.

``--statement-hook MODULE:FUNC`` (docs/extracting.md, "Creator-defined
statements: the statement hook"; kinetic_extract.statement_hooks) asks a
game's own function what each of its creator-defined statements shows:
lines (in the text boxes its module's ``BOXES`` describes, their bubble
pictures shipped as media), pictures shown or hidden, sounds and box
clears, or nothing to leave the statement reported; a hook that raises
or returns another shape is reported with the statement. The ledger's
``statementHook`` records the hook, its file's sha256 and what it did.
Its module's ``TEXT_TAGS`` rewrites or leaves out the game's custom text
tags in every text written (kinetic_extract.custom_text_tags); the tags
no entry names are kept and counted, the ledger's ``customTextTags``.

The story is read as Ren'Py runs it (docs/plan.md Phase 57 item 4e,
kinetic_extract.flow): from ``label start`` through ``jump``, ``call``
and ``return`` and the fall-through into the next statement; labels and
scripts it never reaches are listed in the ledger's ``walk`` and the
summary, not emitted. ``--also-label NAME`` (repeatable) walks the story
from more labels after it, and ``--include-unreached`` appends every
label still unreached that holds dialogue.

Slice options (docs/plan.md Phase 11) extract part of a big game:
``--label NAME`` starts the walk at that label, ``--max-items N`` stops
after N manifest items, and ``--files GLOB`` restricts which ``.rpy``
files feed the walk (matched in ``game/``, parsed in filename order;
by default every script under ``game/`` but ``tl/``, as Ren'Py loads
them).
With none of them the whole project is extracted, as before.

Several projects (episodes, docs/plan.md Phase 25) become one game: each
is parsed and walked on its own, in the order given, and episode N's
items follow episode N-1's in one manifest. Every item, decision and
route reference from project N gets the id prefix ``epN-`` (stable across
re-runs, unique by construction); ledger sources say which project they
came from (``project``: N, 1-based) and one ``media/`` holds identical
media once. The story id, title and game version come from the first
project unless given; the display size is the most common across all.
The slice options work only with one project. A single project's output
is unchanged.

Ren'Py translations under ``game/tl/<language>/`` (docs/plan.md Phase 56
item 9; docs/extracting.md, "Translations") become language files,
``lang/<tag>.json`` and ``lang/<tag>.js``, listed in the manifest's
``languages``: dialogue blocks matched to items by Ren'Py's own
translation identifier, ``strings`` blocks for route labels, prompts,
speakers, title and version (kinetic_extract.translations).
``--no-translations`` leaves them out; ``--language-map NAME=TAG``
(repeatable) names the tag of a language the built-in table does not
know, or overrides it. ``--base-language TAG`` names the language the
game's own script is written in (the manifest's ``language``; default
English, left unwritten): a ``tl/`` language with that tag is skipped,
and ``tl/english`` becomes an ``en`` language file like any other.

An ``if``/``elif``/``else`` chain on one variable the script sets becomes
a decision (docs/plan.md Phase 60 item 6; docs/extracting.md,
"Conditions"; kinetic_extract.conditions): one that ``follows`` the menu
whose choices alone set it, else an ordinary one labelled by ranges
("love 3 or more") or in words ("If you chose: A", "met is set"), in the
base language and each language file's words. ``--condition-names FILE``
(a JSON object of variable to reader words, one string or an object of
language tag to string) names the variables in those labels; a key no
chain reads is a warning. The ledger's ``conditions`` lists each such
decision, and the languages whose words fell back to English.

``--previous FOLDER`` (docs/plan.md Phase 61 item 15; docs/extracting.md,
"Re-converting: stable ids") names the folder shipped from an earlier
conversion of the game: the new items, decisions, routes, spans and
chapters that match its own (kinetic_extract.previous_ids) take its ids,
hand-renamed ones included, so readers' places, seen lines, bookmarks
and translations keyed by id carry over; only new ones get new ids,
never one that folder or an earlier conversion used (its ledger's
`previousIds.retired`, item 15b). Chapters added there by hand carry
over when their first item does. Its `storyId` is kept unless
`--story-id` is given. The summary counts matched, new and dropped,
lists the dropped ids, and the ledger's `previousIds` records the same
with the retired ids carried forward. The folder is only read.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from . import __version__, adapters, assets, called_again, chance
from . import conditions
from . import hook_engine, statement_reading, text_dictionary
from .interpolation import percent_join
from . import hints as hints_mod
from . import previous_ids
from . import screen_choices
from . import custom_text_tags, motion, sprites, statement_hooks, text_boxes
from . import auto_voice as auto_voice_mod
from . import coverage as coverage_mod
from . import follow_first as follow_first_mod
from . import hubs as hubs_mod
from . import settings as settings_mod
from . import scenes as scenes_mod
from .assets import run_asset_pass, ship_generated
from .language_pictures import (Lookups, mark_layer_copies,
                                search_prefixes, ship_language_pictures,
                                with_files)
from .audio_cues import (AudioFiles, carry_dropped_audio, collapse_copies,
                         rename_tracks)
from .audio_ship import SoundShipment, ship_sound
from .decoders import Decoder, DecoderError, load_decoder
from .statement_hooks import (StatementHook, StatementHookError,
                              load_statement_hook)
from .fill import fill_story
from .flow import ELSEWHERE, IN_FILE_ORDER, add_timeouts
from .images import ImplicitImages
from .language_file import (DEFAULT_LANGUAGE, canonical_tag,
                            write_language_file)
from .media import (DEFAULT_SIZE, ExistingFileError,
                    most_common_image_size)
from .media_cache import open_cache
from .media_tools import MediaToolsError, run_tools
from .parser import (CREATOR_STATEMENT, ID_MAX, FileParse, HintFolds,
                     Report, end_state, nvl_list_length, parse_project,
                     slug)
from .presentation import (characters_table, place_presentation,
                           speaker_name_tags, translated_name_tags,
                           transition_summary)
from .rpa import AssetArchives
from .schema_copy import LANG_SCHEMA_REF, SCHEMA_REF, write_schema_copy
from .selftest import ensure_ready
from .timeline import (ItemRecord, TimelineResult, build_timeline,
                       solid_key, sounding_records)
from .translations import (EXAMPLES_MAX, LanguageStats, ProjectTranslations,
                           language_files, language_map_option,
                           language_tag, norm_key, read_project,
                           summary_lines)
from .version import add_version_option

SIMPLIFICATIONS = [
    "the story is read from label start (or --label) through jump, call "
    "and return, fall-through and the jumps and calls inside if/while "
    "blocks, unconverted menus and shown screens, each statement once; a "
    "computed jump/call expression walks the labels string literals in "
    "the game's code name (ledger walk); with no label start the scripts "
    "are read in filename order",
    "menus of two or more choices become branch decisions: "
    "each choice block is read as label flow, its path walked up to where "
    "the choices meet (the walk's join), and each route's result is how "
    "its path ended: at the join \"continue\" (the last such route the "
    "continuingRoute, the join's first item continueAt), back at the menu "
    "\"return\", at the story's end \"ending\"; a choice with nothing of "
    "its own is its choice text; a conditional choice is a route "
    "labelled with its condition in words; a menu every choice of which "
    "is empty (a stat choice) is a decision of its choice lines; a menu "
    "straight after a decision's join gets a line before it (its "
    "caption, else the converter's words); a path rejoining content read "
    "elsewhere is reported and its choices' lines kept in a row (ledger "
    "branchDetection)",
    "first dialogue line under a visual attaches to the media item; later "
    "lines become text items over the same visual; a route's first line "
    "said over the menu's visual repeats that visual when an earlier "
    "route showed another (routes hold any item type)",
    "assets ship at their sniffed true format (preserve or lossless-JXL "
    "for images; copy, mp4 remux or h264 transcode for video); unsupported "
    "wrapped images drop their item, recorded in the ledger",
    "compiled-only .rpyc sources (no .rpy twin) are decompiled in memory "
    "via the vendored unrpyc; a .rpy twin always wins over a stale .rpyc",
    "image names resolve like Ren'Py's: explicit `image` defs first (a "
    "string an image name, a file or a colour; another displayable its "
    "first picture that resolves, noted), then loose files under game/ "
    "and .rpa members by path or basename (implicit registration; "
    "ambiguous basenames take the first match in sorted order and are "
    "noted), file names in any case; a visual that resolves nowhere "
    "leaves the picture on screen, its lines kept over it (ledger "
    "unresolvedVisual), never shipped as a missing-file placeholder; a "
    "line before any picture, or a menu, shows over one black still at "
    "the game's size, and a shown solid colour is one still of that "
    "colour (ledger media source {\"generated\": \"black\"} or "
    "{\"generated\": \"#rrggbb\"}), an ATL frame list's colour frames "
    "too; a translucent one (its ATL `alpha` included) shown over a "
    "picture keeps its lines over that picture; a bare `scene` is black "
    "whatever the game's own `image black` is",
    "audio statements attach to the next item emitted (a dropped item's "
    "pass to the next item kept); every file a kept item's cue names "
    "ships by the audio policy, and a track that ships nothing or starts "
    "past its end drops its cues (ledger `audioTracks`); a video item "
    "gets its own sound as `videoSound` only when that is audible and "
    "lasts to the item's range end (ledger item `sound`)",
    "a `with` gives the visual item it lands on a transition only for "
    "Ren'Py's built-in transitions with literal times (docs/content-"
    "format.md's table), a punch or Move/Shake shake as `shake`, a move "
    "transition as sprites' layer motion; a game's own transition, and "
    "`with None`, is a cut (ledger `transitions`); speaker colours come "
    "only from literal Character colours and a `{color}` tag over a "
    "whole name, a name's other text tags being stripped (ledger "
    "`speakerNameTags`)",
    "an ATL frame list's frame `with` becomes its `frameDissolveSeconds` "
    "only for a dissolve (as above), any other is a cut; a frame's "
    "`function` (a store function, or one given constant arguments by "
    "renpy.partial or renpy.curry) becomes its `frameSounds`, on an "
    "animation or an animated layer, only when the function plays one "
    "renpy.sound.play, renpy.play or renpy.music.play of a literal file "
    "on the sound or audio channel and returns None",
    "a renpy.movie_cutscene call of a literal file in a `$` line or at "
    "the top of a `python:` block is a video item that does not carry "
    "on (`carries: false`), the picture before it repeated for the next "
    "line; `loops` becomes `loopCount`, `delay` `holdSeconds` and "
    "`stop_music` a `duck` of 0 on its own sound; it moves on when the "
    "movie ends (`moveOn: \"media\"`), as Ren'Py returns, unless the "
    "movie loops until a click; a file named by an expression, or a call "
    "elsewhere in Python, is reported",
]


def same_folder(a: Path, b: Path) -> bool:
    """Whether two paths name one folder (the second need not exist)."""
    try:
        return a.expanduser().resolve() == b.expanduser().resolve()
    except OSError:
        return False


def resolve_game_dir(project: Path) -> Path:
    """Find the Ren'Py ``game`` directory inside the given input."""
    project = project.expanduser()
    if not project.is_dir():
        raise SystemExit(f"kinetic-extract: {project}: not a directory")
    if project.name == "game":
        return project
    candidate = project / "game"
    if candidate.is_dir():
        return candidate
    for bundle in (project / "Contents" / "Resources" / "autorun" / "game",
                   project / "Contents" / "Resources" / "game"):
        if bundle.is_dir():
            return bundle
    raise SystemExit(
        f"kinetic-extract: {project}: no game/ directory found (checked "
        "game/, Contents/Resources/autorun/game, Contents/Resources/game)")


STORY_ID_MAX = 64      # docs/content-schema.json storyId pattern
_STORY_BAD_RE = re.compile(r"[^a-z0-9_]+")


def story_slug(text: str) -> str:
    """The manifest `storyId` form of a name (docs/content-format.md):
    accents folded to ASCII, lowercased, every run of other characters
    one `-`, no leading/trailing `-`/`_`, at most 64 characters. A name
    with no ASCII letter or digit at all (a Japanese title) becomes
    `story-` plus 12 hex digits of its sha1, still stable and distinct;
    empty text gives "" (the caller falls back to the next source)."""
    folded = unicodedata.normalize("NFKD", text).encode(
        "ascii", "ignore").decode("ascii").lower()
    slugged = _STORY_BAD_RE.sub("-", folded).strip("-_")
    slugged = slugged[:STORY_ID_MAX].rstrip("-_")
    if slugged or not text.strip():
        return slugged
    return "story-" + hashlib.sha1(text.strip().encode("utf-8")).hexdigest()[:12]


def project_folder_name(project: Path) -> str:
    """The game's own folder name: the parent of a `game/` input, a
    macOS bundle without its `.app` suffix."""
    project = project.expanduser().resolve()
    if project.name == "game":
        project = project.parent
    name = project.name
    return name[:-len(".app")] if name.endswith(".app") else name


def derive_story_id(configs: list[dict[str, str]],
                    project: Path) -> tuple[str, str]:
    """(storyId, where it came from), docs/plan.md Phase 21. Ren'Py's
    own per-game save id `config.save_directory` first (it is what the
    game's saves are keyed by), then `config.name`, then the project
    folder name; the first that slugs to something non-empty wins.
    `configs` are the per-file settings in filename order."""
    for setting in ("save_directory", "name"):
        for config in configs:
            if setting in config:
                story = story_slug(config[setting])
                if story:
                    return story, f"config.{setting}"
    return story_slug(project_folder_name(project)) or "story", "folder name"


TITLE_MAX = 200        # docs/content-schema.json title maxLength
VERSION_MAX = 40       # docs/content-schema.json version maxLength
STORY_ID_RE = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
_ESCAPED_QUOTE_RE = re.compile(r"""\\(["'\\])""")


def folder_title(name: str) -> str:
    """A folder name as a readable title: every run of `_`, `-` and
    whitespace one space, trimmed (`My_Game-1.0-pc` -> `My Game 1.0 pc`)."""
    return re.sub(r"[\s_-]+", " ", name).strip()


def derive_title(configs: list[dict[str, str]],
                 project: Path) -> tuple[str, str]:
    """(title, where it came from), docs/plan.md Phase 21: the first
    non-blank `config.name` string literal as written (its escaped quotes
    undone), else the project folder name made readable."""
    for config in configs:
        name = _ESCAPED_QUOTE_RE.sub(r"\1", config.get("name", "")).strip()
        if name:
            return name[:TITLE_MAX].rstrip(), "config.name"
    # A folder name of only `_`/`-` gives "": no title, no heading.
    return folder_title(project_folder_name(project)), "folder name"


def derive_game_version(configs: list[dict[str, str]]
                        ) -> tuple[str | None, str]:
    """(version, where it came from), docs/plan.md Phase 51: the first
    non-blank `config.version` string literal as written (its escaped
    quotes undone), trimmed and cut to 40 characters, as `derive_title`
    reads `config.name`; None when there is none (no fallback)."""
    for config in configs:
        version = _ESCAPED_QUOTE_RE.sub(r"\1",
                                        config.get("version", "")).strip()
        if version:
            return version[:VERSION_MAX].rstrip(), "config.version"
    return None, "no config.version string"


def title_option(text: str) -> str:
    """argparse type for `--title`: trimmed, non-empty, at most 200."""
    title = text.strip()
    if not title or len(title) > TITLE_MAX:
        raise argparse.ArgumentTypeError(
            f"must be 1-{TITLE_MAX} characters after trimming spaces")
    return title


def game_version_option(text: str) -> str:
    """argparse type for `--game-version`: trimmed, non-empty, at most
    40."""
    version = text.strip()
    if not version or len(version) > VERSION_MAX:
        raise argparse.ArgumentTypeError(
            f"must be 1-{VERSION_MAX} characters after trimming spaces")
    return version


def story_id_option(text: str) -> str:
    """argparse type for `--story-id`: already a manifest storyId slug."""
    if not STORY_ID_RE.fullmatch(text):
        raise argparse.ArgumentTypeError(
            f"{text!r} must match [a-z0-9][a-z0-9_-]{{0,63}} (lowercase "
            "letters, digits, '-' and '_', starting with a letter or digit, "
            "at most 64 characters)")
    return text


def _language_map_arg(text: str) -> tuple[str, str]:
    """argparse type for `--language-map`: (Ren'Py name, canonical tag)."""
    try:
        return language_map_option(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def _base_language_arg(text: str) -> str:
    """argparse type for `--base-language`: the canonical tag."""
    tag = canonical_tag(text.strip())
    if tag is None:
        raise argparse.ArgumentTypeError(
            f"{text!r} must be a BCP 47 language tag such as en, ja, pt-BR "
            "or zh-Hans")
    return tag


def _condition_names_arg(text: str) -> dict[str, Any]:
    """argparse type for `--condition-names`: the names file's table."""
    try:
        return conditions.names_option(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from None


def values_option(text: str) -> dict[str, Any]:
    """argparse type for `--values`: a JSON object of names (a variable,
    or a dotted name such as `persistent.name`) to the text or number
    each shows where the converter does not know its value (docs/plan.md
    Phase 60 item 9q)."""
    try:
        data = json.loads(Path(text).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise argparse.ArgumentTypeError(
            f"--values {text}: cannot read it as JSON ({exc})") from None
    if not isinstance(data, dict):
        raise argparse.ArgumentTypeError(
            f"--values {text}: not a JSON object of names to values")
    for name, value in data.items():
        if not re.fullmatch(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*", name):
            raise argparse.ArgumentTypeError(
                f"--values {text}: {name!r} is not a variable's name")
        if isinstance(value, bool) or not isinstance(value,
                                                     (str, int, float)):
            raise argparse.ArgumentTypeError(
                f"--values {text}: the value of {name!r} is not a text or "
                "a number")
    return data


def hints_option(text: str) -> hints_mod.Hints:
    """argparse type for `--hints`: the hints file (kinetic_extract.
    hints), or a usage error naming what is wrong (exit 2)."""
    try:
        return hints_mod.load(Path(text).expanduser())
    except hints_mod.HintsError as exc:
        raise argparse.ArgumentTypeError(f"--hints {text}: {exc}") \
            from None


def link_questions(result: TimelineResult, hints: hints_mod.Hints,
                   reports: list[Report]) -> None:
    """A later build's question about an earlier build's choice follows
    that decision where the hints file maps it (`entry.follows`;
    docs/plan.md Phase 68 item 12): the question's candidate gets
    ``question_of``, the earlier menu's candidate and, by question choice
    index, the earlier choice indices it stands for. A question the file
    does not map stays the decision it is; a mapping that names no menu
    or choice is reported."""
    # A menu, or an `if` chain the walk made a decision of (by its `if`
    # line; docs/plan.md Phase 68 item 13).
    by_source = {cand["record"].source: cand
                 for cand in reversed(result.branch_candidates)
                 if cand.get("record") is not None
                 and (cand["record"].condition is None
                      or cand.get("arms") is not None)}
    for follow in hints.follows:
        question = by_source.get(follow.question)
        decision = by_source.get(follow.decision)
        if question is None or decision is None:
            missing = follow.question if question is None \
                else follow.decision
            reports.append(Report(
                missing, "", "hints: entry.follows names no menu the walk "
                "laid out here; the question stays a decision"))
            continue
        q_choices = _chosen(question)
        d_choices = _chosen(decision)
        # An `if` chain's choices are its routes' (_chosen), so its
        # indices are its routes'.
        mapping: dict[int, list[int]] = {}
        if follow.choices is None:
            if len(q_choices) == len(d_choices):
                mapping = {k: [k] for k in range(len(q_choices))}
        else:
            for text, names in follow.choices.items():
                if text not in q_choices or any(n not in d_choices
                                                for n in names):
                    mapping = {}
                    break
                mapping[q_choices.index(text)] = [d_choices.index(n)
                                                  for n in names]
        if not mapping:
            reports.append(Report(
                follow.question, "", "hints: entry.follows does not map "
                "the question's choices to the decision's; the question "
                "stays a decision"))
            continue
        question["question_of"] = (decision, mapping)


def rename_decisions(result: TimelineResult, hints: hints_mod.Hints
                     ) -> list[str]:
    """The hints file's prompts and labels for the decisions the
    converter makes itself (`decisions`; docs/plan.md Phase 68 item 13),
    by decision id or by the source the decision is made at: a prompt
    the converter worded (a menu with no caption, a hub's pick, a
    decision worded by its condition) and the labels it chose (a hub's
    buttons, a condition's words, a time-out); the game's own words stay.
    Each change noted; the warnings for a key that names no decision."""
    warnings: list[str] = []
    made = [cand for cand in result.branch_candidates if "branch" in cand]
    for key, rename in hints.decisions.items():
        hits = [cand for cand in made if cand["branch"]["id"] == key
                or cand["record"].source == key]
        if not hits:
            warnings.append(f"--hints: decisions: no decision {key!r}")
            continue
        for cand in hits:
            rec, branch = cand["record"], cand["branch"]
            ours = rec.condition is not None or rec.hub is not None
            record: dict[str, Any] = {"decision": branch["id"]}
            if rename.prompt is not None:
                if ours or rec.prompt_defaulted:
                    branch["prompt"] = rename.prompt
                    cand["hinted_prompt"] = True
                    record["prompt"] = rename.prompt
                else:
                    record["prompt"] = "not renamed: the game's own words"
            kept = cand.get("kept") or cand.get("arms") \
                or list(range(len(branch["routes"])))
            for old, new in rename.labels.items():
                k = next((n for n, route in enumerate(branch["routes"])
                          if route["label"] == old), None)
                if k is None:
                    if branch["id"] == key:
                        record.setdefault("labels", {})[old] = \
                            "not renamed: no route so labelled"
                    continue
                c = kept[k] if k < len(kept) else k
                if ours or rec.is_timeout(c) or (
                        c < len(rec.choice_phrases)
                        and rec.choice_phrases[c] is not None):
                    branch["routes"][k]["label"] = new
                    cand.setdefault("hinted_labels", set()).add(
                        branch["routes"][k]["id"])
                    record.setdefault("labels", {})[old] = new
                else:
                    record.setdefault("labels", {})[old] = \
                        "not renamed: the game's own words"
            hints.note("decisions", record)
    return warnings


def _chosen(cand: dict[str, Any]) -> list[str]:
    """A decision candidate's choices as the reader sees them: a menu's
    choices, an `if` chain's arms the walk made routes of (their labels,
    by the chain's arms)."""
    rec = cand["record"]
    if cand.get("arms") is None:
        return list(rec.choices)
    return [rec.choices[a] if a < len(rec.choices) else "" for a in
            cand["arms"]]


def question_whens(cand: dict[str, Any], routes: list[dict[str, Any]]
                   ) -> tuple[dict[str, Any], list[list[Any]]] | None:
    """The decision a question follows and each route's `when` (link_
    questions), when every route names choices of the followed decision
    that became its routes, no outcome twice and every outcome named;
    else None (the question stays an ordinary decision)."""
    question = cand.get("question_of")
    if question is None or "branch" not in question[0]:
        return None
    followed, mapping = question
    kept = list(range(len(routes))) if cand.get("arms") is not None \
        else cand.get("kept") or list(range(len(routes)))
    whens: list[list[Any]] = []
    for k in range(len(routes)):
        picks = mapping.get(kept[k]) if k < len(kept) else None
        when = when_entries([(j,) for j in picks], followed, {}) \
            if picks else None
        if not when:
            return None
        whens.append(when)
    named = [r for when in whens for r in when]
    if len(named) != len(set(named)) or set(named) != {
            r["id"] for r in followed["branch"]["routes"]}:
        return None
    return followed, whens


def previous_option(text: str) -> previous_ids.Previous:
    """argparse type for `--previous`: the shipped folder's manifest, or
    a usage error saying why it cannot be read."""
    try:
        return previous_ids.read_previous(Path(text).expanduser())
    except previous_ids.PreviousError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from None


def decoder_option(text: str) -> Decoder:
    """argparse type for `--decoder`: the loaded hook, or a usage error."""
    try:
        return load_decoder(text)
    except DecoderError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def statement_hook_option(text: str) -> StatementHook:
    """argparse type for `--statement-hook`: the loaded hook with its
    checked BOXES, or a usage error."""
    try:
        return load_statement_hook(text)
    except StatementHookError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def bubble_pictures(hook: StatementHook, game_dirs: list[Path]
                    ) -> list[tuple[str, str, ItemRecord]] | str:
    """An image record for each bubble picture of the statement hook's
    BOXES (docs/plan.md Phase 64 item 12), ``(box, side, record)``,
    found under the first project's game/ folder that has it, loose or
    in its archives; or what is missing. With several projects, the
    record's source names its project."""
    out = []
    archives = [AssetArchives(game_dir) for game_dir in game_dirs]
    for box, side, rel in statement_hooks.bubble_files(hook.boxes):
        found = None
        for n, game_dir in enumerate(game_dirs, start=1):
            path = game_dir / rel
            if path.is_file():
                found = (f"game/{rel}", path, {"path": f"game/{rel}"})
            else:
                found = archives[n - 1].lookup(rel, "image")
            if found is not None:
                if len(game_dirs) > 1:
                    found = (found[0], found[1], {**found[2], "project": n})
                break
        if found is None:
            return (f"statement hook {hook.spec}: BOXES[{box!r}] bubble "
                    f"{side!r} file {rel!r} is not under the game's game/ "
                    "folder")
        ledger_rel, abs_path, src_ref = found
        out.append((box, side, ItemRecord(
            item={"id": f"box-{box}-{side}", "type": "image"},
            source=f"{hook.spec} BOXES[{box!r}].bubbles.{side}",
            asset=ledger_rel, asset_abs=abs_path, source_ref=src_ref)))
    return out


def ship_bubble_pictures(bubbles: list[tuple[str, str, ItemRecord]],
                         result: TimelineResult, out_dir: Path,
                         tools: dict[str, Any], decoders: list[Decoder],
                         media: dict[str, dict[str, Any]], cache: Any,
                         reports: list[Report]
                         ) -> tuple[dict[tuple[str, str], str],
                                    dict[str, dict[str, Any]]]:
    """Ship the bubble pictures of the statement hook's boxes that a kept
    line names, as any picture but untrimmed (their nine-slice border
    counts the picture's own pixels), on top of ``media``: ``(box,
    side) -> shipped path`` and the media section. A bubble that does
    not ship is reported, its side then drawn bare."""
    used = {record.item.get("box") for record in result.items
            if not record.skipped}
    wanted = [(box, side, record) for box, side, record in bubbles
              if box in used]
    if not wanted:
        return {}, media
    _skipped, media = run_asset_pass([r for _b, _s, r in wanted], out_dir,
                                     tools, decoders, [], media=media,
                                     cache=cache)
    shipped: dict[tuple[str, str], str] = {}
    for box, side, record in wanted:
        if record.skipped or not record.item.get("file"):
            reports.append(Report(
                record.source, str(record.asset),
                "statement hook bubble picture not shipped ("
                + "; ".join(record.notes or ["no file"])
                + "): its side is drawn bare"))
        else:
            shipped[(box, side)] = record.item["file"]
    return shipped, media


def _dictionary_translations(project: ProjectTranslations,
                             sources: dict[str, Any], records: list[Any],
                             overrides: dict[str, str] | None,
                             base: str) -> None:
    """A text dictionary's other columns (docs/plan.md Phase 68 item 15d)
    as the project's translations, added to ``project`` for the
    languages its tl/ folder does not have, and for one whose tl/ folder
    has no dialogue (only the interface's strings): there the
    dictionary gives the lines and its strings fill those tl/ lacks."""
    for entry in sources.get("textDictionary") or []:
        found = entry.get("_found")
        if found is None:
            continue
        others, skipped = text_dictionary.other_languages(
            found, overrides, base, language_tag)
        others = {name: tag for name, tag in others.items()
                  if tag not in project.stats
                  or project.stats[tag].blocks == 0}
        read = text_dictionary.project_translations(
            found, records, others, skipped, LanguageStats,
            ProjectTranslations, percent_join, norm_key)
        for tag, stats in read.stats.items():
            had = project.stats.get(tag)
            if had is not None:
                # The dictionary's lines are all the dialogue the
                # language has; tl/'s own strings win over its.
                for name in ("blocks", "matched", "unmatched", "incomplete",
                             "same_as_base"):
                    setattr(had, name, getattr(stats, name))
                had.folders = had.folders + stats.folders
                read.strings[tag] = {**read.strings.get(tag, {}),
                                     **project.strings.get(tag, {})}
                had.string_pairs = len(read.strings[tag])
                stats = had
            project.stats[tag] = stats
        project.strings.update(read.strings)
        project.skipped += read.skipped


def text_dictionary_record(sources: dict[str, Any]
                           ) -> dict[str, Any] | list[dict[str, Any]] | None:
    """The ledger's ``textDictionary`` (docs/extracting.md, "A say
    statement that looks lines up in a dictionary"): one object, or one
    per project with its number; None without a dictionary."""
    records = []
    for entry in sources.get("textDictionary") or []:
        found = entry.get("_found")
        record = (text_dictionary.ledger(found) if found is not None
                  else {"notRead": entry.get("notRead")})
        if "project" in entry:
            record = {"project": entry["project"], **record}
        records.append(record)
    if not records:
        return None
    return records[0] if len(records) == 1 and "project" not in records[0] \
        else records


def text_dictionary_summary(record: Any) -> list[str]:
    """The summary's lines on a text dictionary."""
    lines = []
    for r in record if isinstance(record, list) else [record]:
        at = f"ep{r['project']}: " if "project" in r else ""
        if "notRead" in r:
            lines.append(f"{at}text dictionary: not read: {r['notRead']}")
            continue
        language = r["language"]
        lines.append(
            f"{at}text dictionary {r['file']}: {r['linesRead']} of "
            f"{r['sayLines']} say lines read in {language} "
            f"({r['linesNotInDictionaryWithWords']} with words not in it, "
            f"{r['linesUnreadable']} unreadable), {r['choicesRead']} of "
            f"{r['choices']} choices, {r['namesRead']} of {r['names']} "
            f"names, {r['valuesRead']} of {r['values']} values"
            + (f"; translations: "
               + ", ".join(f"{k} as {v}"
                           for k, v in r["translations"].items())
               if r.get("translations") else ""))
    return lines


def statement_readings_record(sources: dict[str, Any],
                              parses: list[tuple[str, FileParse]],
                              reports: list[Report]) -> dict[str, Any] | None:
    """The ledger's ``statementReadings`` (docs/extracting.md,
    "Creator-defined statements read from their definitions"): per
    statement name what its definition reads as, the statements the
    walk reaches converted, with their pictures, sounds, waits and
    videos, and those reported by why. None when the project registers
    no statement read so."""
    readings = [entry["_readings"] for entry in
                sources.get("statementReadings") or []
                if entry.get("_readings") is not None]
    if not readings:
        return None
    kinds: dict[str, str] = {}
    names: set[str] = set()
    for r in readings:
        names |= set(r.regs)
        for name in r.regs:
            if r.kind(name).kind != "absent":
                kinds.setdefault(name, r.kind(name).kind)
    out: dict[str, dict[str, Any]] = {}

    def entry(name: str) -> dict[str, Any]:
        return out.setdefault(name, {
            "kind": kinds.get(name, "unread"), "converted": 0,
            "pictures": 0, "sounds": 0, "waits": 0, "videos": 0,
            "reported": {}})

    for _rel, parsed in parses:
        for _source, name, counts in parsed.read_converted:
            e = entry(name)
            e["converted"] += 1
            for key in ("pictures", "sounds", "waits", "videos"):
                e[key] += counts[key]
    for rep in reports:
        why = statement_reading.reason_why(rep.reason)
        if why is None:
            continue
        name, _rest = statement_hooks.split_statement(rep.statement, names)
        if name not in kinds:
            continue
        reported = entry(name)["reported"]
        reported[why] = reported.get(why, 0) + 1
    return {name: out[name] for name in sorted(out)}


def statement_readings_summary(record: dict[str, Any]) -> list[str]:
    """The summary's line on the statements read from their
    definitions."""
    converted = sum(e["converted"] for e in record.values())
    reported = sum(sum(e["reported"].values()) for e in record.values())
    counts = {k: sum(e[k] for e in record.values())
              for k in ("pictures", "sounds", "waits", "videos")}
    return [f"creator-defined statements read from their definitions: "
            f"{converted} converted ({counts['pictures']} pictures, "
            f"{counts['sounds']} sounds, {counts['waits']} waits, "
            f"{counts['videos']} videos), {reported} left reported"]


def statement_hook_record(hook: StatementHook,
                          parses: list[tuple[str, FileParse]],
                          reports: list[Report],
                          translations: list[ProjectTranslations],
                          boxes: list[str]) -> dict[str, Any]:
    """The ledger's ``statementHook`` (docs/extracting.md, "Creator-defined
    statements: the statement hook"): the hook as given and the sha256
    of its file; the statements it turned into items, where the walk
    reaches them, with their lines, pictures and sounds; those left
    reported, declined or failed; the boxes of its BOXES in the
    manifest; and per language what it made of the statements in the
    dialogue blocks."""
    record: dict[str, Any] = dict(hook.record())
    converted = [counts for _rel, parsed in parses
                 for _source, counts in parsed.hook_converted]
    record["converted"] = len(converted)
    for key in ("lines", "pictures", "sounds"):
        record[key] = sum(c[key] for c in converted)
    # Declined and not read from its definition either (reported plain,
    # or with why reading it failed).
    declined = sum(r.reason == CREATOR_STATEMENT
                   or statement_reading.reason_why(r.reason) is not None
                   for r in reports)
    failed = sum(r.reason.startswith(statement_hooks.HOOK_FAILED.split(
        "{spec}")[0]) for r in reports)
    record |= {"reported": declined + failed, "declined": declined,
               "failed": failed, "boxes": sorted(boxes)}
    languages: dict[str, dict[str, Any]] = {}
    for project in translations:
        for tag, counts in project.statement_hook.items():
            into = languages.setdefault(tag, {
                "statements": 0, "lines": 0, "declined": 0, "failed": 0,
                "mismatched": 0, "failures": []})
            for key, value in counts.items():
                if key == "failures":
                    into[key] = (into[key] + value)[:EXAMPLES_MAX]
                else:
                    into[key] += value
    if languages:
        record["translations"] = {tag: languages[tag]
                                  for tag in sorted(languages)}
    return record


def statement_hook_summary(record: dict[str, Any]) -> list[str]:
    """The summary's lines on the statement hook."""
    def n(count: int, word: str) -> str:
        return f"{count} {word}{'' if count == 1 else 's'}"

    lines = [f"statement hook: {n(record['converted'], 'statement')} "
             f"converted ({n(record['lines'], 'line')}, "
             f"{n(record['pictures'], 'picture')}, "
             f"{n(record['sounds'], 'sound')}); {record['reported']} left "
             f"reported ({record['declined']} declined, {record['failed']} "
             "failed)"]
    for tag, counts in record.get("translations", {}).items():
        lines.append(
            f"statement hook {tag}: {n(counts['statements'], 'statement')} "
            f"translated ({n(counts['lines'], 'line')}), "
            f"{counts['declined']} declined, {counts['failed']} failed, "
            f"{counts['mismatched']} not matching their base")
    return lines


# Why a decision has a line before it (MenuRecord.lead_kind; Phase 60
# items 9o, 9o2 and 9o2b), in its `branchDetection` note.
LEAD_REASONS = {
    "join": "follows another decision's join with no line between",
    "span": ("opens right after a shared span's last item, which no "
             "decision hangs off"),
    "return": ("follows another decision's join, past a return or an if "
               "that shows nothing, with no line between"),
    "region": ("opens right after another decision's last item, which no "
               "decision hangs off"),
}


def build_manifest(result: TimelineResult, width: int, height: int,
                   branches: list[dict[str, Any]] | None = None,
                   story_id: str | None = None,
                   title: str | None = None,
                   version: str | None = None,
                   audio_tracks: dict[str, dict[str, Any]] | None = None,
                   languages: list[str] | None = None,
                   language: str | None = None,
                   characters: dict[str, dict[str, str]] | None = None,
                   boxes: dict[str, Any] | None = None,
                   ) -> dict[str, Any]:
    manifest: dict[str, Any] = {
        # First, where editors look: the schema copy write_outputs puts
        # beside manifest.json (docs/plan.md Phase 51 item 5).
        "$schema": SCHEMA_REF,
        "schemaVersion": 1,
    }
    if story_id:
        manifest["storyId"] = story_id
    if title:
        manifest["title"] = title
    if version:
        manifest["version"] = version
    if language:
        # The game's own language, given by --base-language.
        manifest["language"] = language
    if languages:
        # The language files kinetic-extract wrote from game/tl/
        # (docs/content-format.md, "Translations").
        manifest["languages"] = languages
    manifest |= {
        "width": width,
        "height": height,
    }
    if audio_tracks:
        manifest["audio"] = {"tracks": audio_tracks}
    if characters:
        # Speaker colours from the Character defines (docs/extracting.md,
        # "Colours and transitions").
        manifest["characters"] = characters
    if boxes:
        # The built-in boxes of NVL mode and `show text` the lines name
        # (docs/extracting.md, "NVL mode and show text").
        manifest["boxes"] = boxes
    manifest["items"] = [record.item for record in result.items
                         if not record.skipped]
    if branches:
        manifest["branches"] = branches
    return manifest


def suffixed_id(base: str, n: int) -> str:
    """`base` with the suffix `-n`, within the 64-character id limit: a
    long base loses characters from its end, never the suffix, so each
    `n` gives another id."""
    suffix = f"-{n}"
    return base[:ID_MAX - len(suffix)] + suffix


def withdrawn_candidates(result: TimelineResult
                         ) -> tuple[set[int], dict[int, str]]:
    """The candidates withdrawn (by id), with the reason for those the
    `follows` rules withdraw: a candidate one of whose items (its span's
    or its `after` item) the asset pass dropped, and by those rules.
    Running it again gives the same answer. main computes it once, after
    the asset pass, and passes it to each step that reads it
    (docs/plan.md Phase 60 item 9o3f): none of them changes it, as a
    lead line they drop is not the asset pass's (``lead_dropped``) and a
    caption line they lay out is kept, every index moved with it."""
    def dropped(cand: dict[str, Any]) -> bool:
        top = max([end for _label, _start, end in cand["route_spans"]]
                  + [span["end"] for span in cand.get("shared", [])])
        return any(result.items[i].skipped
                   and not result.items[i].lead_dropped
                   for i in range(cand["after_idx"], top + 1))

    withdrawn = {id(cand) for cand in result.branch_candidates
                 if dropped(cand)}
    why_withdrawn: dict[int, str] = {}
    for cand in result.branch_candidates:
        # A decision made from a condition that follows another (Phase
        # 60 item 6): when that one is withdrawn it is ordinary, or
        # withdrawn too if it left out an arm for following; a choice
        # there that takes no route passes it, which needs its join.
        followed = cand.get("follows")
        if followed is None or id(cand) in withdrawn:
            continue
        if followed.get("lost"):
            # The decision whose shared span holds it was never made.
            withdrawn.add(id(followed))
        # The menus inside it its `when` paths go through (Phase 61 item
        # 11) are as needed as the one it follows.
        if id(followed) in withdrawn or any(
                id(inner) in withdrawn
                for inner in cand.get("follows_nested", {}).values()):
            if cand.get("dropped"):
                withdrawn.add(id(cand))
                why_withdrawn[id(cand)] = ("the decision it follows was "
                                           "withdrawn")
            else:
                cand["follows"] = None
            continue
        cond = cand["record"].condition
        if cond.leaves_untaken(cand["arms"]) \
                and cand.get("continuing") is None:
            withdrawn.add(id(cand))
            why_withdrawn[id(cand)] = (
                "a choice of the decision it follows takes no route, and "
                "it has no join to pass on to")
    # A decision with a route going back to an enclosing one (docs/plan.md
    # Phase 63 item 9) goes with it when that one is withdrawn or stays
    # linear: its lines are read in a row with the enclosing menu's, as
    # before, never a way back to its own choice where Ren'Py goes back
    # to the other.
    by_record = {id(cand["record"]): cand
                 for cand in result.branch_candidates}
    for cand in result.branch_candidates:
        if id(cand) in withdrawn:
            continue
        for back in cand.get("return_to") or []:
            if back is None:
                continue
            target = by_record.get(id(back[0].menus[back[1]]))
            if target is None or id(target) in withdrawn:
                withdrawn.add(id(cand))
                why_withdrawn[id(cand)] = (
                    "the choice a route goes back to, at "
                    f"{back[0].menus[back[1]].source}, is no decision")
                break
    return withdrawn, why_withdrawn


def collapse_withdrawn_cues(result: TimelineResult,
                            withdrawn: set[int]) -> None:
    """A cue the walk passed to each route of a nested decision going on
    (docs/plan.md Phase 60 item 9o2i) goes on its enclosing route's last
    item alone when a decision those routes pass through is withdrawn
    (``withdrawn``, withdrawn_candidates'): its routes are read in a row,
    and each copy would play (item 9o2l). So do the cues before a
    withdrawn menu, which the walk gave each route's first item: they
    stay on the first route's alone (item 9o3g), as the walk left them
    for a menu it kept linear (``in_a_row``). Run after the asset pass,
    before its dropped items' audio moves."""
    if withdrawn:
        collapse_copies(result.audio_log, lambda copy: copy.in_a_row or any(
            id(cand) in withdrawn for cand in copy.through))


def keep_linear_menu_stops(result: TimelineResult,
                           withdrawn: set[int]) -> None:
    """A picture with no line before a menu moves on into its decision
    (the timeline's into_decision; docs/plan.md Phase 67 item 1); where
    that menu is no decision (withdrawn, ``withdrawn`` being
    withdrawn_candidates' ids, or kept linear by the walk) its choices'
    lines are read in a row, and Ren'Py's wait there for the choice is
    the picture's stop again: its `moveOn` goes, unless the menu's
    caption is laid out as a line after it (lay_out_withdrawn_captions,
    or the walk's for a linear menu), which is that stop. An `if`
    chain's picture keeps its `moveOn` either way, as Ren'Py waits for
    nothing there. Run before lay_out_withdrawn_captions."""
    kept = {id(cand["record"]) for cand in result.branch_candidates
            if id(cand) not in withdrawn}
    captioned = {id(cand["record"]) for cand in result.branch_candidates
                 if id(cand) in withdrawn
                 and cand.get("caption_line") is not None}
    for k, record in enumerate(result.items):
        menu = record.into_menu
        if menu is None or id(menu) in kept or id(menu) in captioned:
            continue
        after = result.items[k + 1] if k + 1 < len(result.items) else None
        if after is not None and any(
                note.startswith(f"the caption of the menu at {menu.source}")
                for note in after.notes):
            continue
        record.item.pop("moveOn", None)
        record.into_menu = None
        result.transitions.into_decision -= 1
        record.notes = [note for note in record.notes
                        if not note.startswith("no line before the ")]
        what = "screen choice" if menu.screen is not None else "menu"
        record.notes.append(
            f"no line before the {what} at {menu.source}, which stays "
            "linear: a stop, where Ren'Py waits for its choice")


def drop_withdrawn_leads(result: TimelineResult,
                         withdrawn: set[int]) -> None:
    """A withdrawn decision's line before it, the converter's words that
    say a choice follows (docs/plan.md Phase 60 item 9o3c), goes with
    it: its lines are read in a row. An earlier decision that continued
    at the line continues at the next item kept (finalize_branches, as
    for a `continueAt` the asset pass dropped), and a cue on it moves
    there (carry_dropped_audio, which runs next). A line that bounds a
    decision kept (its `after`, or a route's or shared span's first or
    last item) stays. ``withdrawn``: withdrawn_candidates'. Run after the
    asset pass."""
    if not withdrawn:
        return
    bounds: set[int] = set()
    for cand in result.branch_candidates:
        if id(cand) in withdrawn:
            continue
        bounds.add(cand["after_idx"])
        for _label, start, end in cand["route_spans"]:
            bounds.update((start, end))
        for span in cand.get("shared", []):
            bounds.update((span["start"], span["end"]))
    for cand in result.branch_candidates:
        rec = cand["record"]
        at = cand["after_idx"]
        if id(cand) not in withdrawn or rec.lead_phrase is None \
                or not rec.lead_used or at in bounds:
            continue
        lead = result.items[at]
        if lead.skipped or lead.converter_phrase != rec.lead_phrase:
            continue
        lead.skipped = lead.lead_dropped = True
        what = ("if chain" if rec.condition is not None
                else "screen choice" if rec.screen is not None
                else "menu")
        lead.notes.append(f"the line before the {what} at {rec.source}, "
                          "dropped with its decision, which was withdrawn: "
                          "its lines are read in a row")


def lay_out_withdrawn_captions(result: TimelineResult, withdrawn: set[int],
                               reports: list[Report]) -> list[ItemRecord]:
    """A withdrawn menu's caption (or say menuitem, its speaker's line)
    laid out as a line before its first route (docs/plan.md Phase 60
    item 9o3e): its routes are read in a row, and the caption, which
    Ren'Py shows, was only the decision's prompt. The timeline made the
    line (``caption_line``, for a menu with a caption and no line laid
    out for it) and kept it off the items; it goes in after the
    decision's `after` item, every candidate's later indices moving on
    by one as _join_results moves a project's, and a `continueAt` that
    was the item after `after` taking the caption, which is read first.
    Its id is the `after` item's with `-caption`, unique among the
    items. It is a full say line (item 9o3f): the voice before the menu
    plays with it, so that voice's report, "voice before a menu: not
    converted", leaves ``reports``, and a say menuitem's image
    attributes made it the changed picture's item, whose files join the
    display-size probe. ``withdrawn``: withdrawn_candidates'. Returns
    the lines laid out that are pictures, for the caller to ship
    (ship_caption_pictures). Run after drop_withdrawn_leads, before
    finalize_branches."""
    held = [cand for cand in result.branch_candidates
            if id(cand) in withdrawn and cand.get("caption_line") is not None]
    pictures: list[ItemRecord] = []
    if not held:
        return pictures
    used = {record.item["id"] for record in result.items}
    for cand in held:
        line = cand.pop("caption_line")
        voice = cand.pop("caption_voice", None)
        if voice is not None:
            reports[:] = [r for r in reports if r is not voice]
            line.notes.append(f"voice at {voice.source} plays with it")
        result.source_images += cand.pop("caption_probe", [])
        if line.item["type"] != "text":
            pictures.append(line)
        at = cand["after_idx"] + 1
        base = result.items[cand["after_idx"]].item["id"] + "-caption"
        line_id, n = base[:ID_MAX], 2
        while line_id in used:
            line_id = suffixed_id(base, n)
            n += 1
        used.add(line_id)
        line.item = {"id": line_id, **{k: v for k, v in line.item.items()
                                       if k != "id"}}
        rec = cand["record"]
        line.notes.append(
            f"the caption of the menu at {rec.source}, laid out as a line: "
            "its decision was withdrawn, so its routes are read in a row")
        result.items.insert(at, line)

        def moved(i: int, at: int = at) -> int:
            return i + 1 if i >= at else i

        for other in result.branch_candidates:
            other["after_idx"] = moved(other["after_idx"])
            if other.get("continue_idx") is not None \
                    and other["continue_idx"] > at:
                other["continue_idx"] += 1
            other["route_spans"] = [(label, moved(start), moved(end))
                                    for label, start, end
                                    in other["route_spans"]]
            other["shared"] = [{**span, "start": moved(span["start"]),
                                "end": moved(span["end"])}
                               for span in other.get("shared", [])]
    return pictures


# How many files the summary's `pictures not shipped` line names.
LOST_SHOWN = 10


def ship_caption_pictures(pictures: list[ItemRecord], out_dir: Path,
                          tools: dict[str, Any], decoders: list[Decoder],
                          result: TimelineResult,
                          media: dict[str, dict[str, Any]],
                          cache: Any) -> dict[str, dict[str, Any]]:
    """Ship the caption lines lay_out_withdrawn_captions laid out as
    pictures (a say menuitem's image attributes; docs/plan.md Phase 60
    item 9o3f), after the asset pass that withdrew their decisions, on
    top of its ``media``, which is returned with theirs. A picture the
    pass cannot ship leaves its line a text line (assets.keep_line), said
    over the picture before it, as the attributes ignored would."""
    if not pictures:
        return media
    _skipped, media = run_asset_pass(pictures, out_dir, tools, decoders,
                                     result.decoded_sizes, media=media,
                                     cache=cache)
    return media


def black_opening(records: list[ItemRecord]) -> None:
    """Give the story's first item kept the black still when it is a
    `text` item, its picture not shipped (assets.keep_line) or that of an
    item before it dropped: a line has no picture before it there, so it
    shows over the black of Ren'Py's empty scene (docs/plan.md Phase 68
    item 16f)."""
    first = next((r for r in records if not r.skipped), None)
    if first is None or first.item["type"] != "text":
        return
    first.item["type"] = "image"
    first.item.pop("keepLayers", None)
    first.generated = solid_key((0, 0, 0))
    first.notes.append("no picture before it: over black")


def lost_pictures(records: list[ItemRecord], reports: list[Report]
                  ) -> list[str]:
    """The summary's line on the pictures and movies the asset pass could
    not ship, by file, one of ``reports`` for each: how many lines were
    kept over the picture before (assets.keep_line) and how many items
    with no line were left out. None: nothing."""
    files: dict[str, list[ItemRecord]] = {}
    for record in records:
        if record.picture_lost or (record.skipped
                                   and not record.lead_dropped):
            files.setdefault(record.asset or record.source,
                             []).append(record)
    if not files:
        return []

    def said(kept: int, left: int) -> str:
        return ", ".join([
            f"{kept} line{'s' * (kept != 1)} kept over the picture before",
            *([f"{left} item{'s' * (left != 1)} with no line left out"]
              if left else [])])

    total = [0, 0]
    for asset, lost in files.items():
        kept = sum(record.picture_lost for record in lost)
        total = [total[0] + kept, total[1] + len(lost) - kept]
        reports.append(Report(lost[0].source, asset,
                              "picture not shipped: "
                              + said(kept, len(lost) - kept)))
    shown = ", ".join(list(files)[:LOST_SHOWN])
    more = len(files) - LOST_SHOWN
    return [f"pictures not shipped: {len(files)}, {said(*total)} ({shown}"
            + (f" and {more} more" if more > 0 else "") + ")"]


def route_pictures(result: TimelineResult) -> list[ItemRecord]:
    """The pictures of the routes of choices made on a screen
    (docs/plan.md Phase 61 item 8), each an image record kept off the
    items."""
    return [picture for cand in result.branch_candidates
            for picture in cand.get("pictures") or []
            if picture is not None]


def ship_route_pictures(result: TimelineResult, out_dir: Path,
                        tools: dict[str, Any], decoders: list[Decoder],
                        media: dict[str, dict[str, Any]], cache: Any,
                        reports: list[Report]
                        ) -> dict[str, dict[str, Any]]:
    """Ship the button pictures of choices made on a screen as any
    picture (docs/plan.md Phase 61 item 8), each trimmed to its visible
    pixels (Phase 63 item 10), on top of ``media``, which is returned
    with theirs. Not counted in the display-size probe: a button is no
    screen's picture. finalize_branches gives each route its shipped
    picture; one the pass cannot ship leaves its route with none. A
    picture with no opaque pixel, or one not trimmed, is reported in
    ``reports``."""
    pictures = route_pictures(result)
    if not pictures:
        return media
    _skipped, media = run_asset_pass(pictures, out_dir, tools, decoders,
                                     [], media=media, cache=cache)
    for picture in pictures:
        found = picture.asset_meta.get("trim")
        if found not in (None, assets.TRIMMED, assets.NO_MARGIN):
            reports.append(Report(
                picture.source, str(picture.asset),
                f"screen choice picture is {found}: shipped untrimmed"
                if found == assets.TRANSPARENT
                else f"screen choice picture {found}"))
    return media


def route_picture_summary(result: TimelineResult) -> list[str]:
    """The summary line counting the route pictures trimmed to their
    visible pixels (docs/plan.md Phase 63 item 10), of those shipped;
    none when no route picture shipped."""
    shipped = [p for p in route_pictures(result)
               if not p.skipped and p.asset_meta.get("file")]
    if not shipped:
        return []
    trimmed = sum(p.asset_meta.get("trim") == assets.TRIMMED
                  for p in shipped)
    return [f"route pictures: {trimmed} trimmed to their visible pixels "
            f"(of {len(shipped)})"]


def lead_phrase_for(cand: dict[str, Any], decision: dict[str, Any],
                    result: TimelineResult) -> None:
    """The converter's line before a decision says what the player shows
    (docs/plan.md Phase 60 item 9o3): "Your earlier choice decides what
    follows." before one that follows another, else "Another choice
    follows."; a chain the CLI no longer lets follow (its followed
    decision withdrawn, or its join item dropped) is an ordinary
    decision, which the player shows as a choice (item 9o3c)."""
    rec = cand["record"]
    if not rec.lead_used or rec.lead_phrase not in (conditions.NEXT_MENU,
                                                    conditions.FOLLOWS_MENU):
        return
    lead = result.items[cand["after_idx"]]
    want = (conditions.FOLLOWS_MENU if "follows" in decision
            else conditions.NEXT_MENU)
    if want == rec.lead_phrase or lead.converter_phrase != rec.lead_phrase:
        return
    base = (rec.condition.base if rec.condition is not None
            else rec.words_base)
    rec.lead_text = conditions.Words(base or conditions.ENGLISH).say(want)
    rec.lead_phrase = lead.converter_phrase = want
    lead.item["text"] = rec.lead_text
    lead.notes.append("its words say another choice follows: the "
                      "decision after it no longer follows another, so the "
                      "player shows a choice")


def held_note(cand: dict[str, Any], decision: dict[str, Any],
              decision_of: dict[int, Any], source_of: dict[str, str]
              ) -> str:
    """Where a decision held by a menu or `if` chain kept linear goes on
    (docs/plan.md Phase 60 item 9o2m): its routes name the join they
    reach, its `continueAt` is an item past that menu's start (its first
    item, the next block's or one past its join), so the note says
    which and where; empty for any other decision."""
    held = cand.get("held_by")
    if held is None or id(held[0]) in decision_of:
        return ""
    rec, kind = held
    what = ("if chain" if rec.condition is not None
            else "screen choice" if rec.screen is not None
            else "menu")
    at = source_of[decision["continueAt"]]
    if kind == "stranded":
        return (f"; its join shows nothing before the end of its route of "
                f"the {what} at {rec.source}, which stays linear, so it "
                f"continues at {decision['continueAt']} ({at}) as that "
                f"{what}'s lines read in a row")
    if kind == "nested":
        return (f"; its choices meet where those of the {what} at "
                f"{rec.source} do, which stays linear, so it continues at "
                f"{decision['continueAt']} ({at}) as that {what}'s lines "
                "read in a row")
    return (f"; its join leads into the {what} at {rec.source}, which "
            f"stays linear, so it continues at {decision['continueAt']} "
            f"({at}) as that {what}'s lines read in a row")


def _follow_first_close(rec: Any, cand: dict[str, Any],
                        continuing: int | None, at: int | None,
                        spans: list[dict[str, Any]],
                        result: TimelineResult) -> str | None:
    """The item a 'which path to follow first' menu's pure choice closes
    onto (docs/plan.md Phase 61 item 10), recorded on its record for the
    ledger note, or None to keep the walk's decision: a menu that is no
    such one, or one whose join item is not the first kept item past its
    region (its routes and its scene between storylines, Phase 63 item
    5), which a pure choice's close would miss. That one is a near miss
    (Phase 63 item 4): its record says so, at the item there. So is one
    whose scene between storylines the walk did not lay out
    (kinetic_extract.flow._lay_out_between, Phase 63 item 6): kept too."""
    if rec.follow_first is None or rec.follow_first_miss is not None \
            or continuing is None or at is None \
            or any(not span.get("between") for span in spans) \
            or at >= len(result.items):
        return None
    last = max([end for _label, _start, end in cand["route_spans"]]
               + [span["end"] for span in spans])
    past = last + 1
    while past < len(result.items) and result.items[past].skipped:
        past += 1
    if past != at:
        rec.follow_first["kept"] = (
            "its join item is not the first item past its routes")
        rec.follow_first_miss = {
            "condition": follow_first_mod.KEPT,
            "at": result.items[min(past, at)].source}
        return None
    rec.follow_first["pureAt"] = result.items[at].item["id"]
    return rec.follow_first["pureAt"]


def between_span(decision: dict[str, Any]) -> str | None:
    """The id of a decision's between-only span (docs/plan.md Phase 63
    item 5), None when it has none."""
    return next((span["id"] for span in decision.get("shared", [])
                 if span.get("between")), None)


def follow_first_note(rec: Any, decision: dict[str, Any]) -> str:
    """The ledger note's words for a 'which path to follow first' menu
    made a pure choice (docs/plan.md Phase 61 item 10), with its scene
    between storylines (Phase 63 item 5)."""
    got = rec.follow_first
    if got.get("hub"):
        return (f"a pure choice, a round of screen hub {got['hub']}'s "
                "closed set: read every route in the reader's order, then "
                f"the story goes on at {got['pureAt']}")
    between = between_span(decision)
    return ("a pure choice, a 'which path to follow first' menu: each "
            "storyline ends in an if chain ("
            + ", ".join(got["chains"])
            + ") going on to another storyline's start"
            + (f" through a scene between storylines (shared span "
               f"{between}, between: true, played while another storyline "
               "is unread)" if between else "")
            + " or, once every "
            f"storyline is read, to label {got['join']}: read every route "
            "in the reader's order, then the story goes on at "
            f"{got['pureAt']}")


def follow_first_ledger(candidates: list[dict[str, Any]]
                        ) -> list[dict[str, Any]]:
    """The build ledger's `followFirst`: each 'which path to follow
    first' menu made a pure choice (docs/plan.md Phase 61 item 10), its
    decision, source, routes (the storylines), the chains they ended in,
    the join's label, the item the choice closes onto and its scene
    between storylines' span (Phase 63 item 5; None for none)."""
    out = []
    for cand in candidates:
        branch = cand.get("branch")
        got = cand["record"].follow_first
        if branch is None or got is None or "pureAt" not in got \
                or got.get("hub"):
            continue
        out.append({"decision": branch["id"],
                    "source": cand["record"].source,
                    "routes": [route["id"] for route in branch["routes"]],
                    "chains": list(got["chains"]),
                    "join": got["join"],
                    "joinItem": got["pureAt"],
                    "between": between_span(branch)})
    return out


def follow_first_miss_note(rec: Any) -> str:
    """The ledger note's words for a menu that looks like a 'which path
    to follow first' menu but fails a later condition (docs/plan.md
    Phase 63 item 4)."""
    miss = rec.follow_first_miss
    return (f"not a 'which path to follow first' menu: {miss['condition']}"
            f" at {miss['at']}")


def follow_first_near_misses(parses: list[tuple[str, Any]]
                             ) -> list[dict[str, Any]]:
    """The build ledger's `followFirstNearMisses`: each menu that looks
    like a 'which path to follow first' menu but fails a later condition
    (docs/plan.md Phase 63 item 4), in program order: the decision it
    became (None when it stayed linear), its source, the condition and
    where it first failed."""
    return [{"decision": rec.follow_first_miss.get("decision"),
             "source": rec.source,
             "condition": rec.follow_first_miss["condition"],
             "at": rec.follow_first_miss["at"]}
            for _rel, parsed in parses
            for rec in getattr(parsed, "menus", [])
            if getattr(rec, "follow_first_miss", None) is not None]


def timer_loops(parses: list[tuple[str, Any]]) -> list[dict[str, Any]]:
    """The build ledger's `timerLoops` (docs/plan.md Phase 68 item 1):
    each loop the walk read that only a shown screen's `timer` ends, in
    program order: the `jump` closing it and its label (``loop``), the
    screen, where it is shown, the timer, the label it jumps to
    (``goesTo``), the menus whose routes read the loop and the screen's
    `timer` and `text` lines, which are not converted."""
    keys = ("source", "statement", "loop", "screen", "shown", "timer",
            "timerStatement", "goesTo", "menus", "notConverted")
    return [{key: record[key] for key in keys}
            for _rel, parsed in parses
            for record in getattr(parsed, "timer_loops", {}).values()
            if record["walked"]]


def timed_choices(parses: list[tuple[str, Any]]) -> list[dict[str, Any]]:
    """The build ledger's `timedChoices` (docs/plan.md Phase 68 item 1b):
    each menu the walk read that gained a timed choice's time-out route,
    in program order: the menu (``source``), the decision it became
    (None when it stayed linear), the screen, where it is shown, its
    timer, the label the time-out goes to (``goesTo``), the variable that
    named it (None for a literal) and the screen's `timer` and `text`
    lines, which are not converted."""
    keys = ("decision", "screen", "shown", "timer", "timerStatement",
            "goesTo", "variable", "notConverted")
    return [{"source": rec.source, **{key: rec.timeout.get(key)
                                      for key in keys}}
            for _rel, parsed in parses
            for rec in getattr(parsed, "menus", [])
            if getattr(rec, "timeout", None) is not None
            and rec.timeout.get("walked")]


def finalize_branches(result: TimelineResult,
                      parses: list[tuple[str, object]],
                      reports: list[Report],
                      withdrawn: tuple[set[int], dict[int, str]] | None
                      = None,
                      ) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Turn the walked menu candidates into manifest `branches`.

    A candidate is withdrawn when the asset pass dropped any item of its
    span (or its `after` item): the route references would dangle, and
    the ledger says so. Route ids reuse the slug scheme of item ids;
    decision and route ids are made unique manifest-wide. Every menu
    parsed in the run gets one ledger `branchDetection` note — detected
    (each route's result and how the walk proved it) or skipped (with its
    reason). Results, the continuing route and `continueAt` come from the
    walk (docs/plan.md Phase 60 item 4): the join is where the choices'
    paths meet, never guessed. A `continueAt` item the asset pass dropped
    moves to the next item kept; with none the decision is a pure choice.
    ``withdrawn``: withdrawn_candidates' answer, computed here when not
    given."""
    # The item ids kept and the decision ids made so far, which a new
    # decision id avoids; it only grows, so the suffix a decision id
    # last took is where the next search for its base starts.
    used = {record.item["id"] for record in result.items
            if not record.skipped}
    next_suffix: dict[str, int] = {}
    # The span ids in `span_ids`, which a new span id avoids.
    span_made: set[str] = set()
    branches: list[dict[str, Any]] = []
    decision_of: dict[int, tuple[dict[str, Any], list[str],
                                 dict[str, Any]]] = {}
    # A shared span's key -> its decision and id; each route's `then`
    # key, set once every decision is made (a nested decision is made
    # before the one whose span it names).
    span_ids: dict[str, tuple[dict[str, Any], str]] = {}
    pending_then: list[tuple[dict[str, Any], dict[str, Any], str]] = []
    # Each route going back to an enclosing decision: its decision, the
    # route, the record of the menu it goes back to and whether it is
    # filler (its choice's text alone).
    pending_back: list[tuple[dict[str, Any], dict[str, Any], Any, bool]] = []
    # Each decision in a shared span of the one it follows, both and that
    # one's candidate.
    pending_follow: list[tuple[dict[str, Any], dict[str, Any],
                               dict[str, Any]]] = []
    span_notes: dict[int, list[tuple[dict[str, Any], dict[str, Any]]]] = {}

    withdrawn_ids, why_withdrawn = (withdrawn if withdrawn is not None
                                    else withdrawn_candidates(result))
    for cand in result.branch_candidates:
        rec = cand["record"]
        after_idx = cand["after_idx"]
        if rec.timeout is not None:
            # Walked: the ledger's `timedChoices` lists it (Phase 68
            # item 1b).
            rec.timeout["walked"] = True
        if id(cand) in withdrawn_ids:
            rec.skip_reason = why_withdrawn.get(
                id(cand), "route item dropped by the asset pass")
            reports.append(Report(
                rec.source, rec.statement,
                f"{fork_word(rec)} unsupported ({rec.skip_reason}): "
                "decision withdrawn, linear flow kept"))
            continue
        decision_id = rec.decision_id
        if decision_id in used:
            n = next_suffix.get(rec.decision_id, 2)
            while (decision_id := suffixed_id(rec.decision_id, n)) in used:
                n += 1
            next_suffix[rec.decision_id] = n + 1
        used.add(decision_id)
        results = list(cand.get("results")
                       or ["ending"] * len(cand["route_spans"]))
        how = list(cand.get("how") or [""] * len(results))
        continuing = cand.get("continuing")
        at = cand.get("continue_idx")
        lost = ", whose first item the asset pass dropped: a pure choice"
        if id(cand.get("joins_with")) in withdrawn_ids:
            at = None
            lost = (", the join of an enclosing decision the asset pass "
                    "withdrew: a pure choice")
        while at is not None and at < len(result.items) \
                and result.items[at].skipped:
            at += 1
        spans = [dict(span) for span in cand.get("shared", [])]
        if continuing is not None and (at is None
                                       or at >= len(result.items)):
            continuing = None
            for k, got in enumerate(results):
                if got == "continue":
                    results[k] = "ending"
                    how[k] += lost
            for span in spans:
                if span["result"] == "continue":
                    span["result"] = "ending"
                    span["how"] += lost
        follow_first = _follow_first_close(rec, cand, continuing, at,
                                           spans, result)
        if follow_first is not None:
            # A 'which path to follow first' menu (docs/plan.md Phase 61
            # item 10): a pure choice whose region's close lands on the
            # join, laid out right after the last storyline.
            continuing = None
            results = ["ending" if got == "continue" else got
                       for got in results]
        routes = [{
            # The caption's slug cut, never the number (item 9o2e): an
            # id of 64 characters or fewer is as it was.
            "id": suffixed_id(slug(label, 'route', lead=True), k + 1),
            "label": label,
            "start": result.items[start].item["id"],
            "end": result.items[end].item["id"],
            "result": results[k],
        } for k, (label, start, end) in enumerate(cand["route_spans"])]
        unshipped: list[str] = []
        for route, picture in zip(routes, cand.get("pictures") or []):
            # A choice made on a screen: its button's picture on the
            # route's row (docs/plan.md Phase 61 item 8).
            if picture is None:
                continue
            if picture.skipped or not picture.asset_meta.get("file"):
                unshipped.append(f"{route['id']}'s picture {picture.asset} "
                                 "was not shipped")
            else:
                route["picture"] = picture.asset_meta["file"]
        if unshipped:
            cand["unshipped"] = unshipped
        decision: dict[str, Any] = {
            "id": decision_id,
            "after": result.items[after_idx].item["id"],
            "prompt": rec.prompt,
            "routes": routes,
        }
        made_spans: list[dict[str, Any]] = []
        if spans:
            # Shared spans (Phase 60 item 9i), ids from the label's name,
            # unique manifest-wide so a nested route's `then` finds its
            # own (rule 30 takes the nearest of that id): each avoids
            # `used`, `span_made` and `mine`, this decision's route ids
            # and the span ids made for it.
            mine = {r["id"] for r in routes}
            # Ids a span key of this decision takes over from an earlier
            # one: free for later decisions, not for this one's spans.
            replaced: list[str] = []
            for k, span in enumerate(spans):
                base = f"shared-{slug(span.get('label'), str(k + 1))}"
                span_id, n = base[:ID_MAX], 2
                while span_id in used or span_id in mine \
                        or span_id in span_made:
                    span_id = suffixed_id(base, n)
                    n += 1
                mine.add(span_id)
                if span["key"] in span_ids:
                    replaced.append(span_ids[span["key"]][1])
                span_ids[span["key"]] = (decision, span_id)
                span_made.add(span_id)
                made = {"id": span_id,
                        "start": result.items[span["start"]].item["id"],
                        "end": result.items[span["end"]].item["id"],
                        "result": span["result"]}
                if span.get("between") and follow_first is not None:
                    # A scene between storylines (docs/plan.md Phase 63
                    # item 5): its result is moot, the default.
                    made["result"] = "ending"
                    made["between"] = True
                made_spans.append(made)
                if span.get("then") is not None:
                    # A scene going on into another (docs/plan.md Phase
                    # 61 item 13): set once every span is made.
                    pending_then.append((decision, made, span["then"]))
            span_made.difference_update(replaced)
            for key, holding in (("shared", False), ("sharedHolding", True)):
                # A span holding decisions goes in `sharedHolding`, which
                # a player older than 1.16.0 never enters.
                listed = [made for made, span in zip(made_spans, spans)
                          if bool(span.get("holding")) == holding]
                if listed:
                    decision[key] = listed
        for route, key in zip(routes, cand.get("then") or []):
            if key is not None:
                pending_then.append((decision, route, key))
        for route, back, filler in zip(
                routes, cand.get("return_to") or [],
                cand.get("filler") or [False] * len(routes)):
            if back is not None:
                # A route going back to an enclosing decision (docs/plan.md
                # Phase 63 item 9), named once that decision is made;
                # filler when its only line is its choice's text (Phase
                # 64 item 4).
                parsed_back, menu_back = back
                pending_back.append((decision, route,
                                     parsed_back.menus[menu_back], filler))
        if continuing is not None:
            decision["continuingRoute"] = routes[continuing]["id"]
            decision["continueAt"] = result.items[at].item["id"]
        followed = cand.get("follows")
        if followed is not None and "branch" in followed:
            follow_decision(cand, decision, followed)
        elif followed is not None:
            # In a shared span of the decision it follows (docs/plan.md
            # Phase 69 item 8), made after it.
            pending_follow.append((cand, decision, followed))
        asked = question_whens(cand, routes)
        if asked is not None:
            # A later build's question about an earlier build's choice
            # (docs/plan.md Phase 68 item 12).
            for route, when in zip(routes, asked[1]):
                route["when"] = when
            decision["follows"] = asked[0]["branch"]["id"]
        if followed is None or "branch" in followed:
            lead_phrase_for(cand, decision, result)
        branches.append(decision)
        # The decision the candidate became, for its translations.
        cand["branch"] = branches[-1]
        decision_of[id(rec)] = (decision, how, cand)
        span_notes[id(decision)] = list(zip(made_spans, spans))
    for cand, decision, followed in pending_follow:
        if "branch" in followed:
            follow_decision(cand, decision, followed)
        lead_phrase_for(cand, decision, result)
    for decision, route, key in pending_then:
        # A span withdrawn, or dropped with its items, is none: the
        # route (or span) acts on its own result, as an older player
        # does.
        if key in span_ids:
            route["then"] = span_ids[key][1]
    for decision, route, rec, filler in pending_back:
        # An enclosing decision withdrawn is none: the route goes back to
        # its own choice (its `"return"`), as on a player older than
        # 1.18.0.
        if id(rec) in decision_of:
            route["returnTo"] = decision_of[id(rec)][0]["id"]
            if filler:
                # Rule 37: its choice's text alone, which Play all routes
                # never takes.
                route["filler"] = True
    for decision, _route, _rec, _filler in pending_back:
        if all("returnTo" in route for route in decision["routes"]):
            # Rule 36: a decision keeps a route that does not go back.
            for route in decision["routes"]:
                route.pop("returnTo", None)
                route.pop("filler", None)
    notes: list[dict[str, str]] = []
    # Each decision's record, note and routes marked endings though their
    # paths go on (flow.ELSEWHERE).
    going_on: list[tuple[Any, dict[str, str], list[dict[str, Any]]]] = []
    source_of = {record.item["id"]: record.source for record in result.items
                 if not record.skipped}
    for _rel, parsed in parses:
        for rec in getattr(parsed, "menus", []):
            made = decision_of.get(id(rec))
            if made is not None:
                decision, how, cand = made
                # The decision's routes, not the menu's choices or the
                # chain's arms: an absent `else` left out when following
                # is no route (Phase 60 item 9b).
                note = (f"decision {decision['id']}: "
                        f"{len(decision['routes'])} routes: " + "; ".join(
                            f"{route['label']!r} {route['result']} "
                            f"({proof})" if proof else
                            f"{route['label']!r} {route['result']}"
                            for route, proof in zip(decision["routes"], how)))
                thens = [f"{route['id']} then {route['then']}"
                         for route in decision["routes"] if "then" in route]
                if thens:
                    note += "; " + ", ".join(thens)
                backs = [f"{route['id']} goes back to {route['returnTo']}"
                         for route in decision["routes"]
                         if "returnTo" in route]
                if backs:
                    note += "; " + ", ".join(backs)
                for made, span in span_notes.get(id(decision), []):
                    note += (f"; shared span {made['id']} ({span['how']}; "
                             f"the content at {span['source']}, laid out "
                             "once" + (", holding decisions"
                                       if span.get("holding") else "")
                             + ")" + (f", then {made['then']}"
                                      if "then" in made else ""))
                if "continuingRoute" in decision:
                    note += (f"; continuingRoute {decision['continuingRoute']}"
                             f", continueAt {decision['continueAt']}")
                    note += held_note(cand, decision, decision_of,
                                      source_of)
                elif rec.follow_first is not None \
                        and "pureAt" in rec.follow_first:
                    note += "; " + follow_first_note(rec, decision)
                elif rec.falls_through is not None:
                    # Phase 68 item 16b.
                    note += (
                        "; a pure choice whose choices are each used up "
                        "once taken (" + (
                            "the menu's `set`"
                            if rec.falls_through["by"] == "set" else
                            "each choice's test false once its block ran")
                        + ") and come back to it: once every route is "
                        "read the story goes on past the menu, at "
                        f"{rec.falls_through['at']}, as Ren'Py does when "
                        "no choice is left")
                else:
                    note += "; a pure choice (no join item to continue at)"
                if rec.prompt_defaulted:
                    note += "; prompt defaulted (menu has no caption)"
                tests = [(k, t) for k, t in enumerate(rec.choice_tests)
                         if t]
                if tests:
                    note += "; " + "; ".join(
                        f"choice {k + 1} offered only when `{t}`, its "
                        "label in words" for k, t in tests)
                if rec.stat_choice:
                    note += ("; a stat choice (every choice reads nothing "
                             "of its own): its routes are its choice lines")
                if rec.lead_used:
                    note += "; " + LEAD_REASONS[rec.lead_kind]
                    note += (": a line before it, "
                             + ("its caption" if rec.lead_phrase is None
                                else "the converter's words"))
                if rec.passed:
                    note += "; lines passed over: " + ", ".join(
                        src for src, _text in rec.passed)
                if rec.condition is not None:
                    note += "; " + _condition_note(rec.condition, decision)
                if rec.screen is not None:
                    note += "; " + (hubs_mod.note(rec)
                                    if rec.hub is not None else
                                    screen_choices.note(rec, decision))
                    for said in cand.get("unshipped", []):
                        note += "; " + said
                if rec.follow_first_miss is not None:
                    rec.follow_first_miss["decision"] = decision["id"]
                    note += "; " + follow_first_miss_note(rec)
                if rec.timeout is not None:
                    rec.timeout["decision"] = decision["id"]
                notes.append({"source": rec.source, "result": "detected",
                              "note": note})
                going_on.append((rec, notes[-1], [
                    route for route, proof in zip(decision["routes"], how)
                    if route["result"] == "ending" and "then" not in route
                    and proof.startswith(ELSEWHERE)]))
            else:
                if rec.skip_reason is None:
                    rec.skip_reason = ("menu region not completed in the "
                                       "walked flow (slice)")
                reason = rec.skip_reason
                if rec.follow_first_miss is not None:
                    rec.follow_first_miss["decision"] = None
                    reason += "; " + follow_first_miss_note(rec)
                if rec.timeout is not None:
                    rec.timeout["decision"] = None
                notes.append({"source": rec.source, "result": "skipped",
                              "reason": reason})
    # The last item of a decision no route of which goes on past it.
    round_again = {decision["routes"][-1]["end"] for decision in branches
                   if all(route["result"] == "return"
                          for route in decision["routes"])}
    for rec, note, routes in going_on:
        # Said like a fork read in a row (docs/plan.md Phase 69 item 8c):
        # the reader's story ends where the game's goes on.
        short = [route["label"] for route in routes
                 if route["end"] not in round_again]
        if short:
            note["cutShort"] = reason = cut_short(short)
            reports.append(Report(
                rec.source, rec.statement,
                f"{fork_word(rec)} cut short ({reason}): its decision kept"))
    return branches, notes


def fork_word(rec: Any) -> str:
    """What a report calls the menu, chain or screen of ``rec``."""
    return ("if chain" if rec.condition is not None
            else "screen choice" if rec.screen is not None else "menu")


def cut_short(labels: list[str]) -> str:
    """Why a decision tells the reader less than the game does: the routes
    named ``labels`` are marked endings though their paths go on in content
    laid out in other routes, or come round again to what they read
    (flow.ELSEWHERE)."""
    names = ", ".join(repr(label) for label in labels)
    return (f"{names} {'is an ending' if len(labels) == 1 else 'are endings'}"
            " here, but the game goes on from there, round again or in "
            "content laid out in other routes")


def follow_decision(cand: dict[str, Any], decision: dict[str, Any],
                    followed: dict[str, Any]) -> None:
    """Give ``decision``, made from the chain of ``cand``, its `follows`
    and its routes' `when`; it stays an ordinary decision when its join
    item was dropped or a `when` path names no route."""
    cond, routes = cand["record"].condition, decision["routes"]
    whens = [when_entries(cond.when[k], followed,
                          cand.get("follows_nested", {}))
             for k in cand["arms"]]
    passes = cond.leaves_untaken(cand["arms"])
    if any(when is None for when in whens) \
            or passes and "continuingRoute" not in decision:
        return
    for route, when in zip(routes, whens):
        if when:   # none: only ways missing the menu take it
            route["when"] = when
    decision["follows"] = followed["branch"]["id"]
    cond.passes = passes
    nested = [inner["branch"]["id"] for inner
              in cand.get("follows_nested", {}).values()]
    if nested:
        cand["follows_through"] = nested


def when_entries(paths: list[tuple[int, ...]], followed: dict[str, Any],
                 nested: dict[tuple[int, ...], dict[str, Any]]
                 ) -> list[Any] | None:
    """A route's `when` from a chain arm's ways through the followed menu
    (conditions.ChainCondition.when): a route id of the followed decision
    for a choice of it, a path (route id, nested decision id, route id,
    ...) for a way through the menus inside it (docs/plan.md Phase 61
    item 11), each choice index mapped to its decision's route by the
    candidate's kept choices. None when a choice is no route."""
    out: list[Any] = []
    for path in paths:
        ids: list[str] = []
        holder = followed
        for n, k in enumerate(path):
            if n:
                holder = nested.get(path[:n])
                if holder is None or "branch" not in holder:
                    return None
                ids.append(holder["branch"]["id"])
            kept = holder.get("kept")
            at = kept.index(k) if kept is not None and k in kept \
                else (k if kept is None else -1)
            routes = holder["branch"]["routes"]
            if not 0 <= at < len(routes):
                return None
            ids.append(routes[at]["id"])
        out.append(ids[0] if len(ids) == 1 else ids)
    return out


def condition_kind(cond: Any, decision: dict[str, Any]) -> str:
    """`follows`, `ranges` or `words`: what a decision made from a
    condition became (a chain on one menu's choices whose menu did not
    become a decision is worded by those choices, an ordinary one)."""
    if "follows" in decision:
        return "follows"
    return "ranges" if "ranges" in (cond.kind, cond.else_kind) else "words"


def _condition_note(cond: Any, decision: dict[str, Any]) -> str:
    kind = condition_kind(cond, decision)
    note = f"from a condition on {cond.variable}, kind {kind} ("
    if kind == "follows":
        note += (f"it follows {decision['follows']}, each route taking "
                 "the choices there whose value meets its arm")
        through = sorted({pick[k] for route in decision["routes"]
                          for pick in route.get("when", [])
                          if isinstance(pick, list)
                          for k in range(1, len(pick), 2)})
        if through:
            note += (", through the choices of " + ", ".join(through)
                     + " inside its routes")
    elif kind == "ranges":
        note += "an ordinary decision labelled by the counter's ranges"
    else:
        note += "an ordinary decision labelled by the choices or in words"
        menu = getattr(cond.follow, "follow_first", None) \
            if cond.kind == "follows" else None
        if menu is not None and "pureAt" in menu:
            # A storyline's test of the order a 'which path to follow
            # first' menu's pure choice lets the reader pick (docs/plan.md
            # Phase 63 item 6b).
            note += (", as it tests the reading order a 'which path to "
                     f"follow first' menu sets ({cond.follow.source}), "
                     "which the player does not track: kept as a words "
                     "decision")
        elif cond.kind == "follows":
            note += (", as the "
                     + ("menu whose choices set" if cond.else_kind is None
                        else "if chain whose answer decides"
                        if cond.answered else "if chain whose arms set")
                     + " it is no decision before it")
    start = starting_value(cond, decision)
    if start is not None:
        note += ("; the choices there that set nothing start as "
                 f"{json.dumps(start['value'], ensure_ascii=False)} from "
                 + conditions.start_sources(start))
    if cond.passes and "follows" in decision:
        note += "; the choices there no arm takes pass it at continueAt"
    if cond.open_arm is not None and "follows" in decision:
        note += ("; some ways of the story come to it past that decision "
                 "and take an arm none of its choices does: a reader who "
                 "made no pick there is asked")
    if cond.not_checked and "follows" in decision:
        note += ("; not checked against every way of the story: "
                 + cond.not_checked)
    if cond.unread and "follows" not in decision:
        note += f"; {cond.unread}: the reader picks"
    return note + ")"


def starting_value(cond: Any, decision: dict[str, Any]
                   ) -> dict[str, Any] | None:
    """Where the value of the followed menu's choices that set nothing
    came from, when label flow reset it before the menu (Phase 60 items
    6c and 9b; conditions.ChainCondition.start); None for a decision
    that does not follow."""
    if "follows" not in decision or cond.start is None:
        return None
    return dict(cond.start)


def condition_ledger(candidates: list[dict[str, Any]], base: str,
                     written: list[str]) -> list[dict[str, Any]]:
    """The ledger's `conditions`: each decision made from an `if` chain,
    with its chain as written, kind, the decision it follows, its labels,
    the languages (the base, the language files written) whose words
    fell back to English and, for one that follows a menu whose choices
    that set nothing keep a value label flow reset, that value and the
    resets (and `default`) it came from (`startingValue`, else null),
    and, when a place the converter does not read sets the variable, why
    the reader picks (`readerPicks`, item 9k; left out otherwise), and,
    when the story's ways could not tell whether the choices decide it,
    why (`notChecked`, docs/plan.md Phase 69 item 5d; the same)."""
    out: list[dict[str, Any]] = []
    for cand in candidates:
        branch = cand.get("branch")
        cond = cand["record"].condition
        if branch is None or cond is None:
            continue
        out.append({
            "decision": branch["id"],
            "source": cand["record"].source,
            "condition": list(cond.written),
            "kind": condition_kind(cond, branch),
            "follows": branch.get("follows"),
            # The decisions inside it whose picks its `when` paths read
            # (docs/plan.md Phase 61 item 11), [] for none.
            "followsThrough": list(cand.get("follows_through", []))
            if "follows" in branch else [],
            "labels": [route["label"] for route in branch["routes"]],
            "englishFor": sorted(tag for tag in cond.english_for
                                 if tag == base or tag in written),
            "startingValue": starting_value(cond, branch),
        })
        if cond.unread and "follows" not in branch:
            out[-1]["readerPicks"] = cond.unread
        if cond.not_checked and "follows" in branch:
            out[-1]["notChecked"] = cond.not_checked
    return out


def dead_end_ledger(result: TimelineResult) -> list[dict[str, Any]]:
    """The ledger's `likelyDeadEnds` (docs/plan.md Phase 69 item 5c): each
    route that is the case a chain with no `else` leaves over and only ends
    the story, the converter's label its one line: its decision and route,
    the chain's place and heads as written, and why the case is not known
    never to come."""
    lines = {record.item["id"]: record for record in result.items
             if not record.skipped}
    out: list[dict[str, Any]] = []
    for cand in result.branch_candidates:
        branch, cond = cand.get("branch"), cand["record"].condition
        last = None if branch is None or cond is None else cond.leftover()
        if last is None or last not in cand["arms"]:
            continue
        at = cand["arms"].index(last)
        route, line = branch["routes"][at], lines.get(
            branch["routes"][at]["start"])
        if route["result"] != "ending" or route["start"] != route["end"] \
                or "then" in route or line is None \
                or line.condition_arm != (cond, last) \
                or cand["how"][at].startswith((IN_FILE_ORDER, ELSEWHERE)):
            continue
        out.append({"decision": branch["id"], "route": route["id"],
                    "label": route["label"],
                    "source": cand["record"].source,
                    "condition": list(cond.written),
                    "why": cond.left_over})
    return out


def converter_words_ledger(result: TimelineResult, base: str,
                           written: list[str]) -> list[dict[str, Any]]:
    """The ledger's `converterWords`: each place the story shows the
    converter's own words, other than a decision made from an `if` chain
    (`conditions` records those), with the languages (the base, the
    language files written) whose words are English because the
    catalogue lacks them (docs/plan.md Phase 60 items 9o3b, 9o3d). Kinds:
    `prompt`, a decision's prompt made for a menu with no caption, `What
    happens next?`; `label`, a decision's route labels for conditional
    choices (`Kiss her (love 3 or more)`), its routes so labelled; and
    `line`, a line in the converter's words: before a decision saying a
    choice follows (`Another choice follows.`, `Your earlier choice
    decides what follows.`), or a time-out route's label when it reads
    nothing of its own; and `timeout`, a timed choice's time-out route,
    labelled `(Let the time run out)` (docs/plan.md Phase 68 item
    1b)."""
    tags = sorted({base, *written})

    def english(say: Callable[[str], bool]) -> list[str]:
        return [tag for tag in tags if say(tag)]

    def phrase_english(phrase: str) -> Callable[[str], bool]:
        def fell(tag: str) -> bool:
            words = conditions.Words(tag)
            words.say(phrase)
            return words.fell_back
        return fell

    out: list[dict[str, Any]] = []
    for cand in result.branch_candidates:
        branch, rec = cand.get("branch"), cand["record"]
        if branch is None or rec.condition is not None:
            continue
        if rec.prompt_defaulted and not cand.get("hinted_prompt"):
            out.append({"kind": "prompt", "decision": branch["id"],
                        "source": rec.source,
                        "englishFor": english(
                            conditions.default_prompt_english)})
        kept = cand.get("kept") or range(len(branch["routes"]))
        hinted = cand.get("hinted_labels") or set()
        labelled = [(route["id"], k)
                    for route, k in zip(branch["routes"], kept)
                    if k < len(rec.choice_phrases)
                    and rec.choice_phrases[k] is not None
                    and route["id"] not in hinted]
        if labelled:
            out.append({"kind": "label", "decision": branch["id"],
                        "source": rec.source,
                        "routes": [route for route, _k in labelled],
                        "englishFor": english(lambda tag: any(
                            conditions.choice_label(
                                rec, k, tag, rec.choices[k])[1]
                            for _route, k in labelled))})
        timeout = [route["id"] for route, k in zip(branch["routes"], kept)
                   if rec.is_timeout(k)]
        if timeout:
            # A timed choice's time-out route (Phase 68 item 1b).
            out.append({"kind": "timeout", "decision": branch["id"],
                        "source": rec.source, "routes": timeout,
                        "englishFor": english(
                            phrase_english(conditions.TIMEOUT))})
    for record in result.items:
        phrase = record.converter_phrase
        if record.skipped or phrase is None:
            continue
        out.append({"kind": "line", "item": record.item["id"],
                    "source": record.source,
                    "text": record.item.get("text"),
                    "englishFor": english(phrase_english(phrase))})
    return out


def condition_summary(record: list[dict[str, Any]], dead_ends: int
                      ) -> list[str]:
    if not record:
        return []
    kinds = {kind: sum(r["kind"] == kind for r in record)
             for kind in conditions.KINDS}
    line = (f"conditions: {len(record)} "
            f"decision{'s' if len(record) != 1 else ''} from if chains "
            f"(follows {kinds['follows']}, ranges {kinds['ranges']}, "
            f"words {kinds['words']})")
    english = sorted({tag for r in record for tag in r["englishFor"]})
    if english:
        line += f"; English words for: {', '.join(english)}"
    if dead_ends:
        line += f"; likely dead ends: {dead_ends}"
    return [line]


def sorted_keys(value: Any) -> Any:
    """`value` with every dict's keys sorted, recursively (list order is
    kept: steps and ffmpeg args are ordered)."""
    if isinstance(value, dict):
        return {k: sorted_keys(value[k]) for k in sorted(value)}
    if isinstance(value, list):
        return [sorted_keys(v) for v in value]
    return value


def build_ledger(result: TimelineResult, reports: list[Report],
                 inputs: list[str], slice_opts: dict[str, Any] | None = None,
                 sources: dict[str, Any] | None = None,
                 branch_notes: list[dict[str, str]] | None = None,
                 media: dict[str, Any] | None = None,
                 media_tools: dict[str, Any] | None = None,
                 decoders: list[Decoder] | None = None,
                 projects: list[str] | None = None,
                 audio_tracks: dict[str, dict[str, Any]] | None = None,
                 ) -> dict[str, Any]:
    items: dict[str, Any] = {}
    for record in result.items:
        entry: dict[str, Any] = {"source": record.source}
        entry["asset"] = record.asset
        entry["notes"] = record.notes
        # Per-item asset facts from the asset pass: sniffed format,
        # decision, codec, the output paths (`file`, `poster`) that key
        # the `media` section, and a video's `sound` decision. The
        # ledger stays the unreferenced extra: the player and validator
        # ignore it.
        entry.update(record.asset_meta)
        items[record.item["id"]] = entry
        if record.item["id"] in result.repeats:
            # Read again by a later call of its label: the item it repeats
            # and the call (docs/plan.md Phase 69 item 9).
            entry["repeats"] = dict(result.repeats[record.item["id"]])
    ledger: dict[str, Any] = {
        "generatedBy": f"kinetic-extract {__version__}"}
    if projects:
        # Several episodes in one game: the projects' folder names in the
        # order given; `project` N in a media source is the Nth.
        ledger["projects"] = projects
    ledger |= {
        "inputs": inputs,
        "simplifications": SIMPLIFICATIONS,
        "items": items,
        "report": [{"source": r.source, "statement": r.statement,
                    "reason": r.reason} for r in reports],
    }
    if audio_tracks:
        # Every track the shipping step tried (docs/plan.md Phase 47
        # item 9): its source asset, the audio decision, the shipped
        # file and notes; a dropped track is here and not in the
        # manifest.
        ledger["audioTracks"] = audio_tracks
    if slice_opts:
        ledger["slice"] = slice_opts
    if branch_notes:
        # Every menu this run saw, and what was decided about it
        # (docs/plan.md Phase 13): "detected" entries state the
        # conservative choices, "skipped" entries carry the reason
        # (also present in `report`).
        ledger["branchDetection"] = branch_notes
    if sources:
        # .rpyc handling (docs/plan.md Phase 11): which sources were
        # decompiled via the vendored unrpyc, which stale .rpyc twins were
        # left for a .rpy that won, and any .rpyc that failed to read.
        if sources.get("decompiled"):
            ledger["rpycSources"] = sources["decompiled"]
        if sources.get("ignoredTwins"):
            ledger["rpycIgnoredTwins"] = sources["ignoredTwins"]
        if sources.get("failed"):
            ledger["rpycFailed"] = sources["failed"]
        if sources.get("rpaScripts"):
            ledger["rpaScriptSources"] = sources["rpaScripts"]
        if sources.get("rpaIgnoredTwins"):
            ledger["rpaIgnoredTwins"] = sources["rpaIgnoredTwins"]
        if sources.get("rpaFailed"):
            ledger["rpaFailed"] = sources["rpaFailed"]
        if sources.get("labelOverrides"):
            # The `config.label_overrides` entries honoured, each with
            # the jumps, calls and actions it redirects (docs/plan.md
            # Phase 68 item 16c).
            ledger["labelOverrides"] = sources["labelOverrides"]
        if sources.get("adapter"):
            # The run-time hook engine's adapter: what it read and wrote
            # (docs/extracting.md, "Free-roam games: the run-time hook
            # engine"); one object, or one per project with its number.
            records = sources["adapter"]
            ledger["adapter"] = records[0] if len(records) == 1 \
                and "project" not in records[0] else records
    if media_tools is not None:
        ledger["mediaTools"] = sorted_keys(media_tools)
    if decoders:
        # The --decoder hooks in the order they ran, each with the sha256
        # of its source file: a rebuild must run the same code.
        ledger["decoders"] = [sorted_keys(d.record()) for d in decoders]
    if media is not None:
        # Output path -> how to make it again from the original game
        # files (docs/extracting.md, "Build ledger"); keys sorted at every
        # level so the same input gives the same ledger bytes.
        ledger["media"] = sorted_keys(media)
    return ledger


def write_outputs(out_dir: Path, manifest: dict[str, Any],
                  ledger: dict[str, Any],
                  languages: list[dict[str, Any]] | None = None) -> None:
    """Write the folder's manifest, its script, the language files
    (`languages`, before the schema copies so that a folder with them
    gets lang.schema.json), the schema copies and the ledger."""
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_json = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    (out_dir / "manifest.json").write_text(manifest_json, encoding="utf-8",
                                           newline="\n")
    shim = ("window.KINETIC_MANIFEST = "
            + json.dumps(manifest, ensure_ascii=False) + ";\n")
    (out_dir / "manifest.js").write_text(shim, encoding="utf-8", newline="\n")
    for data in languages or []:
        write_language_file(out_dir, data)
    write_schema_copy(out_dir)
    (out_dir / "build-ledger.json").write_text(
        json.dumps(ledger, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8", newline="\n")


def label_overrides_summary(sources: dict[str, Any]) -> list[str]:
    """The summary's line for the `config.label_overrides` entries
    honoured (docs/plan.md Phase 68 item 16c), none without one."""
    records = sources.get("labelOverrides") or []
    if not records:
        return []
    sites = sum(r["sites"] for r in records)
    return [f"label overrides: {len(records)} honoured, {sites} jumps, "
            f"calls and actions redirected"]


def print_summary(result: TimelineResult, reports: list[Report],
                  resolution_note: str, skipped: int,
                  branch_notes: list[dict[str, str]] | None = None,
                  story: tuple[str, str] | None = None,
                  title: tuple[str, str] | None = None,
                  sound: SoundShipment | None = None,
                  version: tuple[str | None, str] | None = None,
                  translation_lines: list[str] | None = None,
                  presentation_lines: list[str] | None = None,
                  walk_lines: list[str] | None = None,
                  voice_lines: list[str] | None = None,
                  ) -> None:
    counts: dict[str, int] = {}
    for record in result.items:
        if record.skipped:
            continue
        item_type = record.item["type"]
        counts[item_type] = counts.get(item_type, 0) + 1
    type_summary = ", ".join(f"{t} {counts[t]}" for t in sorted(counts))
    shipped = sum(1 if r.asset_meta.get("file") else len(r.frames)
                  for r in result.items
                  if r.asset_meta.get("file")
                  or r.asset_meta.get("decision") == "frames")
    print(f"items: {sum(counts.values())} ({type_summary}); "
          f"media shipped: {shipped}; items skipped: {skipped}")
    print(f"resolution: {resolution_note}")
    if story is not None:
        print(f"story id: {story[0]} (from {story[1]})")
    if title is not None:
        print(f"title: {title[0] or '(none)'} (from {title[1]})")
    if version is not None:
        print(f"game version: {version[0]} (from {version[1]})"
              if version[0] else "game version: (none)")
    for line in walk_lines or []:
        print(line)
    notes = branch_notes or []
    detected = sum(1 for n in notes if n["result"] == "detected")
    skipped_menus = [n for n in notes if n["result"] == "skipped"]
    line = (f"branches: {detected} detected, {len(skipped_menus)} "
            "menus skipped")
    if skipped_menus:
        reasons = sorted({n["reason"] for n in skipped_menus})
        line += f" ({'; '.join(reasons)})"
    short = [n for n in notes if "cutShort" in n]
    if short:
        line += (f"; {len(short)} detected but cut short "
                 f"({'; '.join(sorted({n['cutShort'] for n in short}))})")
    print(line)
    for line in presentation_lines or []:
        print(line)
    for record in result.items:
        warning = record.asset_meta.get("warning")
        if warning:
            print(f"warning: {record.source}: {record.item['id']}: "
                  f"{warning}")
    for line in sound.summary() if sound is not None else []:
        print(line)
    for line in voice_lines or []:
        print(line)
    for line in translation_lines or []:
        print(line)
    note_count = sum(len(r.notes) for r in result.items)
    print(f"reported statements: {len(reports)}; item notes: {note_count}")
    for report in reports:
        print(f"  {report.source}: {report.reason}: {report.statement}")
    for record in result.items:
        for note in record.notes:
            print(f"  {record.source}: {record.item['id']}: {note}")


def main(argv: list[str] | None = None) -> int:
    argp = argparse.ArgumentParser(
        prog="kinetic-extract",
        description="Extract a Ren'Py project into a Kinetic content folder.")
    argp.add_argument("renpy_project", type=Path, nargs="+",
                      metavar="renpy_project",
                      help="project dir, game/ dir, or macOS .app bundle; "
                           "several (episodes, in story order) make one "
                           "game")
    argp.add_argument("out_dir", type=Path,
                      help="Kinetic content folder to write")
    argp.add_argument("--width", type=int, default=None,
                      help="override display width (default: most common "
                           "source image width)")
    argp.add_argument("--height", type=int, default=None,
                      help="override display height")
    argp.add_argument("--label", default=None, metavar="NAME",
                      help="start the walk at this label instead of "
                           "label start, following the story from there "
                           "(fatal if no such label is parsed)")
    argp.add_argument("--also-label", action="append", default=[],
                      metavar="NAME",
                      help="after the story, also walk the story from this "
                           "label (repeatable; for a label the walk does "
                           "not reach, such as a Ren'Py entry label)")
    argp.add_argument("--include-unreached", action="store_true",
                      help="after the story, append every label the walk "
                           "still does not reach that holds dialogue, in "
                           "file order")
    argp.add_argument("--max-items", type=int, default=None, metavar="N",
                      help="stop the walk after N manifest items")
    argp.add_argument("--files", default=None, metavar="GLOB",
                      help="only walk the scripts matching GLOB, loose "
                           "(a glob from game/) or archived (key or file "
                           "name); a .rpy pattern also takes a .rpyc with "
                           "no .rpy (default: every loose .rpy under game/ "
                           "and every archived one, tl/ aside, and each "
                           ".rpyc without a .rpy)")
    argp.add_argument("--title", type=title_option, default=None,
                      metavar="TEXT",
                      help="the game's name, shown atop the player's Esc "
                           "screen and as the page title (default: "
                           "config.name, else the project folder name)")
    argp.add_argument("--game-version", type=game_version_option,
                      default=None, metavar="TEXT",
                      help="the game's own release (1.2, 0.9 beta, "
                           "Episode 3), at most 40 characters (default: "
                           "config.version, else none)")
    argp.add_argument("--story-id", type=story_id_option, default=None,
                      metavar="ID",
                      help="the manifest storyId progress is saved under "
                           "(default: derived from config.save_directory, "
                           "config.name or the folder name)")
    argp.add_argument("--decoder", type=decoder_option, action="append",
                      default=[], metavar="MODULE:FUNC",
                      help="run this hook (an importable module or a .py "
                           "path, then the function) over the complete "
                           "bytes of every media source before format "
                           "detection; returns bytes, or None for "
                           "unchanged; repeatable, chained in order")
    argp.add_argument("--statement-hook", type=statement_hook_option,
                      default=None, metavar="MODULE:FUNC",
                      help="ask this function (an importable module or a "
                           ".py path, then the function) what each "
                           "creator-defined statement shows: it returns a "
                           "list of lines, pictures and sounds, or None to "
                           "leave the statement reported; the module's "
                           "BOXES names text boxes and its TEXT_TAGS "
                           "maps custom text tags (docs/extracting.md, "
                           "\"Creator-defined statements: the statement "
                           "hook\")")
    argp.add_argument("--no-translations", dest="translations",
                      action="store_false",
                      help="leave out the Ren'Py translations under "
                           "game/tl/ (default: each language becomes a "
                           "language file, lang/<tag>.json)")
    argp.add_argument("--no-auto-voice", dest="auto_voice",
                      action="store_false",
                      help="leave out the voice files the game's "
                           "config.auto_voice pattern names for lines with "
                           "no voice statement of their own (default: each "
                           "such line whose file exists gets it as its "
                           "voice, in every language; docs/extracting.md, "
                           "\"Auto-voice files\")")
    argp.add_argument("--language-map", type=_language_map_arg,
                      action="append", default=[], metavar="NAME=TAG",
                      help="the BCP 47 tag of the game/tl language NAME, "
                           "for a name the built-in table does not know "
                           "or to override it (repeatable)")
    argp.add_argument("--base-language", type=_base_language_arg,
                      default=None, metavar="TAG",
                      help="the BCP 47 tag of the language the game's "
                           "script is written in, written as the "
                           "manifest's language (default: English, not "
                           "written); a game/tl language with this tag is "
                           "skipped, and game/tl/english becomes an en "
                           "language file")
    argp.add_argument("--condition-names", type=_condition_names_arg,
                      default={}, metavar="FILE",
                      help="a JSON object naming the variables of if "
                           "chains in route labels: variable to words, one "
                           "string for every language or an object of "
                           "language tag to words; _return to an object "
                           "naming the values a screen's buttons return "
                           "(docs/extracting.md, \"Conditions\")")
    argp.add_argument("--values", type=values_option, default={},
                      metavar="FILE",
                      help="a JSON object giving the value a variable's "
                           "[name] in the text shows where the converter "
                           "does not know it (a name the reader types, "
                           "say): variable or dotted name to a text or "
                           "number (docs/extracting.md, \"Variables in "
                           "text\")")
    argp.add_argument("--hints", type=hints_option,
                      default=hints_mod.Hints(), metavar="FILE",
                      help="a JSON object of hints for a free-roam or "
                           "episodic game: `settings`, `entry` (`state`, "
                           "`answers`, `follows`, `from`), `classes`, "
                           "`interleave`, `scenes`, `outcomes`, "
                           "`decisions`, `versions`, `adapter`, "
                           "`hooks`, `branchRule`; an unknown key or name "
                           "is refused (docs/extracting.md, \"Free-roam "
                           "games: the hints file\")")
    argp.add_argument("--previous", type=previous_option, default=None,
                      metavar="FOLDER",
                      help="the folder shipped from an earlier conversion "
                           "of this game: items, decisions, routes, spans "
                           "and chapters that match its own keep its ids, "
                           "and its storyId stays (docs/extracting.md, "
                           "\"Re-converting: stable ids\"); only read")
    add_version_option(argp)
    args = argp.parse_args(argv)
    args.language_map = dict(args.language_map)
    if args.previous is not None and same_folder(args.previous.folder,
                                                 args.out_dir):
        argp.error("--previous names the output folder: extract into "
                   "another folder, so the shipped one stays as it is")
    projects: list[Path] = args.renpy_project
    several = len(projects) > 1
    if several and (args.label is not None or args.max_items is not None
                     or args.files is not None or args.also_label):
        argp.error("--label, --also-label, --max-items and --files work "
                   "only with one project")

    try:
        ensure_ready()
    except MediaToolsError as exc:
        print(f"kinetic-extract: {exc}", file=sys.stderr)
        return 2
    hints: hints_mod.Hints = args.hints
    parsed_builds: list[_Parsed] = []
    for n, project in enumerate(projects, start=1):
        # Each build starts from where the one before it ends, or the
        # one the hints file names (docs/plan.md Phase 68 items 12 and
        # 13).
        before = hints.from_build.get(n, n - 1) if several else None
        carried = end_state(parsed_builds[before - 1].parses) \
            if before else None
        one = _parse_one(project, args, n if several else 0, carried)
        if one is None:
            return 1
        parsed_builds.append(one)
    try:
        # The names the hints file gives, checked before the walk
        # (docs/plan.md Phase 68 item 13).
        hints_mod.check(hints, [(b.prefix, b.parses, b.scene_model)
                                for b in parsed_builds],
                        set().union(*(b.folds.versions_found()
                                      for b in parsed_builds)),
                        [name for b in parsed_builds
                         for name in b.sources.get("unknownState", [])])
        chains: dict[str, set[str]] = {}
        for b in parsed_builds:
            for chain, arms in b.folds.chains().items():
                chains[b.prefix + chain] = {b.prefix + a for a in arms}
        hints_mod.check_outcomes(hints, chains)
    except hints_mod.HintsError as exc:
        print(f"kinetic-extract: --hints: {exc}", file=sys.stderr)
        return 2
    for b in parsed_builds:
        hints_mod.apply_classes(hints, b.scene_model)
        for record in b.folds.applied():
            hints.note(record.pop("key"),
                       {**record, "source": b.prefix + record["source"]})
    episodes: list[_Episode] = []
    for n, one in enumerate(parsed_builds, start=1):
        episode = _walk_project(one, args)
        episode.settings = settings_mod.ledger(episode.parses, one.prefix)
        if several:
            _mark_episode(n, episode)
        episodes.append(episode)
    bubbles: list[tuple[str, str, ItemRecord]] = []
    if args.statement_hook is not None:
        found = bubble_pictures(args.statement_hook,
                                [e.game_dir for e in episodes])
        if isinstance(found, str):
            print(f"kinetic-extract: {found}", file=sys.stderr)
            return 1
        bubbles = found
    result = _join_results([e.result for e in episodes])
    parses = [entry for e in episodes for entry in e.parses]
    read_vars = {v for c in conditions.chains(parses)
                 for v in (c.reads or [c.variable])}
    read_vars.update(name for c in conditions.chains(parses)
                     for p in (c.named or []) + [c.named_else]
                     for name in conditions.phrase_names(p))
    returned = {screen_choices.value_key(button.value)
                for _rel, parsed in parses for record in parsed.menus
                if getattr(record, "screen", None) is not None
                for button in record.screen.screen.buttons}
    if returned:
        # A choice made on a screen reads `_return` (Phase 61 item 8).
        read_vars.add(conditions.RETURN_NAME)
    values_named = args.condition_names.get(conditions.RETURN_NAME)
    for value in (values_named if isinstance(values_named, dict) else {}):
        if value not in returned:
            print(f"kinetic-extract: warning: --condition-names: no "
                  f"screen choice returns {value!r}", file=sys.stderr)
    for name in args.condition_names:
        if name not in read_vars:
            print(f"kinetic-extract: warning: --condition-names: no if "
                  f"chain the converter read tests {name!r}",
                  file=sys.stderr)
    shown_names = set().union(*(e.result.values.names for e in episodes))
    for name in args.values:
        if name not in shown_names:
            print(f"kinetic-extract: warning: --values: no text the "
                  f"converter read shows {name!r}", file=sys.stderr)
    sources = _join_sources([e.sources for e in episodes], several)
    reports: list[Report] = []
    for _rel, parsed in parses:
        reports.extend(parsed.reports)
    if args.hints.follows:
        link_questions(result, args.hints, reports)
    tools = run_tools(__version__)
    cache = open_cache(tools)
    lookups = {n: Lookups(e.result.loader_names, search_prefixes(e.parses))
               for n, e in enumerate(episodes, start=1)}
    tl_projects = [(n, e.translations)
                   for n, e in enumerate(episodes, start=1)
                   if e.translations is not None]
    # Each layer picture's translated copies, so the asset pass cuts it
    # to a box that holds theirs too (docs/plan.md Phase 65 item 5).
    mark_layer_copies(result.items, tl_projects, several, lookups)
    try:
        skipped, media = run_asset_pass(result.items, args.out_dir, tools,
                                        args.decoder, result.decoded_sizes,
                                        cache=cache)
        # The decisions withdrawn, as every step after the asset pass
        # reads them (item 9o3f).
        withdrawn = withdrawn_candidates(result)
        collapse_withdrawn_cues(result, withdrawn[0])
        keep_linear_menu_stops(result, withdrawn[0])
        drop_withdrawn_leads(result, withdrawn[0])
        captions = lay_out_withdrawn_captions(result, withdrawn[0], reports)
        mark_layer_copies(captions, tl_projects, several, lookups)
        media = ship_caption_pictures(captions, args.out_dir, tools,
                                      args.decoder, result, media, cache)
        # The pictures on the choice rows of choices made on a screen
        # (docs/plan.md Phase 61 item 8).
        media = ship_route_pictures(result, args.out_dir, tools,
                                    args.decoder, media, cache, reports)
        # The bubbles of the statement hook's boxes (Phase 64 item 12).
        bubbles_shipped, media = ship_bubble_pictures(
            bubbles, result, args.out_dir, tools, args.decoder, media,
            cache, reports)
        carry_dropped_audio(result.items)
        sound = ship_sound(result, args.out_dir, tools, args.decoder,
                           media, cache, reports)
    except (DecoderError, ExistingFileError) as exc:
        print(f"kinetic-extract: {exc}", file=sys.stderr)
        return 1
    branches, branch_notes = finalize_branches(result, parses, reports,
                                               withdrawn)
    for warning in rename_decisions(result, args.hints):
        print(f"kinetic-extract: warning: {warning}", file=sys.stderr)
    # Where every say line ended up (docs/plan.md Phase 68 item 5).
    script_coverage = run_coverage(episodes, result, args.max_items)
    if not args.hints.empty():
        hints_mod.note_scenes(
            args.hints, [e.world for e in episodes],
            {f"{file}:{part}" for file, parts in
             script_coverage.placed.items() for part in parts})
    # The lines', speakers', prompts' and labels' `[name]` filled where
    # the converter knows the value (docs/plan.md Phase 60 item 9q).
    interpolations = fill_story(
        result.items, result.branch_candidates, branches,
        [e.result.speaker_colors for e in episodes])
    # The speaker names' text tags read: a `{color}` over a whole name its
    # colour, every other tag stripped (docs/plan.md Phase 66 item 8b).
    name_tags = speaker_name_tags(
        result.items, [e.result.speaker_colors for e in episodes], reports)
    shown = [record.item for record in result.items if not record.skipped]
    characters = characters_table(
        [e.result.speaker_colors for e in episodes],
        {item["speaker"] for item in shown if "speaker" in item}, reports,
        name_tags.name_colors)
    transition_line, transition_record = transition_summary(
        shown, result.transitions)
    speakers = len({item["speaker"] for item in shown if "speaker" in item})
    presentation_lines = lost_pictures(result.items, reports) + [
        f"speaker colours: {len(characters)} of {speakers} speakers",
        transition_line]
    if interpolations["counts"]:
        filled = sum(c["filled"] for c in interpolations["counts"].values())
        kept = sum(c["kept"] for c in interpolations["counts"].values())
        presentation_lines.append(
            f"interpolations: {filled} filled, {kept} kept as written"
            + (f" ({len(interpolations['byVariable'])} expressions; "
               "kinetic report lists them, --values gives them)"
               if kept else ""))

    size_found = None
    if args.width and args.height:
        width, height, source_note = args.width, args.height, "--width/--height override"
    else:
        size = most_common_image_size(result.source_images,
                                      result.decoded_sizes)
        size_found = size
        width = args.width or (size[0] if size else DEFAULT_SIZE[0])
        height = args.height or (size[1] if size else DEFAULT_SIZE[1])
        source_note = ("most common source image size" if size
                       else f"default {DEFAULT_SIZE[0]}x{DEFAULT_SIZE[1]}")
        if args.width or args.height:
            source_note += " with --width/--height override"
    black_opening(result.items)
    try:
        # The stills of one colour, the black a line before any picture
        # shows over and the solid colours shown, at the game's size
        # (docs/plan.md Phase 60 items 9n2 and 9n3).
        ship_generated(result.items, args.out_dir, tools, (width, height),
                       sound.media)
    except ExistingFileError as exc:
        print(f"kinetic-extract: {exc}", file=sys.stderr)
        return 1
    # Each layered item's sprites in the stage's coordinates, placed on
    # the game's screen: its own size when the scripts set one, else the
    # most common picture size (docs/plan.md Phase 64 item 9).
    sprites.place_layers(result.items, (width, height),
                         result.screen_size or size_found)
    # Each moving picture's `motion` on the same screen (docs/plan.md
    # Phase 65 item 7).
    motion.place(result.items, (width, height),
                 result.screen_size or size_found)
    # Shakes and tiles in the stage's pixels (docs/plan.md Phase 65 item
    # 12).
    place_presentation(result.items, (width, height),
                       result.screen_size or size_found)
    motion_lines, motion_record = motion.summary(result.motion_statements,
                                                 result.items)
    sprite_lines, sprite_record = sprites.summary(
        result.items, result.sprites_placed, result.sprites_left_out)
    transform_lines, transform_record = sprites.transform_summary(
        result.transforms_not_applied)
    first = episodes[0]
    configs = _identity_configs(first, args.files)
    derived_ids = [derive_story_id(configs, first.project)[0]]
    previous_story = (args.previous.manifest.get("storyId")
                      if args.previous is not None else None)
    if args.story_id:
        story_id, story_source = args.story_id, "--story-id"
    elif isinstance(previous_story, str):
        # Readers' progress is keyed by the story id: keep the shipped
        # folder's (docs/plan.md Phase 61 item 15).
        story_id, story_source = previous_story, "--previous"
    else:
        story_id, story_source = derive_story_id(configs, first.project)
        if several:
            story_source += " of the first project"
            derived_ids = list(dict.fromkeys(
                derive_story_id(_identity_configs(e, None), e.project)[0]
                for e in episodes))
    if args.title:
        title, title_source = args.title, "--title"
    else:
        title, title_source = derive_title(configs, first.project)
        if several:
            title_source += " of the first project"
    if args.game_version:
        version, version_source = args.game_version, "--game-version"
    else:
        version, version_source = derive_game_version(configs)
        if several:
            version_source += " of the first project"
    kept_items = [record.item for record in result.items
                  if not record.skipped]
    list_length = nvl_list_length(parses)
    boxes = text_boxes.boxes(kept_items, width, height,
                             list_length[0] if list_length else None)
    hook_boxes: list[str] = []
    if args.statement_hook is not None:
        # The statement hook's boxes a kept line names, its `nvl` one in
        # place of the converter's own (docs/plan.md Phase 64 item 12).
        named = {item.get("box") for item in kept_items}
        hook_boxes = [name for name in args.statement_hook.boxes
                      if name in named]
        boxes.update(statement_hooks.manifest_boxes(
            {name: args.statement_hook.boxes[name] for name in hook_boxes},
            bubbles_shipped))
    manifest = build_manifest(result, width, height, branches=branches,
                              story_id=story_id, title=title,
                              version=version,
                              audio_tracks=sound.tracks,
                              language=args.base_language,
                              characters=characters, boxes=boxes)
    projects_tl = [e.translations for e in episodes
                   if e.translations is not None]
    lang_files, lang_stats, lang_warnings = language_files(
        manifest, result.items, result.branch_candidates, projects_tl,
        LANG_SCHEMA_REF if manifest.get("$schema") == SCHEMA_REF else None)
    translated_name_tags(lang_files, name_tags)
    condition_record = condition_ledger(
        result.branch_candidates,
        args.base_language or conditions.ENGLISH,
        [d["language"] for d in lang_files])
    converter_words = converter_words_ledger(
        result, args.base_language or conditions.ENGLISH,
        [d["language"] for d in lang_files])
    if lang_files:
        manifest = build_manifest(result, width, height, branches=branches,
                                  story_id=story_id, title=title,
                                  version=version,
                                  audio_tracks=sound.tracks,
                                  language=args.base_language,
                                  languages=[d["language"]
                                             for d in lang_files],
                                  characters=characters, boxes=boxes)
    try:
        # Each language's own pictures, from its tl/ folder's
        # replacements of the pictures the manifest shows (docs/plan.md
        # Phase 61 item 6), found by the names the script wrote (item
        # 6b).
        lang_pictures, sound.media = ship_language_pictures(
            manifest, result.items + route_pictures(result), tl_projects,
            [d["language"] for d in lang_files], lang_stats, args.out_dir,
            tools, args.decoder, sound.media, cache, several, lookups)
    except (DecoderError, ExistingFileError) as exc:
        print(f"kinetic-extract: {exc}", file=sys.stderr)
        return 1
    lang_files = [with_files(d, lang_pictures.get(d["language"], {}))
                  for d in lang_files]
    # The auto-voice files' counts, and each language's own recordings
    # from its tl/ folder (docs/plan.md Phase 63 item 11).
    kept = {id(record) for record in result.items if not record.skipped}
    autos = [e.auto_voice for e in episodes if e.auto_voice is not None]
    auto_setting = next((e.auto_voice_setting for e in episodes
                         if e.auto_voice_setting is not None), None)
    auto_base = auto_voice_mod.count(autos, kept) if autos else None
    auto_langs: dict[str, Any] = {}
    auto_tracks: dict[str, Any] = {}
    if autos:
        try:
            voices, auto_langs, auto_tracks, sound.media = \
                auto_voice_mod.ship_language_voices(
                    [(n, e.auto_voice, e.translations)
                     for n, e in enumerate(episodes, start=1)
                     if e.auto_voice is not None
                     and e.translations is not None],
                    lang_files, lang_stats, kept, args.out_dir, tools,
                    args.decoder, sound.media, cache, several)
        except (DecoderError, ExistingFileError) as exc:
            print(f"kinetic-extract: {exc}", file=sys.stderr)
            return 1
        lang_files = [auto_voice_mod.with_voice(d, voices.get(d["language"]))
                      for d in lang_files]
    # The game's custom text tags: the statement hook's TEXT_TAGS applied
    # to every text written, and those it does not name counted
    # (docs/plan.md Phase 64 item 13).
    tags_applied = custom_text_tags.apply(
        manifest, lang_files,
        args.statement_hook.text_tags if args.statement_hook is not None
        else {})
    slice_opts = {"label": args.label, "maxItems": args.max_items,
                  "files": args.files}
    if args.also_label:
        slice_opts["alsoLabel"] = args.also_label
    if args.include_unreached:
        slice_opts["includeUnreached"] = True
    folders = [project_folder_name(e.project) for e in episodes]
    ledger = build_ledger(result, reports,
                          [rel for rel, _ in parses],
                          slice_opts=slice_opts if any(
                              v is not None for v in slice_opts.values())
                          else None,
                          sources=sources,
                          branch_notes=branch_notes,
                          media=sound.media, media_tools=tools,
                          decoders=args.decoder,
                          projects=folders if several else None,
                          audio_tracks=sound.ledger)
    # What became of the `with` statements (docs/extracting.md, "Colours
    # and transitions").
    ledger["transitions"] = transition_record
    if sprite_lines:
        # The sprites drawn as layers and those left out (docs/extracting.md,
        # "Sprites and layered images").
        ledger["sprites"] = sprite_record
    if transform_record is not None:
        # The transforms on the scene's picture not applied, by kind
        # (docs/extracting.md, "Transforms on the scene's picture").
        ledger["transforms"] = transform_record
    if motion_record is not None:
        # The statements read as motion, by construct, and the items and
        # layers with motion (docs/extracting.md, "Motion from ATL").
        ledger["motion"] = motion_record
    hook_lines: list[str] = []
    if args.statement_hook is not None:
        # What the statement hook made of the creator-defined statements
        # (docs/extracting.md, "Creator-defined statements: the statement
        # hook").
        ledger["statementHook"] = statement_hook_record(
            args.statement_hook, parses, reports, projects_tl, hook_boxes)
        hook_lines = statement_hook_summary(ledger["statementHook"])
    dictionary_record = text_dictionary_record(sources)
    if dictionary_record is not None:
        # The say statement's dictionary read as the game's text
        # (docs/extracting.md, "A say statement that looks lines up in a
        # dictionary").
        ledger["textDictionary"] = dictionary_record
        hook_lines += text_dictionary_summary(dictionary_record)
    readings_record = statement_readings_record(sources, parses, reports)
    if readings_record:
        # The creator-defined statements read from their definitions
        # (docs/extracting.md, "Creator-defined statements read from
        # their definitions").
        ledger["statementReadings"] = readings_record
        hook_lines += statement_readings_summary(readings_record)
    tags_record = tags_applied.record()
    if tags_record is not None:
        # What TEXT_TAGS did and the custom tags kept as written, in texts
        # per name (docs/extracting.md, "Custom text tags").
        ledger["customTextTags"] = tags_record
    box_record = text_boxes.ledger(kept_items, list_length)
    if box_record:
        # The lines put in the built-in boxes (docs/extracting.md, "NVL
        # mode and show text").
        ledger["textBoxes"] = box_record
    name_tags_record = name_tags.record()
    if name_tags_record is not None:
        # Each speaker name's text tags and what each became
        # (docs/extracting.md, "Colours and transitions").
        ledger["speakerNameTags"] = name_tags_record
    if interpolations["counts"]:
        # The `[name]` fields filled and kept as written, each kept one
        # with why (docs/extracting.md, "Variables in text").
        ledger["interpolations"] = interpolations
    if condition_record:
        # Each decision made from an `if` chain (docs/extracting.md,
        # "Conditions"): its chain, kind, labels, and the languages whose
        # words fell back to English.
        ledger["conditions"] = condition_record
    dead_ends = dead_end_ledger(result)
    if dead_ends:
        # Each route that is the case a chain with no `else` leaves over
        # and ends the story (docs/extracting.md, "Conditions").
        ledger["likelyDeadEnds"] = dead_ends
    if converter_words:
        # Each place the story shows the converter's words, and the
        # languages whose words are English (items 9o3b, 9o3d).
        ledger["converterWords"] = converter_words
    screens = screen_choices.ledger(result.branch_candidates)
    if screens:
        # Each decision made from a choice on a screen (docs/
        # extracting.md, "Choices made on a screen"): its screen, chain,
        # prompt and each route's values, label and picture.
        ledger["screenChoices"] = screens
    follow_first = follow_first_ledger(result.branch_candidates)
    if follow_first:
        # Each 'which path to follow first' menu made a pure choice
        # (docs/extracting.md, "Which path to follow first").
        ledger["followFirst"] = follow_first
    near_misses = follow_first_near_misses(parses)
    if near_misses:
        # Each menu that looks like one but fails a later condition, the
        # condition and where (docs/extracting.md, the same section).
        ledger["followFirstNearMisses"] = near_misses
    loops = timer_loops(parses)
    if loops:
        # Each loop only a screen's timer ends, read once, and the
        # screen's timer and text not converted (docs/extracting.md,
        # "Loops a screen's timer ends").
        ledger["timerLoops"] = loops
    hubs = [dict(record) for _rel, parsed in parses
            for record in parsed.hubs]
    if hubs:
        # Each literal screen hub, laid out or kept and why
        # (docs/extracting.md, "Screen hubs").
        ledger["hubs"] = hubs
    timed = timed_choices(parses)
    if timed:
        # Each menu that gained a timed choice's time-out route, its
        # screen's timer and text not converted (docs/extracting.md,
        # "A timed choice's time-out").
        ledger["timedChoices"] = timed
    models = [e.scene_model for e in episodes]
    if any(m is not None and not m.empty() for m in models):
        # The scene model: scenes, their ways in and effects, hubs,
        # dispatchers, computed names, eval strings and each variable's
        # class (docs/extracting.md, "The scene model"): one object, or
        # one per project with its number.
        ledger["scenes"] = (models[0].ledger() if not several else
                            [{"project": n, **m.ledger()}
                             for n, m in enumerate(models, start=1)
                             if m is not None and not m.empty()])
    settings_record = [one for e in episodes for one in e.settings]
    if settings_record:
        # Each setting settled, its value and why, and what it hid
        # (docs/extracting.md, "Settings, galleries and save migration").
        ledger["settings"] = settings_record
    if not args.hints.empty():
        # The hints file's keys and what the run did with each
        # (docs/extracting.md, "Free-roam games: the hints file").
        ledger["hints"] = args.hints.ledger()
    # Every say line of the scripts placed, dropped or unreached
    # (docs/extracting.md, "Coverage of the script").
    ledger["coverage"] = script_coverage.ledger()
    # What the walk reached from label start and what it left
    # (docs/extracting.md, "The walk follows labels"): one object, or one
    # per project with its number.
    ledger["walk"] = (episodes[0].result.walk if not several else
                      [{"project": n, **e.result.walk}
                       for n, e in enumerate(episodes, start=1)])
    if auto_setting is not None and not (auto_setting.literal
                                         and not auto_setting.value):
        # The game's config.auto_voice, and the lines it gave a voice
        # file, per language (docs/extracting.md, "Auto-voice files").
        ledger["autoVoice"] = auto_voice_mod.ledger_section(
            auto_setting, args.auto_voice, bool(autos), auto_base,
            auto_langs, auto_tracks)
    skipped_tl = [name for p in projects_tl for name in p.skipped]
    if lang_stats or skipped_tl:
        # Per Ren'Py language read from game/tl/: its tag, the dialogue
        # blocks matched and not, the strings used, the coverage and
        # what was ignored (docs/extracting.md, "Translations").
        ledger["translations"] = {
            "languages": {tag: lang_stats[tag].ledger()
                          for tag in sorted(lang_stats)},
            "skipped": skipped_tl,
        }
    id_lines: list[str] = []
    if args.previous is not None:
        # The shipped folder's ids for what matches it (docs/plan.md
        # Phase 61 item 15), rewritten wherever an id appears.
        ids = previous_ids.match(
            manifest, args.previous.manifest,
            [r.item["id"] for r in result.items if r.skipped],
            args.previous.retired,
            {r.item["id"]: r.text_unformatted for r in result.items
             if r.text_unformatted is not None and not r.skipped},
            (previous_ids.repeats_in(args.previous.ledger),
             previous_ids.repeats_in(ledger)))
        ids.apply_manifest(manifest)
        ids.apply_ledger(ledger)
        lang_files = [ids.apply_language(d) for d in lang_files]
        reports = [replace(r, reason=ids.rewrite_text(r.reason))
                   for r in reports]
        ledger["previousIds"] = ids.record(args.previous.folder)
        id_lines = ids.summary_lines(args.previous.folder)
    write_outputs(args.out_dir, manifest, ledger, lang_files)
    if several:
        print(f"projects: {len(folders)} ({', '.join(folders)})")
    print_summary(result, reports, f"{width}x{height} ({source_note})",
                  skipped, branch_notes, (story_id, story_source),
                  (title, title_source), sound,
                  (version, version_source),
                  [f"warning: {w}" for w in lang_warnings]
                  + summary_lines(lang_stats,
                                  [d["language"] for d in lang_files],
                                  skipped_tl),
                  presentation_lines + name_tags.summary()
                  + sprite_lines + motion_lines
                  + transform_lines
                  + text_boxes.summary(kept_items, list_length)
                  + hook_lines + tags_applied.summary()
                  + condition_summary(condition_record, len(dead_ends))
                  + route_picture_summary(result)
                  + hubs_mod.summary(parses) + args.hints.summary()
                  + [(f"ep{n}: " if several else "") + line
                     for n, m in enumerate(models, start=1)
                     if m is not None for line in m.summary()],
                  [(f"ep{n}: " if several else "") + line
                   for n, e in enumerate(episodes, start=1)
                   for line in e.result.walk_summary]
                  + label_overrides_summary(sources)
                  + script_coverage.summary(),
                  auto_voice_mod.summary_lines(
                      auto_setting, args.auto_voice, bool(autos),
                      auto_base, auto_langs))
    for line in id_lines:
        print(line)
    if len(derived_ids) > 1:
        print("note: the projects derive different story ids ("
              + ", ".join(derived_ids) + "); using the first; --story-id "
              "sets one")
    return 0


def run_coverage(episodes: list[_Episode], result: TimelineResult,
                 max_items: int | None) -> coverage_mod.Coverage:
    """Each project's say lines classed (kinetic_extract.coverage), once
    the decisions are made: the items kept and the decisions' prompts
    place lines. A project of several knows its own items by its walk's
    records (and its menus' captions)."""
    decisions = {id(cand["record"]): cand["branch"]["id"]
                 for cand in result.branch_candidates if "branch" in cand}
    kept = [record for record in result.items if not record.skipped]
    out = coverage_mod.Coverage()
    several = len(episodes) > 1
    for n, episode in enumerate(episodes, start=1):
        records = kept
        if several:
            own = {id(record) for record in episode.result.items}
            own.update(id(cand["caption_line"])
                       for cand in episode.result.branch_candidates
                       if cand.get("caption_line") is not None)
            records = [record for record in kept if id(record) in own]
        placed = coverage_mod.placed_ids(
            records, coverage_mod.prompt_keys(episode.parses, decisions))
        coverage_mod.build(out, episode.parses, episode.result.walk_lines,
                           placed, f"ep{n}:" if several else "", max_items)
    return out


@dataclass
class _Episode:
    """One project parsed and walked (docs/plan.md Phase 25, several
    episodes into one game)."""

    project: Path
    game_dir: Path
    parses: list[tuple[str, FileParse]]
    sources: dict[str, Any]
    result: TimelineResult
    # Its game/tl/ translations, matched to its items (None with
    # --no-translations).
    translations: ProjectTranslations | None = None
    # Its auto-voice files (None without a usable config.auto_voice or
    # with --no-auto-voice) and its config.auto_voice setting.
    auto_voice: Any = None
    auto_voice_setting: Any = None
    # Its scene model (kinetic_extract.scenes, docs/plan.md Phase 68 item
    # 8).
    scene_model: Any = None
    # Its settled settings and what each hid (settings.ledger).
    settings: list[dict[str, Any]] = field(default_factory=list)
    # The hints file's for its free-roam worlds (hints.WorldHints).
    world: Any = None


@dataclass
class _Parsed:
    """One project parsed, before its walk (_parse_one): its scripts,
    pictures, speakers, sources, scene model, its builds' prefix
    (`ep2:`, empty alone) and the hints file's folds it read."""

    project: Path
    game_dir: Path
    asset_archives: Any
    parses: list[tuple[str, FileParse]]
    image_defs: dict[str, Any]
    characters: dict[str, str]
    sources: dict[str, Any]
    scene_model: Any
    prefix: str
    folds: Any = None
    # Its place among several and the state it goes on from (_parse_one),
    # to read it again.
    n: int = 0
    carried: dict[str, Any] | None = None


def _parse_one(project: Path, args: argparse.Namespace, n: int = 0,
               carried: dict[str, Any] | None = None,
               adapter: str | None = None) -> _Parsed | None:
    """Parse one project (``n`` its place among several, 0 for one
    alone) up to its scene model; None (after saying why) when it has no
    script sources. The hints file's settings hold for every project,
    its entry state for the first, its answers, outcomes, versions
    dropped and branch rule for each by its sources, and ``carried``
    (the build it goes on from, parser.end_state) holds for what this
    one reads but never sets (docs/plan.md Phase 68 items 12 and 13).
    ``adapter`` in place of the hints file's (_walk_project's reading
    again without the hook engine's)."""
    game_dir = resolve_game_dir(project)
    asset_archives = AssetArchives(game_dir)
    hints = getattr(args, "hints", None) or hints_mod.Hints()
    prefix = f"ep{n}:" if n else ""
    folds = HintFolds(outcomes=hints.outcomes_for(prefix),
                      dropped=list(hints.versions_dropped),
                      branch_rule=hints.branch_rule == "pictures")
    parses, image_defs, characters, sources = parse_project(
        game_dir, args.files, statement_hook=args.statement_hook,
        setting_hints=hints.settings,
        entry_state=hints.state if n <= 1 else None,
        answers=hints.answers_for(prefix),
        carried=carried,
        hint_folds=folds if (folds.outcomes or folds.dropped
                             or folds.branch_rule) else None,
        hooks=hints.hooks if adapter is None else None)
    if not parses:
        print(f"kinetic-extract: {game_dir}: no .rpy or .rpyc source files"
              + (f" matching {args.files!r}" if args.files else ""),
              file=sys.stderr)
        return None
    # A timed choice's time-out, one more route of its menu (docs/plan.md
    # Phase 68 item 1b), before the menus are worded.
    add_timeouts(parses, args.label, args.base_language)
    # A roll's or a minigame's losing outcome dropped, the outcome that
    # moves the story on read (docs/plan.md Phase 68 item 11), before the
    # scene model and the hubs read the scenes.
    chance.settle(parses)
    # The scene model of a free-roam game (docs/plan.md Phase 68 item 8),
    # read from the game as written, before the hubs are laid out; it
    # changes nothing the walk reads.
    scene_model = scenes_mod.build_safely(parses)
    return _Parsed(project, game_dir, asset_archives, parses, image_defs,
                   characters, sources, scene_model, prefix, folds, n,
                   carried)


def _hook_world_kept(parses: list[tuple[str, FileParse]]) -> str | None:
    """Why the hook engine's world (docs/plan.md Phase 68 item 15) was
    kept, None when it was laid out or there is none."""
    for _rel, parsed in parses:
        for record in parsed.hubs:
            if record.get("hub") == hook_engine.WORLD \
                    and "layout" not in record:
                return str(record.get("kept", "kept"))
    return None


# How many lines a hook engine's world may place short of the scripts
# read as written and still be kept, beside a tenth of them.
_HOOK_SLACK = 10


def _hook_world_laid(parses: list[tuple[str, FileParse]]) -> bool:
    """Whether the hook engine's world was laid out."""
    return any(record.get("hub") == hook_engine.WORLD
               and "layout" in record
               for _rel, parsed in parses for record in parsed.hubs)


def hook_world_holds(mine: int, theirs: int) -> bool:
    """Whether a hook engine's world laid out, placing or dropping
    ``mine`` lines, is kept over the scripts read as written, placing
    ``theirs`` (docs/plan.md Phase 68 item 15c): not when it is short of
    them by more than a tenth (or a few lines), a world stuck early, its
    later scenes registered in scenes it cannot read. A few lines more as
    written are the build's stale scenes and the dead ends a world
    drops."""
    return theirs - mine <= max(_HOOK_SLACK, theirs // 10)


def dropped_lines(parses: list[tuple[str, FileParse]]) -> int:
    """How many say lines the hook engine's world drops."""
    return len({drop.get("line") for _rel, parsed in parses
                for record in parsed.hubs
                if record.get("hub") == hook_engine.WORLD
                for drop in record.get("dropped", [])})


def placed_lines(result: Any, parses: list[tuple[str, FileParse]]
                 ) -> int:
    """How many of the scripts' say lines a walk places."""
    says = {say.key for _rel, parsed in parses for say in parsed.say_lines}
    return len(says & set(coverage_mod.placed_ids(
        [r for r in result.items if not r.skipped], [])))


def _read_again(one: _Parsed, args: argparse.Namespace,
                hints: hints_mod.Hints, adapter: str | None
                ) -> tuple[_Parsed, Any]:
    """A project parsed afresh, its free-roam worlds laid out with
    ``hints`` and ``adapter``: it and its world's hints
    (hints.WorldHints)."""
    args = argparse.Namespace(**{**vars(args), "hints": hints})
    again = _parse_one(one.project, args, one.n, one.carried,
                       adapter=adapter)
    hints_mod.apply_classes(hints, again.scene_model)
    world = hints_mod.world_hints(hints, one.prefix, again.scene_model,
                                  again.parses)
    hubs_mod.unfold(again.parses, args.base_language, again.scene_model,
                    world)
    return again, world


def _note_worlds_kept(one: _Parsed, args: argparse.Namespace,
                      hints: hints_mod.Hints,
                      parses: list[tuple[str, FileParse]],
                      adapter: str | None) -> None:
    """Record in ``hints`` each world kept in ``parses`` that is laid out
    without the hints file's (docs/plan.md Phase 68 item 17b), and the
    hints that keep it: each one that alone, left out, lets it be laid
    out, or all of them when none does. The project is read again for
    this, only when it has a kept world and a hint that worlds read: once
    without those hints, then, when that lays a kept world out, once
    without each."""
    parts = hints.world_parts()
    kept = {record["source"]: record for _rel, parsed in parses
            for record in parsed.hubs if "layout" not in record}
    if not parts or not kept:
        return

    def laid_out(without: list[str]) -> set[str]:
        again, _world = _read_again(one, args, hints.without(without),
                                    adapter)
        return {record["source"] for _rel, parsed in again.parses
                for record in parsed.hubs if "layout" in record}

    without = laid_out(parts)
    lost = [source for source in kept if source in without]
    if not lost:
        return
    alone = {part: laid_out([part]) for part in parts} \
        if len(parts) > 1 else {}
    for source in lost:
        hints.note_kept(kept[source], [part for part in parts
                                       if source in alone.get(part, ())]
                        or parts, one.prefix)


def _walk_project(one: _Parsed, args: argparse.Namespace) -> _Episode:
    """Walk one parsed project (_parse_one): its free-roam worlds laid
    out with the hints file's (docs/plan.md Phase 68 item 13), then the
    story."""
    project, game_dir, asset_archives = (one.project, one.game_dir,
                                         one.asset_archives)
    parses, image_defs, characters, sources = (one.parses, one.image_defs,
                                               one.characters, one.sources)
    scene_model = one.scene_model
    hints = getattr(args, "hints", None) or hints_mod.Hints()
    world = hints_mod.world_hints(hints, one.prefix, scene_model, parses)
    for read in sources.get("adapter", []):
        # A function the hints file names that this build does not have.
        said = read.get("hookEngine", "")
        if said.startswith(hook_engine.NOT_FOUND):
            print("kinetic-extract: warning: --hints: hooks: "
                  + (f"{one.prefix} " if one.prefix else "")
                  + said.removeprefix(hook_engine.NOT_FOUND)
                  + "; they are read as written", file=sys.stderr)
    # The adapter the scripts end up read with, None the hints file's.
    adapter: str | None = None
    if adapters.named(hints.adapter).unfold:
        # Literal screen hubs unfolded into ordinary story (docs/plan.md
        # Phase 68 item 7), before the menus and chains are worded.
        hubs_mod.unfold(parses, args.base_language, scene_model, world)
        kept = _hook_world_kept(parses) \
            if hints.adapter == hook_engine.NAME else None
        if kept is not None:
            # A hook engine's world the hub stage keeps (docs/plan.md
            # Phase 68 item 15) is no better read than the scripts as
            # written: read again so, the record saying why.
            read = sources["adapter"][0]
            adapter = "none"
            again, world = _read_again(one, args, hints, adapter)
            parses, image_defs, characters, sources = (
                again.parses, again.image_defs, again.characters,
                again.sources)
            scene_model = again.scene_model
            sources["adapter"] = [{
                "name": hook_engine.NAME,
                "hookEngine": f"found, not used: its world was kept "
                              f"({kept}); the scripts are read as written",
                **{k: read[k] for k in ("scenes", "autoruns", "buttons",
                                        "notRead", "notReadCount")
                   if k in read}}]
    implicit = ImplicitImages(game_dir, asset_archives)
    audio_files = AudioFiles(game_dir, asset_archives)

    def walk(parses: list[tuple[str, FileParse]], image_defs: Any,
             characters: Any, world: Any) -> tuple[Any, Any, Any, Any]:
        hints_mod.mark_dropped(world, parses)
        hints_mod.mark_versions(hints, parses)
        # Labels called again, copied for each call (docs/plan.md Phase 69
        # item 9), before their menus and chains are worded.
        called_again.expand(parses, args.label, args.also_label)
        # The if chains' kinds and words, before the walk lays them out.
        conditions.prepare(parses, args.base_language,
                           args.condition_names, args.label)
        # The voice files config.auto_voice names (docs/plan.md Phase 63
        # item 11), by each line's translation identifier.
        auto, auto_setting, auto_problem = auto_voice_mod.auto_voice_for(
            parses, game_dir, audio_files, args.files, args.auto_voice)
        result = build_timeline(
            parses, image_defs, characters, game_dir,
            start_label=args.label, max_items=args.max_items,
            asset_lookup=asset_archives.lookup,
            implicit_lookup=implicit.lookup, audio_files=audio_files,
            also_labels=args.also_label,
            include_unreached=args.include_unreached,
            automatic_names=implicit.automatic_names,
            given_values=args.values, auto_voice=auto,
            picture_probe=sprites.PictureProbe(args.decoder),
            game_size=((args.width, args.height)
                       if args.width and args.height else None))
        return result, auto, auto_setting, auto_problem

    result, auto, auto_setting, auto_problem = walk(
        parses, image_defs, characters, world)
    if hints.adapter == hook_engine.NAME and _hook_world_laid(parses):
        # A hook engine's world laid out (docs/plan.md Phase 68 item 15c)
        # is kept only where it places (or drops) about the lines the
        # scripts read as written place: both are walked, the record
        # saying how many each placed.
        again, world_again = _read_again(one, args, hints, "none")
        walked = walk(again.parses, again.image_defs, again.characters,
                      world_again)
        # The world's lines are those it places and those it drops (a
        # refusal, a repeat: shown in the scene that plays instead).
        mine = placed_lines(result, parses) + dropped_lines(parses)
        theirs = placed_lines(walked[0], again.parses)
        read = sources["adapter"][0]
        if not hook_world_holds(mine, theirs):
            parses, image_defs, characters, sources = (
                again.parses, again.image_defs, again.characters,
                again.sources)
            scene_model, world = again.scene_model, world_again
            adapter = "none"
            result, auto, auto_setting, auto_problem = walked
            sources["adapter"] = [{
                "name": hook_engine.NAME,
                "hookEngine": f"found, not used: its world places or "
                              f"drops {mine} lines, the scripts as written "
                              f"place {theirs}; the scripts are read as "
                              f"written",
                **{k: read[k] for k in ("scenes", "autoruns", "buttons",
                                        "notRead", "notReadCount")
                   if k in read}}]
        else:
            read["linesPlacedOrDropped"] = mine
            read["linesPlacedAsWritten"] = theirs
    if adapters.named(hints.adapter).unfold:
        _note_worlds_kept(one, args, hints, parses, adapter)
    if auto_problem is not None:
        # A pattern not used (not a literal string, or not fillable).
        auto_problem[0].reports.append(auto_problem[1])
    if asset_archives.failed:
        sources.setdefault("rpaFailed", []).extend(asset_archives.failed)
    # A menu's caption line kept off the items until the CLI withdraws
    # its decision (lay_out_withdrawn_captions) is translated as a line.
    captions = [cand["caption_line"] for cand in result.branch_candidates
                if cand.get("caption_line") is not None]
    translations = (read_project(game_dir, result.items + captions,
                                 args.language_map,
                                 args.base_language or DEFAULT_LANGUAGE,
                                 args.files,
                                 [record for _rel, parsed in parses
                                  for record in parsed.menus],
                                 args.statement_hook)
                    if args.translations else None)
    if translations is not None:
        _dictionary_translations(translations, sources, result.items,
                                 args.language_map,
                                 args.base_language or DEFAULT_LANGUAGE)
    return _Episode(project, game_dir, parses, sources, result,
                    translations, auto, auto_setting, scene_model,
                    world=world)


def _identity_configs(episode: _Episode,
                      files: str | None) -> list[dict[str, str]]:
    """The config settings a project's story id, title and version
    derive from."""
    configs = [parsed.config for _rel, parsed in episode.parses]
    if files and not all(any(setting in c for c in configs)
                         for setting in ("save_directory", "name",
                                         "version")):
        # A slice's identity, name and release are the whole game's: read
        # the settings file the --files glob left out.
        options, _i, _c, _s = parse_project(episode.game_dir, "options.rpy")
        configs += [parsed.config for _rel, parsed in options]
    return configs


def prefix_id(prefix: str, value: str) -> str:
    """`value` with `prefix`, within the 64-character id limit: a long id
    loses characters from before its last `-` part (the item counter or
    menu line), so ids unique within an episode stay unique."""
    full = prefix + value
    if len(full) <= ID_MAX:
        return full
    head, sep, tail = value.rpartition("-")
    if not sep or len(tail) + 1 >= ID_MAX - len(prefix):
        return full[:ID_MAX]
    return (prefix + head)[:ID_MAX - len(tail) - 1] + "-" + tail


def _mark_episode(n: int, episode: _Episode) -> None:
    """Make project `n`'s walk its own part of a several-project game:
    ids get ``epN-``, source names ``epN:``, media sources (items' and
    audio tracks') ``project``."""
    tag = f"ep{n}"
    tracks = episode.result.audio_tracks
    new_id = {old: prefix_id(f"{tag}-", old) for old in tracks}
    episode.result.audio_tracks = {
        new_id[old]: replace(track, id=new_id[old], source=replace(
            track.source,
            source_ref={**track.source.source_ref, "project": n}))
        for old, track in tracks.items()}
    episode.result.repeats = {
        prefix_id(f"{tag}-", name): {
            **one, "of": prefix_id(f"{tag}-", one["of"])}
        for name, one in episode.result.repeats.items()}
    for record in episode.result.items:
        record.item["id"] = prefix_id(f"{tag}-", record.item["id"])
        if record.audio:
            record.audio = rename_tracks(record.audio, new_id)
        # An animation's frame sounds (Phase 61 item 5), and its animated
        # layers' (Phase 65 item 9).
        for one in sounding_records(record):
            sounds = one.item.get("frameSounds")
            if isinstance(sounds, list):
                one.item["frameSounds"] = [
                    None if entry is None else [new_id[t] for t in entry]
                    for entry in sounds]
        record.source = f"{tag}:{record.source}"
        for media in [record, *record.frames,
                      *(one for layer in record.layer_parts
                        for one in layer.pictures())]:
            if media.source_ref is not None:
                media.source_ref = {**media.source_ref, "project": n}
    for cand in episode.result.branch_candidates:
        for picture in cand.get("pictures") or []:
            # A screen choice's button picture (Phase 61 item 8).
            if picture is not None and picture.source_ref is not None:
                picture.source = f"{tag}:{picture.source}"
                picture.source_ref = {**picture.source_ref, "project": n}
        # A menu's caption line kept off the items (item 9o3e).
        line = cand.get("caption_line")
        if line is not None:
            line.source = f"{tag}:{line.source}"
            if line.audio:
                # The voice before the menu (item 9o3f).
                line.audio = rename_tracks(line.audio, new_id)
            for media in [line, *line.frames]:
                if media.source_ref is not None:
                    media.source_ref = {**media.source_ref, "project": n}
    for logged in episode.result.audio_log:
        # The audio a withdrawn decision's copies are rebuilt from.
        if logged.base:
            logged.base = rename_tracks(logged.base, new_id)
        logged.pieces = [(copy, alone, rename_tracks(audio, new_id))
                         for copy, alone, audio in logged.pieces]
    walk = episode.result.walk
    for entry in (walk.get("labelsUnreached", []) + walk.get(
            "callsNotRepeated", []) + walk.get("notFollowed", [])
            + walk.get("dynamic", []) + walk.get("appendedUnreached", [])):
        entry["source"] = f"{tag}:{entry['source']}"
    if "scriptsUnreached" in walk:
        walk["scriptsUnreached"] = [f"{tag}:{rel}"
                                    for rel in walk["scriptsUnreached"]]
    for _rel, parsed in episode.parses:
        for report in parsed.reports:
            report.source = f"{tag}:{report.source}"
        for menu in parsed.menus:
            menu.source = f"{tag}:{menu.source}"
            menu.decision_id = prefix_id(f"{tag}-", menu.decision_id)
    episode.parses = [(f"{tag}:{rel}", parsed)
                      for rel, parsed in episode.parses]
    episode.sources = {
        key: [f"{tag}:{v}" if isinstance(v, str) else {**v, "project": n}
              for v in values]
        for key, values in episode.sources.items()}


def _join_results(results: list[TimelineResult]) -> TimelineResult:
    """The walks of several projects as one, in order (one result is
    returned as it is)."""
    if len(results) == 1:
        return results[0]
    joined = TimelineResult()
    copies: dict[int, dict[str, Any]] = {}
    for result in results:
        offset = len(joined.items)
        joined.items += result.items
        joined.source_images += result.source_images
        joined.decoded_sizes += result.decoded_sizes
        joined.audio_tracks |= result.audio_tracks
        joined.repeats |= result.repeats
        joined.audio_log += result.audio_log
        joined.transitions.add(result.transitions)
        joined.sprites_placed += result.sprites_placed
        for kind, count in result.sprites_left_out.items():
            joined.sprites_left_out[kind] = \
                joined.sprites_left_out.get(kind, 0) + count
        for kind, count in result.transforms_not_applied.items():
            joined.transforms_not_applied[kind] = \
                joined.transforms_not_applied.get(kind, 0) + count
        for kind, count in result.motion_statements.items():
            joined.motion_statements[kind] = \
                joined.motion_statements.get(kind, 0) + count
        joined.screen_size = joined.screen_size or result.screen_size
        for cand in result.branch_candidates:
            copies[id(cand)] = {
                **cand,
                "after_idx": cand["after_idx"] + offset,
                "continue_idx": (None if cand.get("continue_idx") is None
                                 else cand["continue_idx"] + offset),
                "route_spans": [(label, start + offset, end + offset)
                                for label, start, end in cand["route_spans"]],
                "shared": [{**span, "start": span["start"] + offset,
                            "end": span["end"] + offset}
                           for span in cand.get("shared", [])],
            }
            joined.branch_candidates.append(copies[id(cand)])
    for cand in joined.branch_candidates:
        if "joins_with" in cand:
            cand["joins_with"] = copies[id(cand["joins_with"])]
        if cand.get("follows") is not None:
            cand["follows"] = copies[id(cand["follows"])]
        if cand.get("follows_nested"):
            # The menus a `when` path goes through (Phase 61 item 11).
            cand["follows_nested"] = {
                path: copies[id(inner)]
                for path, inner in cand["follows_nested"].items()}
    remapped: set[int] = set()
    for entry in joined.audio_log:
        for copy, _alone, _audio in entry.pieces:
            if copy is not None and id(copy) not in remapped:
                remapped.add(id(copy))
                copy.through = [copies[id(cand)] for cand in copy.through]
    return joined


def _join_sources(all_sources: list[dict[str, Any]],
                  several: bool) -> dict[str, Any]:
    """The projects' script-source provenance lists, concatenated."""
    if not several:
        return all_sources[0]
    joined: dict[str, Any] = {}
    for sources in all_sources:
        for key, values in sources.items():
            joined.setdefault(key, []).extend(values)
    return joined
