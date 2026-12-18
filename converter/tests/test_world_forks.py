"""Menus that leave a free-roam world, chains a world cannot tell, and
values its ways in bring many of (docs/plan.md Phase 68 item 10b;
kinetic_extract.hubs and kinetic_extract.versions; docs/extracting.md,
"Decisions in the unfolded story").

A menu inside a world played by story day whose choice jumps out of the
world forks the run on the reader's pick: that choice's route is a way
out, the others go on in the world. A reader-fed number the story brings
with more values than the converter plays one name with is played once
per range its tests tell apart, and versions on a number are told apart
as ranges. A counter brought with several values no test tells apart
takes any of them. Each case converts a synthetic project end to end and
reads the manifest and the build ledger; the walks to the end are
test_world_forks_walks.py.
"""

from __future__ import annotations

from pathlib import Path

from test_hubs import branch, hub, labels, route_texts, synthetic, texts

# A town played by story day whose smithy scene asks whether to steal the
# smith's horse: riding off leaves the town for the moor, asking about the
# road goes on in the town.
LEAVES = """\
define c = Character("Cass")
default day = 1
default met_smith = False
default met_baker = False

screen town():
    vbox:
        if not met_smith:
            textbutton "Smithy" action Jump("smithy")
        if not met_baker and day >= 2:
            textbutton "Bakery" action Jump("bakery")
        if met_smith and met_baker:
            textbutton "Gate" action Jump("gate")
        textbutton "Sleep" action Jump("sleep")

label start:
    c "A town at the edge of the moor."
    jump town

label town:
    call screen town
    jump town

label sleep:
    $ day += 1
    jump town

label smithy:
    c "The smith looks up from the anvil."
    menu:
        "Ask about the road":
            c "He draws me a map in the ash."
        "Steal his horse and ride off":
            c "I take the reins and kick hard."
            jump ride_off
    $ met_smith = True
    jump town

label bakery:
    c "Warm bread and gossip."
    $ met_baker = True
    jump town

label gate:
    c "I leave by the north gate on foot."
    jump ending

label ride_off:
    c "The moor goes by in a blur."
    jump ending

label ending:
    c "The end of the road."
    return
"""

# The same, asking about the road jumping back to the town's own label.
LEAVES_BACK = """\
define c = Character("Cass")
default day = 1
default met_smith = False
default met_baker = False

screen town():
    vbox:
        if not met_smith:
            textbutton "Smithy" action Jump("smithy")
        if not met_baker and day >= 2:
            textbutton "Bakery" action Jump("bakery")
        if met_smith and met_baker:
            textbutton "Gate" action Jump("gate")
        textbutton "Sleep" action Jump("sleep")

label start:
    c "A town at the edge of the moor."
    jump town

label town:
    call screen town
    jump town

label sleep:
    $ day += 1
    jump town

label smithy:
    c "The smith looks up from the anvil."
    menu:
        "Ask about the road":
            c "He draws me a map in the ash."
            $ met_smith = True
            jump town
        "Steal his horse and ride off":
            c "I take the reins and kick hard."
            jump ride_off
    $ met_smith = True
    jump town

label bakery:
    c "Warm bread and gossip."
    $ met_baker = True
    jump town

label gate:
    c "I leave by the north gate on foot."
    jump ending

label ride_off:
    c "The moor goes by in a blur."
    jump ending

label ending:
    c "The end of the road."
    return
"""

# The same town whose own label asks on the third day whether to ride
# off with the carter, before its screen is shown again.
AT_THE_WAY_IN = LEAVES.replace("""label town:
    call screen town
""", """label town:
    if day == 3:
        menu:
            "Stay another night":
                pass
            "Ride off with the carter":
                c "The carter makes room on his cart."
                jump ride_off
    call screen town
""")

# A dispatcher by day whose storm night offers the lifeboat, which leaves
# the ferry for a beach.
DISPATCHER_LEAVES = """\
define c = Character("Cass")
default day = 1

label start:
    c "Three days on the ferry."
    jump next_day

label next_day:
    if day > 3:
        jump arrive
    jump expression "day_%d" % day

label day_1:
    c "Gulls follow the wake."
    $ day += 1
    jump next_day

label day_2:
    c "A storm rises in the night."
    menu:
        "Ride it out below deck":
            c "I hold on to the bunk until dawn."
        "Take the lifeboat":
            c "I lower the lifeboat into the swell."
            jump lifeboat
    $ day += 1
    jump next_day

label day_3:
    c "The coast comes into view."
    $ day += 1
    jump next_day

label lifeboat:
    c "I wash up on a beach alone."
    return

label arrive:
    c "We dock at noon."
    return
"""

