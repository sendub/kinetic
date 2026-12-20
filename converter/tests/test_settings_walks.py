"""Settings, galleries and episodes, walked to the end (docs/plan.md
Phase 68 item 12; their layouts are test_settings_editions.py).

Each project converts with `kinetic extract` (with its hints file where
it has one), validates `--strict` with nothing printed, assembles, and
`kinetic check --steps all` walks it to the story's end with exit 0:
Play all routes plays every route once, so an item no walk shows would
be exit 3.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import test_settings_editions as forms
from helpers import REPO_ROOT
from test_hub_walks import run_kinetic

pytestmark = pytest.mark.browser

FIXTURES = REPO_ROOT / "fixtures" / "free_roam"

# name -> (the projects' scripts, the hints file or None).
FORMS = {
    "toggle_menu": ([forms.TOGGLE_MENU], None),
    "toggle_off": ([forms.TOGGLE_MENU],
                   {"settings": {"persistent.rough": False}}),
    "variant": ([forms.VARIANT], None),
    "disabled": ([forms.DISABLED], None),
    "edition": ([forms.EDITION], None),
    "listed_gallery": ([forms.LISTED_GALLERY], None),
    "gallery": ([forms.GALLERY], None),
    "two_builds": ([forms.FIRST, forms.SECOND], forms.MAPPED),
    "build_alone": ([forms.SECOND], forms.ALONE),
}


def _walk(projects: list[Path], hints: dict | None, tmp_path: Path) -> None:
    out, play = tmp_path / "out", tmp_path / "play"
    args = ["extract", *map(str, projects), str(out)]
    if hints is not None:
        path = tmp_path / "hints.json"
        path.write_text(json.dumps(hints), encoding="utf-8")
        args += ["--hints", str(path)]
    proc = run_kinetic(*args)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("validate", str(out), "--strict")
    assert proc.returncode == 0 and proc.stdout == "" \
        and proc.stderr == "", proc.stdout + proc.stderr
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("check", str(play), "--steps", "all",
                       "--no-media-check")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "story ended" in proc.stdout


@pytest.mark.parametrize("name", sorted(FORMS))
def test_form_walks_to_the_end(name: str, tmp_path: Path) -> None:
    scripts, hints = FORMS[name]
    projects = [forms.project(tmp_path, f"p{n}", script)
                for n, script in enumerate(scripts, start=1)]
    _walk(projects, hints, tmp_path)


def test_settings_fixture_walks_to_the_end(tmp_path: Path) -> None:
    _walk([FIXTURES / "settings"], None, tmp_path)
