"""An `if` chain the story ties to nothing (docs/plan.md Phase 69 item 7;
docs/extracting.md, "Conditions").

A chain whose test the converter cannot follow to a choice is a decision
with one route an arm, whatever the test reads, not lines read in a row.
Then what must be no question: arms a reader would notice nothing of or
that differ only while nothing is said, the head of a loop, and a test of
Ren'Py's own state. Each case is a synthetic project extracted end to end
and read choice by choice (test_straight_after.readings).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_conditions import LEAD, extract
from test_cues_after_nested_menus import audio_of, sounds
from test_jump_menus import check_folder, texts
from test_straight_after import AFTER, ROLL, convert as straight, menu
from test_straight_after import readings, test

pytestmark = pytest.mark.browser

LUCK = ("init python:\n    def lucky():\n"
        "        return renpy.random.random() < 0.5\n")
BLUE = test(("if lucky()", '"Blue sky."'), ("else", '"Grey sky."'))
CODE = "    if {}:\n        \"Blue sky.\"\n    else:\n        \"Grey sky.\"\n"
YARD = '    scene yard\n    "Lead."\n'


def convert(tmp_path: Path, script: str, before: str = LUCK, *args: str
            ) -> tuple[Path, dict, dict]:
    """``script`` after the opening line, ``before`` above the label, with
    the pictures `yard` and `shore`."""
    straight(tmp_path / "pictures", AFTER)
    (tmp_path / "proj" / "game").mkdir(parents=True, exist_ok=True)
    images = tmp_path / "proj" / "game" / "images"
    if not images.exists():
        (tmp_path / "pictures" / "proj" / "game" / "images").rename(images)
    out, manifest, ledger, _err = extract(tmp_path, (
        "default tea = 0\ndefault lamp = False\ndefault dice = 0\n"
        + before + LEAD + script), *args)
    return out, manifest, ledger


def labels(manifest: dict, index: int = -1) -> list[str]:
    return [r["label"] for r in manifest["branches"][index]["routes"]]


def reasons(ledger: dict, start: str) -> list[str]:
    return [r["reason"] for r in ledger["report"]
            if r["reason"].startswith(start)]


def shown(manifest: dict) -> dict[tuple[str, ...], list[str]]:
    """The readings past the opening's picture and line."""
    return {picks: said[2:] for picks, said in readings(manifest).items()}


# --- a question whatever the test reads --------------------------------------

DAYS = 'default days = ["fair", "wet"]\n'
CLOCK = ("init python:\n    class Clock(object):\n"
         "        def __init__(self):\n"
         "            self.hour = renpy.random.randint(1, 12)\n"
         "default clock = Clock()\n")
TESTS = {
    # name: (above the label, before the chain, the test, each route)
    "function": (LUCK, "", "lucky()", ["lucky()", "not lucky()"]),
    "engine call": ("", "", 'renpy.seen_label("porch")',
                    ["renpy.seen_label('porch')",
                     "not renpy.seen_label('porch')"]),
    "never set": ("", "", "breeze", ["breeze is set", "breeze is not set"]),
    "part": (DAYS, ROLL, 'days[dice] == "fair"',
             ["days[dice] is fair", "days[dice] is not fair"]),
    "attribute": (CLOCK, "", "clock.hour > 6",
                  ["clock.hour 7 or more", "clock.hour under 7"]),
    "two and a call": (LUCK, ROLL, "lucky() and dice > 1",
                       ["lucky() and dice 2 or more",
                        "not lucky() or dice under 2"]),
    "persistent": (LUCK, "    $ persistent.seen_yard = lucky()\n",
                   "persistent.seen_yard", ["persistent.seen_yard is set",
                                            "persistent.seen_yard is not set"]),
}


@pytest.mark.parametrize("how", list(TESTS))
def test_a_test_tied_to_nothing_asks(tmp_path: Path, how: str) -> None:
    before, first, code, words = TESTS[how]
    out, manifest, ledger = convert(
        tmp_path, first + CODE.format(code) + AFTER, before)
    assert labels(manifest) == words
    assert shown(manifest) == {
        (words[0],): ["Blue sky.", "You drink."],
        (words[1],): ["Grey sky.", "You drink."]}
    (record,) = ledger["conditions"]
    assert record["follows"] is None and record["readerPicks"]
    assert reasons(ledger, "if chain") == []
    if how == "function":
        check_folder(tmp_path, out, manifest)


