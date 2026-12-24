"""Registered movies and lines without their picture, walked to the end
(docs/plan.md Phase 68 item 16f; how they convert is
test_registered_movies.py): `kinetic check --steps all` shows every item
and exits 0.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_hub_walks import run_kinetic
from test_registered_movies import LOOP, project

pytestmark = pytest.mark.browser


def test_movies_and_lines_without_a_picture_walk_to_the_end(
        tmp_path: Path) -> None:
    """The story opens on a line whose picture does not ship, plays a
    registered movie of each kind with its line, and says a route's line
    over the picture before it."""
    root = project(tmp_path, LOOP + '''
label start:
    scene broken
    "In the dark."
    scene rain
    "It rains."
    scene wave_once
    "She waves."
    menu:
        "Follow her?"
        "Yes":
            scene broken
            "The dark lane."
        "No":
            "You stay."
    scene bg
    "Home."
    return
''', ("videos/rain.webm", "videos/wave_once.webm"))
    out, play = tmp_path / "out", tmp_path / "play"
    proc = run_kinetic("extract", str(root), str(out))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("validate", str(out), "--strict")
    assert proc.returncode == 0 and proc.stdout == "" \
        and proc.stderr == "", proc.stdout + proc.stderr
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("check", str(play), "--steps", "all")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "story ended" in proc.stdout
    for line in ("In the dark.", "It rains.", "She waves.",
                 "The dark lane.", "You stay.", "Home."):
        assert f'"{line}"' in proc.stdout
