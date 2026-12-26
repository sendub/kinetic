"""`getattr(persistent, ...)` read (docs/plan.md Phase 68 item 3;
docs/extracting.md, "Variables in text" and "Conditions").

`$ x = getattr(persistent, 'NAME', DEFAULT)` reads as `persistent.NAME`
where the values' walk knows that value, else as DEFAULT where nothing
has set the field yet on any way the story reaches the line (a first
playthrough), for `[x]` fields and conditions alike. Without a default,
or where the field's value is not known (it differs on the ways there),
the field stays as written and is reported, as `[persistent.NAME]`
would be.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_conditions import PROMPT, decision_shape
from test_jump_menus import check_folder, texts
from test_text_values import extract, kept, lines

pytestmark = pytest.mark.browser

START = 'label start:\n    scene bg\n'


def naming(input_call: str) -> str:
    """The reader names the hero, the name kept in persistent data, read
    back later with a default."""
    return (
        START +
        f'    $ Player = {input_call}\n'
        '    if Player == "":\n'
        '        $ Player = _("Anonymous")\n'
        '    $ persistent.Player = Player\n'
        '    "Hello, [Player]."\n'
        '    jump later\n'
        'label later:\n'
        '    $ Player = getattr(persistent, \'Player\', _("Anonymous"))\n'
        '    "Welcome back, [Player]!"\n'
        '    "Still [Player]."\n'
        '    return\n')


def said(manifest: dict) -> list[str]:
    return [t for _s, t in lines(manifest)]


# --- fields -----------------------------------------------------------------

def test_a_known_persistent_value_fills_the_field(tmp_path: Path) -> None:
    """The request's case: the name the reader gets by pressing Enter is
    kept in persistent data and read back with getattr."""
    out, manifest, ledger, _err = extract(
        tmp_path, naming('renpy.input(_("You can call me..."), '
                         'length=25)'))
    assert said(manifest) == ["Hello, Anonymous.", "Welcome back, Anonymous!",
                              "Still Anonymous."]
    assert ledger["interpolations"]["kept"] == []
    check_folder(tmp_path, out, manifest)


def test_the_known_value_wins_over_the_default(tmp_path: Path) -> None:
    out, manifest, ledger, _err = extract(
        tmp_path, naming('renpy.input("Name?", default="Sam")'))
    assert said(manifest) == ["Hello, Sam.", "Welcome back, Sam!",
                              "Still Sam."]
    assert ledger["interpolations"]["kept"] == []


def test_an_unknown_persistent_value_gives_the_default(
        tmp_path: Path) -> None:
    """A field the script never sets (a later episode converted alone):
    the default, a `_()` text or another variable's value."""
    script = (
        'default pal_default = "Cy"\n'
        + START +
        '    $ hero = getattr(persistent, "hero", _("Anonymous"))\n'
        '    python:\n'
        '        pal = getattr(store.persistent, "pal", pal_default)\n'
        '    "Hi [hero], this is [pal]."\n'
        '    "And [getattr(persistent, \'pet\', \'Rex\')]."\n'
        '    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert said(manifest) == ["Hi Anonymous, this is Cy.", "And Rex."]
    assert ledger["interpolations"]["kept"] == []
    check_folder(tmp_path, out, manifest)


def test_the_default_until_the_story_sets_the_field(tmp_path: Path) -> None:
    """On a first playthrough the field is empty until a line sets it:
    the default before, the value after, though one value is all the
    script ever gives it."""
    script = (
        START +
        '    $ pal = getattr(persistent, "pal", "Bo")\n'
        '    "Pal [pal]."\n'
        '    $ persistent.pal = "Ann"\n'
        '    $ pal = getattr(persistent, "pal", "Bo")\n'
        '    "Pal now [pal], kept as [persistent.pal]."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert said(manifest) == ["Pal Bo.", "Pal now Ann, kept as Ann."]
    assert ledger["interpolations"]["kept"] == []


def test_no_default_and_an_unknown_value_keep_the_field(
        tmp_path: Path) -> None:
    """Without a default Ren'Py's empty field is None: the field stays as
    written, as before, reported with the persistent field's why."""
    script = (
        START +
        '    $ who = getattr(persistent, "who")\n'
        '    "Who is [who]?"\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert said(manifest) == ["Who is [who]?"]
    assert kept(ledger) == {
        "who": (1, "is read from persistent.who, which is never set by "
                   "the script")}


NAME_IT = ('        "Name the cat.":\n'
           '            $ persistent.cat = "Tom"\n')
LEAVE_IT = ('        "Leave it.":\n'
            '            pass\n')


@pytest.mark.parametrize("choices", [NAME_IT + LEAVE_IT, LEAVE_IT + NAME_IT],
                         ids=["named-first", "left-first"])
def test_a_field_set_on_one_way_only_is_not_the_default(
        tmp_path: Path, choices: str) -> None:
    """A choice sets the field, the other does not: the field is not set
    yet on one way, so neither its value nor the default is shown,
    whichever way the walk meets first."""
    script = (
        START +
        '    menu:\n'
        + choices +
        '    $ cat = getattr(persistent, "cat", "the cat")\n'
        '    "There goes [cat]."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert "There goes [cat]." in said(manifest)
    assert set(kept(ledger)) == {"cat"}


# --- conditions -------------------------------------------------------------

def test_a_condition_on_a_known_copy_takes_its_arm(tmp_path: Path) -> None:
    """The getattr line reads as the literal the walk knows there, so the
    arm no value takes is left out and the chain read in line."""
    script = (
        START +
        '    $ persistent.met = True\n'
        '    "Lead."\n'
        '    jump later\n'
        'label later:\n'
        '    $ met = getattr(persistent, "met", False)\n'
        '    if met:\n'
        '        "We met, [met]."\n'
        '    else:\n'
        '        "Strangers."\n'
        '    "End."\n'
        '    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert texts(manifest) == ["Lead.", "We met, True.", "End."]
    assert "branches" not in manifest or manifest["branches"] == []
    assert any(r["reason"].startswith("if arm never taken")
               for r in ledger["report"])
    check_folder(tmp_path, out, manifest)


def test_a_condition_on_the_default_takes_its_arm(tmp_path: Path) -> None:
    script = (
        START +
        '    $ met = getattr(persistent, "met", False)\n'
        '    if met:\n'
        '        "We met."\n'
        '    else:\n'
        '        "Strangers, [met]."\n'
        '    "End."\n'
        '    return\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert texts(manifest) == ["Strangers, False.", "End."]


def test_a_condition_on_an_unknown_copy_is_the_readers_pick(
        tmp_path: Path) -> None:
    """The field differs on the ways there: the line reads as `met =
    persistent.met`, which the reader picks, and a test of the getattr
    itself reads as a test of the field, which the menu before it answers
    (docs/plan.md Phase 69 item 7)."""
    script = (
        START +
        '    menu:\n'
        '        "Meet":\n'
        '            $ persistent.met = True\n'
        '        "Skip":\n'
        '            $ persistent.met = False\n'
        '    if getattr(persistent, "met", False):\n'
        '        "Remembered."\n'
        '    $ met = getattr(persistent, "met", False)\n'
        '    if met:\n'
        '        "We met."\n'
        '    else:\n'
        '        "Strangers."\n'
        '    "End."\n'
        '    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert decision_shape(manifest) == {
        "prompt": PROMPT, "follows": None,
        "routes": [
            ("met is set", "We met.", "We met.", "continue", None),
            ("met is not set", "Strangers.", "Strangers.", "continue",
             None)],
        "continueAt": "End."}
    (entry,) = ledger["conditions"]
    assert entry["readerPicks"] == (
        "met is set from another variable (persistent.met) at "
        "game/script.rpy:10")
    said = {item["id"]: item.get("text") for item in manifest["items"]}
    meet, skip = manifest["branches"][0]["routes"]
    assert said[meet["end"]] == "Remembered."
    assert said[skip["end"]] == "Skip"
    check_folder(tmp_path, out, manifest)


def test_the_requests_condition_after_the_getattr(tmp_path: Path) -> None:
    """The request's name, tested after it is read back: the name is also
    what the reader types, so the reader still picks the arm; the lines
    after it show the name."""
    script = naming('renpy.input(_("You can call me..."), length=25)') \
        .replace('    "Still [Player]."\n',
                 '    if Player == "Anonymous":\n'
                 '        "No name given."\n'
                 '    else:\n'
                 '        "A fine name."\n'
                 '    "Still [Player]."\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert said(manifest) == ["Hello, Anonymous.", "Welcome back, Anonymous!",
                              "No name given.", "A fine name.",
                              "Still Anonymous."]
    assert ledger["interpolations"]["kept"] == []
    (entry,) = ledger["conditions"]
    assert entry["labels"] == ["Player is Anonymous",
                               "Player is not Anonymous"]
    assert entry["readerPicks"].startswith(
        "Player is set from a call to renpy.input at game/script.rpy:3")
    check_folder(tmp_path, out, manifest)
