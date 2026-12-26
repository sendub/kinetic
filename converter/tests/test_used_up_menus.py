"""Looping menus that fall through once used up (docs/plan.md Phase 68
item 16b; kinetic_extract.flow._fall_throughs; docs/extracting.md, "The
walk follows labels").

A menu each choice of which is gone once taken (`menu: set x`, or a test
its own block makes false: `"Ask" if not asked:` with `$ asked = True`)
and comes back to the menu goes on, in Ren'Py, to the statement after
the menu once no choice is left. Before, the walk stopped at such a menu,
so everything after it was unreached. Now it is a pure choice whose
routes return to it, and the story goes on past it: the player closes a
pure choice once every route is read and goes on past its routes
(docs/content-format.md, "Branches").

Each case converts a synthetic project and reads the manifest, the build
ledger and the coverage; the walks to the end are
test_used_up_menus_walks.py.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_hubs import synthetic, texts

# `menu: set`, a named menu its choices jump back to.
SET = """\
define e = Character("Eve")

label start:
    scene black
    e "Welcome to the cafe."
    menu talk:
        set chosen
        "Ask about the weather":
            e "It looks like rain."
            jump talk
        "Ask about the soup":
            e "The soup is good today."
            jump talk
    jump walk_on

label walk_on:
    e "Shall we walk on?"
    e "The end."
    return
"""

# Flags each choice sets and tests, back through a lead-in line.
FLAGS = """\
define e = Character("Eve")
default asked_home = False
default asked_work = False

label start:
    scene black
    e "We sit by the river."

label questions:
    e "What would you like to know?"
    menu:
        "Where do you live?" if not asked_home:
            $ asked_home = True
            e "By the old mill."
            jump questions
        "What do you do?" if not asked_work:
            e "I bake bread."
            $ asked_work = True
            jump questions
    e "It was nice to talk."
    e "The end."
    return
"""

# Counters set to 1 by their choice, as some games write flags.
COUNTERS = """\
define e = Character("Eve")
default talk_1 = 0
default talk_2 = 0

label start:
    scene black
    e "The market is busy."

label market:
    menu:
        "The fruit" if talk_1 == 0:
            e "Apples, fresh today."
            $ talk_1 = 1
            jump market
        "The fish" if talk_2 == 0:
            $ talk_2 = 1
            e "Caught this morning."
            jump market
    e "We head home."
    return
"""

# A count of choices taken that jumps on to the statement after the menu
# once every choice is taken: the menu's own way on, read as falling
# through (before, a choice reaching it went on at once).
COUNT_OUT = """\
define e = Character("Eve")
default sit_done = 0
default paw_done = 0
default tricks = 0

label start:
    scene black
    e "Let us train the dog."

label commands:
    menu:
        "Sit" if sit_done == 0:
            e "The dog sits."
            $ sit_done = 1
            $ tricks = tricks + 1
            if tricks == 2:
                jump park
            jump commands
        "Paw" if paw_done == 0:
            e "The dog gives a paw."
            $ paw_done = 1
            $ tricks = tricks + 1
            if tricks == 2:
                jump park
            jump commands

label park:
    e "Off to the park."
    return
"""

# Menus of one choice each, read once and then passed (the choice is
# offered once, its flag hides it, the menu falls through to the next).
ONE_CHOICE = """\
define e = Character("Eve")
default sea_done = False
default hill_done = False
default liked = False

label start:
    scene black
    e "Where shall we start?"
    menu tell_sea:
        "The sea." if sea_done == False:
            e "The sea was calm."
            $ sea_done = True
            jump tell_sea
    menu tell_hill:
        "The hill." if liked == True and hill_done == False:
            e "The hill was steep."
            $ hill_done = True
            jump tell_hill
    e "That is all."
    return
"""

# A used-up menu in a called label: once used up it reaches the label's
# `return`, and the story goes on after the `call`.
CALLED = """\
define e = Character("Eve")

label start:
    scene black
    e "A quiet evening."
    call chat
    e "Time for bed."
    return

label chat:
    menu chat_menu:
        set said
        "Talk about food":
            e "Bread and cheese."
            jump chat_menu
        "Talk about books":
            e "An old novel."
            jump chat_menu
    return
"""

# A used-up menu in a chapter an enclosing menu's choice dispatches to,
# a chain on the chapter reached: the enclosing menu, which the chapter
# comes back to, stays linear, and the used-up menu still meets past its
# statement (before the fix in _menu_join its choices' way on passed the
# enclosing menu, so it met nowhere).
DISPATCH = """\
define e = Character("Eve")
default chapter = 0

label start:
    scene black
    e "The story begins."

label chapter_end:
    menu:
        "View the status":
            jump status
        "Skip":
            if chapter == 0:
                jump chapter_one
            else:
                jump finale

