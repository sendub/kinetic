"""Scenes a route holds one after another, walked to the end (docs/plan.md
Phase 68 item 16f; how they convert is test_scenes_in_a_row.py): `kinetic
check --steps all` shows every item and exits 0, where it exited 3.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import test_scenes_in_a_row as row
from test_chance_walks import _walk_in_line

pytestmark = pytest.mark.browser


def test_every_scene_of_a_route_is_shown(tmp_path: Path) -> None:
    _walk_in_line(row.project(tmp_path, row.DOORS), tmp_path)
