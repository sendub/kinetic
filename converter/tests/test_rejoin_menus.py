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

Guards: a label read in an earlier decision's route (content read
before the menu, which no span of this menu can hold) and a nested join
that passes a sound before the `jump` stay linear, reported as before;
a nested route into an enclosing span holding a linear menu leaves
nothing never shown (item 9i2). A label whose run holds a decision, a
guard here too, is a span holding that decision since Phase 61 item 13
(test_cross_linked_menus.py).

Item 9o4b adds: a label reached from menus in labels two routes call,
whose `return` goes back into each route with nothing more before the
join (guard: a route reading on after its call stays a rejoin); a menu
the parser keeps linear keeps its caption, and `"Name" "text"` is a
say menuitem; a route looping back into content it read is a loop
inside it, not a rejoin (guards: a route that only loops, a join that
shows nothing, a nested decision linked past more of the route); a
span holding a decision with its own span, refused here as one that
would swallow that decision, is a `sharedHolding` span since Phase 61
item 13.

Item 9o4c adds: a path in a label a route calls that jumps to content
read before the menu or in another route rejoins it for that route
(guards: a jump back into what the route read is a loop inside it, a
menu a nested decision goes on where it does stays a decision, and so
does one straight after a join whose own join shows nothing); a
say menuitem after or between the choices is the prompt, or the
caption line of a linear menu; and a linear menu's caption straight
after a decision's join is a line over the visual waiting there (guard:
a decision there keeps the visual as its item).

Item 9o4d adds: a decision nested in a menu such a jump keeps linear, or
waiting on it, goes on at the menu's lines read in a row (or what
follows them), so the rejoin is taken for that menu too (guard: a menu
straight after a join that says no line of its own and whose join
shows nothing still keeps the jump from saying anything of its route);
a callee whose every path goes back to the menu makes its route a
`"return"` (guard: one path returning goes on); and a label read in a
callee whose `return` the walk takes up as the caller's next task is a
span of the routes whose callees reach it (guards: a route reading on
after its call, one jumping to the label outside any call).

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

pytestmark = pytest.mark.browser

NOTE = ("laid out as a line: the menu stays linear, so its choices' lines "
        "are read in a row")
WHO = 'define e = Character("Eve")\n'


def item_notes(ledger: dict, manifest: dict, text: str) -> list[str]:
    line = next(i for i in manifest["items"] if i.get("text") == text)
    return ledger["items"][line["id"]]["notes"]


# --- 1. a linear menu's caption -----------------------------------------------

# A refusal calling a scene that jumps into one read before the menu: no
# route can hold that one (item 9o4d), so the menu stays linear.
REFUSAL = (LEAD + '    call rest\nlabel ask:\n'
           '    "Will you come with me?"\n'
           '    menu:\n'
           '        "Yes":\n            "Good."\n            jump go\n'
           '        "No":\n            "I can\'t."\n            call lie\n'
           '            jump go\n'
           'label lie:\n    jump rest\n'
           'label rest:\n    "You rest first."\n    return\n'
           'label go:\n    "We go."\n    return\n')


