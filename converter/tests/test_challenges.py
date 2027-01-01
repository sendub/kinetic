"""Challenges and their outcomes (docs/plan.md Phase 69 item 10;
docs/extracting.md, "Challenges").

A screen the reader plays (a timer, a tested value or a drawn game says what
it gives back), called from many scenes, each testing the result: one
decision per call where the challenge is, worded by the call's own texts or
plain words; later tests of the result follow it. Each shape has its near
miss. Each case is a synthetic project extracted end to end; most are
validated and walked to the end as test_jump_menus does.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from kinetic_extract import challenges, choice_values
from test_conditions import decision_shape, extract
from test_jump_menus import check_folder, texts

pytestmark = pytest.mark.browser

LOCK = """\
define narrator = Character(None)
default won = False

screen lockpick(good="", bad=""):
    default tries = 3
    textbutton "Turn":
        action If(tries > 1, SetScreenVariable("tries", tries - 1), Return(False))
    timer 9.0 action Return(True)

"""
SHED = ("The lock clicks open.", "The pick snaps.")
CHEST = ("The chest opens.", "The chest stays shut.")
GATE = ("The gate swings.", "The gate holds.")


def outcome(good: str, bad: str, test: str = "_return") -> str:
    return (f'    if {test}:\n        "{good}"\n'
            f'    else:\n        "{bad}"\n')


def scenes(how: str, more: str = "", between: str = "") -> str:
    """Three scenes, each with a challenge called as ``how`` says, given its
    texts."""
    def given(pair: tuple[str, str]) -> str:
        return how.replace("TEXTS", f'"{pair[0]}", "{pair[1]}"')
    return (LOCK + 'label start:\n    "The shed is shut."\n' + given(SHED)
            + between
            + outcome("You step inside.", "You walk round to the window.")
            + '    "The day goes on."\n' + given(CHEST) + between
            + outcome("A map lies there.", "You carry the chest home.")
            + '    "Evening comes."\n' + given(GATE) + between
            + outcome("You take the short road.",
                         "You take the long road.")
            + '    "Home."\n    return\n' + more)


def read(manifest: dict) -> list[tuple[list[str], int | None]]:
    """Each decision's labels and the decision it follows."""
    shapes = [decision_shape(manifest, k)
              for k in range(len(manifest.get("branches", [])))]
    return [([r[0] for r in one["routes"]], one["follows"])
            for one in shapes]


def firsts(manifest: dict, k: int) -> list[str]:
    return [r[1] for r in decision_shape(manifest, k)["routes"]]


# --- one decision per call, in the call's words ----------------------------


def test_each_call_of_a_challenge_is_a_decision_in_its_own_texts(
        tmp_path: Path) -> None:
    out, manifest, _ledger, _err = extract(
        tmp_path, scenes("    call screen lockpick(TEXTS)\n"))
    assert read(manifest) == [(list(SHED), None), (list(CHEST), None),
                              (list(GATE), None)]
    assert decision_shape(manifest, 0)["prompt"] == "What happens next?"
    assert firsts(manifest, 1) == ["A map lies there.",
                                   "You carry the chest home."]
    check_folder(tmp_path, out, manifest)


def test_a_challenge_given_no_texts_has_plain_words(tmp_path: Path) -> None:
    out, manifest, ledger, _err = extract(
        tmp_path, scenes("    call screen lockpick()\n"))
    assert read(manifest) == [(["Success", "Failure"], None)] * 3
    assert "readerPicks" in ledger["conditions"][0]
    check_folder(tmp_path, out, manifest)


