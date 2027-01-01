"""Ren'Py auto-voice files (docs/plan.md Phase 63 item 11;
docs/extracting.md, "Auto-voice files").

A game may set ``config.auto_voice`` to a pattern such as
``"voice/{id}.ogg"``. For each line with no ``voice`` statement of its
own, Ren'Py fills it with the line's translation identifier and plays
that file when it exists (renpy/common/00voice.rpy, ``VoiceInfo``):

- a string pattern is filled with ``pattern.format(id=identifier)``; a
  function is called with the identifier (not followed here: a pattern
  that is not a literal string is reported and unused, as is one whose
  ``format`` fails, a field other than ``id`` say);
- the identifiers tried are the line's own, then its alternate (a line
  under a label starting with ``_``); the first file
  ``renpy.loadable(fn, directory="audio")`` finds wins, so ``fn`` and
  then ``audio/fn``, loose or in an archive (audio_cues.AudioFiles);
- ``config.voice_filename_format`` is not applied to it;
- an explicit ``voice`` statement for the line wins, whether or not its
  file exists (``_voice.play`` is set); ``voice sustain`` sets no file,
  so a line after it takes its auto-voice file.

The identifiers are the converter's own (kinetic_extract.translations,
Phase 56), computed from the scripts the walk reads. The cue walker
(audio_cues.CueWalker) asks ``AutoVoice.voice_for`` for each line with
no voice waiting, so the file becomes the item's ``audio.voice`` track
exactly as a ``voice`` statement's does, and ships with the other
tracks.

Per language, Ren'Py's loader tries ``tl/<language>/<name>`` before
``<name>`` (renpy/loader.py ``get_prefixes``): a replacement there for a
line's file is that language's recording, shipped into ``media/`` and
written to the language file's ``voice`` table (``ship_language_voices``),
for an item the language file gives text. A line whose file the
language does not replace plays the base file under the translation
(the language file's ``keepOriginalVoice``, kinetic_extract.translations).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .assets import run_asset_pass
from .audio_cues import AudioFiles, AudioSource, fresh_track_id
from .decoders import Decoder
from .parser import AutoVoiceSetting, FileParse, Report
from .rpa import RpaError, extract_cached
from .timeline import ItemRecord
from .translations import (Group, LanguageStats, ProjectTranslations,
                           project_groups, replacement_key)

__all__ = ["AutoVoice", "Candidate", "Counts", "auto_voice_for",
           "count", "ledger_section", "setting", "ship_language_voices",
           "summary_lines", "with_voice"]

NOT_LITERAL = ("config.auto_voice is not a literal string (a function or "
               "a computed name): auto-voice files not used")
NOT_FILLED = ("config.auto_voice cannot be filled with a line's "
              "identifier ({error}): auto-voice files not used")
EXAMPLES_MAX = 5
# renpy.loadable(fn, directory="audio") tries the name, then under audio/.
AUDIO_DIRECTORY = "audio/"


def setting(parses: list[tuple[str, FileParse]]) -> AutoVoiceSetting | None:
    """The game's `config.auto_voice`: the last assignment in the parsed
    files, in their order; None when no file assigns it."""
    found = [parsed.auto_voice for _rel, parsed in parses
             if parsed.auto_voice is not None]
    return found[-1] if found else None


def _say_explicit(group: Group) -> bool:
    """Whether a `voice` statement (not `voice sustain`) is among the
    statements Ren'Py groups with the line."""
    for code in group.codes[:-1]:
        words = code.split()
        if words[:1] == ["voice"] and words[1:] != ["sustain"]:
            return True
    return False


@dataclass
class Candidate:
    """One line the walk asked about: its record, the file names its
    identifiers fill the pattern to (first first), the base file found
    (None when none), and ``state``: ``"file"`` (a base file found),
    ``"missing"``, ``"explicit"`` (a `voice` statement of its own) or
    ``"no identifier"`` (its say statement names no group, as a line of
    a compiled-only script)."""

    record: ItemRecord
    names: list[str]
    state: str
    source: AudioSource | None = None


