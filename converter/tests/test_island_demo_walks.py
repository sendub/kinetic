"""fixtures/island_demo built as its builder builds it and played to the
end (docs/plan.md Phase 68 item 17; what it converts to is
test_island_demo.py).

`fixtures/build_island_demo.py` makes the folder, and `kinetic check
--steps all` walks it: Play all routes plays every route once, so an item
no walk shows would be exit 3.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from helpers import REPO_ROOT
from test_hub_walks import run_kinetic

pytestmark = pytest.mark.browser

BUILD = REPO_ROOT / "fixtures" / "build_island_demo.py"


def build(out: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(BUILD), "--out", str(out)],
                          cwd=REPO_ROOT, capture_output=True, text=True,
                          timeout=300)


def test_built_demo_plays_to_the_end(tmp_path: Path) -> None:
    play = tmp_path / "play"
    for _again in range(2):  # a second build replaces the first
        proc = build(play)
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert "unreached 0" in proc.stdout
    proc = run_kinetic("check", str(play), "--steps", "all")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "story ended" in proc.stdout
    items = json.loads((play / "manifest.json").read_text("utf-8"))["items"]
    assert f"visited {len(items)} of {len(items)} items" in proc.stdout


def test_builder_replaces_only_a_built_game(tmp_path: Path) -> None:
    kept = tmp_path / "notes.txt"
    kept.write_text("mine", encoding="utf-8")
    proc = build(tmp_path)
    assert proc.returncode == 1
    assert "not replacing it" in proc.stderr
    assert kept.read_text("utf-8") == "mine"
