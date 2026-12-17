"""The simulation by story day (docs/plan.md Phase 68 item 9;
kinetic_extract.simulation).

A screen hub whose picks do not exclude each other, or a dispatcher
label that runs the next scene of a story day, is played from its entry
state: each scene whose gate can hold plays once, a wait (a time slot,
a weekday, a delay) is passed by moving the clock, grind is passed but
for the instances that show new lines, resources are taken as met when
nothing else opens a scene, and the run ends at the way out. Lines no
play shows are dropped by kind (`empty visit`, `refusal`, `repeat`);
a scene no state reaches is unreached as `gate never held`. Each case
converts a free-roam fixture or a synthetic project end to end and
reads the manifest and the build ledger; the walks to the end are
test_simulation_walks.py.
"""

from __future__ import annotations

from pathlib import Path

from test_hubs import (FIXTURES, branch, fixture, hub, labels, route_texts,
                       synthetic, texts)


def say_lines(ledger: dict, kind: str) -> str:
    return ledger["coverage"]["droppedLines"][kind]["game/script.rpy"]


def summary(project: Path, out: Path) -> list[str]:
    from contextlib import redirect_stderr, redirect_stdout
    from io import StringIO

    from kinetic_extract.cli import main as cli_main
    got = StringIO()
    with redirect_stdout(got), redirect_stderr(got):
        assert cli_main([str(project), str(out)]) == 0
    return [line for line in got.getvalue().splitlines()
            if line.startswith(("screen hubs:", "story days:"))]


def test_parallel_chains_interleave_by_day(tmp_path: Path) -> None:
    manifest, ledger = fixture("parallel_chains", tmp_path)
    lines = texts(manifest)
    firsts = [lines.index(line) for line in (
        "You're the new one. You look like you need coffee.",
        "Spot me? The last one dropped the bar on his foot.",
        "I'm painting a mural for the festival. Want to see the sketches?",
        "The mural's done. Come and see it before anyone else does.",
        "Ana showed you the mural first? Of course she did.",
        "I'm carrying the festival banner tomorrow. Help me practise.",
        "Lanterns, the mural, and Bram with the banner almost straight.")]
    assert firsts == sorted(firsts)
    assert "branches" not in manifest
    record = hub(ledger)
    assert record["layout"] == "days"
    sim = record["simulation"]
    assert sim["played"] == 6 and sim["end"] == "way out"
    assert sim["clockMoves"] > 0 and "wait" in sim["passed"]
    # A visit to a chain whose next scene waits for another day shows
    # its "come back later" line: an empty visit.
    assert say_lines(ledger, "empty visit") == "60,94"
    assert ledger["coverage"]["unreached"] == 0


def test_ladder_climbs_step_by_step(tmp_path: Path) -> None:
    manifest, ledger = fixture("ladder", tmp_path)
    lines = texts(manifest)
    assert lines[1:5] == [
        "You're blocking my light. Sit, if you're staying.",
        "What are you fishing for?",
        "Nothing. That's the trick of it.",
        "Back again. Here, hold these chips while I bait the hook."]
    assert lines[-1] == "The wooden fish rides home on the seat beside me."
    step2 = branch(manifest, "menu-pier-41")
    assert labels(step2) == ["Feed the gulls", "Keep the chips safe"]
    record = hub(ledger)
    assert record["layout"] == "days"
    assert [s["labels"] for s in record["simulation"]["steps"]] == [
        ["pier"], ["pier"], ["pier"]]
    # The pier past the last step plays its plain repeat.
    assert say_lines(ledger, "repeat") == "55-56"


def test_grind_keeps_the_shifts_with_new_lines(tmp_path: Path) -> None:
    manifest, ledger = fixture("grind", tmp_path)
    lines = texts(manifest)
    assert lines.count("Plates, coffee, plates, coffee.") == 1
    assert lines.count("Ten more coins in the jar.") == 2
    assert lines.index("Coach party! Everyone on the floor!") < lines.index(
        "One single, the morning train.")
    sim = hub(ledger)["simulation"]
    assert [s["kind"] for s in sim["steps"]] == ["grind", "grind"]
    assert sim["passed"] == {"grind": [{"button": "game/script.rpy:24",
                                         "count": 3}]}
    # The ticket office before the fare is saved: a refusal.
    assert say_lines(ledger, "refusal") == "54"


