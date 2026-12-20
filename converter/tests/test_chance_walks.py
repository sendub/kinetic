"""Rolls, pools and minigames, walked to the end (docs/plan.md Phase 68
item 11; their layouts are test_chance.py).

Each project converts with `kinetic extract`, validates `--strict` with
nothing printed, assembles, and `kinetic check --steps all` walks it to
the story's end with exit 0: Play all routes plays every route once, so
an item no walk shows would be exit 3.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import test_chance as chance
from helpers import REPO_ROOT
from test_hub_walks import run_kinetic
from test_versions_walks import walk

pytestmark = pytest.mark.browser

FIXTURES = REPO_ROOT / "fixtures" / "free_roam"

# Worlds the forms let play: a hub or dispatcher laid out.
WORLDS = {
    "exam_world": chance.EXAM_WORLD,
    "encounter": chance.ENCOUNTER,
    "encounter_guarded": chance.ENCOUNTER_GUARDED,
    "shuffle_bag": chance.SHUFFLE_BAG,
}

# Read in line: no world.
IN_LINE = {
    "roll": chance.ROLL,
    "exam": chance.EXAM,
    "pictures": chance.PICTURES,
    "hidden_scenes": chance.HIDDEN_SCENES,
}


def _project(script: str, tmp_path: Path) -> Path:
    game = tmp_path / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(script, encoding="utf-8")
    return game.parent


def _walk_in_line(project: Path, tmp_path: Path) -> None:
    out, play = tmp_path / "out", tmp_path / "play"
    proc = run_kinetic("extract", str(project), str(out))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("validate", str(out), "--strict")
    assert proc.returncode == 0 and proc.stdout == "" \
        and proc.stderr == "", proc.stdout + proc.stderr
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("check", str(play), "--steps", "all",
                       "--no-media-check")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "story ended" in proc.stdout


@pytest.mark.parametrize("name", sorted(WORLDS))
def test_world_walks_to_the_end(name: str, tmp_path: Path) -> None:
    walk(_project(WORLDS[name], tmp_path), tmp_path)


def test_random_pool_fixture_walks_to_the_end(tmp_path: Path) -> None:
    walk(FIXTURES / "random_pool", tmp_path)


@pytest.mark.parametrize("name", sorted(IN_LINE))
def test_in_line_form_walks_to_the_end(name: str, tmp_path: Path) -> None:
    _walk_in_line(_project(IN_LINE[name], tmp_path), tmp_path)


def test_minigame_fixture_walks_to_the_end(tmp_path: Path) -> None:
    _walk_in_line(FIXTURES / "minigame", tmp_path)
