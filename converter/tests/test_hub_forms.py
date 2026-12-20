"""Screen hubs and screen choices as the corpus writes them (docs/plan.md
Phase 68 item 7b; kinetic_extract.hubs; docs/extracting.md, "Screen
hubs").

A screen the story shows whose buttons lead away and never back (a choice
drawn as a screen: two picture buttons that each `Jump` to a scene) is
one decision of its ways out, in the screen's place, its prompt the line
before it; a value its buttons set that a later line tests is followed,
the story past it read once per pick. `Jump ("x")`, with a space before
the bracket, is a `Jump` as Python reads it. A hub entered from several
places is laid out once per state its ways in carry, ways in that carry
one state sharing its layout, and kept as before when a value its scenes
change is not set again before each way in. The walks to the end are
test_hub_form_walks.py.
"""

from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from kinetic_extract.cli import main as cli_main
from test_hubs import branch, hub, labels, route_texts, synthetic, texts

# A choice drawn as a screen: called, its buttons jump to scenes that
# meet again.
CHOICE_CALLED = """\
define e = Character("Eve")
image bg room = "#334455"
image bg lake = "#3f6f8f"
image bg woods = "#2f5d50"

screen pick_walk():
    modal True
    hbox:
        imagebutton:
            idle "bg lake"
            action Jump("walk_lake")
        textbutton "The woods" action Jump("walk_woods")

label start:
    scene bg room
    e "A free afternoon."
    e "Where should we walk?"
    call screen pick_walk

label walk_lake:
    scene bg lake
    e "The lake is flat as glass."
    jump walk_home

label walk_woods:
    scene bg woods
    e "The woods smell of rain."
    jump walk_home

label walk_home:
    scene bg room
    e "Home before dark."
    return
"""

# The same shown with `show screen` and a pause, its actions written
# with a space before the bracket, two in a row.
CHOICE_SHOWN_SPACED = """\
define e = Character("Eve")
image bg room = "#334455"

screen door_or_window:
    modal True
    textbutton "The door" action Jump ("by_door")
    textbutton "The window" action Jump ('by_window')

screen stay_or_go:
    modal True
    textbutton "Stay" action Jump ("stay")
    textbutton "Go" action Jump ("go")

label start:
    scene bg room
    e "Someone knocks."
    e "How do I get out?"
    show screen door_or_window
    pause

label by_door:
    hide screen door_or_window
    e "I take the door."
    jump outside

label by_window:
    hide screen door_or_window
    e "I climb out of the window."
    jump outside

label outside:
    e "Outside, the street is empty."
    e "Do I stay?"
    show screen stay_or_go
    $ renpy.pause(hard=True)

label stay:
    hide screen stay_or_go
    e "I wait by the wall."
    return

label go:
    hide screen stay_or_go
    e "I walk away."
    return
"""

# A choice whose buttons set a value a later line tests.
CHOICE_PICK_FOLLOWED = """\
define e = Character("Eve")
image bg room = "#334455"
default gift = "none"

screen pick_gift():
    modal True
    textbutton "Flowers" action [SetVariable("gift", "flowers"), Jump("give")]
    textbutton "A book" action [SetVariable("gift", "book"), Jump("give")]

label start:
    scene bg room
    e "What should I bring her?"
    call screen pick_gift

label give:
    e "I hand it over."
    if gift == "flowers":
        e "She smells the flowers."
    else:
        e "She opens the book at once."
    e "Then we walk on."
    return
"""

# A hub two routes of a menu lead into, in the morning or the evening:
# each way in sets the hub's values again, and the evening's offers
# another stall and another line at the fish stall.
HUB_TWO_STATES = """\
define m = Character("Mara")
image bg room = "#334455"
image bg market = "#7a5a3a"

default evening = False
default seen_fish = False
default seen_bread = False
default seen_lamps = False

screen market():
    vbox:
        if not seen_fish:
            textbutton "Fish stall" action Jump("fish")
        if not evening and not seen_bread:
            textbutton "Bread stall" action Jump("bread")
        if evening and not seen_lamps:
            textbutton "Lamp seller" action Jump("lamps")
        if seen_fish and (seen_bread or seen_lamps):
            textbutton "Go home" action Jump("night")

label start:
    scene bg room
    m "Market day."
    menu:
        "Go in the morning":
            $ evening = False
            $ seen_fish = False
            $ seen_bread = False
            $ seen_lamps = False
            jump market_hub
        "Go in the evening":
            m "I sleep in."
            $ evening = True
            $ seen_fish = False
            $ seen_bread = False
            $ seen_lamps = False
            jump market_hub

label market_hub:
    scene bg market
    call screen market

label fish:
    if evening:
        m "The fish are cheap now."
    else:
        m "The fish are still jumping."
    $ seen_fish = True
    jump market_hub

label bread:
    m "Warm bread, first of the day."
    $ seen_bread = True
    jump market_hub

label lamps:
    m "The lamps come on one by one."
    $ seen_lamps = True
    jump market_hub

label night:
    scene bg room
    m "Home with my basket."
    return
"""