# A meter three picks may raise, read by the camp's buttons on the
# second day: four values, the versions told apart as ranges.
METER = """\
define c = Character("Cass")
default trust = 0
default day = 1

screen camp():
    vbox:
        if day == 1:
            textbutton "Walk" action Jump("walk")
        if day == 2 and trust >= 2:
            textbutton "Talk by the fire" action Jump("talk")
        if day == 2 and trust < 2:
            textbutton "Sit alone" action Jump("alone")
        if day == 3:
            textbutton "Move on" action Jump("move_on")

label start:
    c "The first evening."
    menu:
        "Share the bread":
            $ trust += 1
        "Keep it":
            pass
    menu:
        "Share the fire":
            $ trust += 1
        "Sit apart":
            pass
    menu:
        "Share the watch":
            $ trust += 1
        "Sleep":
            pass
    jump camp

label camp:
    call screen camp
    jump camp

label walk:
    c "A long road."
    $ day = 2
    jump camp

label talk:
    c "She tells me about her brother."
    $ day = 3
    jump camp

label alone:
    c "I sit alone by the fire."
    $ day = 3
    jump camp

label move_on:
    c "On to the hills."
    return
"""

# The same meter raised by seven picks: eight values, more than one name
# is played with, so once per range the camp's test tells apart.
METER_EIGHT = """\
define c = Character("Cass")
default trust = 0
default day = 1

screen camp():
    vbox:
        if day == 1:
            textbutton "Walk" action Jump("walk")
        if day == 2 and trust >= 4:
            textbutton "Talk by the fire" action Jump("talk")
        if day == 2 and trust < 4:
            textbutton "Sit alone" action Jump("alone")
        if day == 3:
            textbutton "Move on" action Jump("move_on")

label start:
    c "Seven evenings on the road."
    menu:
        "Share the bread":
            $ trust += 1
        "Keep it":
            pass
    menu:
        "Share the fire":
            $ trust += 1
        "Sit apart":
            pass
    menu:
        "Share the watch":
            $ trust += 1
        "Sleep":
            pass
    menu:
        "Share the map":
            $ trust += 1
        "Hide it":
            pass
    menu:
        "Share the water":
            $ trust += 1
        "Drink alone":
            pass
    menu:
        "Share the song":
            $ trust += 1
        "Hum to myself":
            pass
    menu:
        "Share the secret":
            $ trust += 1
        "Keep quiet":
            pass
    jump camp

label camp:
    call screen camp
    jump camp

label walk:
    c "A long road."
    $ day = 2
    jump camp

label talk:
    c "She tells me about her brother."
    $ day = 3
    jump camp

label alone:
    c "I sit alone by the fire."
    $ day = 3
    jump camp

label move_on:
    c "On to the hills."
    return
"""

# The seven-pick meter read by a dispatcher's chain on the day and the
# meter, which the converter cannot tell at the way in.
CHAIN_EIGHT = """\
define c = Character("Cass")
default trust = 0
default day = 1

label start:
    c "Seven evenings on the road."
    menu:
        "Share the bread":
            $ trust += 1
        "Keep it":
            pass
    menu:
        "Share the fire":
            $ trust += 1
        "Sit apart":
            pass
    menu:
        "Share the watch":
            $ trust += 1
        "Sleep":
            pass
    menu:
        "Share the map":
            $ trust += 1
        "Hide it":
            pass
    menu:
        "Share the water":
            $ trust += 1
        "Drink alone":
            pass
    menu:
        "Share the song":
            $ trust += 1
        "Hum to myself":
            pass
    menu:
        "Share the secret":
            $ trust += 1
        "Keep quiet":
            pass
    jump next_day

label next_day:
    if day > 3:
        jump home
    if day == 2 and trust >= 4:
        jump fire_talk
    jump expression "day_%d" % day

label day_1:
    c "A long road."
    $ day += 1
    jump next_day

label day_2:
    c "I sit alone by the fire."
    $ day += 1
    jump next_day

label fire_talk:
    c "She tells me about her brother."
    $ day += 1
    jump next_day

label day_3:
    c "The hills at last."
    $ day += 1
    jump next_day

label home:
    c "Home again."
    return
"""