class AutoVoice:
    """One project's auto-voice: its pattern, the identifiers of its
    say statements, its audio files and the lines asked about."""

    def __init__(self, pattern: str, setting_: AutoVoiceSetting,
                 groups: list[Group], files: AudioFiles,
                 written: Callable[[str], str] = str) -> None:
        self.pattern = pattern
        self.setting = setting_
        self.files = files
        # A line's place as the script has it (kinetic_extract.called_again).
        self.written = written
        self._groups: dict[str, Group] = {}
        for group in groups:
            # Each say statement of a group of the game's own say
            # statements plays the group's file, as in Ren'Py.
            for source in group.say_sources():
                self._groups.setdefault(source, group)
        self.candidates: dict[int, Candidate] = {}

    def names(self, group: Group) -> list[str]:
        """The file names the line's identifiers fill the pattern to."""
        ids = [group.identifier] + ([group.alternate] if group.alternate
                                    else [])
        return list(dict.fromkeys(_normal(self.pattern.format(id=i))
                                  for i in ids))

    def voice_for(self, record: ItemRecord) -> AudioSource | None:
        """The base file of a line with no voice statement waiting in the
        walk, recorded as a candidate; None when it has none."""
        source = record.text_parts[0][0] if record.text_parts \
            else record.text_source
        if (source is None or record.converter_phrase is not None
                or source in record.string_sources):
            # The converter's own line, or one made of a menu's choice or
            # caption text: no say statement's.
            return None
        group = self._groups.get(self.written(source))
        if group is None:
            self.candidates[id(record)] = Candidate(record, [],
                                                    "no identifier")
            return None
        if _say_explicit(group):
            self.candidates[id(record)] = Candidate(record, [], "explicit")
            return None
        names = self.names(group)
        found = next((hit for name in names
                      if (hit := self.files.find(name)) is not None), None)
        self.candidates[id(record)] = Candidate(
            record, names, "missing" if found is None else "file", found)
        return found

    def explicit(self, record: ItemRecord) -> None:
        """A line the walk gave a voice statement of its own."""
        self.candidates[id(record)] = Candidate(record, [], "explicit")

    def language_file(self, cand: Candidate,
                      replacements: dict[str, Any]) -> Any:
        """The replacement under a language's tl/ the loader opens for
        the line's file in that language (``replacements``:
        translations.LanguageRead.replacements), None when it opens the
        base file or none: each name in turn, ``tl/<language>/<path>``
        before ``<path>``, for the name and then under audio/."""
        for name in cand.names:
            for path in (name, AUDIO_DIRECTORY + name):
                hit = replacements.get(replacement_key(path))
                if hit is not None:
                    return hit
                if self.files.find_at(path) is not None:
                    return None
        return None


def _normal(name: str) -> str:
    return re.sub(r"/+", "/", name).lstrip("/")


def auto_voice_for(parses: list[tuple[str, FileParse]], game_dir: Path,
                   files: AudioFiles, files_glob: str | None,
                   enabled: bool
                   ) -> tuple[AutoVoice | None, AutoVoiceSetting | None,
                              tuple[FileParse, Report] | None]:
    """(the project's AutoVoice, or None when it has no usable pattern or
    `enabled` is False; its `config.auto_voice` setting; the report, with
    the file it belongs to, of a pattern that is not a literal string or
    cannot be filled, for the caller to add once the walk has dropped
    the reports of labels it does not reach)."""
    found = setting(parses)
    if found is None or not enabled or (found.literal and not found.value):
        return None, found, None
    parsed = next(p for _rel, p in parses if p.auto_voice is found)
    if not found.literal:
        return None, found, (parsed, Report(found.source, found.statement,
                                            NOT_LITERAL))
    assert found.value is not None
    try:
        found.value.format(id="x")
    except (KeyError, IndexError, ValueError, AttributeError) as exc:
        return None, found, (parsed, Report(
            found.source, found.statement, NOT_FILLED.format(error=exc)))
    return AutoVoice(found.value, found,
                     project_groups(game_dir, files_glob), files,
                     parses[0][1].again.written if parses[0][1].again
                     else str), found, None


# --------------------------------------------------------------------------
# Counting
# --------------------------------------------------------------------------

@dataclass
class Counts:
    """One language's lines (the base's under ``base``): ``lines`` asked
    about with no voice statement of their own and an identifier,
    ``matched`` of them given a recording (``own``: the language's own
    replacement), ``missing`` with no file, ``notShipped`` whose file did
    not ship (silent or unreadable), ``untranslated`` (a language's own
    file for a line its file gives no text, so it would never play), and
    for the base the lines with a voice statement of their own
    (``explicit``) and those with no identifier; a few missing files
    with their items (``missingExamples``)."""

    lines: int = 0
    matched: int = 0
    own: int = 0
    missing: int = 0
    notShipped: int = 0
    untranslated: int = 0
    explicit: int = 0
    noIdentifier: int = 0
    missingExamples: list[str] = field(default_factory=list)

    def miss(self, cand: Candidate) -> None:
        self.missing += 1
        if len(self.missingExamples) < EXAMPLES_MAX:
            self.missingExamples.append(
                f"{cand.names[0]} ({cand.record.item['id']})")


