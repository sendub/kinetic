"""The free-roam fixture projects (docs/plan.md Phase 68 item 6;
fixtures/free_roam/README.md).

One small Ren'Py project per free-roam shape, each with the story it
should unfold into written down beside it in EXPECTED.md, ending in a
"Coverage once converted" block: the say line count and each line the
unfolded story drops, by kind; every other line placed, none unreached.

These tests check that each project parses with only the parser reports
listed here, that `kinetic extract` converts it today, and record its
coverage baseline (item 5's ledger `coverage`): the counts per class
and reason, the unreached labels, today's decision count, and the gap,
the say lines whose class today differs from EXPECTED.md's. A later item
that converts a shape more updates its fixture's baseline here; once a
fixture's gap is 0 its coverage is EXPECTED.md's.
"""

from __future__ import annotations

import json
import re
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

import pytest

from helpers import REPO_ROOT
from kinetic_extract import coverage
from kinetic_extract.cli import main as cli_main
from kinetic_extract.parser import parse_project
from test_hook_engine import HOOKS

FIXTURES = REPO_ROOT / "fixtures" / "free_roam"
SCRIPT = "game/script.rpy"

NAMES = ("map_screen", "visit_all", "job_board", "parallel_chains", "ladder",
         "grind", "empty_visits", "closed_room", "fight_loop", "random_pool",
         "minigame", "meter", "switches", "settings", "hook_engine")

# Kinds EXPECTED.md drops lines by that coverage.DROPPED_KINDS does not
# list yet; the item that first drops one adds it there and here (item 7
# added "other order").
PROPOSED_KINDS: set[str] = set()

# Each project's parser reports, (line, the reason up to its first " ("
# or ":"): only statements later items of the phase read.
PARSE_REPORTS = {
    "map_screen": [(50, "call screen"), (50, "screen choice not converted"),
                   (51, "if chain not converted")],
    "visit_all": [(43, "call screen")],
    "job_board": [(41, "call screen")],
    "parallel_chains": [(42, "call screen"), (56, "if chain not converted"),
                        (81, "if chain not converted")],
    "ladder": [(30, "call screen")],
    "grind": [(33, "call screen")],
    "empty_visits": [(35, "show screen"), (40, "hide skipped"),
                     (51, "hide skipped"), (64, "hide skipped"),
                     (70, "hide skipped")],
    "closed_room": [(42, "call screen"), (84, "if chain not converted")],
    "fight_loop": [(29, "call screen"), (29, "screen choice not converted")],
    "random_pool": [],
    "minigame": [(28, "call screen"), (28, "screen choice not converted")],
    "meter": [],
    "switches": [(56, "call screen")],
    "settings": [(39, "if chain read in line"),
                 (42, "if arm never taken"),
                 (46, "if chain passed over")],
    # The engine's own `while` loop, the `call screen` of the world the
    # hook engine's adapter writes (game/~hooks.rpy:18) and its runner
    # call that names its object from the clock (game/~hooks.rpy:180).
    "hook_engine": [(18, "call screen"), (100, "if chain not converted"),
                    (109, "unrecognized statement"),
                    (180, "if chain not converted"),
                    (199, "if chain not converted"),
                    (225, "if chain not converted"),
                    (259, "if chain not converted")],
}

