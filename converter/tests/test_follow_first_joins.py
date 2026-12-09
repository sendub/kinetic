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

The join may open with a decision instead (Phase 64 item 2): an `if`
chain that is a `follows` decision on an earlier menu, or a menu, each
way of which jumps to a line, a picture or a video, perhaps past a
sound. The pure choice closes onto the line the converter lays out
before a decision straight after another decision's join (the earlier
pick's words, or the menu's caption), which the join's decision hangs
off. A way of that decision showing nothing (it returns, or jumps on to
another menu) is a near miss. The walks of these shapes are
test_follow_first_join_walks.py's.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from kinetic_extract import follow_first as ff
from kinetic_extract.conditions import ENGLISH, FOLLOWS_MENU, Words
from test_follow_first_between import TWO_SCENE, extract, scene_shape
from test_follow_first_menus import TWO
from test_jump_menus import LEAD, detection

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


# An earlier menu setting the variable the join's chain follows, in every
# way (so the chain has no "Otherwise" route), before the storylines.
UMBRELLA = (
    '    menu:\n'
    '        "Take the umbrella?"\n'
    '        "Yes":\n'
    '            $ took_umbrella = "yes"\n'
    '            "You take it."\n'
    '        "No":\n'
    '            $ took_umbrella = "no"\n'
    '            "You leave it."\n'
    '    "Off you go."\n')
JOIN_END = 'label joined:\n    "Together again."\n    return\n'
# The join's ways (12 spaces: inside the chain's or menu's block).
WAYS = (
    'label dry:\n'
    '    "A dry evening."\n'
    '    jump night\n'
    'label wet:\n'
    '    "A wet evening."\n'
    '    jump night\n'
    'label night:\n'
    '    "Together again."\n'
    '    return\n')
CHAIN = ('    if took_umbrella == "yes":\n'
         '        jump dry\n'
         '    elif took_umbrella == "no":\n'
         '        jump wet\n')
MENU = ('    menu:\n'
        '        "Where to now?"\n'
        '        "Home":\n'
        '            jump dry\n'
        '        "Out":\n'
        '            jump wet\n')


def decision_join(base: str, opening: str, ways: str = WAYS) -> str:
    """``base`` (TWO or TWO_SCENE) with the umbrella menu after its lead
    and its join label opening with ``opening`` (a chain or a menu) whose
    ways go on to ``ways``."""
    assert base.count(JOIN_END) == 1 and base.count(LEAD) == 1
    return base.replace(LEAD, LEAD + UMBRELLA).replace(
        JOIN_END, "label joined:\n" + opening + ways)


def closes_into(manifest: dict, ledger: dict, prompt: str
                ) -> tuple[dict, dict, dict]:
    """The follow-first pure choice, checked, closing onto the line the
    join's decision hangs off: (that choice, the join's decision, the
    line). Both chains skipped as ending a storyline, no near miss."""
    branches = {b["id"]: b for b in manifest["branches"]}
    assert "followFirstNearMisses" not in ledger
    [made] = ledger["followFirst"]
    menu = branches[made["decision"]]
    assert "continuingRoute" not in menu and "continueAt" not in menu
    assert made["join"] == "joined"
    chains = [n for n in detection(ledger)
              if n["source"] in made["chains"]]
    assert [n["result"] for n in chains] == ["skipped", "skipped"]
    assert all("ends a storyline of the menu" in n["reason"]
               for n in chains)
    items = manifest["items"]
    ids = [i["id"] for i in items]
    last = max([ids.index(r["end"]) for r in menu["routes"]]
               + [ids.index(s["end"]) for s in menu.get("shared", [])])
    # The close lands on the line straight past the region, which the
    # join's decision hangs off.
    assert ids.index(made["joinItem"]) == last + 1
    [join] = [b for b in manifest["branches"]
              if b["after"] == made["joinItem"]]
    assert join["prompt"] == prompt
    line = items[ids.index(made["joinItem"])]
    assert line["type"] == "text"
    return menu, join, line


