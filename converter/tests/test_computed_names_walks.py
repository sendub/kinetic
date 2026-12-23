"""Computed names read in the script's order, walked to the end
(docs/plan.md Phase 68 item 16d; their readings are
test_computed_names.py).

Each project converts with `kinetic extract`, validates `--strict` with
nothing printed, assembles, and `kinetic check --steps all` walks it to
the story's end with exit 0: a story told day by day from a list, which
a main menu's button starts, and chapters each jumping to the next by
its number.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import test_computed_names as forms
from test_hub_walks import run_kinetic

pytestmark = pytest.mark.browser

FORMS = {
    "day_list": (forms.DAY_LIST, "The boat leaves at midnight.",
                 "walk: a screen also starts the story at run_day"),
    "chapters": (forms.CHAPTERS, "Thank you for reading.",
                 "candidate labels walked 3"),
}


@pytest.mark.parametrize("name", sorted(FORMS))
def test_the_story_walks_to_the_end(name: str, tmp_path: Path) -> None:
    script, before, summary = FORMS[name]
    game = tmp_path / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(script, encoding="utf-8")
    out, play = tmp_path / "out", tmp_path / "play"
    proc = run_kinetic("extract", str(game.parent), str(out))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert summary in proc.stdout
    proc = run_kinetic("validate", str(out), "--strict")
    assert proc.returncode == 0 and proc.stdout == "" \
        and proc.stderr == "", proc.stdout + proc.stderr
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("check", str(play), "--steps", "all",
                       "--no-media-check")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    walked = proc.stdout.split("story ended")
    assert len(walked) == 2, proc.stdout
    steps = walked[0].splitlines()
    assert '"The end."' in steps[-1]
    assert f'"{before}"' in steps[-2]
