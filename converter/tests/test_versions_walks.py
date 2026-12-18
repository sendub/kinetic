"""Free-roam worlds played once per value the reader picked, and a
choice screen's button offered on the reader's pick, walked to the end
(docs/plan.md Phase 68 item 10; their layouts are test_versions.py).

Each project converts with `kinetic extract`, validates `--strict` with
nothing printed, assembles, and `kinetic check --steps all` walks it to
the story's end with exit 0: Play all routes plays every route once, so
an item no walk shows would be exit 3.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import test_versions as versions
from test_hub_walks import FIXTURES, run_kinetic

pytestmark = pytest.mark.browser

FORMS = {
    "three_way": versions.THREE_WAY,
    "ordered": versions.ORDERED,
    "dispatcher_picked": versions.DISPATCHER_PICKED,
    "gated": versions.GATED,
}


def walk(project: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    proc = run_kinetic("extract", str(project), str(out))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    # Laid out, not kept and read one after another as before.
    assert "kept as before 0" in proc.stdout \
        or "0 hubs and 1 dispatchers played" in proc.stdout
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


@pytest.mark.parametrize("name", sorted(FORMS))
def test_form_walks_to_the_end(name: str, tmp_path: Path) -> None:
    game = tmp_path / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(FORMS[name], encoding="utf-8")
    walk(game.parent, tmp_path)


def test_switches_walks_to_the_end(tmp_path: Path) -> None:
    walk(FIXTURES / "switches", tmp_path)