# A town entered from two gates, a counter the road there raised by one
# or by two: the town's only test of it holds for both, so either value.
COUNTED = """\
define c = Character("Cass")
default visits = 0
default seen_market = False
default seen_inn = False
default seen_hall = False

screen town():
    vbox:
        if not seen_market:
            textbutton "Market" action Jump("market")
        if not seen_inn:
            textbutton "Inn" action Jump("inn")
        if visits >= 1 and not seen_hall:
            textbutton "Town hall" action Jump("hall")
        if seen_market and seen_inn:
            textbutton "Leave" action Jump("leave")

label start:
    c "Two roads into the valley."
    menu:
        "Walk the long road":
            jump walk
        "Ride the short road":
            jump ride

label walk:
    c "The long road winds through three villages."
    $ visits += 2
    jump fork_road

label ride:
    c "The short road passes one farm."
    $ visits += 1
    jump fork_road

label fork_road:
    c "The town has two gates."
    menu:
        "The north gate":
            jump town
        "The south gate":
            jump town

label town:
    call screen town
    jump town

label market:
    c "Apples and rope at the market."
    $ seen_market = True
    $ visits += 1
    jump town

label inn:
    c "A warm fire at the inn."
    $ seen_inn = True
    $ visits += 1
    jump town

label hall:
    c "The mayor shakes my hand."
    $ seen_hall = True
    jump town

label leave:
    c "Over the hills and away."
    return
"""


def test_a_menu_choice_that_leaves_the_world_is_a_way_out(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, LEAVES)
    # Before, the town was kept (the menu at ...:30 jumps, calls or
    # returns from a choice) and its scenes read one after another.
    record = hub(ledger)
    assert "kept" not in record and record["layout"] == "days"
    smithy = branch(manifest, "menu-smithy-30")
    assert labels(smithy) == ["Ask about the road",
                              "Steal his horse and ride off"]
    ask, steal = smithy["routes"]
    # Asking goes on in the town: the bakery opens on the second day, then
    # the gate.
    assert route_texts(manifest, ask) == [
        "He draws me a map in the ash.", "Warm bread and gossip.",
        "I leave by the north gate on foot."]
    # Riding off leaves the town: its route is the moor, the town's other
    # scenes never read.
    assert route_texts(manifest, steal) == [
        "I take the reins and kick hard.", "The moor goes by in a blur."]
    assert texts(manifest)[-1] == "The end of the road."
    assert ledger["coverage"]["placed"] == 8
    assert ledger["coverage"]["unreached"] == 0


def test_a_choice_jumping_back_to_the_world_goes_on_there(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, LEAVES_BACK)
    assert hub(ledger)["layout"] == "days"
    ask, steal = branch(manifest, "menu-smithy-30")["routes"]
    # The choice's jump back to the town is left out of its copy: the run
    # goes on in the town after the menu, the smith met.
    assert route_texts(manifest, ask) == [
        "He draws me a map in the ash.", "Warm bread and gossip.",
        "I leave by the north gate on foot."]
    assert route_texts(manifest, steal)[-1] == "The moor goes by in a blur."


def test_a_menu_that_leaves_on_the_way_to_the_screen(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, AT_THE_WAY_IN)
    assert hub(ledger)["layout"] == "days"
    stay, carter = branch(manifest, "menu-town-22")["routes"]
    # Staying goes on to the gate; riding off with the carter meets the
    # smith's thief on the moor.
    assert route_texts(manifest, stay) == [
        "I leave by the north gate on foot."]
    assert route_texts(manifest, carter) == [
        "The carter makes room on his cart."]
    assert carter["then"] == branch(manifest, "menu-smithy-37")[
        "routes"][1]["then"] == "shared-ride_off"
    assert ledger["coverage"]["unreached"] == 0


def test_a_dispatcher_s_menu_that_leaves(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, DISPATCHER_LEAVES)
    record = hub(ledger)
    assert record["dispatcher"] is True and record["layout"] == "days"
    below, lifeboat = branch(manifest, "menu-day_2-20")["routes"]
    assert route_texts(manifest, below) == [
        "I hold on to the bunk until dawn.", "The coast comes into view.",
        "We dock at noon."]
    assert route_texts(manifest, lifeboat) == [
        "I lower the lifeboat into the swell.",
        "I wash up on a beach alone."]
    assert ledger["coverage"]["unreached"] == 0


