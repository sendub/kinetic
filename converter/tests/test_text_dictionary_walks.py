"""The text dictionary fixture walked to the end (docs/plan.md Phase 68
item 15d; its reading is test_text_dictionary.py and
test_statement_reading.py).

fixtures/text_dictionary, a game written in German whose say statement
looks its lines up in a JSON dictionary and whose pictures, waits and
music go through statements of its own, converts with `kinetic
extract`, validates `--strict` with nothing printed, assembles, and
`kinetic check --steps all` walks it to the story's end showing the
dictionary's English lines over the game's own pictures, then again in
the game's French.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from test_jump_menus import run_kinetic
from test_settings_walks import _walk
from test_text_dictionary import ENGLISH, FIXTURE

pytestmark = pytest.mark.browser


def test_fixture_walks_to_the_end_in_english(tmp_path: Path) -> None:
    _walk([FIXTURE], None, tmp_path)
    out, play = tmp_path / "out", tmp_path / "play"
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    # Every picture is one of the game's own, shown by its statements.
    pictures = [i for i in manifest["items"] if i.get("file")]
    assert len(pictures) == 4
    for item in pictures:
        assert (play / item["file"]).is_file()
    # The walk shows the dictionary's English.
    proc = run_kinetic("check", str(play), "--steps", "all",
                       "--no-media-check")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    shown = re.findall(r'^\s*\d+: \S+ "(.*)"', proc.stdout, re.M)
    for _speaker, text in ENGLISH:
        assert text in shown, proc.stdout
    # And in the game's French.
    proc = run_kinetic("check", str(play), "--steps", "all",
                       "--no-media-check", "--lang", "fr")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "Le port est calme dans la brume du matin." in proc.stdout
    assert "La Mouette est toujours en retard." in proc.stdout