@pytest.mark.usefixtures("long_scenes")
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
    assert texts(manifest) == ["Lead.", "You rest first.",
                               "Will you come with me?", "Well?", "Good.",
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


def test_a_new_span_where_the_join_shows_nothing_is_an_ending(
        tmp_path: Path) -> None:
    """The menu holding such a span is a pure choice, its join the
    story's end (docs/plan.md Phase 69 item 8; before, linear). So is
    that menu's choice to get up, the other asking again (item 8c)."""
    out, manifest, ledger = extract(tmp_path, held(EMPTY).replace(
        'label after:\n    "After."\n', 'label after:\n'))
    assert thens(manifest) == {"Fight": "shared-lose", "Run": "shared-lose"}
    menu, inner = sorted(manifest["branches"],
                         key=lambda b: b["id"] != "menu-start-4")
    assert {r["result"] for r in menu["routes"]} == {"ending"}
    assert [(r["label"], r["result"]) for r in inner["routes"]] == [
        ("Stay", "return"), ("Get up", "ending")]
    assert not any("rejoins content read at" in r
                   for r in menu_reports(ledger))
    check_folder(tmp_path, out, manifest)


def test_a_span_holding_a_decision_of_its_own(tmp_path: Path) -> None:
    """A menu in the run that is a decision (its choices read lines of
    their own) kept the label a rejoin; since Phase 61 item 13 the label
    is a `sharedHolding` span holding that decision, which goes on where
    the outer decision does."""
    out, manifest, ledger = extract(tmp_path, held(
        '    menu:\n'
        '        "Stay":\n            "You stay down."\n'
        '            jump after\n'
        '        "Get up":\n            "You get up."\n'
        '            jump after\n'))
    assert texts(manifest) == ["Lead.", "You swing.", "You run.",
                               "You talk.", "You lose.", "You stay down.",
                               "You get up.", "After."]
    assert shape(manifest) == [
        {"after": "You lose.",
         "routes": [("Stay", "You stay down.", "You stay down.",
                     "continue"),
                    ("Get up", "You get up.", "You get up.", "continue")],
         "continuing": "Get up", "continueAt": "After."},
        {"after": "Lead.",
         "routes": [("Fight", "You swing.", "You swing.", "continue"),
                    ("Run", "You run.", "You run.", "continue"),
                    ("Talk", "You talk.", "You talk.", "continue")],
         "continuing": "Talk", "continueAt": "After."}]
    assert spans(manifest) == {}
    outer = manifest["branches"][1]
    text_of = {i["id"]: i.get("text") for i in manifest["items"]}
    assert [(s["id"], text_of[s["start"]], text_of[s["end"]], s["result"])
            for s in outer["sharedHolding"]] == [
        ("shared-lose", "You lose.", "You get up.", "continue")]
    assert thens(manifest) == {"Fight": "shared-lose", "Run": "shared-lose"}
    assert menu_reports(ledger) == []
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


def test_a_nested_join_passing_a_sound_goes_into_the_scene(tmp_path: Path
                                                           ) -> None:
    """A sound between the nested menu's join and the `jump`: both of its
    choices go on into the label's scene (docs/plan.md Phase 69 item 8;
    before, the outer menu stayed linear)."""
    (tmp_path / "proj" / "game").mkdir(parents=True)
    ogg(tmp_path / "proj" / "game" / "door.ogg", 440)
    out, manifest, ledger = extract(
        tmp_path, join_path('            play sound "door.ogg"\n'))
    assert thens(manifest) == {"A": "shared-tail", "B": "shared-tail"}
    assert len(manifest["branches"]) == 2
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


# --- guards: content read before the menu -------------------------------------

def test_a_label_read_in_an_earlier_decision_asks_again(tmp_path: Path
                                                       ) -> None:
    """`bad`, read by the first decision's Brave route, is content read
    before the second menu, and leads straight to it: the way back asks
    the second menu again (docs/plan.md Phase 69 item 8; before, linear).
    """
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
    again = {r["label"]: r["result"] for r in manifest["branches"][1][
        "routes"]}
    assert again == {"Brave again": "return", "Wise again": "continue"}
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


# --- 4. a call inside a route (item 9o4b) -------------------------------------

def called(after: str = "") -> str:
    """A and B each call a label whose menu's first choice jumps to
    `common`, which returns; ``after`` is each route's line after its
    call."""
    return LEAD + (
        '    menu:\n'
        '        "A":\n            "A1."\n            call date_a\n'
        + after.replace("X", "A") +
        '        "B":\n            "B1."\n            call date_b\n'
        + after.replace("X", "B") +
        '    "Join."\n'
        '    return\n'
        'label date_a:\n'
        '    "Date A."\n'
        '    menu:\n'
        '        "Kiss":\n            "You kiss."\n            jump common\n'
        '        "Leave":\n            "You leave."\n'
        '    return\n'
        'label date_b:\n'
        '    "Date B."\n'
        '    menu:\n'
        '        "Hug":\n            "You hug."\n            jump common\n'
        '        "Go":\n            "You go."\n'
        '    return\n'
        'label common:\n    "Common."\n    return\n')


@pytest.mark.usefixtures("long_scenes")
def test_a_label_reached_inside_calls_from_two_routes(tmp_path: Path
                                                      ) -> None:
    """Kiss and Hug, each in a menu of a label a route of the outer menu
    calls, go on to `common`, whose `return` goes back into that route,
    which goes on to the join: a span of the outer decision, Kiss and Hug
    leaving their decisions at it (item 9i2), where before the call cut
    the outer decision off Hug's rejoin and the menu holding Hug stayed
    linear."""
    out, manifest, ledger = extract(tmp_path, called())
    assert texts(manifest) == ["Lead.", "A1.", "Date A.", "You kiss.",
                               "You leave.", "B1.", "Date B.", "You hug.",
                               "You go.", "Common.", "Join."]
    assert spans(manifest) == {"Lead.": [
        ("shared-common", "Common.", "Common.", "continue")]}
    assert thens(manifest) == {"Kiss": "shared-common",
                               "Hug": "shared-common"}
    assert len(manifest["branches"]) == 3
    assert all(r.get("result") == "continue"
               for b in manifest["branches"] for r in b["routes"])
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


@pytest.mark.usefixtures("long_scenes")
def test_a_route_reading_on_after_its_call_stays_a_rejoin(tmp_path: Path
                                                         ) -> None:
    """Guard: each route reads a line of its own after its call, which
    `common`'s `return` comes back to: no span can say that (its end
    would go on in each route), so the menu holding Hug stays linear, as
    before."""
    out, manifest, ledger = extract(tmp_path, called(
        '            "After X."\n'))
    assert spans(manifest) == {}
    assert any("choice 1 (Hug) rejoins content read at" in r
               for r in menu_reports(ledger))
    check_folder(tmp_path, out, manifest)


# --- 5. the caption of a menu the parser keeps linear (item 9o4b) -------------

def test_a_one_choice_menu_keeps_its_say_menuitem(tmp_path: Path) -> None:
    """A one-choice menu with a say menuitem stays linear for its shape
    (fewer than two choices): the say menuitem, which Ren'Py shows with
    the choice, is its speaker's line before the choice's lines,
    translated, where it was gone."""
    code = 'e "Ready?" nointeract'
    own = (f'translate de {test_menu_prompts.ident("start", code)}:\n'
           '    e "BEREIT?" nointeract\n\n')
    out, manifest, ledger = test_menu_prompts.extract(tmp_path, WHO + LEAD + (
        '    menu:\n'
        '        e "Ready?"\n'
        '        "Go":\n            "You go."\n'
        '    "After."\n'), own=own)
    assert texts(manifest) == ["Lead.", "Ready?", "You go.", "After."]
    assert manifest.get("branches", []) == []
    (reason,) = menu_reports(ledger)
    assert "fewer than two choices" in reason
    line = next(i for i in manifest["items"] if i.get("text") == "Ready?")
    assert line["speaker"] == "Eve"
    assert any(NOTE in n for n in item_notes(ledger, manifest, "Ready?"))
    assert test_menu_prompts.line_text(out, manifest, "de", "Ready?") \
        == "BEREIT?"
    test_menu_prompts.check(tmp_path, out, manifest)


def test_a_named_say_menuitem_is_the_menu_s_prompt(tmp_path: Path) -> None:
    """`"Name" "text"` in a menu is a say menuitem said by Name, as the
    say statement outside a menu is (item 9m), not a line the parser
    refuses: the menu is a decision with it as its prompt."""
    out, manifest, ledger = extract(tmp_path, LEAD + (
        '    menu:\n'
        '        "System" "Again?"\n'
        '        "Yes":\n            "Once more."\n'
        '        "No":\n            "Done."\n'
        '    "After."\n'
        '    return\n'))
    assert menu_reports(ledger) == []
    (decision,) = manifest["branches"]
    assert decision["prompt"] == "Again?"
    check_folder(tmp_path, out, manifest)


# --- 6. a route looping back into what it read (item 9o4b) --------------------

LOOP = LEAD + (
    '    menu:\n'
    '        "A":\n'
    '            "A1."\n'
    '            label loop:\n'
    '                if tired:\n                    jump after\n'
    '                menu:\n'
    '                    "x":\n                        "X."\n'
    '                        jump loop\n'
    '                    "y":\n                        "Y."\n'
    '                        jump after\n'
    '        "B":\n            "B1."\n'
    'label after:\n    "After."\n    return\n')


def test_a_route_looping_back_into_what_it_read(tmp_path: Path) -> None:
    """x jumps back to `loop`, read in route A before the nested menu,
    past an `if` (no straight-line lead-in, item 4b): the nested menu is
    asked again (docs/plan.md Phase 69 item 8; before, linear), and for
    the outer menu it is a loop inside route A."""
    out, manifest, ledger = extract(tmp_path, LOOP)
    assert texts(manifest) == ["Lead.", "A1.", "X.", "Y.", "B1.", "After."]
    inner, outer = shape(manifest)
    assert [(r[0], r[1], r[3]) for r in inner["routes"]] == [
        ("x", "X.", "return"), ("y", "Y.", "continue")]
    assert outer == {
        "after": "Lead.",
        "routes": [("A", "A1.", "Y.", "continue"),
                   ("B", "B1.", "B1.", "continue")],
        "continuing": "B", "continueAt": "After."}
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


def test_a_route_that_only_loops_reads_once(tmp_path: Path) -> None:
    """Route A's every path loops back to `loop` (Ren'Py reads it again and
    again): the route reads it once and ends, whatever the chain on the way
    round tests (docs/plan.md Phase 69 item 7; before, a chain the
    converter could not read kept the menu linear)."""
    out, manifest, ledger = extract(tmp_path, LEAD + (
        '    menu:\n'
        '        "A":\n'
        '            label loop:\n'
        '                "A1."\n'
        '                if tired:\n                    "Tired."\n'
        '                jump loop\n'
        '        "B":\n            "B1."\n'
        '    "After."\n    return\n'))
    assert shape(manifest) == [{
        "after": "Lead.",
        "routes": [("A", "A1.", "Tired.", "ending"),
                   ("B", "B1.", "B1.", "continue")],
        "continuing": "B", "continueAt": "After."}]
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


def test_a_looping_route_where_the_join_shows_nothing_ends(
        tmp_path: Path) -> None:
    """With the story's end as the join, no item of its own, the outer
    menu is a pure choice and the nested one ends the story or asks again
    (docs/plan.md Phase 69 item 8; before, both linear)."""
    out, manifest, ledger = extract(tmp_path, LOOP.replace(
        'label after:\n    "After."\n', 'label after:\n'))
    got = {r["label"]: r["result"] for b in manifest["branches"]
           for r in b["routes"]}
    assert (got["x"], got["y"], got["B"]) == ("return", "ending", "ending")
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


def test_a_span_holding_a_decision_with_a_span_of_its_own(
        tmp_path: Path) -> None:
    """A jumps to `spank`, in B's block, whose nested menu's x and y go
    on to `hard` inside it. A span of the outer decision holding the
    nested menu as lines was refused (`spank` stayed a rejoin, the outer
    menu linear); since Phase 61 item 13 `spank` is a `sharedHolding`
    span of the outer decision holding the nested decision, whose x and
    y go on to `hard`, its own span."""
    out, manifest, ledger = extract(tmp_path, LEAD + (
        '    menu:\n'
        '        "A":\n            "A1."\n            jump spank\n'
        '        "B":\n'
        '            "B1."\n'
        '            label spank:\n'
        '            "S."\n'
        '            menu:\n'
        '                "x":\n                    jump hard\n'
        '                "y":\n'
        '                    "Y."\n'
        '                    label hard:\n'
        '                    "Hard."\n'
        '                "z":\n                    "Z."\n'
        '    "After."\n    return\n'))
    assert texts(manifest) == ["Lead.", "A1.", "B1.", "S.", "x", "Y.",
                               "Z.", "Hard.", "After."]
    inner, outer = manifest["branches"]
    assert [r["label"] for r in inner["routes"]] == ["x", "y", "z"]
    assert thens(manifest) == {"x": "shared-hard", "y": "shared-hard",
                               "A": "shared-spank", "B": "shared-spank"}
    assert spans(manifest) == {"S.": [
        ("shared-hard", "Hard.", "Hard.", "continue")]}
    text_of = {i["id"]: i.get("text") for i in manifest["items"]}
    assert [(s["id"], text_of[s["start"]], text_of[s["end"]], s["result"])
            for s in outer["sharedHolding"]] == [
        ("shared-spank", "S.", "Hard.", "continue")]
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


def test_a_looping_route_holding_a_linked_decision_reads_on(
        tmp_path: Path) -> None:
    """Route A shows a screen whose button jumps to a menu whose choices
    go on to the join, then reads on (`Rest.`) and loops back. The nested
    decision goes on at `Rest.`, so every item is shown (docs/plan.md
    Phase 69 item 8; before, the outer menu stayed linear)."""
    out, manifest, ledger = extract(tmp_path, (
        'screen pick():\n'
        '    textbutton "Go" action Jump("inner")\n\n') + LEAD + (
        '    menu:\n'
        '        "A":\n'
        '            label again:\n'
        '            "A1."\n'
        '            show screen pick\n'
        '            "Rest."\n'
        '            if hungry:\n                jump again\n'
        '            jump after\n'
        '        "B":\n            "B1."\n'
        'label after:\n    "After."\n    return\n'
        'label inner:\n'
        '    menu:\n'
        '        "n1":\n            "N1."\n            jump after\n'
        '        "n2":\n            "N2."\n            jump after\n'))
    assert texts(manifest) == ["Lead.", "A1.", "N1.", "N2.", "Rest.",
                               "B1.", "After."]
    inner, outer = shape(manifest)
    assert [r[0] for r in inner["routes"]] == ["n1", "n2"]
    assert inner["continueAt"] == "Rest."
    assert [r[0] for r in outer["routes"]] == ["A", "B"]
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


# --- 7. a called label's jump to content read already (item 9o4c) ------------

def jumping(read: str) -> str:
    """Route B calls `sub`, which jumps to `chat` and never returns
    itself: `chat`'s `return` comes back after the call. ``read`` says
    where `chat` is read first: ``before`` the menu (called from the
    lead-in), in route ``A`` (called there) or ``again`` in route B
    itself (a label in B's block, before the call, past an `if`)."""
    first = {"before": '    call chat\n', "A": "", "again": ""}[read]
    in_a = '            call chat\n' if read == "A" else ""
    in_b = ('            label again:\n            "Again."\n'
            if read == "again" else "")
    target = "again" if read == "again" else "chat"
    loop = ('    if tired:\n        jump again\n    return\n'
            if read == "again" else f'    jump {target}\n')
    return LEAD + first + (
        '    menu:\n'
        '        "A":\n            "A1."\n' + in_a +
        '        "B":\n            "B1."\n' + in_b +
        '            call sub\n'
        '    "Join."\n'
        '    return\n'
        'label chat:\n    "Chat."\n    return\n'
        'label sub:\n    "Sub."\n' + loop)


@pytest.mark.usefixtures("long_scenes")
def test_a_called_label_s_jump_to_content_read_elsewhere(tmp_path: Path
                                                         ) -> None:
    """`sub`, called in route B, jumps to `chat`, read before the menu:
    Ren'Py reads `chat` there, its `return` coming back into route B. The
    route rejoins content read elsewhere, which no shared span of the
    menu holds, so the menu stays linear, its lines read in a row, where
    before it was a decision whose route B silently skipped `chat`. (With
    `chat` called in route A instead it is a span: item 9o4d, below.)"""
    out, manifest, ledger = extract(tmp_path, jumping("before"))
    assert texts(manifest) == ["Lead.", "Chat.", "A1.", "B1.", "Sub.",
                               "Join."]
    assert manifest.get("branches", []) == []
    (reason,) = menu_reports(ledger)
    assert "choice 2 (B) rejoins content read at game/script.rpy:" in reason
    check_folder(tmp_path, out, manifest)


@pytest.mark.usefixtures("long_scenes")
def test_a_called_label_s_jump_back_into_its_route_goes_on(tmp_path: Path
                                                           ) -> None:
    """Guard: `sub` jumps back to `again`, read in route B before the
    call: a loop inside that route, which Ren'Py reads again, so the
    route goes on after the call as before, and the menu is a
    decision."""
    out, manifest, ledger = extract(tmp_path, jumping("again"))
    assert texts(manifest) == ["Lead.", "A1.", "B1.", "Again.", "Sub.",
                               "Join."]
    assert shape(manifest) == [{
        "after": "Lead.",
        "routes": [("A", "A1.", "A1.", "continue"),
                   ("B", "B1.", "Sub.", "continue")],
        "continuing": "B", "continueAt": "Join."}]
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)



