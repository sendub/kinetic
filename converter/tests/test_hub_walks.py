"""The free-roam fixtures item 7 lays out, walked to the end (docs/plan.md
Phase 68 item 7; kinetic_extract.hubs; their layouts are test_hubs.py).

Each converts with `kinetic extract`, validates `--strict` with nothing
printed, assembles, and `kinetic check --steps all` walks it to the
story's end with exit 0: Play all routes plays every route once, so an
item no walk shows would be exit 3.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from helpers import REPO_ROOT

pytestmark = pytest.mark.browser

FIXTURES = REPO_ROOT / "fixtures" / "free_roam"
LAID_OUT = ("map_screen", "visit_all", "job_board", "empty_visits",
            "closed_room", "fight_loop")


def run_kinetic(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "kinetic_extract.kinetic_cli", *args],
        capture_output=True, text=True, cwd=REPO_ROOT, timeout=300)


@pytest.mark.parametrize("name", LAID_OUT)
def test_fixture_walks_to_the_end(name: str, tmp_path: Path) -> None:
    out = tmp_path / "out"
    proc = run_kinetic("extract", str(FIXTURES / name), str(out))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("validate", str(out), "--strict")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout == "" and proc.stderr == ""
    play = tmp_path / "play"
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("check", str(play), "--steps", "all",
                       "--no-media-check")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "story ended" in proc.stdout