def test_a_call_with_no_name_in_it_beside_a_tied_chain(tmp_path: Path
                                                       ) -> None:
    """What such a chain reads, `renpy.has_label("day_3")`, is no part of a
    dictionary to the plays that weigh a tie the ways do not prove."""
    wet, warm = "    if dice == 1:\n", '    if renpy.has_label("day_3"):\n'
    _out, manifest, ledger = convert(tmp_path, (
        ROLL + wet + '        "Rain."\n    else:\n        "Dry."\n'
        + warm + '        "A third day."\n    else:\n        "Two days."\n'
        + wet + '        menu:\n            "Mint":\n'
        '                $ tea = 1\n                "Mint it is."\n'
        '            "Black":\n                $ tea = 2\n'
        '                "Black it is."\n    "An hour later."\n'
        + wet + '        if tea == 1:\n            "It smells of mint."\n'
        '        elif tea == 2:\n            "It is strong."\n'
        '    "Good night."\n    return\n'))
    assert "no play of the story was found" in str(ledger["conditions"])
    assert "renpy.has_label('day_3')" in labels(manifest, 1)


def test_a_test_in_python_2_asks(tmp_path: Path) -> None:
    """`<>`, which Ren'Py 7 still reads, with no `else`: no value is tried
    on it."""
    _out, manifest, _ledger = convert(tmp_path, ROLL + test(
        ("if dice <> 2", '"Blue sky."')) + '    "Later."\n')
    assert labels(manifest) == ["dice <> 2", "not (dice <> 2)"]


def test_a_labels_parameter_asks(tmp_path: Path) -> None:
    _out, manifest, _ledger = convert(
        tmp_path, '    call porch(lucky())\n    return\nlabel porch(warm):\n'
        + CODE.format("warm") + AFTER)
    assert labels(manifest) == ["warm is set", "warm is not set"]


def test_every_arm_is_a_route_and_none_is_worded_alike(tmp_path: Path
                                                       ) -> None:
    _out, manifest, _ledger = convert(tmp_path, test(
        ("if days[dice].fair", '"Blue sky."'),
        ("elif days[dice] .fair", '"White sky."'),
        ("elif lucky()", '"Grey sky."')) + AFTER, LUCK + DAYS)
    words = ["days[dice].fair is set", "days[dice].fair is set (2)",
             "lucky()", "Otherwise"]
    assert labels(manifest) == words
    assert [said[0] for said in shown(manifest).values()] == [
        "Blue sky.", "White sky.", "Grey sky.", "(Otherwise)"]


def test_the_names_file_words_a_test_by_what_it_says(tmp_path: Path) -> None:
    names = tmp_path / "names.json"
    names.write_text('{"lucky()": "The wind turned", '
                     '"not lucky()": "The wind held"}', encoding="utf-8")
    _out, manifest, _ledger = convert(
        tmp_path, BLUE + AFTER, LUCK, "--condition-names", str(names))
    assert labels(manifest) == ["The wind turned", "The wind held"]


# --- a question only where nothing answers it --------------------------------

def test_an_earlier_answer_goes_first(tmp_path: Path) -> None:
    again = CODE.replace("Blue", "Bright").replace("Grey", "Dim")
    _out, manifest, _ledger = convert(
        tmp_path, "    $ persistent.fair = lucky()\n"
        + CODE.format("persistent.fair") + '    "Noon."\n'
        + again.format("persistent.fair") + AFTER)
    first, second = manifest["branches"]
    assert second["follows"] == first["id"]
    assert list(shown(manifest).values()) == [
        ["Blue sky.", "Noon.", "Bright sky.", "You drink."],
        ["Grey sky.", "Noon.", "Dim sky.", "You drink."]]


WALK = menu(("The yard", '$ persistent.seen_yard = True\n"You go out."'),
            ("The porch", '"You stay in."')) + '    "Later."\n'


def test_a_persistent_field_follows_the_choice_that_sets_it(tmp_path: Path
                                                            ) -> None:
    out, manifest, ledger = convert(
        tmp_path, WALK + CODE.format("persistent.seen_yard") + AFTER, "")
    menu_, chain = manifest["branches"]
    assert chain["follows"] == menu_["id"]
    assert shown(manifest) == {
        ("The yard",): ["You go out.", "Later.", "Blue sky.", "You drink."],
        ("The porch",): ["You stay in.", "Later.", "Grey sky.",
                         "You drink."]}
    check_folder(tmp_path, out, manifest)


def test_a_persistent_field_set_later_is_a_first_playthroughs(
        tmp_path: Path) -> None:
    _out, manifest, ledger = convert(
        tmp_path, CODE.format("persistent.ended")
        + "    $ persistent.ended = True\n" + AFTER, "")
    assert "branches" not in manifest
    assert texts(manifest) == ["Lead.", "Grey sky.", "You drink."]
    assert reasons(ledger, "if arm never taken: no value persistent.ended")


