"""tools/hub_yardstick.py: the free-roam worlds a corpus comes out with
(docs/plan.md Phase 68 item 14).

    .venv/bin/pytest tools/test_hub_yardstick.py -q

The yardstick runs on a folder of the free-roam fixture projects (each
copied, as a corpus holds games, under folders of its own) and one
project with no scripts, and its totals are checked against what each
fixture unfolds into; kept reasons print in their template form, naming
nothing of the game.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / "tools" / "hub_yardstick.py"
FIXTURES = REPO / "fixtures" / "free_roam"
sys.path.insert(0, str(REPO / "tools"))
import hub_yardstick  # noqa: E402

# A hub whose buttons jump on a test of a value nothing sets: kept.
KEPT = """\
default day = 1

screen yard():
    textbutton "Barn" action Jump("barn")
    textbutton "Field" action Function(plough)

label start:
    "The farm wakes."
    jump yard

label yard:
    call screen yard
    jump yard

label barn:
    "Hay and dust."
    $ day += 1
    jump yard
"""


def _corpus(root: Path) -> Path:
    corpus = root / "corpus"
    for name, where in (("map_screen", "a/one"), ("parallel_chains",
                                                   "a/two"),
                        ("meter", "b/deeper/three")):
        shutil.copytree(FIXTURES / name / "game", corpus / where / "game")
    (corpus / "c" / "four" / "game").mkdir(parents=True)
    (corpus / "c" / "four" / "game" / "script.rpy").write_text(
        KEPT, encoding="utf-8")
    (corpus / "d" / "empty" / "game").mkdir(parents=True)
    return corpus


def test_find_games_takes_each_folder_holding_a_game_folder(
        tmp_path: Path) -> None:
    corpus = _corpus(tmp_path)
    (corpus / ".hidden" / "x" / "game").mkdir(parents=True)
    got = [str(p.relative_to(corpus))
           for p in hub_yardstick.find_games(corpus)]
    assert got == ["a/one", "a/two", "b/deeper/three", "c/four", "d/empty"]


@pytest.mark.parametrize("reason, kind", [
    ("button at game/s.rpy:9: an action the converter does not read "
     "(Function(plough))",
     "button at *: an action the converter does not read (*)"),
    ("screen town_map is not read", "screen * is not read"),
    ("the if chain at game/s.rpy:4 reads a value the converter cannot "
     "tell there (met_ana: progress, roll: random)",
     "the if chain at * reads a value the converter cannot tell there "
     "(progress, random)"),
    ("it is entered from 3 places, and hour, which it reads, is not known "
     "at the way in at game/s.rpy:68, which the story's flow does not "
     "reach",
     "it is entered from * places, and *, which it reads, is not known at "
     "the way in at *, which the story's flow does not reach"),
    ("something new", "other"),
])
def test_reason_kind_names_nothing_of_the_game(reason: str,
                                               kind: str) -> None:
    assert hub_yardstick.reason_kind(reason) == kind


def test_yardstick_on_the_fixtures(tmp_path: Path) -> None:
    corpus = _corpus(tmp_path)
    out = tmp_path / "out"
    proc = subprocess.run(
        [sys.executable, str(TOOL), str(corpus), "--out", str(out)],
        capture_output=True, text=True, cwd=tmp_path, timeout=600)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    totals = json.loads((out / "totals.json").read_text(encoding="utf-8"))
    assert totals["games"] == 5
    assert totals["noScripts"] == 1 and totals["failed"] == 0
    # The map hub, the parallel chains hub and the meter's dispatcher
    # are laid out, every line their layouts show placed by the walk.
    assert totals["hub"]["laidOut"] == 2
    assert totals["dispatcher"]["laidOut"] == 1
    assert totals["gamesWithWorldsLaidOut"] == 3
    for kind in ("hub", "dispatcher"):
        assert totals[kind]["linesShown"] > 0
        assert totals[kind]["linesPlaced"] == totals[kind]["linesShown"]
    assert totals["hub"]["keptBy"] == {
        "button at *: an action the converter does not read (*)": 1}
    # A record per game, naming it; the printed totals name none.
    records = sorted((out / "games").glob("*.json"))
    assert len(records) == 5
    games = {json.loads(p.read_text(encoding="utf-8"))["game"]
             for p in records}
    assert games == {"a/one", "a/two", "b/deeper/three", "c/four",
                     "d/empty"}
    assert "hubs: laid out 2" in proc.stdout
    for word in ("a/one", "four", "yard", "barn", "plough", "game/"):
        assert word not in proc.stdout
    # Scripts only: the caches are the run's own, the corpus untouched.
    assert (out / "cache").is_dir()
    assert sorted(p.name for p in (corpus / "c" / "four" / "game")
                  .iterdir()) == ["script.rpy"]


def test_a_hook_engine_found_is_read_as_written(tmp_path: Path) -> None:
    # The hook engine's adapter runs only where a hints file asks for it
    # (docs/plan.md Phase 68 item 15c): the yardstick reads such a game
    # as `kinetic extract` does with none, and counts it.
    corpus = tmp_path / "corpus"
    shutil.copytree(FIXTURES / "hook_engine" / "game",
                    corpus / "hooks" / "game")
    out = tmp_path / "out"
    proc = subprocess.run(
        [sys.executable, str(TOOL), str(corpus), "--out", str(out)],
        capture_output=True, text=True, cwd=tmp_path, timeout=600)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    totals = json.loads((out / "totals.json").read_text(encoding="utf-8"))
    assert totals["hookEnginesFound"] == 1
    assert 'hook engines: found 1, not used (the hints file\'s "adapter": ' \
        '"hooks" asks for one)' in proc.stdout
    record = json.loads(next((out / "games").glob("*.json")).read_text(
        encoding="utf-8"))
    assert record["hookEngine"].startswith("found, not used")
    assert "kinetic_hooks" not in [w["hub"] for w in record["worlds"]]
    assert record["walkPlaced"] > 0


def test_no_walk_counts_lines_shown_only(tmp_path: Path) -> None:
    corpus = tmp_path / "corpus"
    shutil.copytree(FIXTURES / "map_screen" / "game",
                    corpus / "one" / "game")
    out = tmp_path / "out"
    proc = subprocess.run(
        [sys.executable, str(TOOL), str(corpus), "--out", str(out),
         "--no-walk"], capture_output=True, text=True, timeout=600)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    totals = json.loads((out / "totals.json").read_text(encoding="utf-8"))
    assert totals["hub"]["laidOut"] == 1
    assert totals["hub"]["linesShown"] > 0
    assert totals["hub"]["linesPlaced"] == 0
    assert ", placed" not in proc.stdout


@pytest.mark.parametrize("argv", [[], ["missing-folder"],
                                  ["{corpus}", "--jobs", "0"],
                                  ["{corpus}", "--out", "{corpus}/x"]])
def test_bad_arguments_exit_2(argv: list[str], tmp_path: Path) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    args = [a.replace("{corpus}", str(corpus)) for a in argv]
    proc = subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True, cwd=tmp_path,
                          timeout=60)
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert not (corpus / "x").exists()
