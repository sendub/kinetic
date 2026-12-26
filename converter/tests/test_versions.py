"""Free-roam worlds played once per value the reader picked, the
versions merged into one story (docs/plan.md Phase 68 item 10;
kinetic_extract.versions; docs/extracting.md, "Decisions in the unfolded
story").

A world that reads a global switch, or a value its ways in bring as the
reader picked it, is played once per value; what every version plays in
the same order is laid out once, what only some play is a decision
following the menu that set the value, each route's `when` its versions,
the others passing it. A choice screen's button offered only on such a
value is a conditional choice worded by its condition. Each case
converts the switches fixture or a synthetic project end to end and
reads the manifest and the build ledger; the walks to the end are
test_versions_walks.py.
"""

from __future__ import annotations

from pathlib import Path

from test_hubs import branch, fixture, hub, labels, route_texts, synthetic, texts


# A three-way switch picked before the harbour: the market's badge and
# note lines are the guild's and the smugglers', each side has a place of
# its own on the second day, the tavern is the guild's and the smugglers'
# third day, and every side sails.
THREE_WAY = """\
define c = Character("Cass")
default side = None
default progress = 0

screen harbour():
    vbox:
        if progress == 0:
            textbutton "Market" action Jump("market")
        if progress == 1 and side == "guild":
            textbutton "Guild hall" action Jump("guild_hall")
        if progress == 1 and side == "smugglers":
            textbutton "Night docks" action Jump("night_docks")
        if progress == 1 and side == "crown":
            textbutton "Palace" action Jump("palace")
        if progress == 2 and side != "crown":
            textbutton "Tavern" action Jump("tavern")
        if progress == 3 or progress == 2 and side == "crown":
            textbutton "Set sail" action Jump("set_sail")

label start:
    c "Three offers, and I can take one."
    menu:
        "The guild":
            $ side = "guild"
        "The smugglers":
            $ side = "smugglers"
        "The crown":
            $ side = "crown"
    jump harbour

label harbour:
    call screen harbour
    jump harbour

label market:
    c "Fish and rope at the market."
    if side == "guild":
        c "The stallholders nod at my badge."
    elif side == "smugglers":
        c "A stallholder slips me a note."
    c "I buy a coil of rope."
    $ progress = 1
    jump harbour

label guild_hall:
    c "I count crates for the guild."
    $ progress = 2
    jump harbour

label night_docks:
    c "I carry crates for the smugglers."
    $ progress = 2
    jump harbour

label palace:
    c "The crown's clerk hands me a sealed letter."
    $ progress = 2
    jump harbour

label tavern:
    c "The tavern hears every rumour first."
    $ progress = 3
    jump harbour

label set_sail:
    c "The harbour shrinks behind us."
    return
"""

# Two roads into a village that visit the same two places in opposite
# orders: the mill is laid out once, the well in each road's place.
ORDERED = """\
define c = Character("Cass")
default side = None
default seen_mill = False
default seen_well = False

screen village():
    vbox:
        if not seen_mill and (side == "north" or seen_well):
            textbutton "Mill" action Jump("mill")
        if not seen_well and (side == "south" or seen_mill):
            textbutton "Well" action Jump("well")
        if seen_mill and seen_well:
            textbutton "Leave" action Jump("leave")

label start:
    c "Which road into the village?"
    menu:
        "The north road":
            $ side = "north"
        "The south road":
            $ side = "south"
    jump village

label village:
    call screen village
    jump village

label mill:
    c "The mill wheel creaks."
    $ seen_mill = True
    jump village

label well:
    c "The well is deep and cold."
    $ seen_well = True
    jump village

label leave:
    c "On to the next village."
    return
"""

# A dispatcher whose day's scene is named by the holiday the reader
# picked: the way into each day reads the pick.
DISPATCHER_PICKED = """\
define c = Character("Cass")
default route = "sea"
default day = 1

label start:
    c "Sea or hills for the holiday?"
    menu:
        "The sea":
            $ route = "sea"
        "The hills":
            $ route = "hills"
    jump next_day

label next_day:
    if day > 2:
        jump home
    jump expression route + "_%d" % day

label sea_1:
    c "Sand in everything."
    $ day += 1
    jump next_day

label sea_2:
    c "A storm over the water."
    $ day += 1
    jump next_day

label hills_1:
    c "Sheep on every path."
    $ day += 1
    jump next_day

label hills_2:
    c "Fog on the top."
    $ day += 1
    jump next_day

label home:
    c "Home again."
    return
"""