@pytest.mark.parametrize("goes", ["jump", "call"])
def test_a_persistent_field_set_before_the_start_asks(tmp_path: Path,
                                                      goes: str) -> None:
    """Ren'Py runs `splashscreen` before the story, which may have set the
    field by then: neither way on from `start` is lost."""
    out, manifest, _ledger = extract(tmp_path, (
        "default persistent.agreed = False\n"
        "label splashscreen:\n    if persistent.agreed:\n        return\n"
        '    "The house rules."\n    $ persistent.agreed = True\n    return\n'
        "label start:\n    scene bg\n"
        f"    if not persistent.agreed:\n        {goes} splashscreen\n"
        '    "The first day."\n    "The second day."\n    return\n'))[:3]
    said = [i.get("text") for i in manifest["items"]]
    assert said[-2:] == ["The first day.", "The second day."]
    asked = manifest["branches"][-1]
    assert [r["label"] for r in asked["routes"]] == [
        "persistent.agreed is not set", "persistent.agreed is set"]
    check_folder(tmp_path, out, manifest)


def test_a_persistent_field_set_by_its_name_asks(tmp_path: Path) -> None:
    _out, manifest, ledger = convert(
        tmp_path, WALK + '    $ keep("seen_yard")\n'
        + CODE.format("persistent.seen_yard") + AFTER,
        "init python:\n    def keep(name):\n"
        "        setattr(persistent, name, True)\n")
    assert "follows" not in manifest["branches"][-1]
    assert ledger["conditions"][-1]["readerPicks"] == (
        "persistent.seen_yard may be set by its name at game/script.rpy:6")


# --- arms that lead elsewhere ------------------------------------------------

ENDS = ('label hill:\n    "The hill."\n    jump pier\n'
        'label lake:\n    "The lake."\n    jump pier\n'
        'label pier:\n    "The pier."\n    return\n')
HILL = ["The hill.", "The pier."]
LAKE = ["The lake.", "The pier."]


@pytest.mark.parametrize("where", ["chapter", "file"])
def test_arms_that_jump_take_what_follows_with_them(tmp_path: Path,
                                                    where: str) -> None:
    script = "    if lucky():\n        jump hill\n    jump lake\n"
    if where == "file":
        game = tmp_path / "proj" / "game"
        game.mkdir(parents=True)
        (game / "later.rpy").write_text(ENDS, encoding="utf-8")
    out, manifest, _ledger = convert(
        tmp_path, script + (ENDS if where == "chapter" else ""))
    assert shown(manifest) == {("lucky()",): HILL, ("not lucky()",): LAKE}
    assert texts(manifest).count("The pier.") == 1
    check_folder(tmp_path, out, manifest)


def test_arms_that_call_and_return(tmp_path: Path) -> None:
    _out, manifest, _ledger = convert(tmp_path, (
        '    if lucky():\n        call prize\n    "Noon."\n'
        '    if windy() > 2:\n        "You stop."\n'
        '        return\n' + AFTER
        + 'label prize:\n    "A prize."\n    return\n'))
    stop, go = "windy() 3 or more", "windy() under 3"
    assert shown(manifest) == {
        ("lucky()", stop): ["A prize.", "Noon.", "You stop.", "<ending>"],
        ("lucky()", go): ["A prize.", "Noon.", f"({go})", "You drink."],
        ("not lucky()", stop): ["(not lucky())", "Noon.", "You stop.",
                                "<ending>"],
        ("not lucky()", go): ["(not lucky())", "Noon.", f"({go})",
                              "You drink."]}


# --- arms that differ only in what is shown or heard ---------------------------

PICTURES = test(("if lucky()", "scene yard"), ("else", "scene shore"))


def test_pictures_that_stay_while_a_line_is_said_ask(tmp_path: Path) -> None:
    _out, manifest, _ledger = convert(tmp_path, PICTURES + AFTER)
    assert shown(manifest) == {("lucky()",): ["[yard]", "You drink."],
                               ("not lucky()",): ["[shore]", "You drink."]}


@pytest.mark.parametrize("wiped", [
    PICTURES + "    scene bg\n", PICTURES + "    show screen hud\n"
    "    scene bg\n",
    PICTURES.replace("shore", "yard"),
    test(("if lucky()", 'play sound "audio/bell.ogg"'))])