label status:
    e "Your status is fine."
    if chapter == 0:
        jump chapter_one
    else:
        jump finale

label chapter_one:
    menu talk:
        set asked
        "Ask about the lake":
            e "The lake is cold."
            jump talk
        "Ask about the woods":
            e "The woods are dark."
            jump talk
    jump after_talk

label after_talk:
    e "We part as friends."
    $ chapter = 1
    jump chapter_end

label finale:
    e "The end."
    return
"""

# Choices that jump to scenes of their own, each with an `if` on a value
# set before the menu, the scenes jumping back to it: the scenes are not
# read before the menu, so their `if` chains do not stop it going on.
SCENES = """\
define e = Character("Eve")
default brave = False

label start:
    scene black
    e "The story begins."
    $ brave = True

label talk_loop:
    menu talk:
        set asked
        "Go to the lake":
            jump lake_scene
        "Go to the woods":
            jump woods_scene
    e "Home again."
    return

label lake_scene:
    if brave:
        e "You swim in the lake."
    else:
        e "You look at the lake."
    jump talk

label woods_scene:
    if brave:
        e "You climb a tree."
    else:
        e "You stay on the path."
    jump talk
"""

# A used-up menu behind a guard on what it uses up: the game goes past
# it by the guard's `else`, never by the menu running out, and the walk
# reads it as before (each choice going back through the guard, past a
# jump, to content read before the menu).
GUARDED = """\
define e = Character("Eve")
default asked_lake = False
default asked_woods = False

label start:
    scene black
    e "The story begins."

label questions:
    scene black
    e "What next?"
    if not asked_lake or not asked_woods:
        menu:
            "Ask about the lake" if not asked_lake:
                $ asked_lake = True
                e "The lake is cold."
                jump questions
            "Ask about the woods" if not asked_woods:
                $ asked_woods = True
                e "The woods are dark."
                jump questions
    else:
        e "You know it all now."
    e "We part as friends."
    return
"""

# Choices that loop back with nothing used up: Ren'Py offers them for
# ever, so nothing after the menu is reached, as before.
FOR_EVER = """\
define e = Character("Eve")

label start:
    scene black
    e "Welcome."
    menu again:
        "Wave":
            e "You wave."
            jump again
        "Nod":
            e "You nod."
            jump again
    e "Never read."
    return
"""

# Tests no block makes false (the flag set elsewhere): not used up.
OTHER_FLAG = """\
define e = Character("Eve")
default tired = False
default bored = False

label start:
    scene black
    e "Welcome."
    menu again:
        "Rest" if not tired:
            e "You rest."
            jump again
        "Play" if not bored:
            $ tired = True
            e "You play."
            jump again
    e "Never read."
    return
"""

# A choice that leaves: the menu's join is where it goes, as before.
LEAVES = """\
define e = Character("Eve")

label start:
    scene black
    e "Welcome."
    menu again:
        set seen
        "Look around":
            e "Nice place."
            jump again
        "Leave":
            e "You leave."
            jump outside
    e "Never read."
    return

label outside:
    e "Outside at last."
    return