@pytest.mark.usefixtures("long_scenes")
def test_a_called_label_s_jump_beside_a_linked_decision(tmp_path: Path
                                                        ) -> None:
    """Route A ends in a nested menu whose choices go on where the outer
    menu's do (its link). Route B's jump to `chat` keeps the outer menu
    linear, its lines read in a row, and the nested decision goes on at
    the next of them, route B's first line, where before item 9o4d the
    jump said nothing of route B, which skipped `chat`."""
    out, manifest, ledger = extract(tmp_path, jumping("before").replace(
        '        "A":\n            "A1."\n',
        '        "A":\n            "A1."\n'
        '            menu:\n'
        '                "x":\n                    "X."\n'
        '                "y":\n                    "Y."\n', 1))
    assert texts(manifest) == ["Lead.", "Chat.", "A1.", "X.", "Y.", "B1.",
                               "Sub.", "Join."]
    assert shape(manifest) == [{
        "after": "A1.",
        "routes": [("x", "X.", "X.", "continue"),
                   ("y", "Y.", "Y.", "continue")],
        "continuing": "y", "continueAt": "B1."}]
    (reason,) = menu_reports(ledger)
    assert "choice 2 (B) rejoins content read at" in reason
    check_folder(tmp_path, out, manifest)


@pytest.mark.usefixtures("long_scenes")
def test_a_called_label_s_jump_after_a_join_with_nothing_after_stays_off(
        tmp_path: Path) -> None:
    """Guard: a menu met straight after the first decision's join, whose
    own join shows nothing (a `return`), with Go calling `sub`, which
    jumps to `chat`: made linear, it would lay out no line where the
    first decision goes on (a menu with no caption that stays linear
    offers no choice), so the jump says nothing of Go, as before, and
    the menu stays a pure choice."""
    out, manifest, ledger = extract(tmp_path, LEAD + (
        '    call chat\n'
        '    menu:\n'
        '        "Rest":\n            "You rest."\n'
        '        "Wait":\n            "You wait."\n'
        '    menu:\n'
        '        "Go":\n            call sub\n'
        '        "Stay":\n            pass\n'
        '    return\n'
        'label chat:\n    "Chat."\n    return\n'
        'label sub:\n    jump chat\n'))
    assert texts(manifest) == ["Lead.", "Chat.", "You rest.", "You wait.",
                               "Another choice follows.", "Go", "Stay"]
    first, second = shape(manifest)
    assert first["continueAt"] == "Another choice follows."
    assert [r[0] for r in second["routes"]] == ["Go", "Stay"]
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


