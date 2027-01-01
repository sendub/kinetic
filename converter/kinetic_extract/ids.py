"""`kinetic ids`: a game folder's ids (docs/plan.md Phase 63 item 2;
docs/extracting.md, "Re-converting: stable ids").

Usage:

    kinetic ids match OLD NEW [--map FILE] [--out DIR]

`match` gives NEW the ids of OLD wherever their content matches, with
the matcher `kinetic extract --previous` uses (previous_ids: `match`,
`IdMap`), for a folder that no converter run made from OLD: a game built
from parts whose ids the author's own tools keep, or one whose build
ledger was lost. OLD is the shipped folder whose ids should survive,
NEW the new folder. Both are only read: their `manifest.json`, NEW's
language files and each one's `build-ledger.json` when it has one. OLD's
ledger gives the ids earlier conversions retired (`previousIds.retired`,
`retired_from_ledger`), which no new id takes; a folder with no ledger
gives none beyond its manifest. NEW's ledger, when there is one, gives
the item ids it lists that its manifest lacks (items a converter
dropped), which keep their ids unless one is taken, as with
`--previous`.

It always prints `--previous`'s summary: the counts matched, new and
dropped per kind, then each dropped id (`  dropped item line-007`, a
route or span as `decision/route`, a chapter with why), and a note when
OLD and NEW have different `storyId`s (readers' progress is stored under
it, and NEW's is kept).

- `--map FILE` writes one JSON object: `old` and `new` (the folders as
  given), then per kind each NEW id to the id it takes, every id listed:
  `items`, `decisions`, `routes` and `spans` (per NEW decision id, its
  route or span ids), `chapters`, and `carriedChapters`, the ids of
  OLD's chapters that carry over to NEW (wherever their first item
  matched; the converter writes none, so they were added by hand).
- `--out DIR` writes a copy of NEW with the ids applied: `manifest.json`
  (and `manifest.js` when NEW has one) as the converter writes them,
  each language file `lang/<tag>.json` (and its script), and
  `build-ledger.json` when NEW has one, with `previousIds` recording the
  match and the retired ids carried forward as `--previous` writes it,
  all rewritten through `IdMap.apply_manifest`, `apply_language` and
  `apply_ledger`. Every other file is hard-linked when DIR is on NEW's
  volume (else copied), except the player (`index.html`, `app.js`) and
  the schema copies, which `kinetic upgrade` rewrites in place and so
  are always copied; symbolic links are made again as the same links.
  DIR is built in a hidden temporary folder beside it and renamed only
  when complete. An existing DIR must be an empty folder; DIR may not
  be OLD or NEW or lie inside either, and its parent must exist.

Exit codes: 0 when it ran; 1 when OLD or NEW cannot be read (no
`manifest.json`, not a Kinetic manifest of schemaVersion 1 with an id on
every item, an unreadable build ledger or language file) or DIR or FILE
cannot be written, with the reason on stderr; 2 for bad arguments (DIR
or FILE refused as above, OLD and NEW the same folder), and `kinetic
ids` with no subcommand, which prints its help.
"""

from __future__ import annotations

import argparse
import copy
import errno
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

from .version import add_version_option

PROG = "kinetic ids match"
MANIFEST_NAME = "manifest.json"
SHIM_NAME = "manifest.js"
SHIM_PREFIX = "window.KINETIC_MANIFEST = "
LEDGER_NAME = "build-ledger.json"
TEMP_SUFFIX = ".writing"
# A hard link refused for these reasons is made a copy instead.
_NO_LINK = {errno.EXDEV, errno.EPERM, errno.EMLINK,
            getattr(errno, "ENOTSUP", errno.EPERM),
            getattr(errno, "EOPNOTSUPP", errno.EPERM)}


def refuse(status: int, message: str) -> int:
    print(f"{PROG}: {message}", file=sys.stderr)
    return status


def _inside(path: Path, folder: Path) -> bool:
    """Whether `path` (resolved) is `folder` or lies inside it."""
    return path == folder or folder in path.parents


def _resolved(path: Path) -> Path:
    """`path` made absolute with its existing parent's links resolved
    (the path itself may not exist yet)."""
    absolute = Path(os.path.abspath(path))
    return absolute.parent.resolve() / absolute.name