def _shown(cands: list[Candidate], kept: set[int]) -> list[Candidate]:
    return [c for c in cands if id(c.record) in kept
            and not c.record.skipped]


def count(projects: list[AutoVoice], kept: set[int]) -> Counts:
    """The base counts over the lines the folder shows (``kept``: ids of
    the item records in the manifest), once the tracks shipped."""
    counts = Counts()
    for auto in projects:
        for cand in _shown(list(auto.candidates.values()), kept):
            if cand.state == "explicit":
                counts.explicit += 1
                continue
            if cand.state == "no identifier":
                counts.noIdentifier += 1
                continue
            counts.lines += 1
            audio = cand.record.item.get("audio")
            if isinstance(audio, dict) and audio.get("voice"):
                counts.matched += 1
            elif cand.state == "file":
                counts.notShipped += 1
            else:
                counts.miss(cand)
    return counts


# --------------------------------------------------------------------------
# Each language's own recordings
# --------------------------------------------------------------------------

def _file_path(f: Any) -> Path | None:
    """The file holding a replacement's bytes (loose, or the archive
    member extracted to the shared cache); None when unreadable."""
    if f.path is not None:
        return f.path if f.path.is_file() else None
    try:
        return extract_cached(f.archive, f.member)
    except (RpaError, OSError):
        return None


def ship_language_voices(projects: list[tuple[int, AutoVoice,
                                              ProjectTranslations]],
                         lang_files: list[dict[str, Any]],
                         stats: dict[str, LanguageStats],
                         kept: set[int], out_dir: Path,
                         tools: dict[str, Any], decoders: list[Decoder],
                         media: dict[str, dict[str, Any]], cache: Any,
                         several: bool,
                         ) -> tuple[dict[str, dict[str, Any]],
                                    dict[str, Counts],
                                    dict[str, dict[str, Any]],
                                    dict[str, dict[str, Any]]]:
    """Ship each language's own recordings of the auto-voiced lines the
    folder shows (``kept``) and count every language with a file
    (``lang_files``). ``projects`` pairs each project's number with its
    AutoVoice and translations. Returns (tag -> its ``voice`` table, tag
    -> its Counts, tag -> track id -> its ledger entry, the ledger
    ``media`` with the recordings added). A shipped replacement leaves
    the language's ``not_shipped`` sounds and counts as a voice line
    shipped (LanguageStats.voices_shipped)."""
    texts = {d["language"]: set((d.get("items") or {})) for d in lang_files}
    counts = {tag: Counts() for tag in sorted(texts)}
    # (project, tag, candidate, replacement, where) of each own recording
    # to ship.
    wanted: list[tuple[int, str, Candidate, Any, str]] = []
    for n, auto, translations in projects:
        cands = [c for c in _shown(list(auto.candidates.values()), kept)
                 if c.state in ("file", "missing")]
        for tag, c in counts.items():
            replacements = translations.replacements.get(tag, {})
            for cand in cands:
                c.lines += 1
                hit = auto.language_file(cand, replacements)
                item_id = cand.record.item["id"]
                if hit is not None and item_id in texts[tag]:
                    where = f"ep{n}:{hit.rel}" if several else hit.rel
                    wanted.append((n, tag, cand, hit, where))
                    continue
                if hit is not None:
                    c.untranslated += 1
                audio = cand.record.item.get("audio")
                if isinstance(audio, dict) and audio.get("voice"):
                    c.matched += 1
                elif cand.state == "file":
                    c.notShipped += 1
                else:
                    c.miss(cand)
    tables: dict[str, dict[str, Any]] = {}
    ledger: dict[str, dict[str, Any]] = {}
    if not wanted:
        return tables, counts, ledger, media
    records: dict[str, ItemRecord] = {}
    for n, tag, _cand, hit, where in wanted:
        if where in records:
            continue
        path = _file_path(hit)
        ref = ({"path": hit.rel} if hit.path is not None else
               {"archive": f"game/{hit.archive.path.name}",
                "member": hit.member})
        if several:
            ref["project"] = n
        records[where] = ItemRecord(
            item={"id": f"{tag}-voice-{len(records) + 1}", "type": "audio"},
            source=where, asset=hit.rel, asset_abs=path, source_ref=ref)
    _skipped, media = run_asset_pass(
        [r for r in records.values() if r.asset_abs is not None], out_dir,
        tools, decoders, media=media, cache=cache)
    track_of: dict[tuple[str, str], str] = {}
    for _n, tag, cand, hit, where in wanted:
        rec, c, s = records[where], counts[tag], stats.get(tag)
        file = rec.asset_meta.get("file")
        if rec.asset_abs is None or rec.skipped or file is None:
            c.notShipped += 1
            continue
        table = tables.setdefault(tag, {"tracks": {}, "items": {}})
        track_id = track_of.get((tag, where))
        if track_id is None:
            stem = Path(hit.rel.rsplit("!", 1)[-1]).stem
            track_id = fresh_track_id(stem, table["tracks"])
            track_of[tag, where] = track_id
            table["tracks"][track_id] = {
                "file": file, "durationSeconds": rec.item["durationSeconds"]}
            ledger.setdefault(tag, {})[track_id] = {
                "asset": hit.rel if not several else where,
                "decision": rec.asset_meta.get("decision"), "file": file}
            if s is not None:
                sounds = s.not_shipped.get("sounds", [])
                if where in sounds:
                    sounds.remove(where)
                    if not sounds:
                        del s.not_shipped["sounds"]
                s.voices_shipped += 1
        table["items"][cand.record.item["id"]] = track_id
        c.matched += 1
        c.own += 1
    return tables, counts, ledger, media