def test_a_caption_by_name_and_a_translation(tmp_path: Path) -> None:
    script = LOCK.replace('good="", bad=""', 'prompt, on_fail, on_win') \
        + ('label start:\n    "The shed is shut."\n'
           '    call screen lockpick(_("Can you pick it?"), '
           'on_win="It opens.", on_fail="It jams.")\n'
           + outcome("You step inside.", "You walk on.")
           + '    "Home."\n    return\n')
    strings = "".join(f'    old "{old}"\n    new "{new}"\n\n' for old, new in (
        ("Can you pick it?", "Geht es auf?"), ("It opens.", "Offen."),
        ("It jams.", "Es klemmt.")))
    out, manifest, _ledger, _err = extract(
        tmp_path, script,
        tl={"german": "translate german strings:\n" + strings})
    shape = decision_shape(manifest, 0)
    assert shape["prompt"] == "Can you pick it?"
    assert read(manifest) == [(["It opens.", "It jams."], None)]
    said = (out / "lang" / "de.json").read_text("utf-8")
    for text in ("Geht es auf?", "Offen.", "Es klemmt."):
        assert text in said


NAMES = {
    "a-word-for-each": ('"win"', ("win", "lose"), ["Success", "Failure"]),
    "the-other-way": ('"lose"', ("win", "lose"), ["Failure", "Success"]),
}


@pytest.mark.parametrize("name", list(NAMES))
def test_a_result_that_is_a_word(tmp_path: Path, name: str) -> None:
    word, (good, bad), labels = NAMES[name]
    script = LOCK.replace("Return(False)", f'Return("{bad}")').replace(
        "Return(True)", f'Return("{good}")')
    _out, manifest, _ledger, _err = extract(
        tmp_path, script + 'label start:\n    "The shed is shut."\n'
        '    call screen lockpick()\n    $ result = _return\n'
        + outcome("One.", "Two.", f"result == {word}")
        + '    "Home."\n    return\n')
    assert read(manifest) == [(labels, None)]


# --- through a wrapper -----------------------------------------------------

WRAPPERS = {
    "passes-it-on": "    call screen lockpick(good, bad)\n"
                    "    return _return\n",
    "gives-its-own": "    call screen lockpick(good, bad)\n"
                     "    if _return:\n        return True\n"
                     "    return False\n",
}


@pytest.mark.parametrize("name", list(WRAPPERS))
def test_a_challenge_through_a_label(tmp_path: Path, name: str) -> None:
    out, manifest, _ledger, _err = extract(tmp_path, scenes(
        "    call pick(TEXTS)\n",
        "label pick(good, bad):\n" + WRAPPERS[name]))
    got = read(manifest)
    asked = [labels for labels, follows in got if follows is None]
    assert asked == [list(SHED), list(CHEST), list(GATE)]
    scenes_at = [k for k in range(len(got)) if firsts(manifest, k)[0] in (
        "You step inside.", "A map lies there.", "You take the short road.")]
    assert len(scenes_at) == 3
    check_folder(tmp_path, out, manifest)


def test_a_wrapper_with_lines_of_its_own_is_followed(tmp_path: Path) -> None:
    out, manifest, _ledger, _err = extract(tmp_path, scenes(
        "    call pick(TEXTS)\n",
        'label pick(good, bad):\n    call screen lockpick(good, bad)\n'
        '    if _return:\n        "You grin."\n        return True\n'
        '    "You sigh."\n    return False\n'))
    got = read(manifest)
    assert [follows for _labels, follows in got] == [None, 0, None, 2, None, 4]
    for k in (1, 3, 5):
        shape = decision_shape(manifest, k)
        assert [r[4] for r in shape["routes"]] == [[x] for x in got[k][0]]
    check_folder(tmp_path, out, manifest)


def test_a_challenge_inside_a_route_of_another(tmp_path: Path) -> None:
    script = LOCK + (
        'label start:\n    "The shed is shut."\n'
        f'    call pick("{SHED[0]}", "{SHED[1]}")\n'
        '    $ won = _return\n    "You wait."\n    if won:\n'
        '        "You step inside."\n'
        f'        call pick("{CHEST[0]}", "{CHEST[1]}")\n'
        '        $ won = _return\n        "You wait again."\n'
        '        if won:\n            "A map lies there."\n'
        '        else:\n            "You carry the chest home."\n'
        '        "It grows dark."\n    "Home."\n    return\n'
        'label pick(good, bad):\n    call screen lockpick(good, bad)\n'
        '    if _return:\n        "You grin."\n        return True\n'
        '    "You sigh."\n    return False\n')
    out, manifest, _ledger, _err = extract(tmp_path, script)
    asked = [labels for labels, follows in read(manifest) if follows is None]
    assert asked == [list(SHED), list(CHEST)]
    assert len(manifest["branches"]) == 4
    check_folder(tmp_path, out, manifest)


