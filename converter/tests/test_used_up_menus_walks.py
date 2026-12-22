"""Looping menus that fall through once used up, walked to the end
(docs/plan.md Phase 68 item 16b; their layouts are test_used_up_menus.py).

Each project converts with `kinetic extract`, validates `--strict` with
nothing printed, assembles, and `kinetic check --steps all` walks it to
the story's end with exit 0, through the lines after each used-up menu:
the pure choice closes once every route is read and the story goes on
past it, so an item no walk shows would be exit 3.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import test_used_up_menus as used_up
from test_hub_walks import run_kinetic

pytestmark = pytest.mark.browser

FORMS = {
    "set": (used_up.SET, "The end."),
    "flags": (used_up.FLAGS, "The end."),
    "counters": (used_up.COUNTERS, "We head home."),
    "count_out": (used_up.COUNT_OUT, "Off to the park."),
    "called": (used_up.CALLED, "Time for bed."),
    "dispatch": (used_up.DISPATCH, "The end."),
    "guarded": (used_up.GUARDED, "We part as friends."),
    "scenes": (used_up.SCENES, "Home again."),
    "one_choice": (used_up.ONE_CHOICE, "That is all."),
}


@pytest.mark.parametrize("name", sorted(FORMS))
def test_used_up_menu_walks_to_the_end(name: str, tmp_path: Path) -> None:
    script, last = FORMS[name]
    game = tmp_path / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(script, encoding="utf-8")
    out, play = tmp_path / "out", tmp_path / "play"
    proc = run_kinetic("extract", str(game.parent), str(out))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "unreached 0" in proc.stdout
    proc = run_kinetic("validate", str(out), "--strict")
    assert proc.returncode == 0 and proc.stdout == "" \
        and proc.stderr == "", proc.stdout + proc.stderr
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("check", str(play), "--steps", "all",
                       "--no-media-check")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "story ended" in proc.stdout
    assert f'"{last}"' in proc.stdout.split("story ended")[0] \
        .splitlines()[-1]
