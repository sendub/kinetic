"""Menus kept linear because a choice rejoins content read elsewhere
(docs/plan.md Phase 60 item 9o4).

The corpus's menus kept linear for a rejoin fall into shapes by why the
label a choice reaches is no shared span (item 9i). Three of them the
format can say:

1. The caption. A menu the walk keeps linear (a rejoin, a choice it
   does not follow, every choice empty) lost its caption (or say
   menuitem), which Ren'Py shows with the choices: it is now a line
   before the choices' lines read in a row, translated as the line
   before a decision is, its speaker a say menuitem's, with a ledger
   note.
2. A span holding a menu that stays linear. A label two routes reach
   whose run holds a menu stayed a rejoin, since a span holds no
   decision; a menu that stays linear there (every choice empty, a
   choice looping back to it) is lines, so the span takes it, and the
   enclosing menu is a decision.
3. A label read on a nested decision's join's path. A route holding a
   nested menu whose choices meet at a `jump` to the label (nothing laid
   out between) reads the label before any item of its own; another
   route reaching it rejoined that content. The nested decision now
   joins at the span's first item, as one whose join is the label
   itself does (item 9i).

Both new spans are taken only where each menu whose routes reach the
span has a join that shows an item: a menu that was linear, made a pure
choice, would end the story where its lines read in a row read on (as
item 9o2m keeps item 9o2j's).

Guards: a label whose run holds a decision, a label read in an earlier
decision's route (content read before the menu, which no span of this
menu can hold), and a nested join that passes a sound before the
`jump` stay linear, reported as before; a nested route into an
enclosing span holding a linear menu leaves nothing never shown (item
9i2).

Each case is a synthetic project extracted end to end and checked as
test_jump_menus checks its folders: `kinetic validate --strict` prints
nothing, `kinetic routes` counts what the manifest has and `kinetic
check --steps all` walks to the story's end (with the caption's German,
`kinetic check --lang de` too).
"""

from __future__ import annotations

from pathlib import Path

import pytest

import test_menu_prompts
from test_jump_menus import (LEAD, check_folder, detection, extract,
                             menu_reports, ogg, shape, texts)
from test_prompt_lines import captioned, say_menu
from test_shared_tails import spans, thens

NOTE = ("laid out as a line: the menu stays linear, so its choices' lines "
        "are read in a row")
WHO = 'define e = Character("Eve")\n'


def item_notes(ledger: dict, manifest: dict, text: str) -> list[str]:
    line = next(i for i in manifest["items"] if i.get("text") == text)
    return ledger["items"][line["id"]]["notes"]


# --- 1. a linear menu's caption -----------------------------------------------

# A refusal whose way back to the menu passes an `if` with a jump (on a
# variable nothing sets, so its block is read in line): no straight-line
# lead-in (item 4b), so the menu stays linear.
REFUSAL = (LEAD + 'label ask:\n'
           '    "Will you come with me?"\n'
           '    if tired:\n        jump rest\n'
           '    menu:\n'
           '        "Yes":\n            "Good."\n            jump go\n'
           '        "No":\n            "I can\'t."\n            jump ask\n'
           'label rest:\n    "You rest first."\n    jump go\n'
           'label go:\n    "We go."\n    return\n')


@pytest.mark.parametrize("kind", ["caption", "say"])
def test_a_linear_menu_keeps_its_caption(tmp_path: Path, kind: str) -> None:
    """The refusal menu stays linear: its caption (a say menuitem, its
    speaker's line) is a line before the choices' lines, translated,
    where it was gone."""
    if kind == "caption":
        script, own = REFUSAL.replace("    menu:\n", captioned(
            "Well?", "    menu:\n")), ""
    else:
        script = WHO + REFUSAL.replace("    menu:\n", say_menu(
            "Well?", "    menu:\n"))
        # The say menuitem's dialogue block, under its label `ask`.
        code = 'e "Well?" nointeract'
        own = (f'translate de {test_menu_prompts.ident("ask", code)}:\n'
               '    e "WELL?" nointeract\n\n')
    out, manifest, ledger = test_menu_prompts.extract(tmp_path, script,
                                                      own=own)
    assert texts(manifest) == ["Lead.", "Will you come with me?",
                               "You rest first.", "Well?", "Good.",
                               "I can't.", "We go."]
    assert manifest.get("branches", []) == []
    (reason,) = menu_reports(ledger)
    assert "choice 2 (No) rejoins content read at" in reason
    assert any(NOTE in n for n in item_notes(ledger, manifest, "Well?"))
    assert test_menu_prompts.line_text(out, manifest, "de", "Well?") \
        == "WELL?"
    if kind == "say":
        line = next(i for i in manifest["items"] if i.get("text") == "Well?")
        assert line["speaker"] == "Eve"
    test_menu_prompts.check(tmp_path, out, manifest)