def out_problem(out: Path, old: Path, new: Path) -> str | None:
    """Why DIR cannot be written, or None when it can."""
    there = _resolved(out)
    for name, folder in (("NEW", new), ("OLD", old)):
        if folder.is_dir() and _inside(there, folder.resolve()):
            return (f"--out {out} is {name} or lies inside it; it names a "
                    "folder outside both (nothing written)")
    if not there.parent.is_dir():
        return (f"--out {out}: {out.parent} does not exist; make it first "
                "(nothing written)")
    if os.path.lexists(out):
        if out.is_symlink() or not out.is_dir():
            return (f"--out {out} already exists and is not a folder "
                    "(nothing written)")
        if any(out.iterdir()):
            return (f"--out {out} is not empty; it names a new or empty "
                    "folder (nothing written)")
    return None


def map_problem(path: Path, old: Path, new: Path) -> str | None:
    """Why the map cannot be written at `path`, or None when it can."""
    there = _resolved(path)
    for name, folder in (("NEW", new), ("OLD", old)):
        if folder.is_dir() and _inside(there, folder.resolve()):
            return (f"--map {path} lies inside {name}, which is only read "
                    "(nothing written)")
    if not there.parent.is_dir():
        return (f"--map {path}: {path.parent} does not exist; make it first "
                "(nothing written)")
    if path.is_dir():
        return f"--map {path} is a folder (nothing written)"
    return None


# --- reading NEW ------------------------------------------------------------

def language_files(folder: Path, manifest: dict[str, Any]) -> list[str]:
    """The tags of NEW's language files to rewrite: each `lang/<tag>.json`
    there whose name is a canonical tag, with those the manifest lists
    (a listed file that is missing is left to the validator)."""
    from . import language_file
    tags = {path.stem for path in (folder / language_file.LANG_DIR).glob(
        "*.json") if language_file.canonical_tag(path.stem) == path.stem}
    listed = manifest.get("languages")
    for tag in listed if isinstance(listed, list) else []:
        if isinstance(tag, str) and language_file.canonical_tag(tag) == tag \
                and (folder / language_file.json_path(tag)).is_file():
            tags.add(tag)
    return sorted(tags)


def read_language(folder: Path, tag: str) -> dict[str, Any]:
    """NEW's language file for `tag`. Raises ValueError saying why it
    cannot be read."""
    from . import language_file
    path = folder / language_file.json_path(tag)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"{path}: cannot read it: {exc}") from None
    if not isinstance(data, dict):
        raise ValueError(f"{path}: not a language file (a JSON object)")
    return data


def extra_items(manifest: dict[str, Any], ledger: Any) -> list[str]:
    """The item ids NEW's build ledger lists that its manifest lacks, in
    the ledger's order (items the converter dropped)."""
    listed = ledger.get("items") if isinstance(ledger, dict) else None
    if not isinstance(listed, dict):
        return []
    held = {item["id"] for item in manifest["items"]}
    return [k for k in listed if isinstance(k, str) and k not in held]


# --- the map ----------------------------------------------------------------

def map_record(ids: Any, manifest: dict[str, Any], old: Path, new: Path
               ) -> dict[str, Any]:
    """`--map`'s object: per kind each NEW id -> the id it takes."""
    from . import folder_model
    routes: dict[str, dict[str, str]] = {}
    spans: dict[str, dict[str, str]] = {}
    for branch in manifest.get("branches", []):
        if not isinstance(branch, dict):
            continue
        own = branch["id"]
        table = ids.routes.get(own, {})
        routes[own] = {r["id"]: table.get(r["id"], r["id"])
                       for r in branch.get("routes", [])
                       if isinstance(r, dict)}
        spans[own] = {s["id"]: table.get(s["id"], s["id"])
                      for _key, _k, s in folder_model.span_entries(branch)
                      if isinstance(s, dict)}
    return {"old": str(old), "new": str(new),
            "items": dict(ids.items), "decisions": dict(ids.decisions),
            "routes": routes, "spans": spans,
            "chapters": dict(ids.chapters),
            "carriedChapters": [c.get("id") for c in ids.carried]}


