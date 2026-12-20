"""The run-time hook engine's worlds walked to the end (docs/plan.md
Phase 68 item 15; their layouts are test_hook_engine.py).

The fixture project, the engine in another style (no way out of its
world) and a build whose store is loaded from a data file each convert
with `kinetic extract`, validate `--strict` with nothing printed,
assemble, and `kinetic check --steps all` walks them to the story's end
with exit 0: Play all routes plays every route once, so an item no walk
shows would be exit 3. Each walk is of the world the adapter laid out:
the build ledger names it, and the story holds the lines its scenes
show (read as written, the engine's loop shows none of them).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kinetic_extract import hook_engine
from test_hook_engine import FIXTURE, OTHER, SAVED, SAVED_WORLD
from test_settings_editions import project
from test_settings_walks import _walk

pytestmark = pytest.mark.browser


def _laid_out(tmp_path: Path, line: str) -> None:
    out = tmp_path / "out"
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    assert ledger["adapter"]["name"] == hook_engine.NAME
    assert hook_engine.WORLD in [h["hub"] for h in ledger["hubs"]]
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    assert line in [i.get("text") for i in manifest["items"]]


def test_fixture_walks_to_the_end(tmp_path: Path) -> None:
    _walk([FIXTURE], None, tmp_path)
    _laid_out(tmp_path, "Lanterns on the quay, round loaves on every "
              "table.")


def test_a_world_with_no_way_out_walks_to_the_end(tmp_path: Path) -> None:
    _walk([project(tmp_path, "other", OTHER)], None, tmp_path)
    _laid_out(tmp_path, "The ledger is closed now, its last page signed.")


def test_a_store_from_a_data_file_walks_to_the_end(tmp_path: Path) -> None:
    game = project(tmp_path, "saved", SAVED)
    (game / "game" / "saved_world.json").write_text(
        json.dumps(SAVED_WORLD), encoding="utf-8")
    _walk([game], None, tmp_path)
    _laid_out(tmp_path, "The ledger is closed now, its last page signed.")
