"""Per-language pictures from a Ren'Py game's translations (docs/plan.md
Phase 61 item 6; docs/extracting.md, "Translations").

Ren'Py's loader opens ``tl/<language>/<path>`` in place of ``<path>``
under game/ while that language is chosen (``renpy.loader``'s
``get_prefixes``: each search prefix is tried under
``tl/<language>/`` first; a name is matched lower case, NFC, among the
loose files and every archive's members). So a translation replaces any
file: a picture, a movie, a sound.

The folder replaces pictures only (docs/content-format.md, "Per-language
pictures"). For each picture the manifest shows (an image item's file,
an animation frame, a layer's picture on any item) whose source a
language's tl/ folder replaces at the same path under game/, the
replacement ships through the same asset pass as the base picture, into
``lang/<tag>/media/``, and the language file's ``files`` maps the base
picture's shipped path to it. A layer is drawn in its box, so a layer
picture and its copies are cut to one box holding the visible pixels of
all of them (docs/plan.md Phase 65 item 5): ``mark_layer_copies`` gives
each layer picture its copies before the asset pass, which cuts it to
that box (``ItemRecord.trim_box``), and each copy ships cut to the same
box. A
replacement whose bytes are the base picture's is not shipped (the
language shows the base's). Every other replacement file is counted by
kind (a video, a sound, a picture no shipped picture is, any other
file, one unreadable, any of a language that gets no language file,
and, of several projects, one replacing a picture
an earlier project's replacement already replaces) with its path, for
the summary and the build ledger.

The replacement is found as the loader finds it (docs/plan.md Phase 61
item 6b): by the name the script or image definition wrote, which the
timeline keeps for each file it found (``TimelineResult.loader_names``).
``load(name)`` tries, for each of ``config.search_prefixes`` (default
``[""]``; an older Ren'Py's ``["", "images/"]``) and then the
``images/`` directory an image is loaded with,
``tl/<language>/<prefix><name>`` and then ``<prefix><name>``, and stops
at the first file found. So a script naming ``x.png`` that plays
``images/x.png`` is replaced by ``tl/<language>/x.png``, else by
``tl/<language>/images/x.png``; one naming ``images/x.png`` only by the
latter. An image Ren'Py defines from the images directory loads by its
path (``renpy.image(base, fn)`` in ``00images.rpy``), as does a picture
the converter found by no name it kept: its replacement is the one at
its own path. A replacement no shipped picture reaches first is counted
with the pictures nothing shows.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import folder_model
from .assets import run_asset_pass
from .audio_cues import AUDIO_NAME_EXTS
from .decoders import Decoder
from .media import IMAGE_EXTS, VIDEO_EXTS
from .rpa import RpaError, extract_cached
from .timeline import ItemRecord
from .translations import (LanguageStats, ProjectTranslations,
                           replacement_key)


# The folder an image is loaded from after the search prefixes
# (``renpy.display.im`` loads with ``directory="images"``).
IMAGES_DIRECTORY = "images/"
# Ren'Py's ``config.search_prefixes``.
DEFAULT_SEARCH_PREFIXES = [""]


@dataclass
class Lookups:
    """How one project's pictures were looked up: the names each file
    was found by (``TimelineResult.loader_names``) and the game's
    ``config.search_prefixes``."""

    names: dict[str, list[str]] = field(default_factory=dict)
    prefixes: list[str] = field(
        default_factory=lambda: list(DEFAULT_SEARCH_PREFIXES))


@dataclass
class _Base:
    """The shipped pictures one source file under game/ became, the file
    holding its bytes, and the replacement paths Ren'Py's loader tries
    for it, first first (replacement_key form)."""

    asset_abs: Path | None
    candidates: list[str]
    shipped: list[str] = field(default_factory=list)
    # The shipped pictures route pictures ship as, trimmed to their
    # visible pixels (docs/plan.md Phase 63 item 10), and those other
    # pictures ship as: a replacement of a picture only a route shows is
    # trimmed by the same rule (one a story picture shows too, having
    # no transparent margin, is not).
    trimmed: set[str] = field(default_factory=set)
    plain: set[str] = field(default_factory=set)
    # The shipped layer pictures cut to a box their copies share
    # (Phase 65 item 5): shipped path -> the box and the picture's size.
    boxed: dict[str, tuple[Any, ...]] = field(default_factory=dict)


def search_prefixes(parses: list[tuple[str, Any]]) -> list[str]:
    """A project's ``config.search_prefixes``: the last literal list the
    parsed files assign, in file order, else Ren'Py's default."""
    found = [parsed.search_prefixes for _rel, parsed in parses
             if parsed.search_prefixes is not None]
    return list(found[-1]) if found else list(DEFAULT_SEARCH_PREFIXES)


def replacement_candidates(names: list[str], found: str,
                           prefixes: list[str]) -> list[str]:
    """The paths under ``tl/<language>/`` Ren'Py's loader tries, in
    order, for a file found at ``found`` under game/ by each of `names`
    (renpy/loader.py ``load`` over ``get_prefixes(directory="images")``:
    ``tl/<language>/<prefix><name>`` then ``<prefix><name>`` for each
    search prefix and then the images directory, up to the prefix the
    file is found at); each name's in turn, without repeats. A name that
    does not lead to ``found``, or none, gives ``found`` itself."""
    target = replacement_key(found)
    out: list[str] = []
    for name in names:
        tried: list[str] = []
        for prefix in [*prefixes, IMAGES_DIRECTORY]:
            path = prefix + name
            tried.append(path)
            if replacement_key(path) == target:
                out += [p for p in tried if p not in out]
                break
    return out or [found]


def _source_path(ref: dict[str, Any] | None) -> str | None:
    """The path under game/ a source ref names (an archive member's key
    is one), or None."""
    if not ref:
        return None
    if "member" in ref:
        return ref["member"]
    path = ref.get("path")
    if isinstance(path, str) and path.startswith("game/"):
        return path[len("game/"):]
    return None


def layer_records(record: ItemRecord) -> list[ItemRecord]:
    """The records of an item's layer pictures, in drawing order: an
    animated layer's frames and the layers a layer holds included
    (docs/plan.md Phase 65 item 8)."""
    return [one for layer in record.layer_parts for one in layer.pictures()]


def _picture_records(records: list[ItemRecord]):
    """(record, whether it is a layer's) for every picture shipped from a
    game file: image items, animation frames and layer pictures, not a
    generated still or a held video's."""
    for record in records:
        for media, layer in ((record, False),
                             *((frame, False) for frame in record.frames),
                             *((part, True)
                               for part in layer_records(record))):
            if (media.skipped or media.generated is not None
                    or media.last_frame_of is not None
                    or media.item.get("type") != "image"):
                continue
            yield media, layer


def _names(lookups: dict[int, Lookups]) -> dict[int, dict[str, list[str]]]:
    """Per project, the names each file was found by, by replacement_key
    of the file's path (two spellings of one path are one file to the
    loader)."""
    names: dict[int, dict[str, list[str]]] = {}
    for n, how in lookups.items():
        table = names.setdefault(n, {})
        for path, written in how.names.items():
            have = table.setdefault(replacement_key(path), [])
            have += [w for w in written if w not in have]
    return names


def _candidates(path: str, project: int,
                names: dict[int, dict[str, list[str]]],
                lookups: dict[int, Lookups]) -> list[str]:
    """The replacement paths tried for the file at `path` under game/ of
    `project`, first first (replacement_key form)."""
    how = lookups.get(project, Lookups())
    return [replacement_key(c) for c in replacement_candidates(
        names.get(project, {}).get(replacement_key(path), []), path,
        how.prefixes)]


def _bases(records: list[ItemRecord], used: set[str],
           lookups: dict[int, Lookups]) -> dict[int, dict[str, _Base]]:
    """Per project number, the source files of the pictures the manifest
    shows (`used`), by replacement_key of their path under game/, each
    with the replacement paths tried for it (`lookups`)."""
    found: dict[int, dict[str, _Base]] = {}
    names = _names(lookups)
    for media, layer in _picture_records(records):
        shipped = media.asset_meta.get("file")
        path = _source_path(media.source_ref)
        if shipped not in used or path is None:
            continue
        project = (media.source_ref or {}).get("project", 1)
        key = replacement_key(path)
        own = found.setdefault(project, {})
        if key not in own:
            own[key] = _Base(media.asset_abs,
                             _candidates(path, project, names, lookups))
        base = own[key]
        if shipped not in base.shipped:
            base.shipped.append(shipped)
        if layer and media.trim_box is not None:
            # Cut to the box its copies share (Phase 65 item 5).
            base.boxed[shipped] = media.trim_box
        elif media.trim and (not layer
                             or "trimBox" in media.asset_meta):
            base.trimmed.add(shipped)
        else:
            base.plain.add(shipped)
    return found


def _ref(f: Any, n: int, several: bool) -> dict[str, Any]:
    """The ledger source of replacement file `f` of project `n`."""
    ref: dict[str, Any] = ({"path": f.rel} if f.path is not None else
                           {"archive": f"game/{f.archive.path.name}",
                            "member": f.member})
    if several:
        ref["project"] = n
    return ref


def mark_layer_copies(records: list[ItemRecord],
                      projects: list[tuple[int, ProjectTranslations]],
                      several: bool,
                      lookups: dict[int, Lookups] | None = None) -> None:
    """Before the asset pass, give each layer picture's record its
    translated copies (``ItemRecord.trim_with``; docs/plan.md Phase 65
    item 5): for each language of its project, the replacement Ren'Py's
    loader opens in its place (the first of its candidates present), as
    ``ship_language_pictures`` finds it, so the asset pass cuts the
    layer picture to a box holding the copies' visible pixels too. A
    language that gets no language file counts as well (which languages
    get one is known only after the asset pass); a copy with the base's
    bytes changes nothing."""
    lookups = lookups or {}
    translations = dict(projects)
    names = _names(lookups)
    memo: dict[tuple[int, str], list[ItemRecord]] = {}
    for record in records:
        for part in layer_records(record):
            path = _source_path(part.source_ref)
            project = (part.source_ref or {}).get("project", 1)
            if path is None or project not in translations:
                continue
            key = (project, replacement_key(path))
            if key not in memo:
                memo[key] = _copies(path, project, translations[project],
                                    names, lookups, several)
            part.trim_with = memo[key]


def _copies(path: str, project: int, translations: ProjectTranslations,
            names: dict[int, dict[str, list[str]]],
            lookups: dict[int, Lookups], several: bool
            ) -> list[ItemRecord]:
    """The image records of each language's replacement of the picture at
    `path` under game/ of `project`, in tag order."""
    candidates = _candidates(path, project, names, lookups)
    out = []
    for tag in sorted(translations.replacements):
        replacements = translations.replacements[tag]
        hit = next((c for c in candidates if c in replacements), None)
        if hit is None:
            continue
        f = replacements[hit]
        found = _replacement_file(f)
        if found is not None:
            out.append(ItemRecord(
                item={"id": f"{tag}-copy", "type": "image"}, source=f.rel,
                asset=f.rel, asset_abs=found,
                source_ref=_ref(f, project, several), language=tag))
    return out


def _chosen(bases: dict[str, _Base], replacements: dict[str, Any]
            ) -> dict[str, list[_Base]]:
    """Replacement key -> the bases whose first candidate present among
    `replacements` it is (the one Ren'Py's loader opens for them)."""
    chosen: dict[str, list[_Base]] = {}
    for _key, base in sorted(bases.items()):
        hit = next((c for c in base.candidates if c in replacements), None)
        if hit is not None:
            chosen.setdefault(hit, []).append(base)
    return chosen


def _kind(key: str) -> str:
    ext = Path(key).suffix.lower()
    if ext[1:] in VIDEO_EXTS:
        return "videos"
    if ext in AUDIO_NAME_EXTS:
        return "sounds"
    if ext[1:] in IMAGE_EXTS:
        return "pictures"
    return "others"


def _sha(path: Path | None) -> str | None:
    if path is None or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ship_language_pictures(manifest: dict[str, Any],
                           records: list[ItemRecord],
                           projects: list[tuple[int, ProjectTranslations]],
                           tags: list[str],
                           stats: dict[str, LanguageStats],
                           out_dir: Path, tools: dict[str, Any],
                           decoders: list[Decoder],
                           media: dict[str, dict[str, Any]], cache: Any,
                           several: bool,
                           lookups: dict[int, Lookups] | None = None,
                           ) -> tuple[dict[str, dict[str, str]],
                                      dict[str, dict[str, Any]]]:
    """Ship the replacement pictures of each language in `tags` (the
    language files written) and count every replacement file in
    `stats`. `projects` pairs each project's number (1 for a single
    project) with its translations, `lookups` each project's number
    with how its pictures were looked up (none kept: each picture's
    replacement is the one at its own path); `records` are the walked
    item records, `manifest` the built manifest, `media` the ledger's
    ``media`` so far. Returns (tag -> its ``files`` table, base shipped
    path -> replacement, in path order; the ``media`` with the
    replacements' entries)."""
    used = folder_model.picture_paths(manifest)
    bases = _bases(records, used, lookups or {})
    wanted = set(tags)
    # (record, where, the base pictures it replaces, whether it counts:
    # a replacement of both a route picture and a story picture ships
    # twice, trimmed and not, and counts once).
    to_ship: list[tuple[ItemRecord, str, list[str], bool]] = []
    # (tag, base shipped path) already given a replacement -> its sha256:
    # an earlier project's replacement of the same picture wins (one with
    # the same bytes is that same picture, shipped).
    claimed: dict[tuple[str, str], str | None] = {}
    for n, project in projects:
        own = bases.get(n, {})
        for tag in sorted(project.replacements):
            s = stats.get(tag)
            if s is None:
                continue
            chosen = _chosen(own, project.replacements[tag])
            for key, f in sorted(project.replacements[tag].items()):
                where = f"ep{n}:{f.rel}" if several else f.rel
                if tag not in wanted:
                    # No language file to carry them (no translated
                    # string).
                    s.not_shipped.setdefault("unwritten", []).append(where)
                    continue
                if key not in chosen:
                    s.not_shipped.setdefault(_kind(key), []).append(where)
                    continue
                path = _replacement_file(f)
                if path is None:
                    s.not_shipped.setdefault("unreadable", []).append(where)
                    continue
                sha = _sha(path)
                differ = [b for b in chosen[key] if sha != _sha(b.asset_abs)]
                if not differ:
                    s.pictures_same += 1
                    continue
                shipped = list(dict.fromkeys(
                    p for b in differ for p in b.shipped))
                free = [b for b in shipped if (tag, b) not in claimed]
                if not free:
                    if all(claimed[tag, b] == sha for b in shipped):
                        s.pictures_shipped += 1
                    else:
                        s.not_shipped.setdefault("shadowed", []).append(
                            where)
                    continue
                claimed.update(((tag, b), sha) for b in free)
                ref = _ref(f, n, several)
                trimmed = {p for base in chosen[key]
                           for p in base.trimmed - base.plain}
                # A layer picture cut to the box its copies share: the
                # copy is cut to it too (Phase 65 item 5).
                boxed = {p: box for base in chosen[key]
                         for p, box in base.boxed.items()}
                by_box: dict[Any, list[str]] = {}
                for b in free:
                    if b in boxed:
                        by_box.setdefault(boxed[b], []).append(b)
                groups = [(g, trim, None) for g, trim in (
                    ([b for b in free
                      if b not in trimmed and b not in boxed], False),
                    ([b for b in free if b in trimmed and b not in boxed],
                     True)) if g]
                groups += [(g, True, box) for box, g in by_box.items()]
                for k, (group, trim, box) in enumerate(groups):
                    record = ItemRecord(
                        item={"id": f"{tag}-picture-{len(to_ship) + 1}",
                              "type": "image"},
                        source=where, asset=f.rel, asset_abs=path,
                        source_ref=ref, language=tag, trim=trim,
                        trim_box=box)
                    to_ship.append((record, where, group, k == 0))
    files: dict[str, dict[str, str]] = {}
    if not to_ship:
        return files, media
    _skipped, media = run_asset_pass([r for r, _, _, _ in to_ship],
                                     out_dir, tools, decoders, media=media,
                                     cache=cache)
    for record, where, shipped, counts in to_ship:
        s = stats[record.language]
        if record.skipped:
            if counts:
                s.not_shipped.setdefault("unreadable", []).append(where)
            continue
        if counts:
            s.pictures_shipped += 1
        table = files.setdefault(record.language, {})
        for base in shipped:
            table[base] = record.asset_meta["file"]
    return {tag: dict(sorted(table.items()))
            for tag, table in sorted(files.items())}, media


def _replacement_file(f: Any) -> Path | None:
    """The file holding a replacement's bytes: the loose file, or the
    archive member extracted to the shared cache; None when unreadable."""
    if f.path is not None:
        return f.path if f.path.is_file() else None
    try:
        return extract_cached(f.archive, f.member)
    except (RpaError, OSError):
        return None


def with_files(data: dict[str, Any], files: dict[str, str]
               ) -> dict[str, Any]:
    """Language file `data` with its ``files`` table, in the schema's key
    order (before ``voice`` and ``keepOriginalVoice``)."""
    if not files:
        return data
    head = {k: v for k, v in data.items()
            if k not in ("voice", "keepOriginalVoice")}
    tail = {k: v for k, v in data.items() if k not in head}
    return {**head, "files": files, **tail}