def json_text(data: Any) -> str:
    """JSON as the converter writes its files: two-space indents, UTF-8
    as is, one closing newline."""
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


# --- --out DIR --------------------------------------------------------------

class Copy:
    """What `--out` puts in DIR besides the rewritten files, and how:
    counts and sizes of the files hard-linked and copied."""

    def __init__(self, link: bool) -> None:
        self.link = link
        self.linked = self.linked_bytes = 0
        self.copied = self.copied_bytes = 0

    def make(self, folder: Path, into: Path, rewritten: set[str]) -> None:
        """Fill the empty folder `into` from `folder`, leaving out the
        paths in `rewritten`. Raises OSError."""
        from .upgrade_folder import NEVER_LINKED, writable_dir_mode
        for root, dirs, names in os.walk(folder):
            dirs.sort()
            base = Path(root)
            rel_dir = base.relative_to(folder)
            for name in list(dirs):
                source = base / name
                target = into / rel_dir / name
                if source.is_symlink():
                    os.symlink(os.readlink(source), target)
                    dirs.remove(name)
                    self._count(False, source)
                else:
                    target.mkdir()
                    os.chmod(target, writable_dir_mode(source))
            for name in sorted(names):
                source = base / name
                rel = (rel_dir / name).as_posix()
                if rel in rewritten:
                    continue
                target = into / rel
                if source.is_symlink():
                    os.symlink(os.readlink(source), target)
                    self._count(False, source)
                    continue
                if self.link and rel not in NEVER_LINKED:
                    try:
                        os.link(source, target, follow_symlinks=False)
                        self._count(True, source)
                        continue
                    except OSError as exc:
                        if exc.errno not in _NO_LINK:
                            raise
                shutil.copy2(source, target, follow_symlinks=False)
                self._count(False, source)

    def _count(self, linked: bool, source: Path) -> None:
        size = source.lstat().st_size
        if linked:
            self.linked += 1
            self.linked_bytes += size
        else:
            self.copied += 1
            self.copied_bytes += size


def write_out(out: Path, new: Path, files: dict[str, str], plan: Copy
              ) -> None:
    """Build DIR in a hidden temporary folder beside it: NEW's files by
    `plan`, then `files` (relative path -> text) written; renamed to DIR
    when complete, an empty DIR first removed. On any failure the
    temporary folder is removed. Raises OSError."""
    from .upgrade_folder import remove_tree, writable_dir_mode
    absolute = Path(os.path.abspath(out))
    temp = Path(tempfile.mkdtemp(dir=absolute.parent,
                                 prefix=f".{absolute.name}.",
                                 suffix=TEMP_SUFFIX))
    try:
        os.chmod(temp, writable_dir_mode(new))
        plan.make(new, temp, set(files))
        for rel, text in files.items():
            target = temp / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="\n")
        if os.path.lexists(absolute):
            absolute.rmdir()  # empty, as checked; OSError if not now
        os.rename(temp, absolute)
    except BaseException:
        remove_tree(temp)
        raise


# --- the command ------------------------------------------------------------

