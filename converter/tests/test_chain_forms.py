"""More `if` chains become decisions (docs/plan.md Phase 60 item 9p;
docs/extracting.md, "Conditions").

A chain whose tests the one-variable reader refuses is named whole and
becomes a words decision the reader picks, each route labelled by its
arm's test: tests joined by `and`/`or`, values named by an attribute
(`p.love`), a pure built-in (`len(seen)`) or arithmetic (`love + trust`),
two values compared, what a value includes (`"key" in seen`), arms on
different variables, a chained comparison. A conditional menu choice
with such a test takes the same words. Run-time state (`persistent`,
`renpy`, `_in_replay`, a call of the game's own function, a subscript)
stays unconverted, and so does such a chain with an arm that jumps, or
heading a loop. A `label` inside an arm is read as Ren'Py flows through
it. A chain met straight after a decision's join is a decision of its
own, as one past a crossed `return` is, and chains back to back are each
judged alone.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_conditions import (LEAD, PROMPT, condition_reports, decision_shape,
                             extract)
from test_jump_menus import check_folder, detection, line_of, texts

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


# --- run-time state stays unconverted --------------------------------------

@pytest.mark.parametrize(("test", "why"), [
    ("met and persistent.seen", "persistent"),
    ("met or renpy.random.randint(1, 2) == 1", "calls renpy.random.randint"),
    ("love > 1 and lucky()", "calls lucky"),
    ("_in_replay or met", "run-time state"),
    ('met and flags["x"]', "subscript"),
    ("met and never_set", "never_set is not set by the script"),
    ("love > 0.5 and met", "not a whole number"),
    ("met and seen.count(1) > 0", "calls seen.count"),
    # A value set where the converter does not read it, a parameter or
    # `_return`, is the state of one call or roll, named with others.
    ("met and rolled > 1", "rolled is set from a call to renpy.random"),
    ("met or _return == 1", "_return is the value a call"),
])
def test_run_time_state_stays_unconverted(tmp_path: Path, test: str,
                                          why: str) -> None:
    script = (STATE + 'default flags = {}\n'
              'init python:\n    def lucky():\n        return True\n'
              'label roll:\n'
              '    $ rolled = renpy.random.randint(1, 3)\n    return\n'
              + LEAD + WHO + chain([(f"if {test}:", "Hidden."),
                                    ("else:", "Also hidden.")]))
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert "Hidden." not in texts(manifest)
    assert ledger.get("conditions", []) == []
    at = f"game/script.rpy:{line_of(script, f'if {test}:')}"
    (head,) = [r for r in ledger["report"] if r["source"] == at]
    assert head["reason"].startswith("if chain not converted (")
    assert why in head["reason"]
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
    assert [r["label"] for r in chain_d["routes"]] == ["love 2 or more",
                                                       "love under 2"]
    assert [r.get("result") for r in menu_d["routes"]] == ["return",
                                                           "continue"]
    assert condition_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


# --- a chain straight after a join, chains back to back ---------------------

NEXT = "Another choice follows."
FOLLOWS = "Your earlier choice decides what follows."


def test_a_chain_on_a_stat_choice_straight_after_it_follows_it(
        tmp_path: Path) -> None:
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
    assert texts(manifest) == ["Lead.", "Brave", "Shy", FOLLOWS,
                               "You step up.", "You hang back.", "The end."]
    stat, chain_d = manifest["branches"]
    text_of = {i["id"]: i.get("text") for i in manifest["items"]}
    assert text_of[stat["continueAt"]] == FOLLOWS
    assert text_of[chain_d["after"]] == FOLLOWS
    assert chain_d["follows"] == stat["id"]
    assert {r["result"] for r in stat["routes"] + chain_d["routes"]} == {
        "continue"}
    check_folder(tmp_path, out, manifest)


def test_a_chain_straight_after_a_menus_join_is_a_decision(
        tmp_path: Path) -> None:
    script = STATE + LEAD + (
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
    script = STATE + LEAD + WHO + "".join(
        f'    if {test}:\n        "{name} yes."\n'
        f'    else:\n        "{name} no."\n'
        for name, test in (("A", "met"), ("B", "love >= 2"),
                           ("C", "trust >= 3"), ("D", "love > trust"))) \
        + '    "The end."\n    return\n'
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert texts(manifest)[-12:] == [
        "A yes.", "A no.", NEXT, "B yes.", "B no.", NEXT, "C yes.", "C no.",
        NEXT, "D yes.", "D no.", "The end."]
    chains = manifest["branches"][1:]
    assert len(chains) == 4
    text_of = {i["id"]: i.get("text") for i in manifest["items"]}
    assert [text_of[d["continueAt"]] for d in chains] == [NEXT] * 3 + [
        "The end."]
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


def test_a_named_chain_whose_arm_jumps_stays_unconverted(
        tmp_path: Path) -> None:
    """An arm that leaves the chain (a jump, call or return) would read,
    inside a route, a scene other menus' routes reach later: those
    routes would then end where Ren'Py goes on. Such a chain stays as
    before, its jump followed."""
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
    assert "Warm." not in texts(manifest)
    assert texts(manifest)[-2:] == ["Mid.", "Scene B."]
    at = f"game/script.rpy:{line_of(script, 'if met and')}"
    (head,) = [r for r in ledger["report"] if r["source"] == at]
    assert "an arm that jumps, calls or returns" in head["reason"]
    check_folder(tmp_path, out, manifest)


def test_a_chain_after_a_join_whose_own_join_shows_nothing_holds_it(
        tmp_path: Path) -> None:
    """Guard: a chain straight after a stat choice's join, both in a
    route that loops back to the menu: the chain's own join (the `jump`
    back) shows no item while the story goes on, so as a decision it
    would be a pure choice ending the story where Ren'Py goes on. It
    stays linear, as before item 9p, and the stat choice goes on into
    its lines."""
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
    assert text_of[stat["continueAt"]] == "Smile."
    assert ledger.get("conditions", []) == []
    check_folder(tmp_path, out, manifest)


# --- gates from the hub-game recount ----------------------------------------

def test_a_collection_set_from_a_roll_is_run_time_state(
        tmp_path: Path) -> None:
    """A collection a test looks in may be built any way only by the
    script's own `default`, `define` or a list written out: one set from
    a call (a random sample) holds what one run rolled, so a chain on it
    stays unconverted."""
    script = STATE + LEAD + WHO + (
        '    $ picks = renpy.random.sample([1, 2, 3], 2)\n'
        + chain([("if 1 in picks:", "Rolled one."),
                 ("else:", "Rolled other.")]))
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert "Rolled one." not in texts(manifest)
    at = f"game/script.rpy:{line_of(script, 'if 1 in picks')}"
    (head,) = [r for r in ledger["report"] if r["source"] == at]
    assert "picks is set from a call to renpy.random.sample" \
        in head["reason"]
    check_folder(tmp_path, out, manifest)


def test_a_named_chain_whose_arms_show_no_line_stays_unconverted(
        tmp_path: Path) -> None:
    """Arms that only set variables or show pictures offer the reader no
    choice to see: a chain named whole with no line in its arms stays as
    before."""
    script = STATE + LEAD + WHO + (
        '    if met and love >= 2:\n'
        '        $ trust += 1\n'
        '    else:\n'
        '        scene bg\n'
        '    "The end."\n    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert ledger.get("conditions", []) == []
    at = f"game/script.rpy:{line_of(script, 'if met and')}"
    (head,) = [r for r in ledger["report"] if r["source"] == at]
    assert "whose arms show no line" in head["reason"]
    check_folder(tmp_path, out, manifest)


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
