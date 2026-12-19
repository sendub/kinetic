"""Free-roam worlds the converter reads more of, walked to the end
(docs/plan.md Phase 68 item 14d; their layouts are test_world_places.py
and test_screen_ways_back.py).

Each project converts with `kinetic extract`, validates `--strict` with
nothing printed, assembles, and `kinetic check --steps all` walks it to
the story's end with exit 0: Play all routes plays every route once, so
an item no walk shows would be exit 3.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import test_screen_ways_back as ways_back
import test_world_places as places
from test_hub_walks import run_kinetic
from test_versions_walks import walk

pytestmark = pytest.mark.browser

FORMS = {
    "shifts": places.SHIFTS,
    "shortcut": places.SHORTCUT,
    "map_flag": places.MAP_FLAG,
    "ask_again": places.ASK_AGAIN,
}

# Menus whose choices come to a screen the walk reads as written: no
# world to lay out, their decisions kept.
MENUS = {
    "map": ways_back.MAP,
    "arms": ways_back.ARMS,
}


def _project(script: str, tmp_path: Path) -> Path:
    game = tmp_path / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(script, encoding="utf-8")
    return game.parent


@pytest.mark.parametrize("name", sorted(FORMS))
def test_form_walks_to_the_end(name: str, tmp_path: Path) -> None:
    walk(_project(FORMS[name], tmp_path), tmp_path)


@pytest.mark.parametrize("name", sorted(MENUS))
def test_menus_walk_to_the_end(name: str, tmp_path: Path) -> None:
    out, play = tmp_path / "out", tmp_path / "play"
    proc = run_kinetic("extract", str(_project(MENUS[name], tmp_path)),
                       str(out))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "menus skipped" not in proc.stdout.replace(
        "0 menus skipped", "")
    proc = run_kinetic("validate", str(out), "--strict")
    assert proc.returncode == 0 and proc.stdout == "" \
        and proc.stderr == "", proc.stdout + proc.stderr
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("check", str(play), "--steps", "all",
                       "--no-media-check")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "story ended" in proc.stdout
