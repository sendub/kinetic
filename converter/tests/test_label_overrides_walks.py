"""`config.label_overrides` and the gallery-copy rule, walked to the end
(docs/plan.md Phase 68 item 16c; their readings are
test_label_overrides.py).

Each project converts with `kinetic extract`, validates `--strict` with
nothing printed, assembles, and `kinetic check --steps all` walks it to
the story's end with exit 0: the mod's labels the redirected jumps,
calls and buttons play, and a town whose scenes copy a festival nothing
reaches, read as the story it is.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import test_label_overrides as forms
from test_hub_walks import run_kinetic

pytestmark = pytest.mark.browser

FORMS = {
    "overrides": (forms.OVERRIDES, "The tavern is loud with songs.",
                  "The end.", "label overrides: 4 honoured, 4 jumps"),
    "screen_scenes": (forms.SCREEN_SCENES, "It falls a long way.",
                      "The end.", "gallery copy 3"),
}


@pytest.mark.parametrize("name", sorted(FORMS))
def test_the_story_walks_to_the_end(name: str, tmp_path: Path) -> None:
    script, before, last, summary = FORMS[name]
    game = tmp_path / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(script, encoding="utf-8")
    out, play = tmp_path / "out", tmp_path / "play"
    proc = run_kinetic("extract", str(game.parent), str(out))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert summary in proc.stdout
    proc = run_kinetic("validate", str(out), "--strict")
    assert proc.returncode == 0 and proc.stdout == "" \
        and proc.stderr == "", proc.stdout + proc.stderr
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("check", str(play), "--steps", "all",
                       "--no-media-check")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    walked = proc.stdout.split("story ended")
    assert len(walked) == 2, proc.stdout
    steps = walked[0].splitlines()
    assert f'"{last}"' in steps[-1]
    assert f'"{before}"' in steps[-2]