# A hub two routes of a menu lead into, each setting the same values:
# one state, one layout both share.
HUB_TWO_WAYS_ONE_STATE = """\
define m = Character("Mara")
image bg room = "#334455"
default seen_a = False
default seen_b = False

screen yard():
    vbox:
        if not seen_a:
            textbutton "The shed" action Jump("shed")
        if not seen_b:
            textbutton "The well" action Jump("well")
        if seen_a and seen_b:
            textbutton "Go in" action Jump("go_in")

label start:
    scene bg room
    m "Which gate?"
    menu:
        "The north gate":
            m "North, then."
            $ seen_a = False
            $ seen_b = False
            jump yard_hub
        "The south gate":
            m "South, then."
            $ seen_a = False
            $ seen_b = False
            jump yard_hub

label yard_hub:
    call screen yard

label shed:
    m "Tools and cobwebs."
    $ seen_a = True
    jump yard_hub

label well:
    m "The water is far down."
    $ seen_b = True
    jump yard_hub

label go_in:
    m "Inside, the fire is lit."
    return
"""

# The same, the evening's way in not setting the hub's values again:
# kept as before.
HUB_TWO_WAYS_UNKNOWN = HUB_TWO_STATES.replace(
    """            m "I sleep in."
            $ evening = True
            $ seen_fish = False
            $ seen_bread = False
            $ seen_lamps = False
""", """            m "I sleep in."
            $ evening = True
""").replace("""    m "Market day."
""", """    m "Market day."
    menu:
        "Buy fish on the way":
            $ seen_fish = True
        "Walk past":
            pass
""")

# The same, the fish bought or not by a draw at random: no one value and
# no reader's pick, so the hub is kept (docs/plan.md Phase 68 item 11).
HUB_TWO_WAYS_RANDOM = HUB_TWO_WAYS_UNKNOWN.replace("""        "Buy fish on the way":
            $ seen_fish = True""", """        "Buy fish on the way":
            $ seen_fish = renpy.random.random() < 0.5""")

# A choice whose buttons `Call` labels that jump away: each never comes
# back to the screen, so each is a way out as a `Jump` is.
CHOICE_CALLED_AWAY = """\
define e = Character("Eve")
default good = False
default bad = False

screen pick_side():
    modal True
    textbutton "Be kind" action Call ("kind_start")
    textbutton "Be cruel" action Call ("cruel_start")

label start:
    e "Who will you be?"
    call screen pick_side
    return

label kind_start:
    e "I choose kindness."
    $ good = True
    jump intro

label cruel_start:
    e "I choose cruelty."
    $ bad = True
    jump intro

label intro:
    e "The story begins."
    return
"""

# A choice screen that includes a gallery's buttons, and a button of its
# own that replays a scene: neither is a route, and the replay's copy of
# the scene stays out of the story. A gallery's button is told by its
# action, Ren'Py's `Replay` (docs/plan.md Phase 68 item 12), not by its
# name: a `Jump` of a screen the story shows is the reader's choice.
CHOICE_WITH_GALLERY = """\
define e = Character("Eve")

screen gallery_panel():
    textbutton "Replay the lake" action Replay ("replay_lake")

screen pick_place():
    modal True
    textbutton "The lake" action Jump ("lake")
    textbutton "The hills" action Jump ("hills")
    textbutton "Old scene" action Replay ("lake_replay")
    use gallery_panel

label start:
    e "Where to?"
    call screen pick_place

label lake:
    e "The lake is still."
    jump home

label hills:
    e "The hills are green."
    jump home

label home:
    e "Home again."
    return

label replay_lake:
    e "The lake is still."
    return

label lake_replay:
    e "The hills are green."
    return
"""