def run_match(args: argparse.Namespace) -> int:
    from . import language_file, previous_ids
    from .upgrade_folder import counted, volume

    old, new = Path(args.old), Path(args.new)
    out: Path | None = args.out
    map_path: Path | None = args.map
    if old.is_dir() and new.is_dir() and old.resolve() == new.resolve():
        return refuse(2, "OLD and NEW are the same folder")
    if out is not None:
        problem = out_problem(out, old, new)
        if problem is not None:
            return refuse(2, problem)
    if map_path is not None:
        problem = map_problem(map_path, old, new)
        if problem is not None:
            return refuse(2, problem)
    try:
        before = previous_ids.read_previous(old, "OLD")
        after = previous_ids.read_previous(new, "NEW")
        tags = language_files(new, after.manifest)
        languages = {tag: read_language(new, tag) for tag in tags}
    except (previous_ids.PreviousError, ValueError) as exc:
        return refuse(1, str(exc))

    manifest = copy.deepcopy(after.manifest)
    ids = previous_ids.match(manifest, before.manifest,
                             extra_items(manifest, after.ledger),
                             before.retired, None,
                             (previous_ids.repeats_in(before.ledger),
                              previous_ids.repeats_in(after.ledger)))
    record = map_record(ids, manifest, old, new)
    lines = ids.summary_lines(old)
    story_old = before.manifest.get("storyId")
    story_new = manifest.get("storyId")
    if story_old != story_new:
        lines.append(f"note: OLD's storyId {story_old} is not NEW's "
                     f"{story_new}; readers' progress is stored under it, "
                     "and NEW's is kept")

    if out is not None:
        ids.apply_manifest(manifest)
        files = {MANIFEST_NAME: json_text(manifest)}
        if (new / SHIM_NAME).is_file():
            files[SHIM_NAME] = (SHIM_PREFIX
                                + json.dumps(manifest, ensure_ascii=False)
                                + ";\n")
        for tag, data in languages.items():
            text = json_text(ids.apply_language(data))
            files[language_file.json_path(tag)] = text
            if (new / language_file.script_path(tag)).is_file():
                files[language_file.script_path(tag)] = \
                    language_file.script_text(tag, text)
        if isinstance(after.ledger, dict):
            ledger = copy.deepcopy(after.ledger)
            ids.apply_ledger(ledger)
            ledger["previousIds"] = ids.record(old)
            files[LEDGER_NAME] = json_text(ledger)
        elif ids.retired.ids or ids.retired.routes:
            lines.append(f"note: NEW has no {LEDGER_NAME}, so {out} does "
                         "not carry OLD's retired ids forward; a later "
                         "match against it cannot avoid them")
        plan = Copy(link=volume(new) == volume(_resolved(out).parent))
        try:
            write_out(out, new, files, plan)
        except OSError as exc:
            return refuse(1, f"cannot make {out}: {exc}; nothing written")
        lines.append(f"{out}: a copy of {new} with OLD's ids, "
                     f"{len(files)} files rewritten, "
                     f"{counted(plan.linked, plan.linked_bytes)} hard-linked "
                     f"and {counted(plan.copied, plan.copied_bytes)} copied")
    if map_path is not None:
        try:
            map_path.write_text(json_text(record), encoding="utf-8",
                                newline="\n")
        except OSError as exc:
            return refuse(1, f"cannot write --map {map_path}: {exc}")
        lines.append(f"{map_path}: each NEW id and the id it takes")
    for line in lines:
        print(line)
    return 0


def register(subcommands: Any) -> None:
    """Add `ids` (and its `match`) to the `kinetic` command (kinetic_cli)."""
    argp = subcommands.add_parser(
        "ids", help="match a new folder's ids to a shipped folder's, with "
                    "no converter run",
        description="Work with game folders' ids: `match` gives a new "
                    "folder a shipped folder's ids wherever their content "
                    "matches (docs/extracting.md, \"Re-converting: stable "
                    "ids\").")
    add_version_option(argp)
    actions = argp.add_subparsers(dest="ids_command", metavar="COMMAND")
    sub = actions.add_parser(
        "match", help="give NEW the ids of OLD wherever their content "
                      "matches",
        description="Match NEW's ids to OLD's as `kinetic extract "
                    "--previous` does, reading both folders only: print "
                    "the counts matched, new and dropped, and with "
                    "--map or --out write the ids or a copy of NEW with "
                    "them applied (docs/extracting.md, \"Re-converting: "
                    "stable ids\").")
    sub.add_argument("old", metavar="OLD",
                     help="the shipped folder whose ids should survive")
    sub.add_argument("new", metavar="NEW", help="the new folder")
    sub.add_argument("--map", metavar="FILE", type=Path,
                     help="write JSON giving, per kind, each NEW id and "
                          "the id it takes")
    sub.add_argument("--out", metavar="DIR", type=Path,
                     help="write a copy of NEW with the ids applied into "
                          "DIR (new or empty; files not rewritten are "
                          "hard-linked on the same volume)")
    add_version_option(sub)
    sub.set_defaults(run=run_match)

    def no_action(_args: argparse.Namespace) -> int:
        argp.print_help(sys.stderr)
        return 2
    argp.set_defaults(run=no_action)
