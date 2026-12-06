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
an animation frame) whose source a language's tl/ folder replaces at the
same path under game/, the replacement ships through the same asset
pass as the base picture, into ``lang/<tag>/media/``, and the language
file's ``files`` maps the base picture's shipped path to it. A
replacement whose bytes are the base picture's is not shipped (the
language shows the base's). Every other replacement file is counted by
kind (a video, a sound, a picture no shipped picture is, any other
file, one unreadable, any of a language that gets no language file,
and, of several projects, one replacing a picture
an earlier project's replacement already replaces) with its path, for
the summary and the build ledger.

The match is the file's own path under tl/<language>/: the loader also
tries a name under ``tl/<language>/`` before the ``images/`` search
prefix, so a script naming ``x.png`` that plays ``images/x.png`` would
take ``tl/<language>/x.png`` too; the converter does not keep which
name the script wrote, and matches the path the picture was found at
(the layout Ren'Py's own translation folders mirror).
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


@dataclass
class _Base:
    """The shipped pictures one source file under game/ became, and the
    file holding its bytes."""

    asset_abs: Path | None
    shipped: list[str] = field(default_factory=list)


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


def _picture_records(records: list[ItemRecord]):
    """Every record of a picture shipped from a game file: image items
    and animation frames, not a generated still or a held video's."""
    for record in records:
        for media in (record, *record.frames):
            if (media.skipped or media.generated is not None
                    or media.last_frame_of is not None
                    or media.item.get("type") != "image"):
                continue
            yield media


def _bases(records: list[ItemRecord], used: set[str]
           ) -> dict[int, dict[str, _Base]]:
    """Per project number, the source files of the pictures the manifest
    shows (`used`), by replacement_key of their path under game/."""
    found: dict[int, dict[str, _Base]] = {}
    for media in _picture_records(records):
        shipped = media.asset_meta.get("file")
        path = _source_path(media.source_ref)
        if shipped not in used or path is None:
            continue
        project = (media.source_ref or {}).get("project", 1)
        base = found.setdefault(project, {}).setdefault(
            replacement_key(path), _Base(media.asset_abs))
        if shipped not in base.shipped:
            base.shipped.append(shipped)
    return found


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
                           ) -> tuple[dict[str, dict[str, str]],
                                      dict[str, dict[str, Any]]]:
    """Ship the replacement pictures of each language in `tags` (the
    language files written) and count every replacement file in
    `stats`. `projects` pairs each project's number (1 for a single
    project) with its translations; `records` are the walked item
    records, `manifest` the built manifest, `media` the ledger's
    ``media`` so far. Returns (tag -> its ``files`` table, base shipped
    path -> replacement, in path order; the ``media`` with the
    replacements' entries)."""
    used = folder_model.picture_paths(manifest)
    bases = _bases(records, used)
    wanted = set(tags)
    to_ship: list[tuple[ItemRecord, str, list[str]]] = []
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
            for key, f in sorted(project.replacements[tag].items()):
                where = f"ep{n}:{f.rel}" if several else f.rel
                if tag not in wanted:
                    # No language file to carry them (no translated
                    # string).
                    s.not_shipped.setdefault("unwritten", []).append(where)
                    continue
                base = own.get(key)
                if base is None:
                    s.not_shipped.setdefault(_kind(key), []).append(where)
                    continue
                path = _replacement_file(f)
                if path is None:
                    s.not_shipped.setdefault("unreadable", []).append(where)
                    continue
                sha = _sha(path)
                if sha == _sha(base.asset_abs):
                    s.pictures_same += 1
                    continue
                free = [b for b in base.shipped if (tag, b) not in claimed]
                if not free:
                    if all(claimed[tag, b] == sha for b in base.shipped):
                        s.pictures_shipped += 1
                    else:
                        s.not_shipped.setdefault("shadowed", []).append(
                            where)
                    continue
                claimed.update(((tag, b), sha) for b in free)
                ref = ({"path": f.rel} if f.path is not None else
                       {"archive": f"game/{f.archive.path.name}",
                        "member": f.member})
                if several:
                    ref["project"] = n
                record = ItemRecord(
                    item={"id": f"{tag}-picture-{len(to_ship) + 1}",
                          "type": "image"},
                    source=where, asset=f.rel, asset_abs=path,
                    source_ref=ref, language=tag)
                to_ship.append((record, where, free))
    files: dict[str, dict[str, str]] = {}
    if not to_ship:
        return files, media
    _skipped, media = run_asset_pass([r for r, _, _ in to_ship], out_dir,
                                     tools, decoders, media=media,
                                     cache=cache)
    for record, where, shipped in to_ship:
        s = stats[record.language]
        if record.skipped:
            s.not_shipped.setdefault("unreadable", []).append(where)
            continue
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