# A choice screen shown inside an `if` arm on a menu's pick (docs/plan.md
# Phase 68 item 7c): laid out where it stands, inside the arm's route.
CHOICE_IN_IF_ARM = """\
define e = Character("Eve")
image bg room = "#334455"
default rested = False

screen pick_walk():
    modal True
    hbox:
        textbutton "The lake" action Jump("walk_lake")
        textbutton "The woods" action Jump("walk_woods")

label start:
    scene bg room
    e "A free afternoon."
    menu:
        "Take a nap":
            $ rested = True
            e "I sleep for an hour."
        "Keep reading":
            e "I finish the chapter."
    e "An hour later."
    if rested:
        e "I feel fresh."
        e "Where should we walk?"
        call screen pick_walk
    else:
        e "Too tired to go out."
    jump evening

label walk_lake:
    e "The lake is flat as glass."
    jump evening

label walk_woods:
    e "The woods smell of rain."
    jump evening

label evening:
    e "Evening comes."
    return
"""

# A choice screen shown inside a menu choice, shown with `show screen`
# and a pause: laid out inside the choice's route.
CHOICE_IN_MENU_CHOICE = """\
define e = Character("Eve")
image bg room = "#334455"

screen pick_walk():
    modal True
    hbox:
        textbutton "The lake" action Jump ("walk_lake")
        textbutton "The woods" action Jump ("walk_woods")

label start:
    scene bg room
    e "A free afternoon."
    menu:
        "Go out":
            e "Where should we walk?"
            show screen pick_walk
            pause
        "Stay in":
            e "I stay home and read."
    jump evening

label walk_lake:
    hide screen pick_walk
    e "The lake is flat as glass."
    jump evening

label walk_woods:
    hide screen pick_walk
    e "The woods smell of rain."
    jump evening

label evening:
    e "Evening comes."
    return
"""

# A choice screen inside a menu choice whose buttons set a value a later
# line tests: the story past it is read once per pick.
CHOICE_IN_MENU_PICK_FOLLOWED = """\
define e = Character("Eve")
image bg room = "#334455"
default gift = "none"

screen pick_gift():
    modal True
    textbutton "Flowers" action [SetVariable("gift", "flowers"), Jump("give")]
    textbutton "A book" action [SetVariable("gift", "book"), Jump("give")]

label start:
    scene bg room
    e "Her birthday is today."
    menu:
        "Bring a gift":
            e "What should I bring her?"
            call screen pick_gift
        "Go empty-handed":
            e "I bring nothing."
    e "She waves from the door."
    return

label give:
    e "I hand it over."
    if gift == "flowers":
        e "She smells the flowers."
    else:
        e "She opens the book at once."
    e "Then we walk on."
    return
"""

# A hub whose screen is shown inside an `if` arm: kept as before.
HUB_IN_IF_ARM = """\
define e = Character("Eve")
image bg room = "#334455"
default seen_a = False
default seen_b = False
default open_day = False

screen yard():
    vbox:
        if not seen_a:
            textbutton "The shed" action Jump("shed")
        if not seen_b:
            textbutton "The well" action Jump("well")
        if seen_a and seen_b:
            textbutton "Go in" action Jump("go_in")

label start:
    scene bg room
    menu:
        "Open day":
            $ open_day = True
        "Closed day":
            $ open_day = False
    e "We arrive."
    jump yard_hub

label yard_hub:
    if open_day:
        call screen yard
    e "The gate is shut."
    return

label shed:
    e "Tools and cobwebs."
    $ seen_a = True
    jump yard_hub

label well:
    e "The water is far down."
    $ seen_b = True
    jump yard_hub

label go_in:
    e "Inside, the fire is lit."
    return
"""

# Each project the walks test plays to the end.
WALKED = {
    "choice_called": CHOICE_CALLED,
    "choice_shown_spaced": CHOICE_SHOWN_SPACED,
    "choice_pick_followed": CHOICE_PICK_FOLLOWED,
    "hub_two_states": HUB_TWO_STATES,
    "hub_two_ways_one_state": HUB_TWO_WAYS_ONE_STATE,
    "choice_called_away": CHOICE_CALLED_AWAY,
    "choice_with_gallery": CHOICE_WITH_GALLERY,
    "choice_in_if_arm": CHOICE_IN_IF_ARM,
    "choice_in_menu_choice": CHOICE_IN_MENU_CHOICE,
    "choice_in_menu_pick_followed": CHOICE_IN_MENU_PICK_FOLLOWED,
}


