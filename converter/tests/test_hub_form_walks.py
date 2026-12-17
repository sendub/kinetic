"""The screen choices and hubs entered more than once that item 7b lays
out, walked to the end (docs/plan.md Phase 68 item 7b;
kinetic_extract.hubs; their layouts are test_hub_forms.py).

Each project converts with `kinetic extract`, validates `--strict` with
nothing printed, assembles, and `kinetic check --steps all` walks it to
the story's end with exit 0: Play all routes plays every route once, so
an item no walk shows would be exit 3.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_hub_forms import WALKED
from test_hub_walks import run_kinetic

pytestmark = pytest.mark.browser


@pytest.mark.parametrize("name", sorted(WALKED))
def test_project_walks_to_the_end(name: str, tmp_path: Path) -> None:
    game = tmp_path / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(WALKED[name], encoding="utf-8")
    out = tmp_path / "out"
    proc = run_kinetic("extract", str(game.parent), str(out))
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