def test_a_dispatcher_plays_each_day_in_turn(tmp_path: Path) -> None:
    manifest, ledger = fixture("meter", tmp_path)
    days = [b["id"] for b in manifest["branches"]
            if b["id"].startswith("menu-day_")]
    assert days == ["menu-day_1-33", "menu-day_2-46", "menu-day_3-59"]
    (record,) = ledger["hubs"]
    assert record["dispatcher"] is True and record["layout"] == "days"
    assert [s["clock"] for s in record["simulation"]["steps"]] == [
        {"day": 1}, {"day": 2}, {"day": 3}]
    assert ledger["coverage"]["unreached"] == 0


def test_a_pool_of_exclusive_picks_still_reads_by_state(
        tmp_path: Path) -> None:
    # job_board's clock runs on, but its picks exclude each other: the
    # simulation would lose the other picks, so it reads by state.
    _manifest, ledger = fixture("job_board", tmp_path)
    assert hub(ledger)["layout"] == "tree"
    assert "simulation" not in hub(ledger)


WEEK = """\
define e = Character("Eve")
default day = 1
default met = 0
default met_day = 0
default club = False

screen city():
    vbox:
        textbutton "Park" action Jump("park")
        textbutton "Club" action Jump("club")
        textbutton "Sleep" action Jump("sleep")
        if club:
            textbutton "Leave town" action Jump("leave")

label start:
    e "A week in the city."
    jump city

label city:
    call screen city
    jump city

label sleep:
    $ day += 1
    jump city

label park:
    if met == 0:
        $ met = 1
        $ met_day = day
        e "Someone feeds the ducks beside me."
    elif met == 1 and day >= met_day + 2:
        $ met = 2
        e "The duck feeder again, two days on."
    else:
        e "Just pigeons."
    jump city

label club:
    if day % 7 == 5 and met == 2 and not club:
        $ club = True
        e "Friday night, and the duck feeder is the DJ."
    else:
        e "The club is shut."
    jump city

label leave:
    e "Time to go."
    return
"""


def test_waits_for_a_delay_and_a_weekday_move_the_clock(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, WEEK)
    assert texts(manifest) == [
        "A week in the city.", "Someone feeds the ducks beside me.",
        "The duck feeder again, two days on.",
        "Friday night, and the duck feeder is the DJ.", "Time to go."]
    sim = hub(ledger)["simulation"]
    assert [s["clock"]["day"] for s in sim["steps"]] == [1, 3, 5]
    assert sim["passed"] == {"wait": [{"button": "game/script.rpy:11",
                                       "count": 4}]}
    assert sim["clockMoves"] == 4
    assert say_lines(ledger, "empty visit") == "36,44"


CROSS = """\
define e = Character("Eve")
default a = 0
default b = 0
default secret = False

screen hall():
    vbox:
        if a < 3:
            textbutton "Attic" action Jump("attic")
        if b < 2:
            textbutton "Basement" action Jump("basement")
        if secret:
            textbutton "Secret door" action Jump("secret_room")
        if a == 3 and b == 2:
            textbutton "Front door" action Jump("leave")

label start:
    e "An old house."
    jump hall

label hall:
    call screen hall
    jump hall

label attic:
    $ a += 1
    if a == 1:
        e "Attic one."
    elif a == 2:
        e "Attic two."
    else:
        e "Attic three."
    jump hall

label basement:
    if b == 0:
        $ b = 1
        e "Basement one."
    elif a >= 3:
        $ b = 2
        e "Basement two, now the attic is done."
    else:
        e "The basement door sticks."
    jump hall

label secret_room:
    e "A room nobody finds."
    jump hall

label leave:
    e "Out into the rain."
    return
"""


def test_a_cross_chain_gate_waits_for_the_other_chain(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, CROSS)
    lines = texts(manifest)
    assert lines == ["An old house.", "Attic one.", "Basement one.",
                     "Attic two.", "Attic three.",
                     "Basement two, now the attic is done.",
                     "Out into the rain."]
    assert "branches" not in manifest
    assert say_lines(ledger, "refusal") == "43"
    # Nothing sets `secret`: its scene's gate never holds.
    (entry,) = ledger["coverage"]["unreachedLines"]
    assert entry["label"] == "secret_room"
    assert entry["reason"] == "gate never held"
    assert entry["statement"] == "secret"