def read_before(meet: str) -> str:
    """`town`, called after `done` was read, holds a menu whose route A
    calls `sub`, which jumps to `chat` (read before the menu), and whose
    route B ends in a nested menu. ``meet``: the routes `jump done`
    (``jump``) or fall through into it (``fall``), so the nested menu's
    choices meet where the outer menu's do, a label read already, and
    the story goes on after `call town`."""
    tail = '            jump done\n' if meet == "jump" else ''
    return LEAD + (
        '    call chat\n    call done\n    call town\n'
        '    "Epilogue."\n    return\n'
        'label town:\n    "Town."\n'
        '    menu:\n'
        '        "A":\n            "A1."\n            call sub\n' + tail +
        '        "B":\n            "B1."\n'
        '            menu:\n'
        '                "x":\n                    "X."\n'
        '                "y":\n                    "Y."\n' + tail +
        'label done:\n    "Done."\n    return\n'
        'label chat:\n    "Chat."\n    return\n'
        'label sub:\n    "Sub."\n    jump chat\n')


@pytest.mark.usefixtures("long_scenes")
@pytest.mark.parametrize("meet", ["jump", "fall"])
def test_a_decision_linked_to_a_linear_menu_goes_on(tmp_path: Path,
                                                    meet: str) -> None:
    """Route A's jump to `chat` keeps the outer menu linear; the nested
    decision, which goes on where it does, has no line of it after it,
    and the walk does not lay out its join (read already) next: it goes
    on at the item that follows the menu's lines read in a row, as the
    outer menu would as a decision (docs/plan.md Phase 60 item 9o4d).
    Before, a pure choice ending the story where Ren'Py goes on (with
    ``fall``, item 9o4c kept the outer menu a decision instead, whose
    route A skipped `chat`)."""
    out, manifest, ledger = extract(tmp_path, read_before(meet))
    assert texts(manifest) == ["Lead.", "Chat.", "Done.", "Town.", "A1.",
                               "Sub.", "B1.", "X.", "Y.", "Epilogue."]
    assert shape(manifest) == [{
        "after": "B1.",
        "routes": [("x", "X.", "X.", "continue"),
                   ("y", "Y.", "Y.", "continue")],
        "continuing": "y", "continueAt": "Epilogue."}]
    (reason,) = menu_reports(ledger)
    assert "choice 1 (A) rejoins content read at" in reason
    check_folder(tmp_path, out, manifest)


