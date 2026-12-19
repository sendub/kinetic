"""Worlds entered at several points of the story (docs/plan.md Phase 68
item 9c; kinetic_extract.arrivals, kinetic_extract.hubs).

A free-roam world the story enters from several places is played by
story day once per state its ways in carry, each from the values the
story brings there: what the earlier story set, worked out along it
(kinetic_extract.arrivals), where before a value the world changes had to
be set again by a literal `$` line just before every way in. A computed
`jump expression` into the world is a way in where those values name one
of its labels. Each case converts a synthetic project end to end and
reads the manifest and the build ledger; the walks to the end are
test_simulation_arrivals_walks.py.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from test_hubs import branch, hub, route_texts, synthetic, texts

from kinetic_extract import arrivals as arrivals_mod

# A town the story comes to from two platforms: the early train leaves
# the day as it was, the late one sets it on and the stranger met. Each
# way in jumps from a label of its own, with no `$` line before it.
TWICE = """\
define e = Character("Eve")
default day = 1
default met = 0

screen town():
    vbox:
        textbutton "Park" action Jump("park")
        textbutton "Sleep" action Jump("sleep")
        if met == 2:
            textbutton "Leave" action Jump("leave")

label start:
    e "Arrival."
    menu:
        "Come early":
            $ day = 1
            e "The first train."
            jump early
        "Come late":
            $ day = 3
            $ met = 1
            e "The last train."
            jump late

label early:
    e "Dawn on the platform."
    jump town

label late:
    e "Dusk on the platform."
    jump town

label town:
    call screen town

label sleep:
    $ day += 1
    jump town

label park:
    if met == 0:
        $ met = 1
        e "A stranger on the bench."
    elif met == 1 and day >= 2:
        $ met = 2
        e "The stranger again."
    else:
        e "Nobody."
    jump town

label leave:
    e "Off we go."
    return
"""

# The story comes to the town's morning by a computed name, set before
# a line of its own.
COMPUTED = """\
define e = Character("Eve")
default day = 1
default met = 0
default where = "home"

screen town():
    vbox:
        textbutton "Park" action Jump("park")
        textbutton "Sleep" action Jump("sleep")
        if met == 2:
            textbutton "Leave" action Jump("leave")

label start:
    e "Arrival."
    $ where = "morning"
    e "The bus stops."
    jump expression where

label home:
    e "Home already."
    return

label morning:
    e "Another morning."
    jump town

label town:
    call screen town

label sleep:
    $ day += 1
    jump morning

label park:
    if met == 0 and day == 1:
        $ met = 1
        e "A stranger on the bench."
    elif met == 1 and day >= 2:
        $ met = 2
        e "The stranger again."
    else:
        e "Nobody."
    jump town

label leave:
    e "Off we go."
    return
"""

# The computed name is the reader's pick: the converter cannot tell
# where the story goes.
COMPUTED_PICKED = COMPUTED.replace("""    $ where = "morning"
""", """    menu:
        "Stay":
            $ where = "morning"
        "Go home":
            $ where = "home"
""")

# A town the story enters at the prologue's end and from a label nothing
# in the script leads to (a test menu).
NEVER_TAKEN = """\
define e = Character("Eve")
default day = 1
default met = 0

screen town():
    vbox:
        textbutton "Park" action Jump("park")
        textbutton "Sleep" action Jump("sleep")
        if met == 2:
            textbutton "Leave" action Jump("leave")

label start:
    e "Arrival."
    jump prologue_end

label prologue_end:
    e "The station clock strikes six."
    jump town

label test_menu:
    $ met = 1
    jump town

label town:
    call screen town

label sleep:
    $ day += 1
    jump town

label park:
    if met == 0:
        $ met = 1
        e "A stranger on the bench."
    elif met == 1 and day >= 2:
        $ met = 2
        e "The stranger again."
    else:
        e "Nobody."
    jump town

label leave:
    e "Off we go."
    return
"""

# A dispatcher the story comes to from two places, one with the first
# day already spent on the pier.
DISPATCHER_TWICE = """\
define e = Character("Eve")
default step = 0