def test_a_decision_s_caption_stays_its_prompt(tmp_path: Path) -> None:
    """Guard: a captioned menu that becomes a decision lays out no line
    for its caption, which is its prompt."""
    out, manifest, _ledger = extract(tmp_path, LEAD + captioned(
        "Well?", '    menu:\n'
        '        "Yes":\n            "Good."\n'
        '        "No":\n            "Bad."\n') + '    "After."\n')
    assert texts(manifest) == ["Lead.", "Good.", "Bad.", "After."]
    assert manifest["branches"][0]["prompt"] == "Well?"
    check_folder(tmp_path, out, manifest)


# --- 2. a span holding a menu that stays linear --------------------------------

def held(inner: str) -> str:
    """Fight and Run go on to `lose`, whose run holds the menu
    ``inner`` before it reaches the join, `after`."""
    return LEAD + (
        '    menu:\n'
        '        "Fight":\n            "You swing."\n            jump lose\n'
        '        "Run":\n            "You run."\n            jump lose\n'
        '        "Talk":\n            "You talk."\n            jump after\n'
        'label lose:\n'
        '    "You lose."\n'
        'label lose_menu:\n' + inner +
        'label after:\n'
        '    "After."\n'
        '    return\n')


# Every choice empty, one looping back to the menu: it stays linear.
EMPTY = ('    menu:\n'
         '        "Stay down?"\n'
         '        "Stay":\n            jump lose_menu\n'
         '        "Get up":\n            jump after\n')


def test_a_span_holds_a_menu_that_stays_linear(tmp_path: Path) -> None:
    out, manifest, ledger = extract(tmp_path, held(EMPTY))
    assert texts(manifest) == ["Lead.", "You swing.", "You run.",
                               "You talk.", "You lose.", "Stay down?",
                               "After."]
    assert shape(manifest) == [{
        "after": "Lead.",
        "routes": [("Fight", "You swing.", "You swing.", "continue"),
                   ("Run", "You run.", "You run.", "continue"),
                   ("Talk", "You talk.", "You talk.", "continue")],
        "continuing": "Talk", "continueAt": "After."}]
    assert spans(manifest) == {"Lead.": [
        ("shared-lose", "You lose.", "Stay down?", "continue")]}
    assert thens(manifest) == {"Fight": "shared-lose", "Run": "shared-lose"}
    (reason,) = menu_reports(ledger)
    assert "every choice is empty" in reason
    assert [n["result"] for n in detection(ledger)] == ["detected",
                                                        "skipped"]
    check_folder(tmp_path, out, manifest)


def test_a_new_span_where_the_join_shows_nothing_stays_linear(
        tmp_path: Path) -> None:
    """Guard: the menu holding such a span would be a pure choice (its
    join, the story's end, shows no item), ending where its lines read in
    a row read on: it stays linear, as before."""
    out, manifest, ledger = extract(tmp_path, held(EMPTY).replace(
        'label after:\n    "After."\n', 'label after:\n'))
    assert spans(manifest) == {}
    assert manifest.get("branches", []) == []
    assert any("choice 2 (Run) rejoins content read at" in r
               for r in menu_reports(ledger))
    check_folder(tmp_path, out, manifest)


def test_a_span_would_hold_a_decision_stays_linear(tmp_path: Path) -> None:
    """Guard: a menu in the run that is a decision (its choices read
    lines of their own) keeps the label a rejoin, as before."""
    out, manifest, ledger = extract(tmp_path, held(
        '    menu:\n'
        '        "Stay":\n            "You stay down."\n'
        '            jump after\n'
        '        "Get up":\n            "You get up."\n'
        '            jump after\n'))
    assert spans(manifest) == {}
    assert all(b["after"] != manifest["items"][0]["id"]
               for b in manifest.get("branches", []))
    assert any("choice 2 (Run) rejoins content read at" in r
               for r in menu_reports(ledger))
    check_folder(tmp_path, out, manifest)


