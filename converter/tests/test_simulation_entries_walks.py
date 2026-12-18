"""Free-roam worlds entered by other ways, walked to the end (docs/plan.md
Phase 68 item 9b; their layouts are test_simulation_entries.py).

Each synthetic project converts with `kinetic extract`, validates
`--strict` with nothing printed, assembles, and `kinetic check --steps
all` walks it to the story's end with exit 0: Play all routes plays every
route once, so an item no walk shows would be exit 3.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import test_simulation_entries as entries
from test_hub_walks import run_kinetic

pytestmark = pytest.mark.browser

FORMS = {
    "elsewhere": entries.ELSEWHERE,
    "at_start": entries.AT_START,
    "rooms": entries.ROOMS,
    "shown_first": entries.SHOWN_FIRST,
    "in_an_arm": entries.IN_AN_ARM,
    "from_an_arm": entries.FROM_AN_ARM,
    "dispatcher": entries.DISPATCHER,
}


@pytest.mark.parametrize("name", sorted(FORMS))
def test_form_walks_to_the_end(name: str, tmp_path: Path) -> None:
    game = tmp_path / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(FORMS[name], encoding="utf-8")
    out = tmp_path / "out"
    proc = run_kinetic("extract", str(game.parent), str(out))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "story days: " in proc.stdout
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