label start:
    e "Three days by the sea."
    menu:
        "Walk the pier first":
            $ step = 1
            e "Gulls over the pier."
            jump pier_end
        "Go straight in":
            jump arrive

label pier_end:
    e "Back to the guest house, late."
    jump new_day

label arrive:
    e "The guest house."
    jump new_day

label new_day:
    scene black
    if step == 0:
        jump scene_a
    elif step == 1:
        jump scene_b
    jump finale

label scene_a:
    e "The first day."
    $ step += 1
    jump new_day

label scene_b:
    e "The second day."
    $ step += 1
    jump new_day

label finale:
    e "Home."
    return
"""


def played(ledger: dict) -> dict:
    record = hub(ledger)
    assert record["layout"] == "days", record
    return record


def test_a_world_entered_twice_plays_each_from_its_own_values(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, TWICE)
    record = played(ledger)
    assert record["entries"] == 2
    assert record["tracked"] == ["day", "met"]
    (train,) = manifest["branches"]
    early, late = train["routes"]
    # The early train meets the stranger, sleeps and meets him again; the
    # late one, the stranger met and the day on, meets him again at once.
    assert route_texts(manifest, early) == [
        "The first train.", "Dawn on the platform.",
        "A stranger on the bench.", "The stranger again."]
    assert route_texts(manifest, late) == [
        "The last train.", "Dusk on the platform.", "The stranger again."]
    assert texts(manifest)[-1] == "Off we go."
    assert ledger["coverage"]["unreached"] == 0


def test_a_computed_jump_into_the_world_is_a_way_in(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, COMPUTED)
    record = played(ledger)
    assert record["entersAt"] == ["morning"]
    assert texts(manifest) == [
        "Arrival.", "The bus stops.", "Another morning.",
        "A stranger on the bench.", "The stranger again.", "Off we go."]
    # The jump goes to the layout: no candidate of it is read.
    assert "Home already." not in texts(manifest)


def test_a_computed_jump_the_reader_picks_keeps_the_world(
        tmp_path: Path) -> None:
    _manifest, ledger = synthetic(tmp_path, COMPUTED_PICKED)
    (record,) = [r for r in ledger["hubs"] if "kept" in r]
    assert record["kept"] == ("a computed jump, or an if arm's call, leads "
                              "into it at game/script.rpy:21")


def test_a_way_in_the_story_never_takes_is_no_way_in(
        tmp_path: Path) -> None:
    # Nothing the converter reads leads to the test menu (Phase 68 item
    # 14): it brings no values and keeps nothing, the world played from
    # the way the story takes. Before, the world was kept (it is entered
    # from 2 places, and day, ... which the story's flow does not reach).
    manifest, ledger = synthetic(tmp_path, NEVER_TAKEN)
    record = hub(ledger)
    assert record["layout"] == "days" and record["entries"] == 1
    assert texts(manifest) == [
        "Arrival.", "The station clock strikes six.",
        "A stranger on the bench.", "The stranger again.", "Off we go."]


def test_a_way_in_an_unresolved_computed_jump_may_take_keeps_the_world(
        tmp_path: Path) -> None:
    # A computed jump the converter cannot resolve may lead to the test
    # menu: what it brings there is not known, so the world stays.
    script = NEVER_TAKEN.replace(
        'label start:\n    e "Arrival."\n',
        'label start:\n    e "Arrival."\n    if day > 5:\n'
        '        jump expression "test_" + menu_name\n')
    manifest, ledger = synthetic(tmp_path, script)
    assert hub(ledger)["kept"].startswith(
        "it is entered from 2 places, and day, which it reads, is not "
        "known at the way in at game/script.rpy:")
    assert "Nobody." in texts(manifest)


def test_a_way_in_whose_value_the_reader_picked_plays_it_per_value(
        tmp_path: Path) -> None:
    script = TWICE.replace("""            $ day = 3
            $ met = 1
""", """            $ day = 3
            menu:
                "Wave at him":
                    $ met = 1
                "Look away":
                    pass
