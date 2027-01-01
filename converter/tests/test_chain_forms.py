"""More `if` chains become decisions (docs/plan.md Phase 60 item 9p;
docs/extracting.md, "Conditions").

A chain whose tests the one-variable reader refuses is named whole and
becomes a words decision the reader picks, each route labelled by its
arm's test: tests joined by `and`/`or`, values named by an attribute
(`p.love`), a pure built-in (`len(seen)`) or arithmetic (`love + trust`),
two values compared, what a value includes (`"key" in seen`), arms on
different variables, a chained comparison. A conditional menu choice
with such a test takes the same words. Run-time state (`persistent`,
`renpy`, `_in_replay` compared with a label's name, a call of the
game's own function, a subscript
by a computed key) stays unconverted, and so does such a chain heading
a loop. Item 9p2: an arm that jumps, calls or returns is read as a
choice's; Python setting a literal, a copy of a story variable and a
part of a story collection by literal keys are named; a class's
attributes and a function's own names are no story variables; a chain
whose join shows nothing while the story goes on stays linear wherever
it is met, unless (item 9p3) a menu or chain kept linear holds it: one
it is nested in, or a chain after it that shows nothing and meets where
an enclosing decision's choices do. A `label` inside an arm is read as
Ren'Py flows through it. A chain met straight after a decision's join
is a decision of its own, as one past a crossed `return` is, and chains
back to back are each judged alone.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_conditions import (LEAD, PROMPT, condition_reports, decision_shape,
                             extract)
from test_jump_menus import check_folder, detection, line_of, texts

pytestmark = pytest.mark.browser

STATE = ('default love = 0\n'
         'default trust = 0\n'
         'default met = False\n'
         'default seen = []\n'
         'init python:\n'
         '    class Stats:\n'
         '        pass\n'
         'default p = Stats()\n')
# A menu setting the state, then a line: the chain after it is no
# decision's join.
WHO = ('    menu "Who?":\n'
       '        "Sam":\n'
       '            $ love += 2\n'
       '            $ met = True\n'
       '            "You meet Sam."\n'
       '        "Alex":\n'
       '            $ trust += 3\n'
       '            $ seen.append("alex")\n'
       '            "You meet Alex."\n'
       '    "Later."\n')


def chain(arms: list[tuple[str, str]]) -> str:
    """An `if` chain whose arms are ``(head, line)``, then the end."""
    body = "".join(f'    {head}\n        "{line}"\n' for head, line in arms)
    return body + '    "The end."\n    return\n'


def labels(manifest: dict, index: int = -1) -> list[str]:
    return [r["label"] for r in manifest["branches"][index]["routes"]]


def routes_say(manifest: dict, index: int = -1) -> list[str]:
    """The line each route of a decision starts at."""
    said = {item["id"]: item.get("text") for item in manifest["items"]}
    return [said[r["start"]] for r in manifest["branches"][index]["routes"]]


@pytest.mark.parametrize(("arms", "want"), [
    # Tests joined by `and` and `or`; the `else` the test negated.
    ([("if met and love >= 2:", "Both."), ("else:", "Not both.")],
     ["met is set and love 2 or more", "met is not set or love under 2"]),
    ([("if met or trust > 2:", "Either."), ("else:", "Neither.")],
     ["met is set or trust 3 or more", "met is not set and trust under 3"]),
    ([("if not (met and love >= 2):", "Not both."), ("else:", "Both.")],
     ["met is not set or love under 2", "met is set and love 2 or more"]),
    # Arithmetic and a pure built-in name a value as written.
    ([("if love + trust >= 3:", "Close."), ("else:", "Far.")],
     ["love + trust 3 or more", "love + trust under 3"]),
    ([("if len(seen) > 1:", "Many."), ("else:", "Few.")],
     ["len(seen) 2 or more", "len(seen) under 2"]),
    # An attribute of a variable the script sets.
    ([("if p.love >= 3:", "Fond."), ("else:", "Cool.")],
     ["p.love 3 or more", "p.love under 3"]),
    # Two values compared.
    ([("if love > trust:", "Warm."), ("else:", "Wary.")],
     ["love is more than trust", "love is at most trust"]),
    ([("if love == trust:", "Even."), ("elif love < trust:", "Behind."),
      ("else:", "Ahead.")],
     ["love equals trust", "love is less than trust", "Otherwise"]),
    # What a value the story keeps includes.
    ([('if "alex" in seen:', "Known."), ("else:", "Unknown.")],
     ["seen includes alex", "seen does not include alex"]),
    ([('if "sam" not in seen and met:', "New."), ("else:", "Old.")],
     ["seen does not include sam and met is set",
      "seen includes sam or met is not set"]),
    # Arms on different variables, each its own test.
    ([("if met:", "Met."), ("elif trust >= 3:", "Trusted."),
      ("else:", "Alone.")],
     ["met is set", "trust 3 or more", "Otherwise"]),
    # A chained comparison is each comparison holding: one range.
    ([("if 1 <= love <= 3:", "Some."), ("else:", "Other.")],
     ["love 1 to 3", "love under 1 or love 4 or more"]),
])
def test_a_test_named_whole_is_a_words_decision(
        tmp_path: Path, arms: list[tuple[str, str]], want: list[str]) -> None:
    script = STATE + LEAD + WHO + chain(arms)
    out, manifest, ledger, _err = extract(tmp_path, script)
    lines = [line for _head, line in arms]
    assert texts(manifest)[-len(lines) - 1:] == [*lines, "The end."]
    assert labels(manifest) == want
    shape = decision_shape(manifest)
    assert shape["prompt"] == PROMPT
    assert [r[1] for r in shape["routes"]] == lines
    assert {r[3] for r in shape["routes"]} == {"continue"}
    assert shape["continueAt"] == "The end."
    (cond,) = ledger["conditions"]
    assert cond["kind"] == "words" and cond["follows"] is None
    assert cond["labels"] == want
    assert condition_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


def test_an_absent_else_is_the_test_negated(tmp_path: Path) -> None:
    script = STATE + LEAD + WHO + chain([("if met and love >= 2:", "Both.")])
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert labels(manifest) == ["met is set and love 2 or more",
                                "met is not set or love under 2"]
    assert "(met is not set or love under 2)" in texts(manifest)
    check_folder(tmp_path, out, manifest)


def test_a_named_test_on_unread_state_says_why_the_reader_picks(
        tmp_path: Path) -> None:
    script = STATE + LEAD + WHO + chain([("if len(seen) > 1 and met:",
                                          "Many."), ("else:", "Few.")])
    _out, _manifest, ledger, _err = extract(tmp_path, script)
    (cond,) = ledger["conditions"]
    assert "seen starts as a list" in cond["readerPicks"]
    (note,) = [n for n in detection(ledger)
               if n["source"].endswith(f":{line_of(script, 'if len')}")]
    assert "from a condition on seen, met, kind words" in note["note"]


def test_condition_names_name_each_variable_of_a_named_test(
        tmp_path: Path) -> None:
    names = tmp_path / "names.json"
    names.write_text('{"met": "Sam met", "p.love": "Pat\'s love"}',
                     encoding="utf-8")
    script = STATE + LEAD + WHO + chain([
        ("if met and p.love >= 3:", "Both."), ("else:", "Not both.")])
    _out, manifest, _ledger, err = extract(
        tmp_path, script, "--condition-names", str(names))
    assert labels(manifest) == ["Sam met is set and Pat's love 3 or more",
                                "Sam met is not set or Pat's love under 3"]
    assert "--condition-names" not in err


def test_a_conditional_choice_takes_the_same_words(tmp_path: Path) -> None:
    script = STATE + LEAD + WHO + (
        '    menu:\n'
        '        "Kiss" if met and love >= 2:\n'
        '            "You kiss."\n'
        '        "Ask" if love > trust:\n'
        '            "You ask."\n'
        '        "Leave":\n'
        '            "You leave."\n'
        '    "The end."\n    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert labels(manifest) == ["Kiss (met is set and love 2 or more)",
                                "Ask (love is more than trust)", "Leave"]
    assert not any("not worded" in r["reason"] for r in ledger["report"])
    check_folder(tmp_path, out, manifest)


# --- run-time state is asked -----------------------------------------------

@pytest.mark.parametrize(("test", "why"), [
    ("met and renpy.get_screen(\"hud\")", "calls renpy.get_screen"),
    # A draw in the test itself is taken as holding (test_chance.py).
    ("love > 1 and lucky()", "calls lucky"),
    # A part of a collection by a key that is no literal.
    ("met and flags[k]", "subscript"),
    ("met and never_set", "never_set is not set by the script"),
    ("love > 0.5 and met", "not a whole number"),
    ("met and seen.count(1) > 0", "calls seen.count"),
    # A value set where the converter does not read it, a parameter or
    # `_return`, is the state of one call or roll, named with others.
    ("met and rolled > 1", "rolled is set from a call to renpy.random"),
    ("met or _return == 1", "_return is the value a call"),
])
def test_run_time_state_is_asked(tmp_path: Path, test: str, why: str
                                 ) -> None:
    """A question with a route an arm (docs/plan.md Phase 69 item 7;
    test_untied_chains.py), its lines left out before."""
    script = (STATE + 'default flags = {}\ndefault k = "x"\n'
              'init python:\n    def lucky():\n        return True\n'
              'label roll:\n'
              '    $ rolled = renpy.random.randint(1, 3)\n    return\n'
              + LEAD + WHO + chain([(f"if {test}:", "Hidden."),
                                    ("else:", "Also hidden.")]))
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert routes_say(manifest) == ["Hidden.", "Also hidden."]
    (cond,) = ledger["conditions"]
    assert why in cond["readerPicks"]
    check_folder(tmp_path, out, manifest)


def test_a_choice_on_run_time_state_is_not_always_offered(
        tmp_path: Path) -> None:
    script = STATE + LEAD + WHO + (
        '    menu:\n'
        '        "Gamble" if met and renpy.random.random() < 0.5:\n'
        '            "You gamble."\n'
        '        "Leave":\n'
        '            "You leave."\n'
        '    "The end."\n    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert labels(manifest) == ["Gamble (not always offered)", "Leave"]
    (why,) = [r["reason"] for r in ledger["report"]
              if "not worded" in r["reason"]]
    assert "calls renpy.random.random" in why
    check_folder(tmp_path, out, manifest)


# --- a label inside an arm -------------------------------------------------

def test_a_label_inside_an_arm_is_read_as_flow(tmp_path: Path) -> None:
    script = STATE + LEAD + WHO + (
        '    if met:\n'
        '        "Met."\n'
        '        label met_more:\n'
        '        "More."\n'
        '    else:\n'
        '        "Not met."\n'
        '    "The end."\n    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert texts(manifest)[-4:] == ["Met.", "More.", "Not met.", "The end."]
    shape = decision_shape(manifest)
    assert [(r[1], r[2], r[3]) for r in shape["routes"]] == [
        ("Met.", "More.", "continue"), ("Not met.", "Not met.", "continue")]
    assert shape["continueAt"] == "The end."
    assert condition_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


def test_a_jump_into_an_arm_runs_the_rest_of_it(tmp_path: Path) -> None:
    script = STATE + LEAD + WHO + (
        '    if love >= 2:\n'
        '        "Warm."\n'
        '        label warm_more:\n'
        '        "Warmer."\n'
        '    else:\n'
        '        "Cold."\n'
        '    "Mid."\n'
        '    menu:\n'
        '        "Again":\n'
        '            $ love += 1\n'
        '            jump warm_more\n'
        '        "Done":\n'
        '            "Done."\n'
        '    "The end."\n    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    chain_d, menu_d = manifest["branches"][-2:]
    assert [r["label"] for r in chain_d["routes"]] == [
        "If you chose: Sam", "If you chose: Alex"]
    assert [r.get("result") for r in menu_d["routes"]] == ["return",
                                                           "continue"]
    assert condition_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


# --- a chain straight after a join, chains back to back ---------------------

NEXT = "Another choice follows."
FOLLOWS = "Your earlier choice decides what follows."


def test_a_chain_on_a_stat_choice_straight_after_it_is_read_in_it(
        tmp_path: Path) -> None:
    """Each choice goes on through the arm its value takes (docs/plan.md
    Phase 69 item 6; before, a decision after a line of the converter's)."""
    script = LEAD + (
        '    menu:\n'
        '        "Brave":\n'
        '            $ brave = True\n'
        '        "Shy":\n'
        '            $ brave = False\n'
        '    if brave:\n'
        '        "You step up."\n'
        '    else:\n'
        '        "You hang back."\n'
        '    "The end."\n    return\n')
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert texts(manifest) == ["Lead.", "You step up.", "You hang back.",
                               "The end."]
    (stat,) = manifest["branches"]
    text_of = {i["id"]: i.get("text") for i in manifest["items"]}
    assert text_of[stat["continueAt"]] == "The end."
    assert [(r["label"], text_of[r["start"]], r["result"])
            for r in stat["routes"]] == [
        ("Brave", "You step up.", "continue"),
        ("Shy", "You hang back.", "continue")]
    check_folder(tmp_path, out, manifest)


def test_a_chain_straight_after_a_menus_join_is_a_decision(
        tmp_path: Path) -> None:
    script = STATE + LEAD + (
        '    $ love += renpy.random.randint(0, 3)\n'
        '    menu:\n'
        '        "Sam":\n            "You meet Sam."\n'
        '        "Alex":\n            "You meet Alex."\n'
        '    if love >= 2:\n'
        '        "Warm."\n'
        '    else:\n'
        '        "Cold."\n'
        '    "The end."\n    return\n')
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert texts(manifest)[-5:] == ["You meet Alex.", NEXT, "Warm.", "Cold.",
                                    "The end."]
    assert labels(manifest) == ["love 2 or more", "love under 2"]
    assert decision_shape(manifest)["continueAt"] == "The end."
    check_folder(tmp_path, out, manifest)


def test_chains_back_to_back_are_each_a_decision(tmp_path: Path) -> None:
    script = STATE + LEAD + (
        '    label ask:\n'
        '    menu "Trust?":\n'
        '        "More":\n'
        '            $ trust += 1\n'
        '            "You nod."\n'
        '            jump ask\n'
        '        "Enough":\n'
        '            "You wait."\n') + WHO + "".join(
        f'    if {test}:\n        "{name} yes."\n'
        f'    else:\n        "{name} no."\n'
        for name, test in (("A", "met"), ("B", "love >= 2"),
                           ("C", "trust >= 3"), ("D", "love > trust"))) \
        + '    "The end."\n    return\n'
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert texts(manifest)[-12:] == [
        "A yes.", "A no.", FOLLOWS, "B yes.", "B no.", NEXT, "C yes.",
        "C no.", NEXT, "D yes.", "D no.", "The end."]
    chains = manifest["branches"][2:]
    assert len(chains) == 4
    text_of = {i["id"]: i.get("text") for i in manifest["items"]}
    assert [text_of[d["continueAt"]] for d in chains] == [
        FOLLOWS, NEXT, NEXT, "The end."]
    assert {r["result"] for d in chains for r in d["routes"]} == {"continue"}
    check_folder(tmp_path, out, manifest)


def test_a_chain_after_a_join_and_a_scene_needs_no_line(
        tmp_path: Path) -> None:
    script = STATE + LEAD + WHO + (
        '    if met:\n        "Met."\n    else:\n        "Not met."\n'
        '    scene bg\n'
        '    if love >= 2:\n        "Warm."\n    else:\n        "Cold."\n'
        '    "The end."\n    return\n')
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert NEXT not in texts(manifest)
    first, second = manifest["branches"][1:]
    assert first["continueAt"] == second["after"]
    check_folder(tmp_path, out, manifest)


def test_a_named_chain_at_a_loops_head_stays_unconverted(
        tmp_path: Path) -> None:
    """A chain heading a loop (its label jumped back to after it) is read
    again each time round, on state the loop changes: it stays as before,
    so the menu whose choices loop back goes on where the loop leads."""
    script = ('default a = False\ndefault b = False\n' + LEAD +
              '    label hub:\n'
              '    if a and b:\n        jump done\n'
              '    elif b:\n        scene bg\n'
              '    else:\n        scene bg\n'
              '    menu:\n'
              '        "A" if not a:\n'
              '            $ a = True\n            "Did A."\n'
              '            jump hub\n'
              '        "B" if not b:\n'
              '            $ b = True\n            "Did B."\n'
              '            jump hub\n'
              'label done:\n    "Done."\n    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    at = f"game/script.rpy:{line_of(script, 'if a and b')}"
    (head,) = [r for r in ledger["report"] if r["source"] == at]
    assert "the head of a loop: label hub" in head["reason"]
    shape = decision_shape(manifest)
    assert {r[3] for r in shape["routes"]} == {"continue"}
    assert shape["continueAt"] == "Done."
    check_folder(tmp_path, out, manifest)


def test_a_named_chain_whose_arm_jumps_is_a_decision(
        tmp_path: Path) -> None:
    """An arm that leaves the chain by a jump is read as a menu choice's
    is: its route goes on where the jump leads, here the scene the other
    arm falls through to, the chain's join (item 9p2; item 9p kept such a
    chain unconverted)."""
    script = STATE + LEAD + WHO + (
        '    if met and love >= 2:\n'
        '        "Warm."\n'
        '        jump scene_b\n'
        '    else:\n'
        '        "Cold."\n'
        '    "Mid."\n'
        'label scene_b:\n'
        '    "Scene B."\n    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert texts(manifest)[-4:] == ["Warm.", "Cold.", "Mid.", "Scene B."]
    shape = decision_shape(manifest)
    assert [(r[1], r[2], r[3]) for r in shape["routes"]] == [
        ("Warm.", "Warm.", "continue"), ("Cold.", "Mid.", "continue")]
    assert shape["continueAt"] == "Scene B."
    assert condition_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


def test_a_chain_after_a_join_whose_own_join_shows_nothing(
        tmp_path: Path) -> None:
    """A chain straight after a stat choice, both in a route that loops
    back to the menu: each choice reads its arm, and as their join (the
    `jump` back) shows no item, they go on past the end of the route
    holding them, which goes back to the menu (docs/plan.md Phase 69 item
    6; before, the arms were read in a row)."""
    script = ('default nice = False\n' + LEAD +
              '    label hub:\n'
              '    "Hub."\n'
              '    menu:\n'
              '        "Talk":\n'
              '            "You talk."\n'
              '            menu:\n'
              '                "Nice":\n'
              '                    $ nice = True\n'
              '                "Rude":\n'
              '                    $ nice = False\n'
              '            if nice:\n'
              '                "Smile."\n'
              '            else:\n'
              '                "Frown."\n'
              '            jump hub\n'
              '        "Leave":\n'
              '            "Bye."\n'
              '    "The end."\n    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert FOLLOWS not in texts(manifest)
    assert {r["result"] for d in manifest["branches"]
            for r in d["routes"]} <= {"continue", "return"}
    (stat,) = [d for d in manifest["branches"]
               if [r["label"] for r in d["routes"]] == ["Nice", "Rude"]]
    text_of = {i["id"]: i.get("text") for i in manifest["items"]}
    assert [text_of[r["start"]] for r in stat["routes"]] == [
        "Smile.", "Frown."]
    assert text_of[stat["continueAt"]] == "The end."
    assert ledger.get("conditions", []) == []
    check_folder(tmp_path, out, manifest)


# --- gates from the hub-game recount ----------------------------------------

def test_a_collection_set_from_a_roll_is_run_time_state(
        tmp_path: Path) -> None:
    """A collection a test looks in may be built any way only by the
    script's own `default`, `define` or a list written out: one set from
    a call (a random sample) holds what one run rolled, so the reader
    says what (docs/plan.md Phase 69 item 7)."""
    script = STATE + LEAD + WHO + (
        '    $ picks = renpy.random.sample([1, 2, 3], 2)\n'
        + chain([("if 1 in picks:", "Rolled one."),
                 ("else:", "Rolled other.")]))
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert routes_say(manifest) == ["Rolled one.", "Rolled other."]
    (cond,) = ledger["conditions"]
    assert "picks is set from a call to renpy.random.sample" \
        in cond["readerPicks"]
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize("shown", [
    '        scene bg\n',
    # The strings of an ATL block name pictures (Phase 68 item 16f).
    '        scene bg:\n            "bg"\n            pause 1.0\n',
])
def test_a_named_chain_whose_arms_show_only_pictures(
        tmp_path: Path, shown: str) -> None:
    """Arms that show no line are a question where a line is said while
    their pictures differ, and else are read in line (docs/plan.md Phase
    69 item 7)."""
    script = STATE + LEAD + WHO + (
        '    if met and love >= 2:\n'
        '        $ trust += 1\n'
        '    else:\n'
        + shown +
        '    "The end."\n    return\n')
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert labels(manifest) == ["met is set and love 2 or more",
                                "met is not set or love under 2"]
    check_folder(tmp_path, out, manifest)
    unseen = script.replace('    "The end."', '    scene bg\n    "The end."')
    (tmp_path / "unseen").mkdir()
    _out, manifest, _ledger, _err = extract(tmp_path / "unseen", unseen)
    assert len(manifest["branches"]) == 1   # who was met


def test_a_chain_after_a_join_whose_arm_leaves_holds_it(
        tmp_path: Path) -> None:
    """A chain straight after a join, an arm of which calls a scene and
    returns, would read that scene in its route before the menus that
    reach it later: it stays linear, with no line, and the menu goes on
    into its lines, as before item 9p."""
    script = STATE + LEAD + (
        '    menu:\n'
        '        "Sam":\n            "You meet Sam."\n'
        '        "Alex":\n            "You meet Alex."\n'
        '    if love >= 2:\n'
        '        call scene_b\n'
        '        return\n'
        '    else:\n'
        '        "Cold."\n'
        '    "The end."\n    return\n'
        'label scene_b:\n    "Scene B."\n    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert NEXT not in texts(manifest)
    assert ledger.get("conditions", []) == []
    (menu_d,) = manifest["branches"]
    assert {r["result"] for r in menu_d["routes"]} == {"continue"}
    check_folder(tmp_path, out, manifest)


# --- item 9p2: the chains item 9p held back ---------------------------------

def test_a_class_attribute_is_no_story_variable(tmp_path: Path) -> None:
    """An attribute in an `init python` class body (`class Look: met =
    0`) belongs to the class, not the story: a story variable of the
    same name set only by literals is still named (item 9p2)."""
    script = (STATE + 'init python:\n'
              '    class Look:\n'
              '        met = 0\n'
              '        def __init__(self):\n'
              '            self.met = 1\n'
              + LEAD + WHO
              + chain([("if met and love >= 2:", "Both."),
                       ("else:", "Not both.")]))
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert labels(manifest) == ["met is set and love 2 or more",
                                "met is not set or love under 2"]
    (cond,) = ledger["conditions"]
    assert "readerPicks" not in cond
    check_folder(tmp_path, out, manifest)


FLAGS = ('default flags = {"met": False, "visits": 0}\n'
         'default order = [0, 0]\n')
# A menu setting the story's collections by literal keys and values.
WHO_FLAGS = ('    menu "Who?":\n'
             '        "Sam":\n'
             '            $ flags["met"] = True\n'
             '            $ flags["visits"] += 2\n'
             '            $ order[0] = 3\n'
             '            "You meet Sam."\n'
             '        "Alex":\n'
             '            $ order[1] = 1\n'
             '            "You meet Alex."\n'
             '    "Later."\n')


@pytest.mark.parametrize(("arms", "want"), [
    ([('if flags["met"] and love >= 2:', "Both."), ("else:", "Not both.")],
     ["flags['met'] is set and love 2 or more",
      "flags['met'] is not set or love under 2"]),
    ([("if order[0] > order[1]:", "First."), ("else:", "Second.")],
     ["order[0] is more than order[1]", "order[0] is at most order[1]"]),
    ([('if flags["visits"] >= 2:', "Often."), ("else:", "Seldom.")],
     ["If you chose: Sam", "If you chose: Alex"]),
])
def test_a_subscript_of_a_story_collection_is_named(
        tmp_path: Path, arms: list[tuple[str, str]], want: list[str]) -> None:
    """A part of a collection the story writes out (`default flags =
    {...}`) and changes only by literal keys and values is named as
    written (item 9p2); a test of one part alone follows the choice that
    sets it (docs/plan.md Phase 69 item 5b)."""
    script = STATE + FLAGS + LEAD + WHO_FLAGS + chain(arms)
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert labels(manifest) == want
    shape = decision_shape(manifest)
    assert [r[1] for r in shape["routes"]] == [line for _h, line in arms]
    assert shape["continueAt"] == "The end."
    assert condition_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize(("change", "why"), [
    # A key the converter cannot read, a value from a roll, a method that
    # changes the collection in place, a whole new value from a call.
    ('    $ flags[who] = True\n', "flags is changed at"),
    ('    $ flags["met"] = renpy.random.randint(0, 1)\n',
     "flags is changed at"),
    ('    $ flags.update(met=True)\n', "flags is changed at"),
    ('    $ flags = dict(met=True)\n', "flags is set from a call to dict"),
])
def test_a_subscript_changed_unread_is_asked(
        tmp_path: Path, change: str, why: str) -> None:
    """Guard: a collection changed where the converter cannot read what
    it holds is the state of one run: the reader answers a chain on part
    of it."""
    script = (STATE + FLAGS + 'default who = "met"\n' + LEAD + WHO_FLAGS
              + change + chain([('if flags["met"] and love >= 2:', "Both."),
                                ("else:", "Not both.")]))
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert routes_say(manifest) == ["Both.", "Not both."]
    assert why in ledger["conditions"][-1]["readerPicks"]
    check_folder(tmp_path, out, manifest)


def test_a_function_local_is_no_story_variable(tmp_path: Path) -> None:
    """A name a function sets without declaring it `global` is the
    function's own (item 9p2): a story variable of the same name set
    only by literals is still named."""
    script = (STATE + 'init python:\n'
              '    def tally(items):\n'
              '        met = len(items)\n'
              '        for love in items:\n'
              '            pass\n'
              '        return met\n'
              + LEAD + WHO
              + chain([("if met and love >= 2:", "Both."),
                       ("else:", "Not both.")]))
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert labels(manifest) == ["met is set and love 2 or more",
                                "met is not set or love under 2"]
    (cond,) = ledger["conditions"]
    assert "readerPicks" not in cond
    check_folder(tmp_path, out, manifest)


def test_python_setting_a_literal_is_read_but_a_roll_is_not(
        tmp_path: Path) -> None:
    """A value Python sets to a literal (in a `python:` block, or a
    function declaring it `global`) is one the converter reads, so a
    test naming it is named (item 9p2); one Python rolls or takes from a
    call is the state of one run, and the reader answers its chain."""
    script = (STATE + 'default won = False\ndefault luck = 0\n'
              'init python:\n'
              '    def win():\n'
              '        global won\n'
              '        won = True\n'
              '    def roll():\n'
              '        global luck\n'
              '        luck = renpy.random.randint(1, 6)\n'
              + LEAD + WHO
              + '    python:\n        trust = 1\n'
              + '    if won and trust >= 1:\n        "Lucky."\n'
              + '    else:\n        "Unlucky."\n'
              + '    "Then."\n'
              + chain([("if luck > 3 and met:", "Rolled high."),
                       ("else:", "Rolled low.")]))
    out, manifest, ledger, _err = extract(tmp_path, script)
    cond, rolled = ledger["conditions"]
    assert cond["labels"] == ["won is set and trust 1 or more",
                              "won is not set or trust under 1"]
    assert "won is set in Python code" in cond["readerPicks"]
    assert routes_say(manifest) == ["Rolled high.", "Rolled low."]
    assert "luck is set in Python code" in rolled["readerPicks"]
    check_folder(tmp_path, out, manifest)


def test_a_chain_whose_join_shows_nothing_goes_on_as_its_route_does(
        tmp_path: Path) -> None:
    """A chain in a called label whose `return` goes back to a hub's loop:
    its own join has no item while the story goes on. Its routes go on
    past the end of the "Look" route holding it, which goes back to the
    hub, as Ren'Py does (docs/plan.md Phase 69 item 6; item 9p2 read its
    arms in a row, before which they ended the story there)."""
    script = (
        'default met = False\n'
        'label start:\n'
        '    "Lead."\n'
        '    label hub:\n'
        '    "Hub."\n'
        '    menu:\n'
        '        "Look":\n'
        '            call look\n'
        '            jump hub\n'
        '        "Meet":\n'
        '            $ met = True\n'
        '            "You meet."\n'
        '            jump hub\n'
        '        "Leave":\n'
        '            jump done\n'
        'label look:\n'
        '    "You look."\n'
        '    if met:\n'
        '        "Met."\n'
        '    else:\n'
        '        "Not met."\n'
        '    return\n'
        'label done:\n'
        '    "Done."\n'
        '    return\n'
    )
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert texts(manifest) == ["Lead.", "Hub.", "You look.", "Met.",
                               "Not met.", "You meet.", "Leave", "Done."]
    chain_d, hub = [decision_shape(manifest, k)
                    for k in range(len(manifest["branches"]))]
    assert [(r[0], r[2], r[3]) for r in hub["routes"]] == [
        ("Look", "Not met.", "return"), ("Meet", "You meet.", "return"),
        ("Leave", "Leave", "continue")]
    assert [(r[1], r[3]) for r in chain_d["routes"]] == [
        ("Met.", "continue"), ("Not met.", "continue")]
    assert chain_d["continueAt"] == "Done."
    assert all(n["result"] == "detected" for n in detection(ledger))
    check_folder(tmp_path, out, manifest)


def test_a_named_chain_whose_arm_calls_and_returns_keeps_the_walk_going(
        tmp_path: Path) -> None:
    """A hub's object handler: a chain named whole whose first arm calls
    a scene with a menu and returns. As item 9p kept it, its blocks were
    skipped: the other arm's line was never shown and the scene's menu,
    its join past the skipped chain with no item, ended the story where
    Ren'Py goes back to the hub. Read as a chain (item 9p2), whose own
    join shows nothing (the `jump hub`), both go on past it, at the next
    line laid out (docs/plan.md Phase 69 item 6; before, the chain was
    read in a row, so the ride went on into the other arm's line)."""
    script = (
        'default obj = ""\n'
        'default act = ""\n'
        'label start:\n'
        '    "Lead."\n'
        '    label hub:\n'
        '    "Lobby."\n'
        '    menu:\n'
        '        "Ride the lift":\n'
        '            $ obj = "Lift"\n'
        '            $ act = "ride"\n'
        '        "Look at the lift":\n'
        '            $ obj = "Lift"\n'
        '            $ act = "look"\n'
        '        "Look at the clerk":\n'
        '            $ obj = "Clerk"\n'
        '        "Go home":\n'
        '            jump home\n'
        '    call env\n'
        '    jump hub\n'
        'label env:\n'
        '    if obj == "Clerk":\n'
        '        "A clerk."\n'
        '    if obj == "Lift" and act == "ride":\n'
        '        call lift_ride\n'
        '        return\n'
        '    elif obj == "Lift":\n'
        '        "A lift."\n'
        '    return\n'
        'label lift_ride:\n'
        '    "The lift goes up."\n'
        '    menu:\n'
        '        "Floor one":\n'
        '            "First floor."\n'
        '        "Floor two":\n'
        '            "Second floor."\n'
        '    return\n'
        'label home:\n'
        '    "Home."\n'
        '    return\n'
    )
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert "A lift." in texts(manifest)
    (floors,) = [d for d in manifest["branches"]
                 if [r["label"] for r in d["routes"]]
                 == ["Floor one", "Floor two"]]
    (lift,) = [d for d in manifest["branches"]
               if [r["label"] for r in d["routes"]]
               == ["obj is Lift and act is ride", "obj is Lift", "Otherwise"]]
    text_of = {i["id"]: i.get("text") for i in manifest["items"]}
    for decision in (floors, lift):
        assert {r["result"] for r in decision["routes"]} == {"continue"}
        assert text_of[decision["continueAt"]] == "Home."
    check_folder(tmp_path, out, manifest)


def test_a_copy_of_a_story_variable_is_read(tmp_path: Path) -> None:
    """A value set from another variable the story sets only by literals
    (`$ mood = first_mood`) is the story's too (item 9p2): a test naming
    it is named. A copy of a roll is not, and the reader answers its
    chain."""
    script = (STATE + 'default first_mood = 0\ndefault mood = 0\n'
              'default rolled = 0\ndefault luck = 0\n'
              + LEAD + '    $ first_mood = 2\n    $ mood = first_mood\n'
              '    $ rolled = renpy.random.randint(1, 6)\n'
              '    $ luck = rolled\n' + WHO
              + '    if mood > 1 and met:\n        "Glad."\n'
              + '    else:\n        "Sad."\n'
              + '    "Then."\n'
              + chain([("if luck > 3 and met:", "Rolled high."),
                       ("else:", "Rolled low.")]))
    out, manifest, ledger, _err = extract(tmp_path, script)
    cond, rolled = ledger["conditions"]
    assert cond["labels"] == ["mood 2 or more and met is set",
                              "mood under 2 or met is not set"]
    assert routes_say(manifest) == ["Rolled high.", "Rolled low."]
    assert "luck is set from another variable (rolled)" \
        in rolled["readerPicks"]
    check_folder(tmp_path, out, manifest)


@pytest.mark.usefixtures("long_scenes")
def test_a_decision_in_a_linear_chain_whose_join_shows_nothing_reads_on(
        tmp_path: Path) -> None:
    """A menu in a scene one arm of a chain jumps to, the arm calling a
    scene that jumps into one read before: the chain stays linear (that
    arm rejoins content read elsewhere) and the menu's join shows nothing
    before the arm's route ends. It goes on as the chain's lines read in a row
    do, at the next arm's line (item 9p2: before, a pure choice whose
    routes ended the story where Ren'Py goes on)."""
    script = (
        'default late = False\n'
        'label start:\n'
        '    "Lead."\n'
        '    call lamp\n'
        'label hallway:\n'
        '    "The hallway."\n'
        '    label map:\n'
        '    "Map."\n'
        '    menu:\n'
        '        "Wait":\n'
        '            $ late = True\n'
        '            "You wait."\n'
        '            jump map\n'
        '        "Dorm":\n'
        '            jump dorm\n'
        '        "Sleep":\n'
        '            jump finish\n'
        'label dorm:\n'
        '    "The dorm."\n'
        '    if late:\n'
        '        call dark\n'
        '        jump dorm_scene\n'
        '    else:\n'
        '        "Nobody is here."\n'
        '    "You go back."\n'
        '    jump map\n'
        'label dorm_scene:\n'
        '    "Someone is here."\n'
        '    menu:\n'
        '        "Talk":\n'
        '            "You talk."\n'
        '        "Leave":\n'
        '            "You leave."\n'
        '    jump hallway\n'
        'label dark:\n'
        '    jump lamp\n'
        'label lamp:\n'
        '    "The lamp flickers."\n'
        '    return\n'
        'label finish:\n'
        '    "The end."\n'
        '    return\n'
    )
    out, manifest, ledger, _err = extract(tmp_path, script)
    (talk,) = [d for d in manifest["branches"]
               if [r["label"] for r in d["routes"]] == ["Talk", "Leave"]]
    assert {r["result"] for r in talk["routes"]} == {"continue"}
    text_of = {i["id"]: i.get("text") for i in manifest["items"]}
    assert text_of[talk["continueAt"]] == "Nobody is here."
    (note,) = [n for n in detection(ledger)
               if n["source"].endswith(f":{line_of(script, 'Someone') + 1}")]
    assert "its join shows nothing before the end of its route" \
        in note["note"]
    check_folder(tmp_path, out, manifest)


def test_a_named_chain_heading_a_loop_past_a_quiet_if_is_no_question(
        tmp_path: Path) -> None:
    """A question hub: the label shows its picture by a quiet `if`, then
    a chain named whole on what is asked, whose menu's choices jump back
    to the label. The chain still heads the loop (item 9p2: item 9p saw
    only a label's first statement, and the jumps after the chain), so
    it asks nothing (docs/plan.md Phase 69 item 7): the menu is read, then
    what the loop ends in."""
    script = ('default a = False\ndefault b = False\n' + LEAD +
              '    label hub:\n'
              '    if renpy.showing("bg"):\n        show bg\n'
              '    else:\n        show bg\n        with dissolve\n'
              '    if not (a and b):\n'
              '        menu:\n'
              '            "A" if not a:\n'
              '                $ a = True\n                "Did A."\n'
              '                jump hub\n'
              '            "B" if not b:\n'
              '                $ b = True\n                "Did B."\n'
              '                jump hub\n'
              '    "Done."\n    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    at = f"game/script.rpy:{line_of(script, 'if not (a and b)')}"
    (head,) = [r for r in ledger["report"] if r["source"] == at]
    assert "the head of a loop: label hub" in head["reason"]
    (asked,) = manifest["branches"]
    assert routes_say(manifest) == ["Did A.", "Did B."]
    assert asked["continueAt"] == manifest["items"][-1]["id"]
    assert texts(manifest)[-1] == "Done."
    check_folder(tmp_path, out, manifest)


# --- item 9p3: chains held before reading on --------------------------------

def test_a_chain_held_by_a_following_linear_chain_stays_a_decision(
        tmp_path: Path) -> None:
    """A chain in a route whose join is a chain kept linear that shows
    nothing (its arms only set a value), whose choices meet where the
    enclosing decision's do: the chain's own join shows no item, but that
    linear chain holds it and it goes on where the enclosing decision
    does (item 9p3: item 9p2 read it in a row wherever it was met)."""
    script = ('default calm = False\ndefault money = 0\n'
              'default spent = 0\n' + LEAD +
              '    menu:\n'
              '        "Rest":\n            $ calm = True\n'
              '            "You rest."\n'
              '        "Run":\n            $ money = 300\n'
              '            "You run."\n'
              '    "Then."\n'
              '    menu:\n'
              '        "Walk":\n'
              '            "You walk."\n'
              '            if calm:\n                "A quiet street."\n'
              '            else:\n                "A busy street."\n'
              '            if money > 200:\n                $ spent = 1\n'
              '            else:\n                $ spent = 2\n'
              '        "Stay":\n            "You stay."\n'
              '    "After."\n    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert texts(manifest) == ["Lead.", "You rest.", "You run.", "Then.",
                               "You walk.", "A quiet street.",
                               "A busy street.", "You stay.", "After."]
    (calm,) = [decision_shape(manifest, k)
               for k, d in enumerate(manifest["branches"])
               if d["id"].startswith("if-")]
    assert [(r[1], r[3]) for r in calm["routes"]] == [
        ("A quiet street.", "continue"), ("A busy street.", "continue")]
    assert calm["continueAt"] == "After."
    at = f"game/script.rpy:{line_of(script, 'if money')}"
    (note,) = [n for n in detection(ledger) if n["source"] == at]
    assert note["result"] == "skipped"
    check_folder(tmp_path, out, manifest)


@pytest.mark.usefixtures("long_scenes")
def test_a_chain_nested_in_a_linear_menus_route_stays_a_decision(
        tmp_path: Path) -> None:
    """A chain in a route of a menu kept linear (a choice rejoins content
    read elsewhere), its join a jump back to the menu's label: its own
    join shows no item, but the linear menu's lines read on, and it goes
    on at the next of them, as a decision nested there does (item 9p3:
    item 9p2 read it in a row wherever it was met)."""
    script = ('default met = False\n'
              # Set here, or the test would read its default alone
              # (docs/plan.md Phase 69 item 5).
              'label start:\n    $ met = False\n    call tail\n'
              '    "Lead."\n'
              'label room:\n    "Room."\n'
              '    menu:\n'
              '        "Look":\n'
              '            "You look."\n'
              '            if met:\n                "Met."\n'
              '            else:\n                "Not met."\n'
              '            jump room\n'
              '        "Meet":\n            $ met = True\n'
              '            "You meet."\n            jump room\n'
              '        "Back":\n            call again\n'
              '    "After."\n    return\n'
              'label again:\n    jump tail\n'
              'label tail:\n    "Tail."\n    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert texts(manifest) == ["Tail.", "Lead.", "Room.", "You look.",
                               "Met.", "Not met.", "You meet.", "After."]
    (met,) = [decision_shape(manifest, k)
              for k in range(len(manifest["branches"]))]
    assert [(r[1], r[3]) for r in met["routes"]] == [
        ("Met.", "continue"), ("Not met.", "continue")]
    assert met["continueAt"] == "You meet."
    at = f"game/script.rpy:{line_of(script, 'if met')}"
    (note,) = [n for n in detection(ledger) if n["source"] == at]
    assert "which stays linear, so it continues at" in note["note"]
    check_folder(tmp_path, out, manifest)


def test_a_chain_in_a_decisions_route_whose_join_shows_nothing_goes_back(
        tmp_path: Path) -> None:
    """The same chain in a route of a hub menu that is a decision, its
    join the jump back to the hub: it goes on past the end of the "Look"
    route, which goes back to the hub (docs/plan.md Phase 69 item 6;
    before, read in a row)."""
    script = ('default met = False\n'
              'label start:\n    "Lead."\n'
              '    label hub:\n    "Hub."\n'
              '    menu:\n'
              '        "Meet":\n            $ met = True\n'
              '            "You meet."\n            jump hub\n'
              '        "Look":\n            "You look."\n'
              '            if met:\n                "Met."\n'
              '            else:\n                "Not met."\n'
              '            jump hub\n'
              '        "Leave":\n            jump done\n'
              'label done:\n    "Done."\n    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert [d["id"][:5] for d in manifest["branches"]] == ["if-hu", "menu-"]
    chain_d = decision_shape(manifest, 0)
    assert [(r[1], r[3]) for r in chain_d["routes"]] == [
        ("Met.", "continue"), ("Not met.", "continue")]
    assert chain_d["continueAt"] == "Done."
    at = f"game/script.rpy:{line_of(script, 'if met')}"
    (note,) = [n for n in detection(ledger) if n["source"] == at]
    assert note["result"] == "detected"
    check_folder(tmp_path, out, manifest)


def test_a_chain_held_by_a_quiet_chain_goes_back_with_its_route(
        tmp_path: Path) -> None:
    """The chain's join is a chain kept linear that shows nothing, its
    choices meeting at the jump back to the hub: the first chain goes on
    past the end of the "Walk" route, which goes back to the hub
    (docs/plan.md Phase 69 item 6; before, read in a row)."""
    script = ('default calm = False\ndefault money = 0\n'
              'default spent = 0\n'
              'label start:\n    "Lead."\n'
              '    label hub:\n    "Hub."\n'
              '    menu:\n'
              '        "Rest":\n            $ calm = True\n'
              '            "You rest."\n            jump hub\n'
              '        "Walk":\n            "You walk."\n'
              '            if calm:\n                "A quiet street."\n'
              '            else:\n                "A busy street."\n'
              '            if money > 200:\n                $ spent = 1\n'
              '            else:\n                $ spent = 2\n'
              '            jump hub\n'
              '        "Leave":\n            jump done\n'
              'label done:\n    "Done."\n    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert [d["id"][:5] for d in manifest["branches"]] == ["if-hu", "menu-"]
    chain_d = decision_shape(manifest, 0)
    assert [(r[1], r[3]) for r in chain_d["routes"]] == [
        ("A quiet street.", "continue"), ("A busy street.", "continue")]
    assert chain_d["continueAt"] == "Done."
    at = f"game/script.rpy:{line_of(script, 'if calm')}"
    (note,) = [n for n in detection(ledger) if n["source"] == at]
    assert note["result"] == "detected"
    check_folder(tmp_path, out, manifest)


@pytest.mark.usefixtures("long_scenes")
def test_a_chain_holding_a_decision_whose_join_shows_nothing_goes_on(
        tmp_path: Path) -> None:
    """The nested shape above, with a menu inside the chain's first arm
    whose join (the arm's `jump` back) shows nothing either: both go on at
    the next of the linear menu's lines read in a row (docs/plan.md Phase
    69 item 6; before, the chain was read in a row too)."""
    script = ('default met = False\n'
              # Set here, or the test would read its default alone
              # (docs/plan.md Phase 69 item 5).
              'label start:\n    $ met = False\n    call tail\n'
              '    "Lead."\n'
              'label room:\n    "Room."\n'
              '    menu:\n'
              '        "Look":\n'
              '            "You look."\n'
              '            if met:\n                "Met."\n'
              '                menu:\n'
              '                    "Wave":\n'
              '                        "You wave."\n'
              '                    "Nod":\n'
              '                        "You nod."\n'
              '                jump room\n'
              '            else:\n                "Not met."\n'
              '            jump room\n'
              '        "Meet":\n            $ met = True\n'
              '            "You meet."\n            jump room\n'
              '        "Back":\n            call again\n'
              '    "After."\n    return\n'
              'label again:\n    jump tail\n'
              'label tail:\n    "Tail."\n    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    wave, chain_d = [decision_shape(manifest, k)
                     for k in range(len(manifest["branches"]))]
    assert [(r[1], r[3]) for r in wave["routes"]] == [
        ("You wave.", "continue"), ("You nod.", "continue")]
    assert [(r[1], r[3]) for r in chain_d["routes"]] == [
        ("Met.", "continue"), ("Not met.", "continue")]
    assert wave["continueAt"] == chain_d["continueAt"] == "You meet."
    check_folder(tmp_path, out, manifest)