"""


def _menus(manifest: dict) -> list[dict]:
    return [b for b in manifest["branches"] if b["id"].startswith("menu-")]


def _note(ledger: dict, decision: dict) -> str:
    return next(d["note"] for d in ledger["branchDetection"]
                if d["note"].startswith(f"decision {decision['id']}:"))


def _after_region(manifest: dict, decision: dict) -> str:
    """The text of the first item past the decision's routes, where the
    player goes once the pure choice closes."""
    ids = [i["id"] for i in manifest["items"]]
    last = max(ids.index(r["end"]) for r in decision["routes"])
    return manifest["items"][last + 1]["text"]


def test_a_set_menu_goes_on_past_itself(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, SET)
    (menu,) = _menus(manifest)
    assert [r["result"] for r in menu["routes"]] == ["return", "return"]
    assert "continuingRoute" not in menu and "continueAt" not in menu
    assert texts(manifest) == [
        "Welcome to the cafe.", "It looks like rain.",
        "The soup is good today.", "Shall we walk on?", "The end."]
    assert _after_region(manifest, menu) == "Shall we walk on?"
    note = _note(ledger, menu)
    assert "used up once taken (the menu's `set`)" in note
    assert "goes on past the menu, at game/script.rpy:14" in note
    assert ledger["coverage"]["unreached"] == 0


def test_a_flag_menu_goes_on_past_itself(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, FLAGS)
    (menu,) = _menus(manifest)
    assert [r["result"] for r in menu["routes"]] == ["return", "return"]
    assert "continuingRoute" not in menu
    assert [r["label"] for r in menu["routes"]] == [
        "Where do you live? (asked_home is not set)",
        "What do you do? (asked_work is not set)"]
    assert texts(manifest)[-2:] == ["It was nice to talk.", "The end."]
    assert _after_region(manifest, menu) == "It was nice to talk."
    assert "each choice's test false once its block ran" \
        in _note(ledger, menu)
    assert ledger["coverage"]["unreached"] == 0


def test_counters_set_by_their_choice_are_used_up(tmp_path: Path
                                                  ) -> None:
    manifest, ledger = synthetic(tmp_path, COUNTERS)
    (menu,) = _menus(manifest)
    assert [r["result"] for r in menu["routes"]] == ["return", "return"]
    assert _after_region(manifest, menu) == "We head home."
    assert ledger["coverage"]["unreached"] == 0


def test_a_count_out_of_a_menu_used_up_is_its_way_on(tmp_path: Path
                                                       ) -> None:
    # Before, both routes `continue` (reaching the join at the count's
    # jump): the reader read one and went on.
    manifest, ledger = synthetic(tmp_path, COUNT_OUT)
    (menu,) = _menus(manifest)
    assert [r["result"] for r in menu["routes"]] == ["return", "return"]
    assert "continuingRoute" not in menu
    assert _after_region(manifest, menu) == "Off to the park."
    assert "or on to game/script.rpy:27 once the menu is used up" \
        in _note(ledger, menu)


def test_one_choice_menus_used_up_read_on(tmp_path: Path) -> None:
    # A lone conditional choice stays linear, its lines in a row
    # (`fewer than two choices`), and now the story goes on past it.
    manifest, ledger = synthetic(tmp_path, ONE_CHOICE)
    assert not manifest.get("branches")
    assert texts(manifest) == [
        "Where shall we start?", "The sea was calm.",
        "The hill was steep.", "That is all."]
    assert ledger["coverage"]["unreached"] == 0


def test_a_called_menu_used_up_returns_to_its_caller(tmp_path: Path
                                                     ) -> None:
    manifest, ledger = synthetic(tmp_path, CALLED)
    (menu,) = _menus(manifest)
    assert [r["result"] for r in menu["routes"]] == ["return", "return"]
    assert texts(manifest) == [
        "A quiet evening.", "Bread and cheese.", "An old novel.",
        "Time for bed."]
    assert _after_region(manifest, menu) == "Time for bed."
    # Before, the call's continuation was read only so its lines were
    # laid out (docs/plan.md Phase 60 item 9o4d): the same story, the
    # menu no way on.
    assert "goes on past the menu, at game/script.rpy:19" \
        in _note(ledger, menu)
    assert ledger["coverage"]["unreached"] == 0


def test_a_used_up_menu_in_a_dispatched_chapter_goes_on(tmp_path: Path
                                                        ) -> None:
    manifest, ledger = synthetic(tmp_path, DISPATCH)
    # The chapter, come to from both menus' tests, is a scene of the first
    # menu's, which it goes back to (Phase 69 item 8).
    (talk, first) = _menus(manifest)
    assert [s["result"] for s in first["sharedHolding"]] == ["return"]
    assert [r["result"] for r in talk["routes"]] == ["return", "return"]
    assert _after_region(manifest, talk) == "We part as friends."
    assert ledger["coverage"]["unreached"] == 0


def test_choices_through_scenes_of_their_own_go_on(tmp_path: Path
                                                    ) -> None:
    manifest, ledger = synthetic(tmp_path, SCENES)
    talk = next(b for b in _menus(manifest) if "talk" in b["id"])
    assert [r["result"] for r in talk["routes"]] == ["return", "return"]
    assert "used up once taken" in _note(ledger, talk)
    assert texts(manifest)[-1] == "Home again."
    assert ledger["coverage"]["unreached"] == 0


def test_a_guarded_menu_reads_as_before(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, GUARDED)
    (menu,) = _menus(manifest)
    assert [r["result"] for r in menu["routes"]] == ["continue", "continue"]
    assert "used up" not in _note(ledger, menu)
    assert texts(manifest)[-2:] == ["You know it all now.",
                                    "We part as friends."]


@pytest.mark.parametrize("script", [FOR_EVER, OTHER_FLAG],
                         ids=["for_ever", "other_flag"])
def test_choices_never_used_up_still_stop_the_walk(script: str,
                                                   tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, script)
    (menu,) = _menus(manifest)
    assert "Never read." not in texts(manifest)
    assert "used up" not in _note(ledger, menu)


def test_a_menu_with_a_way_out_joins_where_it_leads(tmp_path: Path
                                                    ) -> None:
    manifest, ledger = synthetic(tmp_path, LEAVES)
    (menu,) = _menus(manifest)
    assert [r["result"] for r in menu["routes"]] == ["return", "continue"]
    assert texts(manifest)[-1] == "Outside at last."
    assert "Never read." not in texts(manifest)
    assert "used up" not in _note(ledger, menu)