def with_voice(data: dict[str, Any], voice: dict[str, Any] | None
               ) -> dict[str, Any]:
    """Language file `data` with its ``voice`` table, before
    ``keepOriginalVoice`` as the schema orders them."""
    if not voice:
        return data
    head = {k: v for k, v in data.items() if k != "keepOriginalVoice"}
    tail = {k: v for k, v in data.items() if k not in head}
    return {**head, "voice": {"tracks": dict(sorted(voice["tracks"].items())),
                              "items": voice["items"]}, **tail}


# --------------------------------------------------------------------------
# The ledger and the summary
# --------------------------------------------------------------------------

def ledger_section(found: AutoVoiceSetting, enabled: bool, used: bool,
                   base: Counts | None, languages: dict[str, Counts],
                   tracks: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """The build ledger's ``autoVoice``: the pattern and where it is set,
    whether it was used (``off`` with --no-auto-voice, ``notLiteral``,
    ``notFilled``) and, when used, the base's and each language's counts
    with the language's own tracks."""
    out: dict[str, Any] = {"pattern": found.value if found.literal
                           else None, "source": found.source,
                           "statement": found.statement}
    if not enabled:
        out["used"] = "off"
        return out
    if not used:
        out["used"] = "notLiteral" if not found.literal else "notFilled"
        return out
    out["used"] = True
    if base is not None:
        out["base"] = _counts_record(base, base=True)
    out["languages"] = {
        tag: {**_counts_record(c), **({"tracks": tracks[tag]}
                                      if tag in tracks else {})}
        for tag, c in sorted(languages.items())}
    return out


def _counts_record(c: Counts, base: bool = False) -> dict[str, Any]:
    keys = (("lines", "matched", "missing", "notShipped", "explicit",
             "noIdentifier") if base else
            ("lines", "matched", "own", "missing", "notShipped",
             "untranslated"))
    return {**{k: getattr(c, k) for k in keys},
            "missingExamples": list(c.missingExamples)}


def summary_lines(found: AutoVoiceSetting | None, enabled: bool,
                  used: bool, base: Counts | None,
                  languages: dict[str, Counts]) -> list[str]:
    """kinetic-extract's summary lines about auto-voice files: none for a
    game without `config.auto_voice`."""
    if found is None or (found.literal and not found.value):
        return []
    where = f"config.auto_voice at {found.source}"
    if not enabled:
        return [f"auto-voice: {where}: off (--no-auto-voice)"]
    if not used or base is None:
        return [f"auto-voice: {where}: not used (see the report below)"]
    pattern = json.dumps(found.value, ensure_ascii=False)
    lines = [f"auto-voice: {pattern} ({found.source}): "
             f"{base.matched} of {base.lines} lines matched, "
             f"{base.missing} missing"
             + (f", {base.notShipped} not shipped" if base.notShipped
                else "")
             + f"; lines with a voice statement of their own "
             f"{base.explicit}"
             + (f", lines with no identifier {base.noIdentifier}"
                if base.noIdentifier else "")]
    for tag, c in sorted(languages.items()):
        lines.append(
            f"  {tag}: {c.matched} of {c.lines} lines matched "
            f"({c.own} own recordings), {c.missing} missing"
            + (f", {c.notShipped} not shipped" if c.notShipped else "")
            + (f", own recordings of untranslated lines {c.untranslated}"
               if c.untranslated else ""))
    if base.missingExamples:
        lines.append("  missing: " + ", ".join(base.missingExamples)
                     + (" ..." if base.missing > len(base.missingExamples)
                        else ""))
    return lines

