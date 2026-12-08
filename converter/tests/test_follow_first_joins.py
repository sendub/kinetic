"""'Which path to follow first' joins that open with cues (docs/plan.md
Phase 64 item 1; kinetic_extract.follow_first, docs/extracting.md, "Which
path to follow first").

The join label may open with statements that show nothing (a sound, a
`stop`, a `hide`, a bare `with`, a `$` line) before its first line,
picture or video: the menu is still a pure choice whose routes are the
storylines, the scene between storylines its between-only shared span
and the join laid out once after it, its first shown item carrying the
cues as any item does. A join that shows nothing before its next jump or
its end stays a near miss. Extract only: the walks of these shapes are
test_follow_first_between.py's.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from kinetic_extract import follow_first as ff
from test_follow_first_between import TWO_SCENE, extract, scene_shape
from test_jump_menus import detection

JOIN = 'label joined:\n    "Together again."\n'


def with_join(opening: str, rest: str = '    "Together again."\n') -> str:
    """TWO_SCENE with the join label opening with ``opening`` before
    ``rest`` (4 spaces a line)."""
    assert TWO_SCENE.count(JOIN) == 1
    return TWO_SCENE.replace(JOIN, "label joined:\n" + opening + rest)


def pure_choice(manifest: dict, ledger: dict) -> dict:
    """The follow-first shape, checked: a pure choice whose routes go on
    to the between-only span, both chains skipped as ending a storyline
    of the menu, no near miss; the join's first item, which the choice
    closes onto."""
    menu, span = scene_shape(manifest)
    assert "followFirstNearMisses" not in ledger
    [made] = ledger["followFirst"]
    assert made["decision"] == menu["id"] and made["between"] == span["id"]
    assert made["join"] == "joined"
    chains = [n for n in detection(ledger)
              if n["source"] in made["chains"]]
    assert [n["result"] for n in chains] == ["skipped", "skipped"]
    assert all("ends a storyline of the menu" in n["reason"]
               for n in chains)
    items = manifest["items"]
    ids = [i["id"] for i in items]
    assert ids.index(made["joinItem"]) == ids.index(span["end"]) + 1
    return items[ids.index(made["joinItem"])]


def test_a_join_opening_with_a_sound(tmp_path: Path) -> None:
    _out, manifest, ledger = extract(tmp_path, with_join(
        '    play sound "audio/chime.ogg"\n'
        '    scene bg with fade\n', '    "Together again."\n'))
    first = pure_choice(manifest, ledger)
    # One item: the picture with the line on it, the sound on it.
    assert first["type"] == "image" and first["file"].startswith("media/")
    assert first["text"] == "Together again."
    assert first is manifest["items"][-1]
    [shot] = first["audio"]["sfx"]
    assert shot["channel"] == "sound"


def test_a_join_opening_with_a_stop(tmp_path: Path) -> None:
    # Music from the lead on, stopped at the join.
    script = with_join('    stop music fadeout 1.0\n').replace(
        '    scene bg\n',
        '    scene bg\n    play music "audio/chime.ogg"\n', 1)
    _out, manifest, ledger = extract(tmp_path, script)
    first = pure_choice(manifest, ledger)
    assert first["text"] == "Together again."
    assert first["audio"] == {"music": None, "fadeMs": 1000}


def test_a_join_opening_with_a_hide(tmp_path: Path) -> None:
    _out, manifest, ledger = extract(tmp_path, with_join(
        '    play sound "audio/chime.ogg"\n'
        '    hide dusk with dissolve\n'))
    first = pure_choice(manifest, ledger)
    assert first["text"] == "Together again."
    [shot] = first["audio"]["sfx"]
    assert shot["channel"] == "sound"


def test_a_join_opening_with_a_with(tmp_path: Path) -> None:
    _out, manifest, ledger = extract(tmp_path, with_join(
        '    play sound "audio/chime.ogg"\n'
        '    with fade\n'))
    first = pure_choice(manifest, ledger)
    assert first["text"] == "Together again."
    [shot] = first["audio"]["sfx"]
    assert shot["channel"] == "sound"


def test_a_join_opening_with_a_python_line(tmp_path: Path) -> None:
    _out, manifest, ledger = extract(tmp_path, with_join(
        '    $ mood = "calm"\n'
        '    play sound "audio/chime.ogg"\n'))
    first = pure_choice(manifest, ledger)
    assert first["text"] == "Together again."
    [shot] = first["audio"]["sfx"]
    assert shot["channel"] == "sound"


@pytest.mark.parametrize("rest", [
    '    return\n',
    '    jump later\nlabel later:\n    "Later on."\n',
], ids=["end", "jump"])
def test_a_join_showing_nothing_first_is_a_near_miss(
        tmp_path: Path, rest: str) -> None:
    script = with_join('    play sound "audio/chime.ogg"\n'
                       '    $ mood = "calm"\n', rest)
    _out, _manifest, ledger = extract(tmp_path, script)
    assert "followFirst" not in ledger
    [miss] = ledger["followFirstNearMisses"]
    assert miss["condition"] == ff.JOIN_SHOWS_NOTHING
    # At the join's first statement, as before.
    lines = script.splitlines()
    assert lines[int(miss["at"].rsplit(":", 1)[1]) - 1].strip() \
        == 'play sound "audio/chime.ogg"'