def test_a_called_screen_of_jumps_is_one_decision(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, CHOICE_CALLED)
    (only,) = manifest["branches"]
    assert only["id"] == "hub-start-18"
    # The line before the screen is the prompt; an image button with no
    # text, its picture not shipped here, the label it jumps to.
    assert only["prompt"] == "Where should we walk?"
    assert labels(only) == ["walk_lake", "The woods"]
    lake, woods = only["routes"]
    assert route_texts(manifest, lake) == ["The lake is flat as glass."]
    assert route_texts(manifest, woods) == ["The woods smell of rain."]
    # The routes meet again: no line of one is read on the other.
    assert [r["result"] for r in only["routes"]] == ["continue", "continue"]
    assert texts(manifest)[-1] == "Home before dark."
    assert texts(manifest).count("Home before dark.") == 1
    record = hub(ledger)
    assert record["choice"] is True
    assert (record["layout"], record["decisions"]) == ("choice", 1)
    assert record["dropped"] == []
    # The screen statement is answered, not reported.
    assert not [r for r in ledger["report"]
                if r["source"] == "game/script.rpy:18"]
    assert ledger["coverage"]["unreached"] == 0


def test_the_summary_counts_choices(tmp_path: Path) -> None:
    game = tmp_path / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(CHOICE_SHOWN_SPACED, encoding="utf-8")
    out = StringIO()
    with redirect_stdout(out), redirect_stderr(StringIO()):
        assert cli_main([str(game.parent), str(tmp_path / "out")]) == 0
    assert "screen hubs: 2: laid out 2 (2 as choices), kept as before 0" \
        in out.getvalue().splitlines()


def test_a_shown_screen_with_spaced_jumps_is_a_choice(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, CHOICE_SHOWN_SPACED)
    door, stay = manifest["branches"]
    assert door["prompt"] == "How do I get out?"
    assert labels(door) == ["The door", "The window"]
    assert [route_texts(manifest, r) for r in door["routes"]] == [
        ["I take the door."], ["I climb out of the window."]]
    assert stay["prompt"] == "Do I stay?"
    assert labels(stay) == ["Stay", "Go"]
    assert [r["result"] for r in stay["routes"]] == ["ending", "ending"]
    assert texts(manifest).count("Outside, the street is empty.") == 1
    assert [r["layout"] for r in ledger["hubs"]] == ["choice", "choice"]
    assert ledger["coverage"]["unreached"] == 0


def test_a_choice_whose_pick_a_later_line_tests(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, CHOICE_PICK_FOLLOWED)
    (only,) = manifest["branches"]
    assert labels(only) == ["Flowers", "A book"]
    flowers, book = only["routes"]
    # The story past the pick is read once per pick: its line on the
    # gift takes the arm the pick gives, with no question of its own.
    assert route_texts(manifest, flowers) == [
        "I hand it over.", "She smells the flowers.", "Then we walk on."]
    assert route_texts(manifest, book) == [
        "I hand it over.", "She opens the book at once.", "Then we walk on."]
    assert hub(ledger)["tracked"] == ["gift"]
    assert ledger["coverage"]["unreached"] == 0
    assert ledger["coverage"]["dropped"] == 0


def test_a_hub_entered_twice_is_laid_out_per_state(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, HUB_TWO_STATES)
    record = hub(ledger)
    assert (record["layout"], record["entries"]) == ("rounds", 2)
    when = branch(manifest, "menu-start-24")
    morning, evening = when["routes"]
    morning_round, evening_round = [
        b for b in manifest["branches"] if b["id"].startswith("hub-")]
    # Each way in its own round, its stalls as its state offers them.
    assert labels(morning_round) == ["Fish stall", "Bread stall"]
    assert labels(evening_round) == ["Fish stall", "Lamp seller"]
    assert [route_texts(manifest, r) for r in morning_round["routes"]] == [
        ["The fish are still jumping."], ["Warm bread, first of the day."]]
    assert [route_texts(manifest, r) for r in evening_round["routes"]] == [
        ["The fish are cheap now."], ["The lamps come on one by one."]]
    lines = texts(manifest)
    assert lines.count("Home with my basket.") == 1
    assert lines[-1] == "Home with my basket."
    assert ledger["coverage"]["unreached"] == 0
    assert ledger["coverage"]["dropped"] == 0


