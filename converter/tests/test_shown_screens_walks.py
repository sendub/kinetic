"""A shown screen's buttons read after the story goes on past it, walked
to the end (docs/plan.md Phase 68 item 15b; the manifests are
test_shown_screens.py).

Each project converts with `kinetic extract`, validates `--strict` with
nothing printed, assembles, and `kinetic check --steps all` walks it to
the story's end with exit 0: Play all routes plays every route once, so
an item no walk shows would be exit 3.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import test_shown_screens as shown
from test_hub_walks import run_kinetic

pytestmark = pytest.mark.browser

FORMS = {
    "door": shown.DOOR,
    "phone": shown.PHONE,
}


@pytest.mark.parametrize("name", sorted(FORMS))
def test_form_walks_to_the_end(name: str, tmp_path: Path) -> None:
    game = tmp_path / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(FORMS[name], encoding="utf-8")
    out, play = tmp_path / "out", tmp_path / "play"
    proc = run_kinetic("extract", str(game.parent), str(out))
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