# A screen of ways out the story does not come back to, one button
# offered only when the reader climbed the wall.
GATED = """\
define c = Character("Cass")
default brave = False

screen shops():
    vbox:
        textbutton "Bakery" action Jump("bakery")
        if brave:
            textbutton "Dark alley" action Jump("alley")

label start:
    c "A long walk into town."
    menu:
        "Climb the old wall":
            $ brave = True
            c "Over the wall."
        "Take the gate":
            c "Through the gate."
    jump town

label town:
    c "Where now?"
    call screen shops

label bakery:
    c "Warm bread."
    jump home

label alley:
    c "Footsteps behind me."
    jump home

label home:
    c "Home at last."
    return
"""


def follows(manifest: dict, branch_id: str) -> list[tuple[str, list[str]]]:
    """Each route of the decision: its label and its `when`."""
    return [(r["label"], r.get("when", []))
            for r in branch(manifest, branch_id)["routes"]]


def test_switches_lays_out_each_side_from_its_pick(tmp_path: Path) -> None:
    manifest, ledger = fixture("switches", tmp_path)
    # The opening menu sets the global switch; the port is played once
    # per side and merged: the market's first line once, then one
    # decision following the opening menu, the side's market line and
    # its place in each route (EXPECTED.md).
    record = hub(ledger)
    assert record["layout"] == "days"
    assert record["versions"] == {
        "names": ["side"],
        "values": [{"side": "guild"}, {"side": "smugglers"}],
        "decisions": 1}
    side = branch(manifest, "hub-port-56-v1")
    assert side["follows"] == "menu-start-46"
    guild, smugglers = side["routes"]
    assert guild["when"] == ["Swear-to-the-guild-1"]
    assert smugglers["when"] == ["Take-the-smugglers-coin-2"]
    # Each route: the side's market line, then its place's two lines.
    assert len(route_texts(manifest, guild)) == 3
    assert len(route_texts(manifest, smugglers)) == 3
    assert route_texts(manifest, guild)[0].startswith(
        "The stallholders nod")
    assert route_texts(manifest, smugglers)[0].startswith(
        "A stallholder slips me a note")
    # Tamsin's arc, the local switch, follows her first scene's menu; the
    # sailing's chain on the global switch follows the opening menu.
    assert branch(manifest, "if-tamsin_2-98")["follows"] == \
        "menu-tamsin_1-86"
    assert branch(manifest, "if-set_sail-109")["follows"] == \
        "menu-start-46"
    assert len(manifest["branches"]) == 5
    assert ledger["coverage"]["placed"] == 20
    assert ledger["coverage"]["dropped"] == 0
    assert ledger["coverage"]["unreached"] == 0


def test_a_three_way_switch(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, THREE_WAY)
    assert hub(ledger)["versions"]["values"] == [
        {"side": "guild"}, {"side": "smugglers"}, {"side": "crown"}]
    lines = texts(manifest)
    # Shared parts once, in the order every side plays them.
    for line in ("Fish and rope at the market.", "I buy a coil of rope.",
                 "The harbour shrinks behind us."):
        assert lines.count(line) == 1
    # The market's lines for two sides: the crown passes at continueAt.
    market = branch(manifest, "hub-harbour-32-v1")
    assert market["follows"] == "menu-start-22"
    assert follows(manifest, "hub-harbour-32-v1") == [
        ("If you chose: The guild", ["The-guild-1"]),
        ("If you chose: The smugglers", ["The-smugglers-2"])]
    assert route_texts(manifest, market["routes"][0]) == [
        "The stallholders nod at my badge."]
    # Each side's own second day: one decision of three routes.
    assert follows(manifest, "hub-harbour-32-v2") == [
        ("If you chose: The guild", ["The-guild-1"]),
        ("If you chose: The smugglers", ["The-smugglers-2"]),
        ("If you chose: The crown", ["The-crown-3"])]
    assert [route_texts(manifest, r) for r in
            branch(manifest, "hub-harbour-32-v2")["routes"]] == [
        ["I count crates for the guild."],
        ["I carry crates for the smugglers."],
        ["The crown's clerk hands me a sealed letter."]]
    # The tavern is two sides' third day, the crown sailing at once.
    third = branch(manifest, "hub-harbour-32-v3")
    assert follows(manifest, "hub-harbour-32-v3") == [
        ("If you chose: The guild or The smugglers",
         ["The-guild-1", "The-smugglers-2"]),
        ("If you chose: The crown", ["The-crown-3"])]
    assert route_texts(manifest, third["routes"][0]) == [
        "The tavern hears every rumour first."]
    assert ledger["coverage"]["placed"] == 10
    assert ledger["coverage"]["unreached"] == 0


