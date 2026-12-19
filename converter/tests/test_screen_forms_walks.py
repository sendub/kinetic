"""Free-roam screens written the ways the corpus writes them, walked to
the end (docs/plan.md Phase 68 item 14; their layouts are
test_screen_forms.py).

Each project converts with `kinetic extract`, validates `--strict` with
nothing printed, assembles, and `kinetic check --steps all` walks it to
the story's end with exit 0: Play all routes plays every route once, so
an item no walk shows would be exit 3.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import test_screen_forms as forms
from test_versions_walks import walk

pytestmark = pytest.mark.browser

FORMS = {
    "init_screen": forms.INIT_SCREEN,
    "parameters": forms.PARAMETERS,
    "if_action": forms.IF_ACTION,
    "shown": forms.SHOWN,
    "click": forms.CLICK,
    "door": forms.DOOR,
    "panel": forms.PANEL,
    "armed": forms.ARMED,
}


@pytest.mark.parametrize("name", sorted(FORMS))
def test_form_walks_to_the_end(name: str, tmp_path: Path) -> None:
    game = tmp_path / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(FORMS[name], encoding="utf-8")
    walk(game.parent, tmp_path)
