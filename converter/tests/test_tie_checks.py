"""The ties of the older rule held against the story's ways (docs/plan.md
Phase 69 item 5d; docs/extracting.md, "Conditions").

The older rule (kinetic_extract.conditions._followed) ties a test to the
one menu whose choices set its variable. Where some way comes to the test
past that menu, or back through it to a choice that sets nothing, the tie
lost lines or gave the wrong arm (kinetic_extract.tie_checks). Each case
is a synthetic project extracted end to end; the tied ones are validated
and walked to the end as test_jump_menus does.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_choice_values import lit, menu, tied
from test_conditions import LEAD, condition_reports, decision_shape, extract
from test_jump_menus import check_folder, texts

pytestmark = pytest.mark.browser

# A roll of the dice the converter cannot tell.
ROLL = '    $ dice = renpy.random.randint(0, 1)\n    if dice == 1:\n'
# Which of three teas was drunk, one a choice each and one with neither.
TEA = ('label supper:\n'
       '    "Supper."\n'
       '    if tea == "mint":\n'
       '        "It smells of mint."\n'
       '    elif tea == "black":\n'
       '        "It is strong."\n'
       '    else:\n'
       '        "The pot is cold."\n'
       '    "Good night."\n'
       '    return\n')
MINT, BLACK, COLD = "It smells of mint.", "It is strong.", "The pot is cold."
BREW = menu('$ tea = "mint"\n"You pick the leaves."',
            '$ tea = "black"\n"You open the tin."', "What tea?",
            ("Mint", "Black"))
START = 'default tea = "none"\ndefault dice = 0\n' + LEAD


def not_checked(ledger: dict) -> list[str | None]:
    return [entry.get("notChecked") for entry in ledger["conditions"]]


# --- ways to the test that miss the menu -------------------------------------

def test_an_arm_only_a_way_past_the_menu_reads_is_kept(
        tmp_path: Path) -> None:
    """A roll sends the story past the menu: no choice leaves the pot
    cold, yet that arm is a route, the one with no `when`."""
    out, manifest, ledger, _err = extract(tmp_path, (
        START + ROLL + '        "Rain."\n        jump supper\n'
        + '    "Dry."\n' + BREW + "    jump supper\n" + TEA))
    assert tied(manifest) == [(MINT, ["Mint"]), (BLACK, ["Black"]),
                              (COLD, None)]
    assert "when" not in manifest["branches"][-1]["routes"][-1]
    assert decision_shape(manifest)["routes"][-1][0] == "Otherwise"
    assert condition_reports(ledger) == []
    assert not_checked(ledger)[-1] is None
    assert "a reader who made no pick there is asked" in [
        n["note"] for n in ledger["branchDetection"]
        if n["result"] == "detected"][-1]
    check_folder(tmp_path, out, manifest)


def test_a_choice_that_goes_past_the_menu_decides_the_arm(
        tmp_path: Path) -> None:
    """A choice before the menu goes past it: the test follows that
    choice, through the menu inside its route, and nobody is asked."""
    out, manifest, ledger, _err = extract(tmp_path, (
        START + menu('"You light the stove."\njump kitchen',
                     '"You are too tired."\njump supper',
                     "The stove is out.", ("Light it", "Leave it"))
        + 'label kitchen:\n    "The kettle sings."\n' + BREW
        + "    jump supper\n" + TEA))
    assert tied(manifest) == [(MINT, [("Light it", "Mint")]),
                              (BLACK, [("Light it", "Black")]),
                              (COLD, ["Leave it"])]
    assert condition_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


def test_a_way_past_the_menu_that_reads_a_choices_arm_changes_nothing(
        tmp_path: Path) -> None:
    out, manifest, ledger, _err = extract(tmp_path, (
        'default lamp = False\ndefault dice = 0\n' + LEAD + ROLL
        + '        "Rain."\n        jump supper\n    "Dry."\n'
        + menu('$ lamp = True\n"You pour."', '"You sit down."')
        + '    jump supper\nlabel supper:\n    "Supper."\n    if lamp:\n'
          '        "The lamp is lit."\n    else:\n'
          '        "You eat in the dark."\n    "Good night."\n'
          '    return\n'))
    assert tied(manifest) == lit(["Fill it"], ["Leave it"])
    assert not_checked(ledger)[-1] is None
    check_folder(tmp_path, out, manifest)


def test_a_menu_and_a_test_under_the_same_condition_stay_tied(
        tmp_path: Path) -> None:
    """The program's shape allows a way past the menu and into the test,
    the story does not: no arm is added, and the ledger says that the
    ways could not tell."""
    out, manifest, ledger, _err = extract(tmp_path, (
        START + ROLL + '        "Rain."\n    else:\n        "Dry."\n'
        "    if dice == 1:\n" + "".join(
            f"    {line}\n" for line in BREW.splitlines())
        + '    "An hour later."\n    if dice == 1:\n'
          '        if tea == "mint":\n'
          f'            "{MINT}"\n'
          '        elif tea == "black":\n'
          f'            "{BLACK}"\n'
          '    "Good night."\n    return\n'))
    # The tests of the roll go by the first's answer (docs/plan.md Phase 69
    # item 5e), the tea by the menu.
    first = manifest["branches"][0]["id"]
    follows = [b for b in manifest["branches"]
               if b.get("follows", first) != first]
    assert [len(b["routes"]) for b in follows] == [2]
    assert all("when" in route for route in follows[0]["routes"])
    assert "no play of the story was found" in str(not_checked(ledger))
    check_folder(tmp_path, out, manifest)


# --- a story that comes back through the menu --------------------------------

SUPPER = ('label supper:\n    "Supper."\n    if lamp:\n'
          '        "The lamp is lit."\n    else:\n'
          '        "You eat in the dark."\n    "Good night."\n    return\n')


def evening(first: str, second: str, again: str = "") -> str:
    """A menu the story may come back to by ``jump evening``."""
    return ('default lamp = False\n' + LEAD + '    jump evening\n'
            f'label evening:\n    "Evening."\n{again}'
            + menu(first, second) + '    jump supper\n' + SUPPER)


def test_a_choice_that_keeps_an_earlier_pick_asks(tmp_path: Path) -> None:
    """The lamp is filled, the menu comes back, and the reader leaves it:
    it is lit, though that choice sets nothing."""
    _out, manifest, ledger, _err = extract(tmp_path, evening(
        '$ lamp = True\n"You pour."\njump evening', '"You sit down."'))
    assert tied(manifest) is None
    assert {"The lamp is lit.", "You eat in the dark."} <= set(
        texts(manifest))
    assert ledger["conditions"][-1]["kind"] == "words"


BACK = {
    # The value is put back before the menu opens again.
    "reset": "default dice = 0\n" + evening(
        '$ lamp = True\n"You pour."\njump yard', '"You sit down."',
        "    $ lamp = False\n") + 'label yard:\n    "The yard."\n' + ROLL
    + '        "Rain."\n        jump evening\n    jump supper\n',
    # Every choice sets it, and more than one goes on.
    "all-set": evening('$ lamp = True\n"You pour."',
                       '$ lamp = False\n"You sit down."').replace(
        '    jump supper\n', '        "Look for oil":\n'
        '            $ lamp = False\n            "You look about."\n'
        '            jump evening\n    jump supper\n', 1),
}


@pytest.mark.parametrize("shape", list(BACK))
def test_a_menu_come_back_to_that_still_decides_stays_tied(
        tmp_path: Path, shape: str) -> None:
    out, manifest, ledger, _err = extract(tmp_path, BACK[shape])
    got = tied(manifest)
    assert got is not None and "Fill it" in got[0][1], got
    assert not_checked(ledger)[-1] is None
    check_folder(tmp_path, out, manifest)


ONE_GOES_ON = {
    # Only the choice that sets nothing comes back: lit in the end.
    "nothing-set": (evening('$ lamp = True\n"You pour."',
                            '"You sit down."\njump evening'),
                    "The lamp is lit.", "You eat in the dark."),
    # Every choice sets it, and the one that goes on puts it out.
    "all-set": (evening('$ lamp = True\n"You pour."\njump evening',
                        '$ lamp = False\n"You sit down."'),
                "You eat in the dark.", "The lamp is lit."),
}


@pytest.mark.parametrize("shape", list(ONE_GOES_ON))
def test_a_menu_only_one_choice_leaves_asks_nothing(
        tmp_path: Path, shape: str) -> None:
    """The story comes to the test from one choice of the menu, which
    leaves one value: its line is read in line (docs/plan.md Phase 69 item
    8; before, a test tied to both choices)."""
    script, read, never = ONE_GOES_ON[shape]
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert len(manifest["branches"]) == 1
    assert read in texts(manifest) and never not in texts(manifest)
    assert any("arm never taken" in r["reason"] for r in ledger["report"])
    check_folder(tmp_path, out, manifest)


# --- what the ways cannot tell -----------------------------------------------

def test_a_tie_past_a_computed_jump_is_kept_and_marked(
        tmp_path: Path) -> None:
    """After supper the game may jump to a label it names by an
    expression: that way may come back to the menu with the lamp lit."""
    script = ("default dice = 0\n" + evening(
        '$ lamp = True\n"You pour."', '"You sit down."')).replace(
            '    "Good night."\n', '    "Good night."\n' + ROLL
            + '        $ place = renpy.random.choice(["start", "evening"])\n'
              '        jump expression place\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    entry = ledger["conditions"][-1]
    assert entry["kind"] == "follows"
    assert tied(manifest) == lit(["Fill it"], ["Leave it"])
    assert "no play of the story was found" in entry["notChecked"]
    assert "not checked against every way of the story" in [
        n["note"] for n in ledger["branchDetection"]
        if n["result"] == "detected"][-1]
    check_folder(tmp_path, out, manifest)


def test_no_play_goes_past_a_screen_whose_buttons_all_jump(
        tmp_path: Path) -> None:
    """The line after the `call screen` goes back to the menu, but no
    reader comes to it: both doors lead elsewhere."""
    script = evening('$ lamp = True\n"You pour."', '"You sit down."').replace(
        '    "Good night."\n    return\n',
        '    "Good night."\n    call screen doors\n    jump evening\n'
        'label yard:\n    "The yard."\n    return\n'
        'label attic:\n    "The attic."\n    return\n'
        'screen doors():\n    vbox:\n'
        '        textbutton "Yard" action Jump("yard")\n'
        '        textbutton "Either" action '
        'If(lamp, Jump("yard"), Jump("attic"))\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert tied(manifest) == lit(["Fill it"], ["Leave it"])
    assert "no play of the story was found" in str(not_checked(ledger))


def test_a_play_takes_the_buttons_of_a_screen_that_shows_them_all(
        tmp_path: Path) -> None:
    """One door leads back to the menu, so the lamp may be lit already
    when the reader leaves it."""
    script = evening('$ lamp = True\n"You pour."', '"You sit down."').replace(
        '    "Good night."\n    return\n',
        '    "Good night."\n    call screen doors\n    return\n'
        'label yard:\n    "The yard."\n    jump evening\n'
        'label attic:\n    "The attic."\n    return\n'
        'screen doors():\n    vbox:\n'
        '        textbutton "Yard" action Jump("yard")\n'
        '        textbutton "Attic" action Jump("attic")\n'
        '        textbutton "Look" action Function(look_round)\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert not any("follows" in b for b in manifest["branches"])
    assert {"The lamp is lit.", "You eat in the dark."} <= set(
        texts(manifest))


def test_ways_too_many_to_follow_leave_the_tie_as_it_was(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from kinetic_extract import tie_checks
    monkeypatch.setattr(tie_checks, "STEPS_MAX", 1)
    _out, manifest, ledger, _err = extract(tmp_path, evening(
        '$ lamp = True\n"You pour."\njump evening', '"You sit down."'))
    assert tied(manifest) == lit(["Fill it"], ["Leave it"])
    assert not_checked(ledger) == ["its ways are too many to follow"]