GRIND_STEP = """\
define e = Character("Eve")
default coins = 0
default bought = False
default price = 30

screen street():
    vbox:
        textbutton "Work" action Jump("work")
        if not bought:
            textbutton "Buy the dress" action Jump("buy")
        if bought:
            textbutton "Go to the party" action Jump("party")

label start:
    e "A party on Saturday, and nothing to wear."
    jump street

label street:
    call screen street
    jump street

label work:
    $ coins += 10
    e "Sorting boxes."
    jump street

label buy:
    if coins < price:
        e "Not enough yet."
        jump street
    $ coins -= price
    $ bought = True
    e "The dress is mine."
    jump street

label party:
    e "Dancing all night."
    return
"""


def test_a_step_only_grind_reaches(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, GRIND_STEP)
    assert texts(manifest) == [
        "A party on Saturday, and nothing to wear.", "Sorting boxes.",
        "The dress is mine.", "Dancing all night."]
    sim = hub(ledger)["simulation"]
    assert [(s["kind"], s["labels"]) for s in sim["steps"]] == [
        ("grind", ["work"]), ("step", ["buy"])]
    assert sim["passed"] == {"grind": [{"button": "game/script.rpy:8",
                                         "count": 2}]}
    assert "resourcesMet" not in sim
    assert say_lines(ledger, "refusal") == "29"


INNER = """\
define e = Character("Eve")
default step = 0
default mood = 0

label start:
    e "Three days by the sea."
    jump next

label next:
    if step == 0:
        jump scene_a
    elif step == 1:
        jump scene_b
    elif step == 2:
        jump scene_c
    jump finale

label scene_a:
    e "The first day."
    $ step += 1
    jump next

label scene_b:
    if mood == 0:
        e "A quiet morning."
        label scene_b_rest:
            e "Tea on the porch."
    $ step += 1
    jump next

label scene_c:
    e "Rain again."
    jump scene_b_rest

label finale:
    e "Home."
    return
"""


def test_a_jump_into_a_block_reads_on_after_it(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, INNER)
    lines = texts(manifest)
    assert lines[:4] == ["Three days by the sea.", "The first day.",
                         "A quiet morning.", "Tea on the porch."]
    assert lines[-3:] == ["Rain again.", "Tea on the porch.", "Home."]
    (record,) = ledger["hubs"]
    assert record["dispatcher"] is True
    assert [s["labels"] for s in record["simulation"]["steps"]] == [
        ["scene_a"], ["scene_b"], ["scene_b_rest", "scene_c"]]
    assert ledger["coverage"]["unreached"] == 0


def test_the_summary_counts_the_story_days(tmp_path: Path) -> None:
    lines = summary(FIXTURES / "parallel_chains", tmp_path / "chains")
    assert lines == [
        "screen hubs: 1: laid out 1 (1 by story day), kept as before 0",
        "story days: 1 hubs and 0 dispatchers played; scenes 6, clock "
        "moves 7; passed wait 7"]
    lines = summary(FIXTURES / "meter", tmp_path / "meter")
    assert lines == ["story days: 0 hubs and 1 dispatchers played; "
                     "scenes 3, clock moves 3"]


def test_the_ways_out_are_one_decision(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, """\
define e = Character("Eve")
default asked = False

screen door():
    vbox:
        if not asked:
            textbutton "Ask the guard" action Jump("ask")
        textbutton "Go left" action Jump("left")
        textbutton "Go right" action Jump("right")

label start:
    e "Two roads."
    jump hall

label hall:
    call screen door

label ask:
    e "Both lead home, he says."
    $ asked = True
    jump hall

label left:
    e "The left road."
    return

label right:
    e "The right road."
    return
""")
    assert texts(manifest)[:2] == ["Two roads.", "Both lead home, he says."]
    (ways,) = manifest["branches"]
    assert labels(ways) == ["Go left", "Go right"]
    assert route_texts(manifest, ways["routes"][1]) == ["The right road."]
    assert hub(ledger)["simulation"]["end"] == "way out"