def test_what_no_line_is_said_over_is_read_in_line(tmp_path: Path,
                                                   wiped: str) -> None:
    sounds(tmp_path, "bell")
    _out, manifest, ledger = convert(tmp_path, wiped + AFTER)
    assert "branches" not in manifest
    (reason,) = reasons(ledger, "if chain read in line")
    assert "no line is said while what its arms show or play differs" \
        in reason and "(if lucky():)" in reason
    if "scene" not in wiped:
        assert audio_of(manifest)["You drink."]["sfx"][0]["track"] == "bell"


def test_music_that_goes_on_asks(tmp_path: Path) -> None:
    sounds(tmp_path, "bell", "drum")
    out, manifest, _ledger = convert(tmp_path, test(
        ("if lucky()", 'play music "audio/bell.ogg"'),
        ("else", 'play music "audio/drum.ogg"')) + AFTER)
    heard = {text: one["music"] for text, one in audio_of(manifest).items()}
    assert heard == {"(lucky())": "bell", "(not lucky())": "drum"}
    check_folder(tmp_path, out, manifest)


def test_arms_a_reader_would_notice_nothing_of(tmp_path: Path) -> None:
    _out, manifest, ledger = convert(tmp_path, test(
        ("if lucky()", "$ tea = 1\nif lamp:\n    $ dice = 3"),
        ("else", "python:\n    tea = 2")) + AFTER)
    assert "branches" not in manifest
    assert reasons(ledger, "if chain") == [
        "if chain passed over: its arms only set values or call the game's "
        "own code, which show a reader nothing and lead nowhere, so there "
        "is nothing to choose"]


def test_a_value_such_arms_set_is_asked_where_it_matters(tmp_path: Path
                                                         ) -> None:
    _out, manifest, _ledger = convert(
        tmp_path, test(("if lucky()", "$ tea = 1"), ("else", "$ tea = 2"))
        + '    "Noon."\n' + CODE.format("tea == 1") + AFTER)
    assert len(manifest["branches"]) == 1
    assert labels(manifest) == ["tea exactly 1", "tea under 1 or tea 2 or more"]


# --- no question: a loop, and Ren'Py's own state -------------------------------

def test_a_loops_head_takes_the_first_time_round_then_leaves(tmp_path: Path
                                                             ) -> None:
    out, manifest, ledger = convert(tmp_path, (
        "label hall:\n"
        '    if lucky() and lamp:\n        "All is done."\n        jump pier\n'
        + menu(("Sweep", '$ lamp = True\n"You sweep."\njump hall'),
               ("Mop", '"You mop."\njump hall')) + ENDS))
    assert len(manifest["branches"]) == 1
    assert shown(manifest) == {
        ("Sweep",): ["You sweep.", "All is done.", "The pier."],
        ("Mop",): ["You mop.", "All is done.", "The pier."]}
    (reason,) = reasons(ledger, "if chain at the head of a loop")
    assert "label hall is come back to after it" in reason
    assert reason.endswith("no question")
    check_folder(tmp_path, out, manifest)


OWN = {
    "developer": ("config.developer", False),
    "not developer": ("not config.developer", True),
    "platform": ("renpy.android or renpy.ios", False),
    "desktop": ("renpy.windows", True),
    "version": ("renpy.version_tuple >= (7, 4, 0)", True),
    "language": ('_preferences.language == "spanish"', False),
    "own language": ("_preferences.language is None", True),
    "text speed": ("preferences.text_cps > 0", False),
    "sound": ('preferences.get_volume("music") > 0', True),
    "constant": ("False", False),
    "literals": ("1 == 1", True),
}


@pytest.mark.parametrize("what", list(OWN))
def test_renpys_own_state_is_no_question(tmp_path: Path, what: str) -> None:
    code, first = OWN[what]
    _out, manifest, ledger = convert(tmp_path, CODE.format(code) + AFTER)
    assert "branches" not in manifest
    assert texts(manifest) == [
        "Lead.", "Blue sky." if first else "Grey sky.", "You drink."]
    assert reasons(ledger, "if arm never taken")


def test_ren_pys_state_and_a_value_leaves_the_value(tmp_path: Path) -> None:
    _out, manifest, _ledger = convert(
        tmp_path, CODE.format("not config.developer and lucky()") + AFTER)
    assert labels(manifest) == ["lucky()", "not lucky()"]


def test_a_menus_choice_for_the_developer_keeps_its_place(tmp_path: Path
                                                          ) -> None:
    """Only a chain is read so: a choice's test stays as before."""
    script = menu(("Up", '"You climb."'), ("Down", '"You sink."')).replace(
        '"Down":', '"Down" if config.developer:')
    _out, manifest, _ledger = convert(tmp_path, script + AFTER)
    assert labels(manifest) == ["Up", "Down (not always offered)"]


