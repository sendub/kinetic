#!/usr/bin/env python3
"""Count the free-roam worlds a corpus of Ren'Py games comes out with
(docs/plan.md Phase 68 item 14; docs/extracting.md, "The hub yardstick").

    .venv/bin/python tools/hub_yardstick.py CORPUS [--out DIR] [--jobs N]
        [--timeout S] [--no-walk]

Every game under CORPUS (each folder holding a `game/` folder, an app
bundle's `Contents/Resources/autorun` included) runs, in a process of its
own, the converter's hub stage on its scripts alone: the scripts parsed
(`.rpyc` decompiled, archives' script members read), timed choices'
time-outs, the scene model and the hubs and dispatchers laid out
(kinetic_extract.scenes, hubs, simulation). Then, unless `--no-walk`,
the walk from `label start` with no media, to count which of a world's
laid-out lines the story places. Scripts only, enforced here: no media
is shipped or encoded, an archive member that is not a script is
written as an empty file, and the archive and decompile caches sit
under DIR (default `.tmp/hub-yardstick/`), so CORPUS is only read.

It writes one record per game into DIR (`games/NNN.json`, its folder
relative to CORPUS, the hub stage's records and their counts) and
`totals.json`, and prints the totals, naming no game: worlds laid out
(hubs and dispatchers) with the lines their layouts show and the lines
the walk places, and worlds kept as before per kept reason, each reason
in its template form with the classes of the values it names. A game
on a run-time hook engine (kinetic_extract.hook_engine) is read as
`kinetic extract` reads it with no hints file: the engine found and not
used, the record's `hookEngine` saying so and the totals counting such
games. Exit 0 when it ran (a game that fails is counted, not fatal), 2 bad arguments.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT / "converter") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "converter"))
from kinetic_extract.version import add_version_option  # noqa: E402

PROG = "hub_yardstick"
DEFAULT_OUT = REPO_ROOT / ".tmp" / "hub-yardstick"
# Script members an archive may hold; any other member is media.
_SCRIPT_SUFFIXES = (".rpy", ".rpyc", ".rpym", ".rpymc")

# Each kept reason's template (kinetic_extract.hubs, simulation and
# versions raise them): `*` stands for a place, a name or a count, so a
# reason prints with no game's names in it.
TEMPLATES = (
    "button at *: its test (*) reads a value the converter does not know",
    "button at *: an action the converter does not read (*)",
    "button at *: Return of a computed value",
    "screen * is not read",
    "screen *: buttons made in a for loop at *",
    "screen *: a button the game's own code makes at *",
    "button at * only sets a value: the screen stays",
    "button at * has more than one jump, call or return",
    "button at * returns from a shown screen",
    "its reading runs too long",
    "its run ends with no way out, * of its lines not played",
    "its layout leads to label *, which it does not write",
    "it leads to label *, which the scripts do not define",
    "the computed jump at * names label *, which the scripts do not "
    "define",
    "a computed jump at *",
    "a scene copies too much",
    "its screen is reached inside a call",
    "a scene shows screen * at *",
    "an if arm at * that calls or returns",
    "the if chain at * is not read",
    "the if chain at * reads a value the converter cannot tell there",
    "the if chain at * holds a statement at * the converter does not read",
    "the if chain at * holds a block at * the converter does not read",
    "a scene's line at * sits in an if chain the walk does not convert",
    "a chain on a label's parameter at *",
    "the chain at * reads a value the converter cannot tell there",
    "a block the walk does not read at *",
    "its screen is shown inside a menu choice, or an if arm on a value "
    "the converter does not follow",
    "the menu at *, whose pick a later test reads, would be read on more "
    "than one path",
    "the menu at * jumps, calls or returns from a choice",
    "the menu at * goes on inside the world two ways: a loop the reader "
    "drives",
    "its entry does not come to its screen",
    "its entry does not come to it",
    "it reads *, which the story brings to it as the reader picked it",
    "it is no closed set",
    "its states go round in a loop the reader never leaves",
    "it has too many states to lay out",
    "at a state it reaches, no button moves the story on",
    "a computed jump, or an if arm's call, leads into it at *",
    "nothing outside it leads into it",
    "it is entered from * places, and *, which it reads, is not known at "
    "the way in at *, which the story's flow does not reach",
    "it is entered from * places, and *, which it reads, is not known at "
    "the way in at *, where the story brings no one value of it",
    "its timer at * jumps to the label * names, which the converter "
    "cannot tell there",
    "its timer at * jumps to label *, which the scripts do not define",
    "by story day it plays no scene",
    "it is shown inside an if arm or a menu choice, and its buttons test "
    "*, which the converter cannot tell there",
    "its simulation plays too long",
    "a pick leaves another's scenes unplayed: a choice, not an order",
    "its loop comes back with nothing changed",
    "the values the reader picked before it (*) give * versions, more "
    "than *",
    "its versions differ where the converter cannot say the condition (*)",
)
_COMPILED = [(re.compile("^" + ".+?".join(map(re.escape, t.split("*")))
                         + "$", re.S), t) for t in TEMPLATES]
# kinetic_extract.hubs.kept_reason's ending: each name with its class.
_CLASSES = re.compile(r"^(.*) \(((?:[^():,]+: [a-z]+)(?:, [^():,]+: "
                      r"[a-z]+)*)\)$", re.S)


def reason_kind(reason: str) -> str:
    """A kept reason in its template form, naming nothing of the game:
    places, names and counts as `*`, the values' names left out and
    their classes kept (`(progress, unclassed)`); `other` for a reason
    no template matches."""
    suffix = ""
    found = _CLASSES.match(reason)
    if found is not None and not any(p.match(reason) for p, _t in
                                     _COMPILED):
        reason = found.group(1)
        classes = sorted({part.rsplit(": ", 1)[1]
                          for part in found.group(2).split(", ")})
        suffix = f" ({', '.join(classes)})"
    for pattern, template in _COMPILED:
        if pattern.match(reason):
            return template + suffix
    return "other" + suffix


# --------------------------------------------------------------------------
# Finding the games
# --------------------------------------------------------------------------


def find_games(corpus: Path) -> list[Path]:
    """Every folder under ``corpus`` that holds a `game/` folder (not
    looked into further), in name order; hidden folders skipped."""
    found: list[Path] = []

    def walk(folder: Path) -> None:
        try:
            kids = sorted(os.scandir(folder), key=lambda e: e.name)
        except OSError:
            return
        if (folder / "game").is_dir():
            found.append(folder)
            return
        for kid in kids:
            if kid.is_dir(follow_symlinks=False) \
                    and not kid.name.startswith("."):
                walk(Path(kid.path))

    walk(corpus)
    return found


# --------------------------------------------------------------------------
# One game (run in a process of its own: `--one GAME RECORD`)
# --------------------------------------------------------------------------


def _scripts_only(cache: Path) -> None:
    """Keep this process to scripts: the archive and decompile caches
    under ``cache``, encodes off, and an archive member that is not a
    script written as an empty file instead of extracted."""
    for name in ("extract", "decompile"):
        (cache / name).mkdir(parents=True, exist_ok=True)
    os.environ["KINETIC_EXTRACT_CACHE"] = str(cache / "extract")
    os.environ["KINETIC_DECOMPILE_CACHE"] = str(cache / "decompile")
    os.environ["KINETIC_MEDIA_CACHE"] = "off"
    import hashlib

    from kinetic_extract import (audio_cues, auto_voice, language_pictures,
                                 rpa)
    real = rpa.extract_cached

    def extract(archive: Any, name: str, cache_dir: Path | None = None
                ) -> Path:
        if name.lower().endswith(_SCRIPT_SUFFIXES):
            return real(archive, name, cache_dir)
        token = f"{archive.path}|{name}".encode("utf-8")
        empty = cache / "empty" / hashlib.sha256(token).hexdigest()[:24] \
            / Path(name).name
        empty.parent.mkdir(parents=True, exist_ok=True)
        empty.touch()
        return empty

    for module in (rpa, audio_cues, auto_voice, language_pictures):
        module.extract_cached = extract
    # No media probed either: a video's length is not known.
    from kinetic_extract import media, timeline
    media.probe_duration_seconds = timeline.probe_duration_seconds = \
        lambda path: None


def _layout_keys(parses: list[tuple[str, Any]],
                 labels: set[str]) -> dict[str, list[str]]:
    """Hub label -> the say keys its layout's labels (`HUB~N`, appended
    to its file) show."""
    from kinetic_extract.hubs import _dialogue_keys
    out: dict[str, list[str]] = {}
    for _rel, parsed in parses:
        current: str | None = None
        body: list[Any] = []
        for event in parsed.events + [None]:
            if event is None or event.kind == "label":
                if current is not None:
                    out.setdefault(current, []).extend(
                        _dialogue_keys(body))
                current, body = None, []
                if event is not None and "~" in (event.name or ""):
                    head = event.name.rsplit("~", 1)[0]
                    if head in labels:
                        current = head
                continue
            if current is not None:
                body.append(event)
    return out


def run_one(game: Path, record_path: Path, cache: Path, walk: bool) -> int:
    """The hub stage (and walk) of one game; its record to
    ``record_path``."""
    _scripts_only(cache)
    from kinetic_extract import chance, conditions, coverage
    from kinetic_extract import hubs as hubs_mod
    from kinetic_extract import scenes as scenes_mod
    from kinetic_extract.cli import resolve_game_dir
    from kinetic_extract.flow import add_timeouts
    from kinetic_extract.parser import parse_project
    out: dict[str, Any] = {}
    started = time.monotonic()
    game_dir = resolve_game_dir(game)
    parses, image_defs, characters, _sources = parse_project(game_dir, None)
    out["parseSeconds"] = round(time.monotonic() - started, 2)
    out["sayLines"] = sum(len(p.say_lines) for _r, p in parses)
    for adapted in _sources.get("adapter") or []:
        # A hook engine found, its adapter not asked for (docs/plan.md
        # Phase 68 item 15c).
        out["hookEngine"] = adapted["hookEngine"]
    if not parses:
        out["noScripts"] = True
        record_path.write_text(json.dumps(out), encoding="utf-8",
                               newline="\n")
        return 0
    add_timeouts(parses, None, None)
    chance.settle(parses)
    at = time.monotonic()
    model = scenes_mod.build_safely(parses)
    records = hubs_mod.unfold(parses, None, model)
    out["hubSeconds"] = round(time.monotonic() - at, 2)
    laid = {r["hub"] for r in records if "layout" in r}
    keys = _layout_keys(parses, laid)
    placed: dict[str, list[str]] | None = None
    if walk:
        at = time.monotonic()
        from kinetic_extract.timeline import build_timeline
        try:
            conditions.prepare(parses, None, None, None)
            result = build_timeline(parses, image_defs, characters,
                                    game_dir)
            placed = coverage.placed_ids(
                [r for r in result.items if not r.skipped], [])
            out["walkPlaced"] = len(placed)
        except (Exception, SystemExit) as exc:
            # A walk that fails keeps the hub stage's counts.
            out["walkError"] = (str(exc) or type(exc).__name__)[:500]
            placed = {}
        out["walkSeconds"] = round(time.monotonic() - at, 2)
    worlds = []
    for record in records:
        one: dict[str, Any] = {
            "kind": ("dispatcher" if record.get("dispatcher")
                     else "choice" if record.get("choice") else "hub"),
            "hub": record["hub"], "source": record["source"]}
        if "layout" in record:
            shown = list(dict.fromkeys(keys.get(record["hub"], [])))
            one.update({"layout": record["layout"],
                        "decisions": record.get("decisions", 0),
                        "labels": len(record.get("labels", [])),
                        "dropped": len(record.get("dropped", [])),
                        "shown": len(shown)})
            if placed is not None:
                one["placed"] = sum(1 for k in shown if k in placed)
        else:
            one["kept"] = record.get("kept", "")
            one["reason"] = reason_kind(one["kept"])
        worlds.append(one)
    out["worlds"] = worlds
    out["seconds"] = round(time.monotonic() - started, 2)
    record_path.write_text(json.dumps(out, indent=1, ensure_ascii=False),
                           encoding="utf-8", newline="\n")
    return 0


# --------------------------------------------------------------------------
# The run
# --------------------------------------------------------------------------


def totals(records: list[dict[str, Any]]) -> dict[str, Any]:
    """The run's totals from the games' records, naming no game."""
    out: dict[str, Any] = {"games": len(records), "failed": 0,
                           "noScripts": 0, "sayLines": 0}
    kinds = ("hub", "dispatcher", "choice")
    laid = {k: 0 for k in kinds}
    shown = {k: 0 for k in kinds}
    placed = {k: 0 for k in kinds}
    kept = {k: Counter() for k in kinds}
    games_laid = 0
    seconds = 0.0
    hooks = 0
    for record in records:
        if record.get("error"):
            out["failed"] += 1
            continue
        if record.get("noScripts"):
            out["noScripts"] += 1
            continue
        out["sayLines"] += record.get("sayLines", 0)
        seconds += record.get("hubSeconds", 0)
        hooks += "hookEngine" in record
        any_laid = False
        for world in record.get("worlds", []):
            kind = world["kind"]
            if "layout" in world:
                laid[kind] += 1
                shown[kind] += world.get("shown", 0)
                placed[kind] += world.get("placed", 0)
                any_laid |= kind != "choice"
            else:
                kept[kind][world["reason"]] += 1
        games_laid += any_laid
    out["hubSeconds"] = round(seconds, 1)
    out["gamesWithWorldsLaidOut"] = games_laid
    out["hookEnginesFound"] = hooks
    for kind in kinds:
        out[kind] = {"laidOut": laid[kind], "linesShown": shown[kind],
                     "linesPlaced": placed[kind],
                     "kept": sum(kept[kind].values()),
                     "keptBy": dict(kept[kind].most_common())}
    return out


def print_totals(t: dict[str, Any], walked: bool) -> None:
    print(f"games {t['games']} (failed {t['failed']}, no scripts "
          f"{t['noScripts']}), say lines {t['sayLines']}, hub stage "
          f"{t['hubSeconds']} s")
    print(f"games with worlds laid out {t['gamesWithWorldsLaidOut']}")
    if t.get("hookEnginesFound"):
        print(f"hook engines: found {t['hookEnginesFound']}, not used "
              f"(the hints file's \"adapter\": \"hooks\" asks for one)")
    for kind, name in (("hub", "hubs"), ("dispatcher", "dispatchers"),
                       ("choice", "choice screens")):
        one = t[kind]
        line = (f"{name}: laid out {one['laidOut']}, lines shown "
                f"{one['linesShown']}")
        if walked:
            line += f", placed {one['linesPlaced']}"
        print(f"{line}; kept {one['kept']}")
        for reason, n in one["keptBy"].items():
            print(f"  {n:6d}  {reason}")


def main(argv: list[str] | None = None) -> int:
    argp = argparse.ArgumentParser(
        prog=PROG, description="Count the free-roam worlds the converter "
        "lays out over a corpus of Ren'Py games, scripts only.")
    add_version_option(argp)
    argp.add_argument("corpus", type=Path, nargs="?",
                      help="the folder the games are under (only read)")
    argp.add_argument("--out", type=Path, default=DEFAULT_OUT,
                      help="where the records and caches go (default "
                      ".tmp/hub-yardstick)")
    argp.add_argument("--jobs", type=int, default=1,
                      help="games run side by side (default 1)")
    argp.add_argument("--timeout", type=float, default=1800,
                      help="seconds one game may take (default 1800)")
    argp.add_argument("--no-walk", dest="walk", action="store_false",
                      help="the hub stage only: lines shown, not placed")
    argp.add_argument("--one", nargs=2, type=Path, help=argparse.SUPPRESS)
    args = argp.parse_args(argv)
    out = args.out.resolve()
    if args.one:
        return run_one(args.one[0], args.one[1], out / "cache", args.walk)
    if args.corpus is None or not args.corpus.is_dir():
        argp.print_usage(sys.stderr)
        print(f"{PROG}: error: CORPUS must be a folder", file=sys.stderr)
        return 2
    if args.jobs < 1 or args.timeout <= 0:
        print(f"{PROG}: error: --jobs and --timeout must be positive",
              file=sys.stderr)
        return 2
    corpus = args.corpus.resolve()
    if out == corpus or corpus in out.parents:
        print(f"{PROG}: error: --out must not be inside CORPUS",
              file=sys.stderr)
        return 2
    games = find_games(corpus)
    (out / "games").mkdir(parents=True, exist_ok=True)
    for old in (out / "games").glob("*.json"):
        old.unlink()

    def one(n: int, game: Path) -> dict[str, Any]:
        path = out / "games" / f"{n:03d}.json"
        cmd = [sys.executable, str(Path(__file__).resolve()), "--one",
               str(game), str(path), "--out", str(out)]
        if not args.walk:
            cmd.append("--no-walk")
        started = time.monotonic()
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True,
                                  timeout=args.timeout)
            error = "" if proc.returncode == 0 and path.exists() else (
                proc.stderr.strip().splitlines() or ["failed"])[-1]
        except subprocess.TimeoutExpired:
            error = f"timed out after {args.timeout:g} s"
        record: dict[str, Any] = {}
        if not error:
            record = json.loads(path.read_text(encoding="utf-8"))
        record["game"] = str(game.relative_to(corpus))
        record["wallSeconds"] = round(time.monotonic() - started, 2)
        if error:
            record["error"] = error[:500]
        path.write_text(json.dumps(record, indent=1, ensure_ascii=False),
                        encoding="utf-8", newline="\n")
        return record

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        records = list(pool.map(one, range(1, len(games) + 1), games))
    t = totals(records)
    (out / "totals.json").write_text(json.dumps(t, indent=1),
                                     encoding="utf-8",
                                     newline="\n")
    print_totals(t, args.walk)
    return 0


if __name__ == "__main__":
    sys.exit(main())
