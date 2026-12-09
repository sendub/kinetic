"""A converted game with sprites and a layered image validates with
`--strict` and plays to its end in `kinetic check`, media check included
(docs/plan.md Phase 64 item 9). The pictures are generated, as in
test_sprites.py."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

from test_sprites import extract, figure, project

pytestmark = pytest.mark.browser

REPO_ROOT = Path(__file__).resolve().parents[2]

SCRIPT = '''\
define e = Character("Eve", image="eve")
layeredimage kit:
    always "kit_base"
    group face:
        attribute smile default
        attribute frown
label start:
    scene bg room
    show eve happy at left
    e "Eve stands at the left."
    show ann at right with dissolve
    e sad "Ann joins her."
    show kit frown at center
    "Kit frowns between them."
    hide eve
    "Eve leaves."
    scene bg hall
    "An empty hall."
'''


def run_kinetic(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "kinetic_extract.kinetic_cli", *args],
        capture_output=True, text=True, cwd=REPO_ROOT, timeout=300)


def test_a_game_with_sprites_validates_and_plays(tmp_path: Path) -> None:
    pictures: dict[str, Image.Image] = {
        "kit_base.png": figure((90, 90, 90)),
        "kit_face_smile.png": figure((250, 250, 0), (15, 25, 25, 30)),
        "kit_face_frown.png": figure((0, 250, 250), (15, 26, 25, 30))}
    out = tmp_path / "out"
    manifest, _ledger, _ = extract(project(tmp_path, SCRIPT, pictures), out)
    assert [len(i.get("layers", [])) for i in manifest["items"]] == \
        [1, 2, 4, 3, 0]
    proc = run_kinetic("validate", str(out), "--strict")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout == proc.stderr == ""
    play = tmp_path / "play"
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("check", str(play), "--steps", "all")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "story ended" in proc.stdout
    assert "never shown" not in proc.stdout