""")
    manifest, ledger = synthetic(tmp_path, script)
    # Whether the stranger was met is the reader's pick on the late
    # train: the town is played once per value, the versions merged
    # (docs/plan.md Phase 68 item 10). Only the version that looked away
    # meets him first; both meet him again.
    record = hub(ledger)
    assert record["versions"]["values"] == [{"met": 0}, {"met": 1}]
    met = branch(manifest, "hub-town-38-v1")
    first, _other = met["routes"]
    assert route_texts(manifest, first) == ["A stranger on the bench."]
    lines = texts(manifest)
    assert lines.count("The stranger again.") == 2
    assert lines[-1] == "Off we go."
    assert ledger["coverage"]["unreached"] == 0


def test_a_way_in_whose_value_the_story_does_not_tell_keeps_the_world(
        tmp_path: Path) -> None:
    script = TWICE.replace("""            $ day = 3
            $ met = 1
""", """            $ day = 3
            $ met = renpy.random.randint(0, 1)
""")
    manifest, ledger = synthetic(tmp_path, script)
    # Whether the stranger was met is drawn at random on the late train:
    # the town stays as before (Phase 68 item 11).
    assert hub(ledger)["kept"] == (
        "button at game/script.rpy:10: its test (met == 2) reads a value "
        "the converter does not know (met: random)")
    assert "Dusk on the platform." in texts(manifest)


def test_a_dispatcher_entered_twice(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, DISPATCHER_TWICE)
    record = played(ledger)
    assert record["dispatcher"] is True and record["entries"] == 2
    pier = branch(manifest, "menu-start-6")
    first, straight = pier["routes"]
    assert route_texts(manifest, first) == [
        "Gulls over the pier.", "Back to the guest house, late.",
        "The second day."]
    assert route_texts(manifest, straight) == [
        "The guest house.", "The first day.", "The second day."]
    assert texts(manifest)[-1] == "Home."


# A world laid out by story day, then a computed jump the converter
# cannot resolve: the world's labels, named by the screen's actions, are
# no candidates of it.
AFTER_A_COMPUTED_JUMP = """\
define e = Character("Eve")
default met = 0
default day = 1

screen town():
    vbox:
        textbutton "Park" action Jump("park")
        textbutton "Sleep" action Jump("sleep")
        if met == 2:
            textbutton "Leave" action Jump("leave")

label start:
    e "Arrival."
    jump town

label town:
    call screen town

label sleep:
    $ day += 1
    jump town

label park:
    if met == 0:
        $ met = 1
        e "A stranger on the bench."
    elif met == 1 and day >= 2:
        $ met = 2
        e "The stranger again."
    else:
        e "Nobody."
    jump town

label leave:
    e "Off we go."
    jump expression pick_next()
"""


def test_a_laid_out_world_is_no_candidate_of_a_computed_jump(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, AFTER_A_COMPUTED_JUMP)
    played(ledger)
    assert texts(manifest) == ["Arrival.", "A stranger on the bench.",
                               "The stranger again.", "Off we go."]


# The two platforms each come by a stop at the ticket office, a label
# called from both.
TWICE_CALLED = TWICE.replace("""label early:
    e "Dawn on the platform.\"""", """label ticket:
    e "Tickets, please."
    return

label early:
    call ticket
    e "Dawn on the platform.\"""").replace("""label late:
    e "Dusk on the platform.\"""", """label late:
    call ticket
    e "Dusk on the platform.\"""")


@pytest.mark.parametrize("each_call", [True, False])
def test_calls_on_the_way_in_are_walked_each_or_together(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        each_call: bool) -> None:
    # A story too large to walk each call on its own walks a label's
    # calls together: the values the ticket office leaves are met, and
    # here it sets none.
    if not each_call:
        monkeypatch.setattr(arrivals_mod, "CALLS_WORK_MAX", 0)
    manifest, ledger = synthetic(tmp_path, TWICE_CALLED)
    assert played(ledger)["entries"] == 2
    (train,) = manifest["branches"]
    early, late = train["routes"]
    assert route_texts(manifest, late)[-2:] == [
        "Dusk on the platform.", "The stranger again."]
    assert route_texts(manifest, early)[-3:] == [
        "Dawn on the platform.", "A stranger on the bench.",
        "The stranger again."]