# Today's coverage (1.23.0-dev, after item 10): (say lines, placed,
# dropped, unreached), droppedBy, each unreachedLines entry as (label,
# reason, lines), the manifest's decision count, and the gap: say lines
# classed otherwise than EXPECTED.md's coverage block. Item 7 lays out
# the literal screen hubs (kinetic_extract.hubs: map_screen, visit_all,
# job_board, empty_visits, closed_room, fight_loop, their layout tested
# in test_hubs.py); item 9 plays the hubs and the dispatcher whose
# states run on by story day (kinetic_extract.simulation:
# parallel_chains, ladder, grind and meter, their layout tested in
# test_simulation.py); item 10 plays switches' world once per side the
# reader picked and merges the versions (kinetic_extract.versions, its
# layout tested in test_versions.py, meter's in test_simulation.py); all
# of these are at gap 0. The walk still follows
# the other fixtures' screens' literal `Jump` and `Call` targets as a
# fork read in a row, so most of their lines come out placed: their gap
# is the lines the unfolded story drops (a losing outcome, a setting),
# and their layout, which coverage does not measure, is what EXPECTED.md
# describes.
BASELINE = {
    "map_screen": {"counts": (12, 12, 0, 0), "droppedBy": {},
                   "unreached": [], "decisions": 1, "gap": 0},
    "visit_all": {"counts": (18, 14, 4, 0), "droppedBy": {"other order": 4},
                  "unreached": [], "decisions": 0, "gap": 0},
    "job_board": {"counts": (13, 13, 0, 0), "droppedBy": {},
                  "unreached": [], "decisions": 4, "gap": 0},
    "parallel_chains": {"counts": (20, 18, 2, 0),
                        "droppedBy": {"empty visit": 2}, "unreached": [],
                        "decisions": 0, "gap": 0},
    "ladder": {"counts": (15, 13, 2, 0), "droppedBy": {"repeat": 2},
               "unreached": [], "decisions": 2, "gap": 0},
    "grind": {"counts": (9, 8, 1, 0), "droppedBy": {"refusal": 1},
              "unreached": [], "decisions": 0, "gap": 0},
    "empty_visits": {"counts": (13, 8, 5, 0),
                     "droppedBy": {"empty visit": 3, "refusal": 2},
                     "unreached": [], "decisions": 0, "gap": 0},
    "closed_room": {"counts": (20, 17, 3, 0), "droppedBy": {"refusal": 3},
                    "unreached": [], "decisions": 4, "gap": 0},
    "fight_loop": {"counts": (12, 12, 0, 0), "droppedBy": {},
                   "unreached": [], "decisions": 3, "gap": 0},
    "random_pool": {"counts": (12, 12, 0, 0), "droppedBy": {},
                    "unreached": [], "decisions": 0, "gap": 0},
    "minigame": {"counts": (7, 5, 2, 0),
                 "droppedBy": {"losing outcome": 2},
                 "unreached": [], "decisions": 0, "gap": 0},
    "meter": {"counts": (17, 17, 0, 0), "droppedBy": {}, "unreached": [],
              "decisions": 5, "gap": 0},
    "switches": {"counts": (20, 20, 0, 0), "droppedBy": {},
                 "unreached": [], "decisions": 5, "gap": 0},
    # Item 12 settles the content toggle (all content on), drops the
    # gallery's copy and the save migration (kinetic_extract.settings,
    # parser.gallery_labels).
    "settings": {
        "counts": (15, 9, 6, 0),
        "droppedBy": {"setting": 1, "gallery copy": 4,
                      "save migration": 1},
        "unreached": [], "decisions": 0, "gap": 0},
    # Item 15 reads the hook engine (kinetic_extract.hook_engine) and
    # plays its world by story day; the layout is test_hook_engine.py's.
    "hook_engine": {
        "counts": (28, 21, 7, 0),
        "droppedBy": {"empty visit": 3, "refusal": 4},
        "unreached": [], "decisions": 3, "gap": 0},
}


# A fixture converted with a hints file (the hook engine's adapter runs
# only where one asks for it and names the engine's functions).
HINTS = {"hook_engine": HOOKS}


def say_line_numbers(name: str) -> list[int]:
    parses, *_ = parse_project(FIXTURES / name / "game",
                               hooks=HINTS.get(name, {}).get("hooks"))
    return [say.line for _rel, parsed in parses for say in parsed.say_lines]


def expand(ranges: str, lines: list[int]) -> list[int]:
    """`12-30,41` -> every say line from 12 to 30, and 41 (coverage.
    line_ranges)."""
    out: list[int] = []
    for part in ranges.split(","):
        first, _, last = part.partition("-")
        low = int(first.split("#")[0])
        high = int((last or first).split("#")[0])
        out += [n for n in lines if low <= n <= high]
    return out


def expected_coverage(name: str) -> tuple[int, int, dict[str, list[int]]]:
    """EXPECTED.md's coverage block: (say lines, placed, kind -> the
    lines dropped by it)."""
    text = (FIXTURES / name / "EXPECTED.md").read_text("utf-8")
    block = re.search(r"## Coverage once converted\n\n```text\n(.*?)```",
                      text, re.S)
    assert block, f"{name}/EXPECTED.md has no coverage block"
    fields = dict(line.split(": ", 1)
                  for line in block.group(1).splitlines())
    assert set(fields) == {"say lines", "placed", "dropped", "unreached"}
    assert fields["unreached"] == "none"
    lines = say_line_numbers(name)
    dropped: dict[str, list[int]] = {}
    if fields["dropped"] != "none":
        for part in fields["dropped"].split("; "):
            kind, ranges = re.fullmatch(r"(\D+) (\S+)", part).groups()
            dropped[kind] = expand(ranges, lines)
    return int(fields["say lines"]), int(fields["placed"]), dropped