@pytest.mark.usefixtures("long_scenes")
def test_a_called_label_s_jump_after_a_join_with_a_line_of_its_own(
        tmp_path: Path) -> None:
    """A menu met straight after the first decision's join, whose own
    join shows nothing, with Go saying a line before calling `sub`,
    which jumps to `chat`: the menu stays linear, and the first decision
    goes on at Go's line, read in a row, where before item 9o4d Go
    skipped `chat` and the menu was a pure choice."""
    out, manifest, ledger = extract(tmp_path, LEAD + (
        '    call chat\n'
        '    menu:\n'
        '        "Rest":\n            "You rest."\n'
        '        "Wait":\n            "You wait."\n'
        '    menu:\n'
        '        "Go":\n            "Going."\n            call sub\n'
        '        "Stay":\n            pass\n'
        '    return\n'
        'label chat:\n    "Chat."\n    return\n'
        'label sub:\n    jump chat\n'))
    assert texts(manifest) == ["Lead.", "Chat.", "You rest.", "You wait.",
                               "Going."]
    (first,) = shape(manifest)
    assert first["continueAt"] == "Going."
    (reason,) = menu_reports(ledger)
    assert "choice 1 (Go) rejoins content read at" in reason
    check_folder(tmp_path, out, manifest)


# --- 8. a say menuitem after the choices (item 9o4c) --------------------------

