"""Labels handed to the game's code, walked to the end (docs/plan.md
Phase 68 item 16e; their readings are test_handed_labels.py).

Each project converts with `kinetic extract`, validates `--strict` with
nothing printed, assembles, and `kinetic check --steps all` walks it to
the story's end with exit 0: events kept as objects, doors made in a
loop, rooms filled at run time, a move action class, a quest framework's
`label=`, rooms in a JSON and an `.ini` file, jumps kept as text, and a
kept screen's `Call ("x")` buttons.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import test_handed_labels as forms
from test_hub_walks import run_kinetic

pytestmark = pytest.mark.browser


@pytest.mark.parametrize("name", sorted(forms.FORMS))
def test_the_story_walks_to_the_end(name: str, tmp_path: Path) -> None:
    project = forms.written(tmp_path, *forms.FORMS[name])
    out, play = tmp_path / "out", tmp_path / "play"
    proc = run_kinetic("extract", str(project), str(out))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "handed to the game's code" in proc.stdout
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
    assert f'"{forms.READ[name][0][-2]}"' in steps[-2]