def test_ways_in_that_carry_one_state_share_a_layout(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, HUB_TWO_WAYS_ONE_STATE)
    record = hub(ledger)
    assert (record["layout"], record["entries"]) == ("rounds", 2)
    gate = branch(manifest, "menu-start-18")
    round_one = next(b for b in manifest["branches"]
                     if b["id"].startswith("hub-yard_hub"))
    assert labels(round_one) == ["The shed", "The well"]
    # The yard is laid out once, after both gates.
    lines = texts(manifest)
    assert lines.count("Tools and cobwebs.") == 1
    assert lines.count("Inside, the fire is lit.") == 1
    assert [r["result"] for r in gate["routes"]] == ["continue", "continue"]
    assert ledger["coverage"]["unreached"] == 0


def test_ways_in_that_bring_the_reader_s_pick_play_it_per_value(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, HUB_TWO_WAYS_UNKNOWN)
    record = hub(ledger)
    # The evening way in sets no stall again, and the story brings it
    # there with the fish bought or not, as the reader picked on the way
    # (docs/plan.md Phase 68 item 10): the market is played once per
    # value, the versions merged, what only one plays a decision worded
    # by its condition (seen_fish is set in more places than one menu).
    assert record["layout"] == "days"
    assert record["versions"] == {
        "names": ["seen_fish"],
        "values": [{"seen_fish": False}, {"seen_fish": True}],
        "decisions": 1}
    picked = branch(manifest, "hub-market_hub-43-v1")
    assert labels(picked) == ["seen_fish is not set", "seen_fish is set"]
    assert route_texts(manifest, picked["routes"][0]) == [
        "The fish are cheap now."]
    lines = texts(manifest)
    assert lines.count("The lamps come on one by one.") == 1
    assert lines[-1] == "Home with my basket."
    assert ledger["coverage"]["unreached"] == 0


def test_ways_in_that_leave_a_value_unknown_keep_the_hub(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, HUB_TWO_WAYS_RANDOM)
    record = hub(ledger)
    # The evening way in sets no stall again, and the story brings it
    # there with the fish bought or not, drawn at random (docs/plan.md
    # Phase 68 item 9c; item 11 reads random draws).
    assert record["kept"] == (
        "it is entered from 2 places, and seen_fish, which it reads, is "
        "not known at the way in at game/script.rpy:39, where the story "
        "brings no one value of it")
    assert "layout" not in record
    # The walk reads the screen's targets in a row, as before.
    assert "The lamps come on one by one." in texts(manifest)


def test_a_call_that_jumps_away_is_a_way_out(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, CHOICE_CALLED_AWAY)
    (only,) = manifest["branches"]
    assert only["prompt"] == "Who will you be?"
    assert labels(only) == ["Be kind", "Be cruel"]
    assert [route_texts(manifest, r) for r in only["routes"]] == [
        ["I choose kindness."], ["I choose cruelty."]]
    # The routes meet at the story's start, read once.
    assert texts(manifest).count("The story begins.") == 1
    assert texts(manifest)[-1] == "The story begins."
    assert hub(ledger)["layout"] == "choice"
    assert ledger["coverage"]["unreached"] == 0


def test_a_gallery_s_buttons_are_not_followed(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, CHOICE_WITH_GALLERY)
    (only,) = manifest["branches"]
    assert labels(only) == ["The lake", "The hills"]
    lines = texts(manifest)
    assert lines.count("The lake is still.") == 1
    assert lines.count("The hills are green.") == 1
    # The replays are the gallery's copies, dropped (Phase 68 item 12).
    assert ledger["coverage"]["unreachedBy"] == {}
    assert ledger["coverage"]["droppedBy"] == {"gallery copy": 2}


def test_a_kept_screen_s_spaced_jumps_are_not_read_in_a_row(
        tmp_path: Path) -> None:
    # The kept hub above, its actions written `Jump ("x")`: the walk's
    # reading of its targets one after another stays as it was, so its
    # scenes stay unreached rather than read in a row.
    script = HUB_TWO_WAYS_RANDOM.replace('Jump("', 'Jump ("')
    manifest, ledger = synthetic(tmp_path, script)
    assert hub(ledger)["kept"].startswith("it is entered from 2 places")
    lines = texts(manifest)
    assert "The lamps come on one by one." not in lines
    assert "Warm bread, first of the day." not in lines
    assert ledger["coverage"]["unreachedBy"].get("screen action", 0) > 0