def test_versions_that_order_a_scene_differently(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, ORDERED)
    lines = texts(manifest)
    # The mill once; the well before it for the south road, in that road's
    # own route, as nothing is said between (docs/plan.md Phase 69 item 6);
    # after it for the north, a route of a decision following the road.
    assert lines.count("The mill wheel creaks.") == 1
    assert lines.count("The well is deep and cold.") == 2
    road = branch(manifest, "menu-start-17")
    after = branch(manifest, "hub-village-25-v2")
    assert [route_texts(manifest, r) for r in road["routes"]] == [
        ["The north road"], ["The well is deep and cold."]]
    assert len(manifest["branches"]) == 2
    assert labels(after) == ["If you chose: The north road",
                             "If you chose: The south road"]
    assert route_texts(manifest, after["routes"][0]) == [
        "The well is deep and cold."]
    assert after["follows"] == road["id"]
    assert lines[-1] == "On to the next village."
    assert ledger["coverage"]["placed"] == 4
    assert ledger["coverage"]["unreached"] == 0


def test_a_world_entered_with_a_reader_picked_value(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, DISPATCHER_PICKED)
    # The way into each day jumps to the holiday the reader picked: the
    # dispatcher is played once per holiday, each in that holiday's route,
    # straight after the menu (docs/plan.md Phase 69 item 6).
    record = hub(ledger)
    assert record["dispatcher"] is True and record["layout"] == "days"
    assert record["versions"]["values"] == [
        {"route": "sea"}, {"route": "hills"}]
    (holiday,) = manifest["branches"]
    assert holiday["id"] == "menu-start-7"
    assert [route_texts(manifest, r) for r in holiday["routes"]] == [
        ["Sand in everything.", "A storm over the water."],
        ["Sheep on every path.", "Fog on the top."]]
    assert texts(manifest)[-1] == "Home again."
    assert ledger["coverage"]["placed"] == 6
    assert ledger["coverage"]["unreached"] == 0


def test_a_choice_screen_button_on_the_reader_s_pick(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, GATED)
    # The alley's button is offered only when the reader climbed the wall:
    # a conditional choice of the screen's decision, labelled with its
    # condition as a menu's `if` choice is. Before, the screen was kept
    # and its ways out read one after another.
    record = hub(ledger)
    assert record["layout"] == "choice" and "kept" not in record
    assert labels(branch(manifest, "hub-town-22")) == [
        "Bakery", "Dark alley (If you chose: Climb the old wall)"]
    assert texts(manifest)[-1] == "Home at last."
    assert ledger["coverage"]["unreached"] == 0


def test_a_choice_screen_button_on_a_value_the_story_sets_is_kept(
        tmp_path: Path) -> None:
    # The same screen, the alley's flag set by the game's own code, not
    # by the reader's choice: offered wherever the screen stands, its
    # route could bring a later scene forward, so the screen stays as
    # before.
    script = GATED.replace("            $ brave = True",
                           "            $ brave = renpy.store.check_wall()")
    manifest, ledger = synthetic(tmp_path, script)
    assert hub(ledger)["kept"] == (
        "button at game/script.rpy:8: its test (brave) reads a value the "
        "converter does not know (brave: progress)")
    assert "Footsteps behind me." in texts(manifest)
