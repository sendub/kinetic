"""A world behind many calls, walked to the end (docs/plan.md Phase 68
item 14c; its layout is test_values_walk.py).

The project converts with `kinetic extract`, validates `--strict` with
nothing printed, assembles, and `kinetic check --steps all` walks it to
the story's end with exit 0: Play all routes plays every route once, so
an item no walk shows would be exit 3.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_values_walk import library
from test_versions_walks import walk

pytestmark = pytest.mark.browser


def test_a_world_behind_many_calls_walks_to_the_end(tmp_path: Path) -> None:
    game = tmp_path / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(library(), encoding="utf-8")
    walk(game.parent, tmp_path)