@pytest.mark.parametrize("test_", ["False", "config.developer"])
@pytest.mark.parametrize("comes, end, after", [
    ("call", "return", ["Back.", "Rest."]), ("jump", "jump rest", ["Rest."])])
def test_a_label_kept_in_an_arm_never_taken_is_read_where_it_is_called(
        tmp_path: Path, test_: str, comes: str, end: str, after: list[str]
        ) -> None:
    """`if False:` over a label, a common way to keep one beside the lines
    it goes with: the story passes it, and comes to it only by its name."""
    _out, manifest, ledger = convert(tmp_path, (
        f'    if {test_}:\n        label aside:\n            "Aside."\n'
        f'            {end}\n    "Here."\n    {comes} aside\n    "Back."\n'
        'label rest:\n    "Rest."\n    return\n'))
    said = texts(manifest)
    assert not manifest.get("branches")
    assert said[said.index("Here."):] == ["Here.", "Aside.", *after]
    (why,) = reasons(ledger, "if arm never taken")
    assert "read where the story jumps or calls to it" in why


def test_the_other_arms_of_a_chain_with_such_a_label_ask(tmp_path: Path
                                                         ) -> None:
    _out, manifest, _ledger = convert(tmp_path, YARD + test(
        ("if renpy.android", "label touch:\n    \"Touch.\"\n    return"),
        ("elif lucky()", '"Blue sky."'), ("else", '"Grey sky."')) + AFTER)
    assert labels(manifest) == ["lucky()", "not lucky()"]
    assert "Touch." not in texts(manifest)


def test_such_a_label_whose_lines_run_on_is_passed_over(tmp_path: Path
                                                        ) -> None:
    """What the label's lines run on to stands after the chain: neither a
    question nor read."""
    _out, manifest, ledger = convert(tmp_path, YARD + (
        '    if False:\n        label aside:\n            "Aside."\n') + AFTER)
    assert not manifest.get("branches")
    assert "Aside." not in texts(manifest)
    (why,) = reasons(ledger, "if chain not converted")
    assert "run on past the arm" in why


# --- a case left over, and a menu another choice misses ------------------------

def test_an_else_ranges_leave_for_what_is_no_whole_number(tmp_path: Path
                                                          ) -> None:
    script = "    $ dice = renpy.random.random() * 3\n" + test(
        ("if dice >= 2", '"High."'), ("elif dice < 2", '"Low."'),
        ("else", '"Neither."')) + AFTER
    _out, manifest, _ledger = convert(tmp_path, script)
    assert labels(manifest) == ["dice 2 or more", "dice under 2", "Otherwise"]


INNER = menu(("Tulip", "$ lamp = True\n\"A tulip.\""),
             ("Fern", "$ lamp = False\n\"A fern.\""), deep=1)


def test_a_choice_that_misses_the_menu_keeps_the_defaults_arm(
        tmp_path: Path) -> None:
    """The menu that sets the value stands in one choice of another, whose
    other choice sets nothing: that way takes the default's arm."""
    _out, manifest, _ledger = convert(tmp_path, (
        menu(("Garden", '"You go out."\njump beds'),
             ("House", '"You stay in."\njump later'))
        + "label beds:\n" + INNER + "    jump later\n"
        "label later:\n    \"Noon.\"\n"
        + test(("if lamp", '"Petals."'), ("else", '"Dust."')) + AFTER))
    assert {picks: said[-2] for picks, said in shown(manifest).items()} == {
        ("Garden", "Tulip"): "Petals.", ("Garden", "Fern"): "Dust.",
        ("House",): "Dust."}


# --- ids ----------------------------------------------------------------------

def test_the_ids_of_what_did_not_change_hold(tmp_path: Path) -> None:
    old = tmp_path / "old"
    old.mkdir()
    rest = WALK + CODE.format("persistent.seen_yard") + AFTER
    before, was, _ledger = convert(old, rest)
    _out, now, _ledger = convert(tmp_path, BLUE + rest, LUCK,
                                 "--previous", str(before))
    ids = {i["text"]: i["id"] for i in was["items"]}
    assert {t: i["id"] for i in now["items"] if (t := i["text"]) in ids} == ids
    decisions = [d["id"] for d in now["branches"]]
    assert len(decisions) == 3
    assert {d["id"] for d in was["branches"]} < set(decisions)