def test_a_menu_going_on_in_the_world_two_ways_keeps_it(
        tmp_path: Path) -> None:
    # Asking falls out of the menu, waiting jumps back to the town: the
    # reader's pick forks the world itself, a loop the reader drives.
    script = LEAVES.replace(
        """        "Steal his horse and ride off":""",
        """        "Come back tomorrow":
            jump town
        "Steal his horse and ride off":""")
    manifest, ledger = synthetic(tmp_path, script)
    assert hub(ledger)["kept"] == (
        "the menu at game/script.rpy:30 goes on inside the world two ways: "
        "a loop the reader drives")
    assert "The moor goes by in a blur." in texts(manifest)


def test_versions_on_a_number_are_told_apart_as_ranges(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, METER)
    assert hub(ledger)["versions"]["values"] == [
        {"trust": 0}, {"trust": 1}, {"trust": 2}, {"trust": 3}]
    # Before: "trust 0 or 1", "trust 2 or 3" and a third route for the
    # numbers no version takes.
    camp = branch(manifest, "hub-camp-36-v1")
    assert labels(camp) == ["trust under 2", "trust 2 or more"]
    assert [route_texts(manifest, r) for r in camp["routes"]] == [
        ["I sit alone by the fire."],
        ["She tells me about her brother."]]


def test_a_meter_of_many_values_played_once_per_range(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, METER_EIGHT)
    # Seven picks give eight values, more than one name is played with:
    # once per range the camp's test tells apart, each value standing for
    # its range.
    record = hub(ledger)
    assert "kept" not in record
    assert record["versions"]["values"] == [{"trust": 3}, {"trust": 4}]
    camp = branch(manifest, "hub-camp-56-v1")
    assert labels(camp) == ["trust under 4", "trust 4 or more"]
    assert [route_texts(manifest, r) for r in camp["routes"]] == [
        ["I sit alone by the fire."],
        ["She tells me about her brother."]]
    assert texts(manifest)[-1] == "On to the hills."


def test_a_meter_a_line_shows_stays_as_before(tmp_path: Path) -> None:
    # The camp says the meter's number: one number per range would say a
    # wrong one, so the camp stays as before.
    script = METER_EIGHT.replace(
        'c "She tells me about her brother."',
        'c "She tells me about her brother. Trust: [trust]."')
    manifest, ledger = synthetic(tmp_path, script)
    assert hub(ledger)["kept"].endswith("(trust: disposition)")


def test_a_chain_on_a_meter_the_world_cannot_tell(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, CHAIN_EIGHT)
    # Before: kept, the chain at the dispatcher reading a value the
    # converter cannot tell there.
    record = hub(ledger)
    assert record["dispatcher"] is True and "kept" not in record
    night = branch(manifest, "hub-next_day-44-v1")
    assert labels(night) == ["trust under 4", "trust 4 or more"]
    assert [route_texts(manifest, r) for r in night["routes"]] == [
        ["I sit alone by the fire."],
        ["She tells me about her brother."]]
    assert texts(manifest)[-2:] == ["The hills at last.", "Home again."]


def test_a_chain_on_a_random_draw_is_kept_naming_its_class(
        tmp_path: Path) -> None:
    script = CHAIN_EIGHT.replace(
        """    jump next_day

label next_day:""", """    $ trust = renpy.random.randint(0, 7)
    jump next_day

label next_day:""")
    manifest, ledger = synthetic(tmp_path, script)
    assert hub(ledger)["kept"].endswith("(trust: random)")
    assert "She tells me about her brother." in texts(manifest)


def test_a_counter_no_test_tells_apart_takes_either_value(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, COUNTED)
    # Before: kept, a button testing the count the two roads brought as 2
    # or 1 (visits: resource).
    record = hub(ledger)
    assert "kept" not in record and record["entries"] == 2
    lines = texts(manifest)
    for line in ("Apples and rope at the market.",
                 "A warm fire at the inn.", "The mayor shakes my hand."):
        assert lines.count(line) == 1
    assert lines[-1] == "Over the hills and away."
    assert ledger["coverage"]["unreached"] == 0


def test_a_counter_a_test_tells_apart_stays_as_before(
        tmp_path: Path) -> None:
    # The hall opens at two visits: the long road's count opens it, the
    # short road's does not, so the town stays as before.
    script = COUNTED.replace("visits >= 1 and", "visits >= 2 and")
    manifest, ledger = synthetic(tmp_path, script)
    assert hub(ledger)["kept"].endswith("(visits: resource)")