def test_a_say_menuitem_after_the_choices_is_the_prompt(tmp_path: Path
                                                        ) -> None:
    """Ren'Py's parse_menu takes a say menuitem anywhere in the menu: one
    after the choices is the decision's prompt, translated from its
    dialogue block, as one placed first is, where before it was passed
    over and the prompt was the converter's words."""
    out, manifest, ledger = test_menu_prompts.extract(tmp_path, WHO + LEAD + (
        '    menu:\n'
        '        "Tea":\n            "You drink tea."\n'
        '        "Coffee":\n            "You drink coffee."\n'
        '        e "Which one?"\n'
        '    "After."\n    return\n'), own=test_menu_prompts.SAY_OWN)
    assert menu_reports(ledger) == []
    (decision,) = manifest["branches"]
    assert decision["prompt"] == "Which one?"
    assert test_menu_prompts.prompts(out, manifest, "de") == ["Welches?"]
    test_menu_prompts.check(tmp_path, out, manifest)


@pytest.mark.usefixtures("long_scenes")
def test_a_linear_menu_keeps_a_say_menuitem_between_its_choices(
        tmp_path: Path) -> None:
    """The refusal menu, its say menuitem after its first choice, stays
    linear: the say menuitem is its speaker's line before the choices'
    lines, translated, as one placed first is (part 1)."""
    script = WHO + REFUSAL.replace(
        '            jump go\n        "No":',
        '            jump go\n        e "Well?"\n        "No":', 1)
    code = 'e "Well?" nointeract'
    own = (f'translate de {test_menu_prompts.ident("ask", code)}:\n'
           '    e "WELL?" nointeract\n\n')
    out, manifest, ledger = test_menu_prompts.extract(tmp_path, script,
                                                      own=own)
    assert texts(manifest) == ["Lead.", "You rest first.",
                               "Will you come with me?", "Well?", "Good.",
                               "I can't.", "We go."]
    line = next(i for i in manifest["items"] if i.get("text") == "Well?")
    assert line["speaker"] == "Eve"
    assert any(NOTE in n for n in item_notes(ledger, manifest, "Well?"))
    assert test_menu_prompts.line_text(out, manifest, "de", "Well?") \
        == "WELL?"
    test_menu_prompts.check(tmp_path, out, manifest)