def classes_today(cov: dict, lines: list[int]) -> dict[int, str]:
    """Each say line's class in the ledger's `coverage`: `placed`,
    `dropped: KIND` or `unreached: REASON`."""
    out = {int(line.split("#")[0]): coverage.PLACED
           for line in cov["placedLines"].get(SCRIPT, {})}
    for kind, files in cov["droppedLines"].items():
        if SCRIPT in files:
            for n in expand(files[SCRIPT], lines):
                out[n] = f"dropped: {kind}"
    for entry in cov["unreachedLines"]:
        for n in expand(entry["lines"], lines):
            out[n] = f"unreached: {entry['reason']}"
    return out


def convert(name: str, out: Path) -> tuple[dict, dict]:
    """The fixture through `kinetic extract`: (manifest, the build
    ledger's `coverage`)."""
    args = [str(FIXTURES / name), str(out)]
    if name in HINTS:
        hints = out.parent / "hints.json"
        hints.write_text(json.dumps(HINTS[name]), encoding="utf-8")
        args += ["--hints", str(hints)]
    with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
        assert cli_main(args) == 0, name
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    return manifest, ledger["coverage"]


def test_every_fixture_is_listed_and_has_its_expected_story() -> None:
    folders = sorted(p.name for p in FIXTURES.iterdir() if p.is_dir())
    assert folders == sorted(NAMES)
    readme = (FIXTURES / "README.md").read_text("utf-8")
    for name in NAMES:
        assert f"[{name}]({name}/EXPECTED.md)" in readme, name
        assert (FIXTURES / name / "EXPECTED.md").is_file(), name
        # Script only: no media or other files to keep in step.
        files = sorted(p.relative_to(FIXTURES / name).as_posix()
                       for p in (FIXTURES / name).rglob("*")
                       if p.is_file() and not p.name.startswith("."))
        assert files == ["EXPECTED.md", SCRIPT], name


@pytest.mark.parametrize("name", NAMES)
def test_fixture_parses_with_only_the_reports_listed(name: str) -> None:
    parses, *_ = parse_project(FIXTURES / name / "game",
                               hooks=HINTS.get(name, {}).get("hooks"))
    reports = sorted((int(r.source.rsplit(":", 1)[1]),
                      re.split(r" \(|:", r.reason, maxsplit=1)[0])
                     for _rel, parsed in parses for r in parsed.reports)
    assert reports == sorted(PARSE_REPORTS[name])


@pytest.mark.parametrize("name", NAMES)
def test_expected_coverage_block_adds_up(name: str) -> None:
    total, placed, dropped = expected_coverage(name)
    lines = say_line_numbers(name)
    assert total == len(lines)
    flat = [n for kind in dropped.values() for n in kind]
    assert len(flat) == len(set(flat))
    assert placed == total - len(flat)
    assert set(dropped) <= set(coverage.DROPPED_KINDS) | PROPOSED_KINDS


@pytest.mark.parametrize("name", NAMES)
def test_coverage_baseline(name: str, tmp_path: Path) -> None:
    manifest, cov = convert(name, tmp_path / "out")
    want = BASELINE[name]
    assert (cov["sayLines"], cov["placed"], cov["dropped"],
            cov["unreached"]) == want["counts"]
    assert cov["droppedBy"] == want["droppedBy"]
    assert [(e["label"], e["reason"], e["lines"])
            for e in cov["unreachedLines"]] == want["unreached"]
    assert len(manifest.get("branches", [])) == want["decisions"]

    lines = say_line_numbers(name)
    _total, _placed, dropped = expected_coverage(name)
    target = {n: coverage.PLACED for n in lines}
    for kind, numbers in dropped.items():
        target.update({n: f"dropped: {kind}" for n in numbers})
    today = classes_today(cov, lines)
    assert sorted(today) == lines
    gap = [n for n in lines if today[n] != target[n]]
    assert len(gap) == want["gap"], gap