def test_labels_a_call_hands_over(tmp_path: Path) -> None:
    script = LOCK + """\
label start:
    "The shed is shut."
    call pick("shed_open", "shed_shut")
label shed_open:
    "You step inside."
    jump day
label shed_shut:
    "You walk round to the window."
    jump day
label day:
    "The day goes on."
    call pick("chest_open", "chest_shut")
label chest_open:
    "A map lies there."
    jump home
label chest_shut:
    "You carry the chest home."
    jump home
label home:
    "Home."
    return
label pick(good, bad):
    call screen lockpick()
    if _return:
        jump expression good
    jump expression bad
"""
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert read(manifest) == [(["Success", "Failure"], None)] * 2
    assert firsts(manifest, 0) == ["You step inside.",
                                   "You walk round to the window."]
    assert firsts(manifest, 1) == ["A map lies there.",
                                   "You carry the chest home."]
    check_folder(tmp_path, out, manifest)


# --- the result tested later and twice -------------------------------------


def test_a_result_tested_twice_asks_once(tmp_path: Path) -> None:
    script = LOCK + (
        'label start:\n    "The shed is shut."\n'
        f'    call screen lockpick("{SHED[0]}", "{SHED[1]}")\n'
        '    $ won = _return\n'
        + outcome("You step inside.", "You walk on.", "won")
        + '    "The day goes on."\n'
        + outcome("Dust is on your sleeve.", "Your sleeve is clean.",
                     "won")
        + '    "Later."\n    call screen lockpick()\n'
          '    $ won = _return\n'
        + outcome("It opens.", "It jams.", "won")
        + '    "Home."\n    return\n')
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert read(manifest) == [(list(SHED), None), (list(SHED), 0),
                              (["Success", "Failure"], None)]
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize("sets", ["copied", "in-an-if"])
def test_a_result_tested_later_is_asked_at_the_challenge(
        tmp_path: Path, sets: str) -> None:
    put = "    $ won = _return\n" if sets == "copied" else (
        "    if _return:\n        $ won = True\n"
        "    else:\n        $ won = False\n")
    script = LOCK + (
        'label start:\n    "The shed is shut."\n'
        '    call screen lockpick()\n' + put
        + '    "You wipe your hands."\n'
        + outcome("You step inside.", "You walk on.", "won")
        + '    "Home."\n    return\n')
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert read(manifest) == [(["Success", "Failure"], None),
                              (["Success", "Failure"], 0)]
    said = texts(manifest)
    asked, later = manifest["branches"]
    at = {item["id"]: k for k, item in enumerate(manifest["items"])}
    assert said[at[asked["after"]]] == "The shed is shut."
    assert at[asked["after"]] < said.index("You wipe your hands.") \
        < at[later["routes"][0]["start"]]
    check_folder(tmp_path, out, manifest)