# --- 9. a linear menu's caption over a waiting visual (item 9o4c) -------------

def waiting(no: str) -> str:
    """A decision whose join reaches a `scene` and then a captioned menu,
    no line between; ``no`` is the menu's second choice's way on."""
    return ('label start:\n    scene bg\n    "Lead."\n    call top\n'
            '    menu:\n'
            '        "Rest":\n            "You rest."\n'
            '        "Wait":\n            "You wait."\n'
            '    scene black\n'
            '    menu "Well?":\n'
            '        "Yes":\n            "Good."\n            jump go\n'
            f'        "No":\n            "I can\'t."\n            {no}\n'
            'label go:\n    "We go."\n    return\n'
            'label lie:\n    jump top\n'
            'label top:\n    "The top."\n    return\n')


@pytest.mark.usefixtures("long_scenes")
def test_a_linear_menu_s_caption_over_a_waiting_visual(tmp_path: Path
                                                        ) -> None:
    """No calls a scene that jumps to `top`, read before the first
    decision: the captioned menu stays linear. The first decision waits on its join's
    path and the `scene` waits too: the caption is a line said over it,
    where the first decision goes on, before the choices' lines, where
    before it was gone."""
    out, manifest, ledger = extract(tmp_path, waiting("call lie"))
    assert texts(manifest) == ["Lead.", "The top.", "You rest.",
                               "You wait.", "Well?",
                               "Good.", "I can't.", "We go."]
    (decision,) = shape(manifest)
    assert decision["continueAt"] == "Well?"
    (reason,) = menu_reports(ledger)
    assert "choice 2 (No) rejoins content read at" in reason
    assert any(NOTE in n for n in item_notes(ledger, manifest, "Well?"))
    check_folder(tmp_path, out, manifest)


def test_a_decision_s_caption_over_a_waiting_visual_stays_its_prompt(
        tmp_path: Path) -> None:
    """Guard: with No going on to `go` the captioned menu is a decision:
    the `scene` is its item, where the first decision goes on, and the
    caption is its prompt, no line."""
    out, manifest, ledger = extract(tmp_path, waiting("jump go"))
    assert texts(manifest) == ["Lead.", "The top.", "You rest.",
                               "You wait.", None,
                               "Good.", "I can't.", "We go."]
    first, second = manifest["branches"]
    assert second["prompt"] == "Well?"
    assert first["continueAt"] == second["after"]
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


# --- 10. a callee that always goes back to the menu (item 9o4d) ---------------

def back_to_menu(sub: str) -> str:
    """Route A calls `sub` (``sub`` its block), a line of its own after
    the call; `ask` is the menu's label."""
    return LEAD + (
        '    label ask:\n'
        '    menu:\n'
        '        "A":\n            "A1."\n            call sub\n'
        '            "A2."\n'
        '        "B":\n            "B1."\n'
        '    "Join."\n'
        '    return\n'
        'label sub:\n    "Sub."\n' + sub)