def test_a_nested_route_into_a_span_holding_a_linear_menu(tmp_path: Path
                                                          ) -> None:
    """Item 9i2's shape with the span holding a linear menu: Jump, a
    route of the menu nested in Climb, and Swim go on to `fall`; Play
    all routes offers the nested menu again at the span's end, so every
    item is shown."""
    out, manifest, ledger = extract(tmp_path, LEAD + (
        '    menu:\n'
        '        "Climb":\n'
        '            "You climb."\n'
        '            menu:\n'
        '                "Jump":\n'
        '                    "You jump."\n'
        '                    jump fall\n'
        '                "Hold":\n'
        '                    "You hold on."\n'
        '                    jump home\n'
        '        "Swim":\n            "You swim."\n            jump fall\n'
        '        "Wait":\n            "You wait."\n            jump home\n'
        'label fall:\n'
        '    "You fall."\n'
        'label lose_menu:\n' + EMPTY.replace("jump after", "jump home") +
        'label home:\n    "Home."\n    return\n'))
    assert spans(manifest) == {"Lead.": [
        ("shared-fall", "You fall.", "Stay down?", "continue")]}
    assert thens(manifest) == {"Jump": "shared-fall", "Swim": "shared-fall"}
    assert len(manifest["branches"]) == 2
    check_folder(tmp_path, out, manifest)


# --- 3. a label read on a nested decision's join's path ----------------------

def join_path(between: str = "") -> str:
    """A holds a menu whose choices meet at a `jump tail` (``between``
    before it); B jumps to `tail` too; C goes on to `after`."""
    return LEAD + (
        '    menu:\n'
        '        "A":\n'
        '            "A1."\n'
        '            menu:\n'
        '                "A-x":\n                    "Ax."\n'
        '                "A-y":\n                    "Ay."\n'
        + between +
        '            jump tail\n'
        '        "B":\n            "B1."\n            jump tail\n'
        '        "C":\n            "C1."\n            jump after\n'
        'label tail:\n    "Tail."\n    jump after\n'
        'label after:\n    "After."\n    return\n')


def test_a_label_read_on_a_nested_join_s_path(tmp_path: Path) -> None:
    out, manifest, ledger = extract(tmp_path, join_path())
    assert texts(manifest) == ["Lead.", "A1.", "Ax.", "Ay.", "B1.", "C1.",
                               "Tail.", "After."]
    outer, inner = sorted(shape(manifest), key=lambda b: b["after"] != "Lead.")
    assert outer == {
        "after": "Lead.",
        "routes": [("A", "A1.", "Ay.", "continue"),
                   ("B", "B1.", "B1.", "continue"),
                   ("C", "C1.", "C1.", "continue")],
        "continuing": "C", "continueAt": "After."}
    assert inner == {
        "after": "A1.",
        "routes": [("A-x", "Ax.", "Ax.", "continue"),
                   ("A-y", "Ay.", "Ay.", "continue")],
        "continuing": "A-y", "continueAt": "Tail."}
    assert spans(manifest) == {"Lead.": [
        ("shared-tail", "Tail.", "Tail.", "continue")]}
    assert thens(manifest) == {"A": "shared-tail", "B": "shared-tail"}
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


def test_a_nested_join_passing_a_sound_stays_a_rejoin(tmp_path: Path
                                                      ) -> None:
    """Guard: a sound between the nested menu's join and the `jump` is
    laid out before the label, which the span would carry past the next
    route's start: the label stays a rejoin, the outer menu linear."""
    (tmp_path / "proj" / "game").mkdir(parents=True)
    ogg(tmp_path / "proj" / "game" / "door.ogg", 440)
    out, manifest, ledger = extract(
        tmp_path, join_path('            play sound "door.ogg"\n'))
    assert spans(manifest) == {}
    assert any("choice 2 (B) rejoins content read at" in r
               for r in menu_reports(ledger))
    check_folder(tmp_path, out, manifest)


# --- guards: content read before the menu -------------------------------------

def test_a_label_read_in_an_earlier_decision_stays_a_rejoin(tmp_path: Path
                                                           ) -> None:
    """`bad`, read by the first decision's Brave route, is content read
    before the second menu (from which a jump after a line goes back to
    the second menu: no lead-in): no span of the second menu can hold
    it, so that menu stays linear, its lines read in a row."""
    out, manifest, ledger = extract(tmp_path, LEAD + (
        '    menu:\n'
        '        "Brave":\n            "You fight."\n            jump bad\n'
        '        "Wise":\n            "You wait."\n'
        'label middle:\n'
        '    "Middle."\n'
        '    menu:\n'
        '        "Brave again":\n            "You fight again."\n'
        '            jump bad\n'
        '        "Wise again":\n            "You wait again."\n'
        '    "End."\n'
        '    return\n'
        'label bad:\n    "Bad end."\n    jump middle\n'))
    assert texts(manifest) == ["Lead.", "You fight.", "Bad end.",
                               "You wait.", "Middle.", "You fight again.",
                               "You wait again.", "End."]
    assert len(manifest["branches"]) == 1
    (reason,) = menu_reports(ledger)
    assert "choice 1 (Brave again) rejoins content read at" in reason
    check_folder(tmp_path, out, manifest)