def test_a_choice_screen_in_an_if_arm_is_laid_out_there(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, CHOICE_IN_IF_ARM)
    nap = branch(manifest, "menu-start-14")
    chain = branch(manifest, "if-start-21")
    assert chain["follows"] == nap["id"]
    rested, tired = chain["routes"]
    # The choice stands where its screen stood, inside the arm's route,
    # prompted by the line before it.
    walk = branch(manifest, "hub-start-24")
    assert walk["prompt"] == "Where should we walk?"
    assert labels(walk) == ["The lake", "The woods"]
    assert route_texts(manifest, rested)[:2] == [
        "I feel fresh.", "Where should we walk?"]
    assert [route_texts(manifest, r) for r in walk["routes"]] == [
        ["The lake is flat as glass."], ["The woods smell of rain."]]
    assert route_texts(manifest, tired) == ["Too tired to go out."]
    # Each way out meets the other arm at the evening, read once.
    assert [r["result"] for r in walk["routes"]] == ["continue",
                                                      "continue"]
    assert walk["continueAt"] == chain["continueAt"]
    lines = texts(manifest)
    assert lines.count("Evening comes.") == 1
    assert lines[-1] == "Evening comes."
    record = hub(ledger)
    assert (record["layout"], record["source"]) == ("choice",
                                                    "game/script.rpy:24")
    assert not [r for r in ledger["report"]
                if r["source"] == "game/script.rpy:24"]
    assert ledger["coverage"]["unreached"] == 0
    assert ledger["coverage"]["dropped"] == 0


def test_a_choice_screen_in_a_menu_choice_is_laid_out_there(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, CHOICE_IN_MENU_CHOICE)
    menu = branch(manifest, "menu-start-13")
    out, stay = menu["routes"]
    walk = branch(manifest, "hub-start-16")
    assert walk["prompt"] == "Where should we walk?"
    assert labels(walk) == ["The lake", "The woods"]
    # The choice is the "Go out" route's own: its routes inside it.
    assert route_texts(manifest, out) == [
        "Where should we walk?", "The lake is flat as glass.",
        "The woods smell of rain."]
    assert [route_texts(manifest, r) for r in walk["routes"]] == [
        ["The lake is flat as glass."], ["The woods smell of rain."]]
    assert route_texts(manifest, stay) == ["I stay home and read."]
    assert walk["continueAt"] == menu["continueAt"]
    assert texts(manifest).count("Evening comes.") == 1
    assert hub(ledger)["layout"] == "choice"
    assert ledger["coverage"]["unreached"] == 0


def test_a_nested_choice_s_pick_is_followed(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, CHOICE_IN_MENU_PICK_FOLLOWED)
    gift = branch(manifest, "hub-start-16")
    assert labels(gift) == ["Flowers", "A book"]
    flowers, book = gift["routes"]
    assert route_texts(manifest, flowers) == [
        "I hand it over.", "She smells the flowers.", "Then we walk on."]
    assert route_texts(manifest, book) == [
        "I hand it over.", "She opens the book at once.", "Then we walk on."]
    assert hub(ledger)["tracked"] == ["gift"]
    _bring, empty = branch(manifest, "menu-start-13")["routes"]
    assert route_texts(manifest, empty) == ["I bring nothing.",
                                            "She waves from the door."]
    assert ledger["coverage"]["unreached"] == 0
    assert ledger["coverage"]["dropped"] == 0


def test_a_hub_shown_inside_a_block_is_kept(tmp_path: Path) -> None:
    # Shown inside an `if` arm on the reader's pick: the converter cannot
    # tell whether the story reaches it (a hub inside an arm the values
    # decide is played: test_simulation_entries.py).
    manifest, ledger = synthetic(tmp_path, HUB_IN_IF_ARM)
    record = hub(ledger)
    assert record["kept"] == ("its screen is shown inside a menu choice, or "
                              "an if arm on a value the converter does not "
                              "follow")
    assert "layout" not in record
    # The walk reads the screen's targets in a row, as before.
    assert "The water is far down." in texts(manifest)