def test_a_join_opening_with_a_following_chain(tmp_path: Path) -> None:
    script = decision_join(TWO, CHAIN)
    _out, manifest, ledger = extract(tmp_path, script)
    assert [i.get("text") for i in manifest["items"]] == [
        "Lead.", "You take it.", "You leave it.", "Off you go.",
        "River one.", "River two.", "Hill one.", "Hill two.",
        Words(ENGLISH).say(FOLLOWS_MENU), "A dry evening.",
        "A wet evening.", "Together again."]
    _menu, join, line = closes_into(manifest, ledger,
                                    "Which fits your story so far?")
    umbrella = manifest["branches"][0]
    assert umbrella["prompt"] == "Take the umbrella?"
    # A following decision on the umbrella menu, each route by its pick,
    # no "Otherwise" route, joining at the join's own join.
    assert join["follows"] == umbrella["id"]
    assert [r.get("when") for r in join["routes"]] == [
        [umbrella["routes"][0]["id"]], [umbrella["routes"][1]["id"]]]
    ids = [i["id"] for i in manifest["items"]]
    assert join["continueAt"] == ids[-1]
    assert [r["result"] for r in join["routes"]] == ["continue",
                                                     "continue"]
    assert "audio" not in line
    [note] = [n for n in detection(ledger) if n.get("result") == "detected"
              and n["note"].startswith(f"decision {join['id']}:")]
    assert "kind follows" in note["note"]


def test_a_join_opening_with_a_sound_then_a_following_chain(
        tmp_path: Path) -> None:
    # With a scene between storylines too: the close past the span.
    script = decision_join(TWO_SCENE, '    play sound "audio/chime.ogg"\n'
                           + CHAIN)
    _out, manifest, ledger = extract(tmp_path, script)
    menu, join, line = closes_into(manifest, ledger,
                                   "Which fits your story so far?")
    [made] = ledger["followFirst"]
    [span] = menu["shared"]
    assert span["between"] is True and made["between"] == span["id"]
    assert all(r["then"] == span["id"] for r in menu["routes"])
    assert line["text"] == Words(ENGLISH).say(FOLLOWS_MENU)
    # The join's sound plays on the line the decision hangs off.
    [shot] = line["audio"]["sfx"]
    assert shot["channel"] == "sound"
    assert join["follows"] == manifest["branches"][0]["id"]


def test_a_join_opening_with_a_menu(tmp_path: Path) -> None:
    _out, manifest, ledger = extract(tmp_path, decision_join(TWO, MENU))
    assert [i.get("text") for i in manifest["items"]] == [
        "Lead.", "You take it.", "You leave it.", "Off you go.",
        "River one.", "River two.", "Hill one.", "Hill two.",
        "Where to now?", "A dry evening.", "A wet evening.",
        "Together again."]
    _menu, join, line = closes_into(manifest, ledger, "Where to now?")
    # The menu's caption is the line it hangs off.
    assert line["text"] == "Where to now?"
    assert "follows" not in join
    assert [r["label"] for r in join["routes"]] == ["Home", "Out"]
    assert join["continueAt"] == manifest["items"][-1]["id"]


@pytest.mark.parametrize(("opening", "ways", "stops"), [
    (CHAIN, WAYS.replace('    "A wet evening."\n    jump night\n',
                         '    return\n'), "return"),
    (MENU, WAYS.replace('label wet:\n    "A wet evening."\n',
                        'label wet:\n    menu:\n        "Again?"\n'
                        '        "Yes":\n            "Once more."\n'
                        '        "No":\n            "No more."\n'
                        '    "A wet evening."\n'), "menu:"),
], ids=["chain-returns", "menu-to-menu"])
def test_a_join_decision_with_a_way_showing_nothing_is_a_near_miss(
        tmp_path: Path, opening: str, ways: str, stops: str) -> None:
    script = decision_join(TWO, opening, ways)
    _out, _manifest, ledger = extract(tmp_path, script)
    assert "followFirst" not in ledger
    [miss] = ledger["followFirstNearMisses"]
    assert miss["condition"] == ff.JOIN_DECISION_SHOWS_NOTHING
    # At what stops the way: its `return`, or the menu it goes on to.
    lines = script.splitlines()
    assert lines[int(miss["at"].rsplit(":", 1)[1]) - 1].strip() == stops