@pytest.mark.usefixtures("long_scenes")
def test_a_callee_that_always_jumps_back_to_the_menu(tmp_path: Path
                                                     ) -> None:
    """`sub` jumps back to `ask` and never returns: Ren'Py never reads on
    after the call, so route A goes back to the menu. Its line after the
    call is still laid out in the route, where before the walk of it
    reached the join and route A read `continue`."""
    out, manifest, ledger = extract(tmp_path,
                                    back_to_menu('    jump ask\n'))
    assert texts(manifest) == ["Lead.", "A1.", "Sub.", "A2.", "B1.",
                               "Join."]
    assert shape(manifest) == [{
        "after": "Lead.",
        "routes": [("A", "A1.", "A2.", "return"),
                   ("B", "B1.", "B1.", "continue")],
        "continuing": "B", "continueAt": "Join."}]
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


def test_a_callee_that_returns_on_one_path_goes_on(tmp_path: Path) -> None:
    """Guard: `sub` goes back to `ask` only when `tired`, else returns:
    Ren'Py reads on after the call on that path, so route A goes on to
    the join, as before."""
    out, manifest, ledger = extract(tmp_path, back_to_menu(
        '    if tired:\n        jump ask\n    return\n'))
    assert shape(manifest)[0]["routes"] == [
        ("A", "A1.", "A2.", "continue"), ("B", "B1.", "B1.", "continue")]
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


# --- 11. a span past a callee's `return` (item 9o4d) --------------------------

def through_return(a: str = "            call sub\n",
                   b: str = "            call sub2\n") -> str:
    """Route A calls `sub`, which reads on into `tail` and returns, the
    walk taking the statement after the call up as its next task; route
    B (``b``) calls `sub2`, which jumps to `tail`."""
    return LEAD + (
        '    menu:\n'
        '        "A":\n            "A1."\n' + a +
        '        "B":\n            "B1."\n' + b +
        '    "Join."\n'
        '    return\n'
        'label sub:\n    "S."\n    label tail:\n    "T."\n    return\n'
        'label sub2:\n    "S2."\n    jump tail\n')


@pytest.mark.usefixtures("long_scenes")
def test_a_called_label_read_in_another_route_is_a_span(tmp_path: Path
                                                        ) -> None:
    """`chat`, called in route A, and reached in route B from `sub`'s
    jump: its `return` goes back into each route, which goes on to the
    join with nothing between, so it is a span of the decision, where
    item 9o4c kept the menu linear (and before that route B skipped
    it)."""
    out, manifest, ledger = extract(tmp_path, jumping("A"))
    assert texts(manifest) == ["Lead.", "A1.", "B1.", "Sub.", "Chat.",
                               "Join."]
    assert spans(manifest) == {"Lead.": [
        ("shared-chat", "Chat.", "Chat.", "continue")]}
    assert thens(manifest) == {"A": "shared-chat", "B": "shared-chat"}
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


@pytest.mark.usefixtures("long_scenes")
@pytest.mark.parametrize("first", ["sub", "tail"])
def test_a_span_past_a_callee_s_return(tmp_path: Path, first: str) -> None:
    """`tail`'s `return` goes back into each route after its call, which
    goes on to the join with nothing between: a span of the decision
    ending at the join, as Ren'Py reads it, where before the run of
    `tail` as first read ended at that `return`, no span was planned and
    the menu stayed linear. ``first``: route A calls `sub` (reading on
    into `tail`) or `tail` itself."""
    out, manifest, ledger = extract(tmp_path, through_return(
        a=f"            call {first}\n"))
    own = ["S."] if first == "sub" else []
    assert texts(manifest) == ["Lead.", "A1.", *own, "B1.", "S2.", "T.",
                               "Join."]
    assert spans(manifest) == {"Lead.": [
        ("shared-tail", "T.", "T.", "continue")]}
    assert thens(manifest) == {"A": "shared-tail", "B": "shared-tail"}
    assert shape(manifest)[0]["continueAt"] == "Join."
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


@pytest.mark.usefixtures("long_scenes")
@pytest.mark.parametrize("variant", ["reads on", "jumps"])
def test_a_route_past_the_return_reading_on_stays_a_rejoin(
        tmp_path: Path, variant: str) -> None:
    """Guard: route A reads a line of its own after its call, which
    `tail`'s `return` comes back to (``reads on``), or route B jumps to
    `tail` outside any call, so `tail`'s `return` ends the story there
    (``jumps``): no span can say that, and the menu stays linear, as
    before."""
    script = (through_return(a='            call sub\n            "Own."\n')
              if variant == "reads on" else
              through_return(b="            jump tail\n"))
    out, manifest, ledger = extract(tmp_path, script)
    assert manifest.get("branches", []) == []
    (reason,) = menu_reports(ledger)
    assert "choice 2 (B) rejoins content read at" in reason
    check_folder(tmp_path, out, manifest)
