"""A game converted through the statement hook plays to its end in
`kinetic check`, media check included (docs/plan.md Phase 64 item 12):
the chat lines in the hook's `phone` box with their bubbles, the phone a
layer of the picture. The game and the hook are test_statement_hook.py's
synthetic ones."""

from __future__ import annotations

from pathlib import Path

import pytest

from test_jump_menus import run_kinetic
from test_statement_hook import convert, lines, project, write_hook

pytestmark = pytest.mark.browser


def test_a_converted_chat_plays_to_its_end(tmp_path: Path) -> None:
    out, manifest, _ledger, _summary = convert(
        tmp_path, project(tmp_path), write_hook(tmp_path))
    assert [line[2] for line in lines(manifest)] == [
        None, "phone", "phone", "phone", None]
    play = tmp_path / "play"
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("check", str(play), "--steps", "all")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "story ended" in proc.stdout
