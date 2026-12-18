"""Menus that leave a free-roam world, chains a world cannot tell, and
values its ways in bring many of, walked to the end (docs/plan.md Phase
68 item 10b; their layouts are test_world_forks.py).

Each project converts with `kinetic extract`, validates `--strict` with
nothing printed, assembles, and `kinetic check --steps all` walks it to
the story's end with exit 0: Play all routes plays every route once, so
an item no walk shows would be exit 3.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import test_world_forks as forks
from test_versions_walks import walk

pytestmark = pytest.mark.browser

FORMS = {
    "leaves": forks.LEAVES,
    "leaves_back": forks.LEAVES_BACK,
    "at_the_way_in": forks.AT_THE_WAY_IN,
    "dispatcher_leaves": forks.DISPATCHER_LEAVES,
    "meter": forks.METER,
    "meter_eight": forks.METER_EIGHT,
    "chain_eight": forks.CHAIN_EIGHT,
    "counted": forks.COUNTED,
}


@pytest.mark.parametrize("name", sorted(FORMS))
def test_form_walks_to_the_end(name: str, tmp_path: Path) -> None:
    game = tmp_path / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(FORMS[name], encoding="utf-8")
    walk(game.parent, tmp_path)