def test_an_outcome_that_shows_and_changes_nothing_is_no_decision(
        tmp_path: Path) -> None:
    script = LOCK + (
        'label start:\n    "The shed is shut."\n'
        '    call screen lockpick()\n    if _return:\n'
        '        $ won = True\n    else:\n        $ won = False\n'
        '    "Home."\n    return\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert manifest.get("branches", []) == []


# --- a menu in the challenge's place ---------------------------------------

SETTING = """\
default persistent.skip_games = False
screen preferences():
    textbutton "Skip challenges" action ToggleField(persistent, "skip_games")
"""
ASKS = """\
label pick(good, bad):
    if persistent.skip_games:
        menu:
            "Win it":
                return True
            "Lose it":
                return False
    call screen lockpick(good, bad)
    return _return
"""


def test_a_setting_that_shows_a_menu_instead(tmp_path: Path) -> None:
    out, manifest, ledger, _err = extract(tmp_path, SETTING + scenes(
        "    call pick(TEXTS)\n", ASKS))
    got = read(manifest)
    assert [x for x, follows in got if follows is None] \
        == [["Win it", "Lose it"]] * 3
    assert [follows for _x, follows in got] == [None, 0, None, 2, None, 4]
    (one,) = [s for s in ledger["settings"]
              if s["name"] == "persistent.skip_games"]
    assert (one["value"], one["kind"]) == (True, "menu")
    assert "menu of a challenge's outcomes" in one["why"]
    check_folder(tmp_path, out, manifest)


def test_the_hints_file_says_which(tmp_path: Path) -> None:
    hints = tmp_path / "hints.json"
    hints.write_text(json.dumps({"settings": {"persistent.skip_games":
                                              False}}), encoding="utf-8")
    _out, manifest, ledger, _err = extract(tmp_path, SETTING + scenes(
        "    call pick(TEXTS)\n", ASKS), "--hints", str(hints))
    assert [x for x, _follows in read(manifest)] \
        == [list(SHED), list(CHEST), list(GATE)]
    assert ledger["settings"][0]["kind"] == "hints"


NO_MENU = {
    # Its menu gives something the challenge does not.
    "other-outcomes": ASKS.replace("return True", 'jump tea').replace(
        "return False", 'jump rest')
    + 'label tea:\n    "Tea."\n    return\n'
      'label rest:\n    "A rest."\n    return\n',
    # Its other arm is a screen of buttons, no challenge.
    "no-challenge": ASKS.replace("lockpick(good, bad)", "asking()")
    + 'screen asking():\n    textbutton "Yes" action Return(True)\n'
      '    textbutton "No" action Return(False)\n',
}


@pytest.mark.parametrize("name", list(NO_MENU))
def test_a_setting_that_does_something_else(tmp_path: Path,
                                            name: str) -> None:
    _out, _manifest, ledger, _err = extract(tmp_path, SETTING + scenes(
        "    call pick(TEXTS)\n", NO_MENU[name]))
    assert [s["kind"] for s in ledger["settings"]] != ["menu"]


# --- what stays as it was --------------------------------------------------


@pytest.mark.parametrize("how", ["call screen lockpick()", "call pick"])
def test_a_lost_round_is_still_dropped(tmp_path: Path, how: str) -> None:
    script = LOCK + (
        'label start:\n    "The shed is shut."\n'
        f'label again:\n    {how}\n    if not _return:\n'
        '        "It jams. Try again."\n        jump again\n'
        '    "You step inside."\n    "Home."\n    return\n'
        'label pick:\n    call screen lockpick()\n    return _return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert manifest.get("branches", []) == []
    assert any("losing outcome dropped" in r["reason"]
               for r in ledger["report"])
    assert texts(manifest) == ["The shed is shut.", "You step inside.",
                               "Home."]


def test_a_screen_of_answers_is_its_own_menu(tmp_path: Path) -> None:
    script = LOCK + (
        'screen asking():\n    textbutton "By the door" action '
        'Return("door")\n    textbutton "By the hatch" action '
        'Return("hatch")\n'
        'label start:\n    "The shed is shut."\n    call screen asking\n'
        + outcome("You knock.", "You climb.", '_return == "door"')
        + '    "Home."\n    return\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert read(manifest) == [(["By the door", "By the hatch"], None)]


NOT_TWO = {
    "a-score": ("_return > 40", "Return(True)", "Return(tries * 20)",
                ["Result 41 or more", "Result under 41"]),
    "a-name": ('_return == "left"', "Return(True)", 'Return("left")',
               ["Result is left", "Result is not left"]),
}


@pytest.mark.parametrize("name", list(NOT_TWO))
def test_an_answer_that_is_no_success_keeps_its_words(
        tmp_path: Path, name: str) -> None:
    test, old, new, words = NOT_TWO[name]
    _out, manifest, _ledger, _err = extract(
        tmp_path, LOCK.replace(old, new) + 'label start:\n'
        '    "The shed is shut."\n    call screen lockpick()\n'
        + outcome("One.", "Two.", test) + '    "Home."\n    return\n')
    (labels, follows), = read(manifest)
    assert (labels, follows) == (words, None)


SCREENS: dict[str, tuple[bool, str]] = {
    "timer": (True, "timer 3.0 action Return(False)"),
    "tested": (True, "textbutton 'Stop' action Return(bar > 4)"),
    "if": (True, "textbutton 'Go' action If(n > 2, Return(1), None)"),
    "drawn": (True, "add lock_game"),
    "drawn-made": (True, "add LockGame(3)"),
    "picture": (False, "add 'images/door.png'"),
    "picture-made": (False, "add Solid('#000')"),
    "another-screens": (False, "add lock_face\nuse buttons_row"),
    "one-button": (False, "textbutton 'Go' action Return(True)"),
    "typed": (False, "input value word\n"
                     "textbutton 'Done' action Return(word)"),
    "timed-choice": (False, "textbutton 'Stay' action Return('stay')\n"
                            "textbutton 'Go' action Return('go')\n"
                            "timer 5.0 action Return('late')"),
    "jumps": (False, "add map_ground\ntextbutton 'Go' action Jump('x')"),
}


@pytest.mark.parametrize("name", list(SCREENS))
def test_which_screens_are_played(name: str) -> None:
    is_played, body = SCREENS[name]
    block: list[Any] = [(n + 1, line, 4)
                        for n, line in enumerate(body.split("\n"))]
    assert challenges.played(block) is is_played


@pytest.mark.parametrize("steps, follows", [
    (0, None), (40, None), (2000, 0)])
def test_a_story_too_long_to_follow_is_still_converted(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, steps: int,
        follows: int | None) -> None:
    """Out of steps, a later test of the result asks; nothing stops."""
    monkeypatch.setattr(choice_values, "STEPS_MAX", steps)
    script = LOCK + (
        'label start:\n    "The shed is shut."\n'
        f'    call pick("{SHED[0]}", "{SHED[1]}")\n'
        '    if _return:\n        "You step inside."\n'
        '    else:\n        "You walk on."\n'
        '    "Home."\n    return\n'
        'label pick(good, bad):\n    call screen lockpick(good, bad)\n'
        '    if _return:\n        "You grin."\n        return True\n'
        '    "You sigh."\n    return False\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert [one for _labels, one in read(manifest)] == [None, follows]
    assert {"You step inside.", "You walk on."} <= set(texts(manifest))


def test_a_label_after_the_wrapper_does_not_hide_what_it_returns(
        tmp_path: Path) -> None:
    script = LOCK + (
        'label start:\n    "The shed is shut."\n'
        f'    call pick("{SHED[0]}", "{SHED[1]}")\n'
        '    if _return:\n        "You step inside."\n'
        '    else:\n        "You walk on."\n'
        '    call rest\n    "Home."\n    return\n'
        'label pick(good, bad):\n    call screen lockpick(good, bad)\n'
        '    if _return:\n        "You grin."\n        return True\n'
        '    "You sigh."\n    return False\n'
        'label rest:\n    "You sit down."\n    return\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert [one for _labels, one in read(manifest)] == [None, 0]


# --- a result kept while another challenge is played ------------------------

KEPT = LOCK + """\
default gate = False
default ways = []
label pick(good, bad):
    call screen lockpick(good, bad)
    return _return
"""
STRAIGHT = f'    call screen lockpick("{SHED[0]}", "{SHED[1]}")\n'
WRAPPED = f'    call pick("{SHED[0]}", "{SHED[1]}")\n'
KEEP = "    $ won = _return\n"
FIRST = outcome("You step inside.", "You walk on.", "won") + '    "Noon."\n'
LAST = (outcome("The shed stands open.", "The shed stands shut.", "won")
        + '    "Home."\n    return\n')
ASKED = outcome("The gate swings.", "The gate holds.") + '    "Later."\n'
OTHER = ("    $ gate = _return\n" + outcome(
    "The gate swings.", "The gate holds.", "gate") + '    "Later."\n')
MENU = ('    menu:\n        "Tea":\n            "You drink tea."\n'
        '        "Milk":\n            "You drink milk."\n    "Later."\n')


def in_start(story: str, head: str = KEPT) -> str:
    return head + 'label start:\n    "The shed is shut."\n' + story


@pytest.mark.parametrize("between, asks", [
    ("", 1), (MENU, 2), (STRAIGHT, 1),
    (STRAIGHT + ASKED, 2), (STRAIGHT + OTHER, 2),
    (WRAPPED + ASKED, 2), (WRAPPED + OTHER, 2)], ids=[
        "nothing", "a-menu", "untested", "straight", "straight-kept",
        "wrapped", "wrapped-kept"])
@pytest.mark.parametrize("first", [STRAIGHT, WRAPPED],
                         ids=["from-a-screen", "from-a-label"])
def test_a_result_kept_is_not_asked_again_after_another_challenge(
        tmp_path: Path, first: str, between: str, asks: int) -> None:
    out, manifest, _ledger, _err = extract(
        tmp_path, in_start(first + KEEP + FIRST + between + LAST))
    follows = [one for _labels, one in read(manifest)]
    assert follows == [None] * asks + [0]
    check_folder(tmp_path, out, manifest)


def test_a_result_kept_from_python_is_not_asked_again(tmp_path: Path) -> None:
    script = in_start('    $ won = renpy.call_screen("lockpick")\n' + FIRST
                      + '    $ gate = renpy.call_screen("lockpick")\n'
                      + OTHER.split("\n", 1)[1] + LAST)
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert [one for _labels, one in read(manifest)] == [None, None, 0]


SETS = KEPT.replace(
    "label pick(", """\
screen bolt():
    default tries = 3
    textbutton "Push":
        action If(tries > 1, SetVariable("won", False), Return(False))
    timer 9.0 action Return(True)
label pick(""")
GIVES = KEPT.replace(
    "label pick(", """\
screen search():
    textbutton "Look" action AddToSet(ways, "north")
    timer 9.0 action Return(ways)
label pick(""")


@pytest.mark.parametrize("head, story", [
    (KEPT, STRAIGHT + KEEP + FIRST + STRAIGHT + KEEP + LAST),
    (SETS, STRAIGHT + KEEP + FIRST + "    call screen bolt\n" + LAST),
    (KEPT, STRAIGHT + outcome("You step inside.", "You walk on.")
     + '    "Noon."\n' + STRAIGHT + LAST.replace("if won", "if _return")),
    (GIVES, "    call screen search\n" + KEEP + FIRST
     + "    call screen search\n" + LAST),
], ids=["kept-in-the-same", "its-action-sets-it", "return-itself",
        "a-list-it-changes"])
def test_a_result_that_may_have_changed_is_asked_again(
        tmp_path: Path, head: str, story: str) -> None:
    _out, manifest, _ledger, _err = extract(tmp_path, in_start(story, head))
    assert [one for _labels, one in read(manifest)] == [None, None]


def test_a_result_kept_where_code_may_run_at_any_time(tmp_path: Path) -> None:
    """Something a key may run sets `_return`, but not between the challenge
    and the line that keeps what it gave."""
    head = KEPT + """\
init python:
    def look():
        renpy.call_in_new_context("bag")
    config.underlay.append(renpy.Keymap(b=look))
label bag:
    "A rope and a map."
    return
"""
    script = in_start(STRAIGHT + KEEP + FIRST + STRAIGHT + OTHER + LAST, head)
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert [one for _labels, one in read(manifest)] == [None, None, 0]
