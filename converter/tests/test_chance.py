"""Rolls, pools and minigames (docs/plan.md Phase 68 item 11;
kinetic_extract.chance, kinetic_extract.hubs, kinetic_extract.values).

A roll that gates the story takes the outcome that moves it on; a
minigame of chance or skill keeps its win line and drops its losing
outcome as `losing outcome`, reported; a random pool shows each of its
members once, one per day it could be drawn; a cosmetic random value
takes its first. Each case converts a fixture or a synthetic project end
to end and reads the manifest and the build ledger; the walks to the end
are test_chance_walks.py.
"""

from __future__ import annotations

from pathlib import Path

from kinetic_extract import coverage
from kinetic_extract.parser import parse_file
from test_hubs import fixture, synthetic, texts

# A dice roll before a guard: the high roll lets the hero in, the low one
# sends him back to roll again.
ROLL = """\
define r = Character("Rook")
default luck = 0

label start:
    r "The dice decide whether the guard lets me pass."
    $ luck = renpy.random.randint(1, 6)
    if luck >= 4:
        r "Six! He waves me through."
        jump inside
    else:
        r "A one. He turns me away."
        jump start

label inside:
    r "Inside at last."
    return
"""

# An exam of two questions on a screen of signs, each answer given by
# `ui.interact()`: a skip asks again, a wrong answer (said by a label it
# calls) starts the exam over from its first question.
EXAM = """\
define t = Character("Tutor")
define p = Character("Pip")

label start:
    t "Your exam. Pick the right sign each time."
    jump exam

label exam_again:
    t "From the top, then."

label exam:
    t "First: the sign for water."

label exam_q1:
    show screen signs()
    $ answer = ui.interact()
    hide screen signs
    if answer == -1:
        jump exam_q1
    if answer != 2:
        call wrong_sign(answer)
        jump exam_again
    p "Water: two fingers, a wave."
    t "Right. Now the sign for fire."

label exam_q2:
    show screen signs()
    $ answer = ui.interact()
    hide screen signs
    if answer != 5:
        call wrong_sign(answer)
        jump exam_again
    p "Fire: a fist that opens."
    t "You pass."
    return

label wrong_sign(got):
    t "No, that is not it."
    return

screen signs():
    hbox:
        for k in range(6):
            textbutton "Sign [k]" action Return(k * 1)
        textbutton "Skip" action Return(-1)
"""

# The exam as one place of a village the reader walks about by day: the
# world plays once the exam is read with its passing answer.
EXAM_WORLD = """\
define t = Character("Tutor")
define p = Character("Pip")
default day = 1
default passed = False
default baked = False

label start:
    p "A week in the village before the exam."
    jump village

label village:
    call screen village_map

label school:
    if passed:
        t "You passed already. Go home."
        jump village
    t "Your exam. Pick the right sign."

label school_q1:
    show screen signs()
    $ answer = ui.interact()
    hide screen signs
    if answer != 2:
        call wrong_sign
        jump school
    p "Water: two fingers, a wave."
    t "You pass."
    $ passed = True
    jump village

label bakery:
    p "The baker lets me knead the dough."
    $ baked = True
    jump village

label sleep:
    $ day += 1
    jump village

label leave:
    p "With the exam passed and the bread baked, I go home."
    return

label wrong_sign:
    t "No, that is not it."
    return

screen signs():
    hbox:
        for k in range(4):
            textbutton "Sign [k]" action Return(k)

screen village_map():
    vbox:
        textbutton "School" action Jump("school")
        textbutton "Bakery" action Jump("bakery")
        textbutton "Sleep" action Jump("sleep")
        if passed and baked:
            textbutton "Go home" action Jump("leave")
"""

# A topic menu on a screen: each answer has lines of its own and comes
# back to the list. The reader's choice, not a lost round: left as it was.
TOPICS = """\
define t = Character("Tutor")

label start:
    t "Ask me anything."

label ask:
    call screen topics
    if _return == "rain":
        t "Rain comes from the west here."
        jump ask
    if _return == "road":
        t "The road north is closed."
        jump ask
    t "Off you go, then."
    return

screen topics():
    vbox:
        for name in ["rain", "road", "bye"]:
            textbutton name action Return(name)
"""


def losing(ledger: dict) -> dict:
    return ledger["coverage"]["droppedLines"].get(coverage.LOSING_OUTCOME,
                                                  {})


def chance_reports(ledger: dict) -> list[str]:
    return [r["reason"] for r in ledger["report"]
            if "losing outcome dropped" in r["reason"]]


def test_roll_takes_the_outcome_that_moves_the_story_on(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, ROLL)
    assert texts(manifest) == [
        "The dice decide whether the guard lets me pass.",
        "Six! He waves me through.", "Inside at last."]
    assert not manifest.get("branches")
    assert losing(ledger) == {"game/script.rpy": "11"}
    assert chance_reports(ledger) == [
        "roll: losing outcome dropped (else:), the outcome that moves the "
        "story on read"]


def test_exam_keeps_the_right_answers_and_drops_the_wrong_ones(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, EXAM)
    assert texts(manifest) == [
        "Your exam. Pick the right sign each time.",
        "First: the sign for water.", "Water: two fingers, a wave.",
        "Right. Now the sign for fire.", "Fire: a fist that opens.",
        "You pass."]
    assert not manifest.get("branches")
    # "From the top, then." (only the wrong answers come back through it)
    # and the wrong answer's own line.
    assert losing(ledger) == {"game/script.rpy": "9,38"}
    assert len(chance_reports(ledger)) == 3
    assert not ledger["coverage"]["unreachedLines"]


def test_minigame_fixture_keeps_the_win_line(tmp_path: Path) -> None:
    manifest, ledger = fixture("minigame", tmp_path)
    assert texts(manifest) == [
        "Supper's whatever you catch. Wait for the tug, then reel.",
        "No pressure.", "A silver trout, as long as my arm!",
        "Supper, then.", "You can gut it, too. Fair's fair."]
    assert losing(ledger) == {"game/script.rpy": "32-33"}
    assert chance_reports(ledger) == [
        "minigame: losing outcome dropped (the absent else), the outcome "
        "that moves the story on read"]


def test_minigame_over_a_world_lets_the_world_play(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, EXAM_WORLD)
    # The village laid out; the exam's screen is no hub of its own.
    assert [(h["hub"], h.get("kept")) for h in ledger["hubs"]] == [
        ("village", None)]
    story = texts(manifest)
    assert "No, that is not it." not in story
    for line in ("Water: two fingers, a wave.", "You pass.",
                 "The baker lets me knead the dough.",
                 "With the exam passed and the bread baked, I go home."):
        assert line in story
    assert losing(ledger) == {"game/script.rpy": "46"}


def test_a_topic_screen_is_left_to_the_reader(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, TOPICS)
    assert chance_reports(ledger) == []
    assert losing(ledger) == {}
    assert texts(manifest)[0] == "Ask me anything."


# Scenes drawn again and again from several, each drawing the next (a
# pool of kisses), and a chance event that comes back to its place by way
# of other labels: no arm is a lost round, so nothing is dropped.
SCENES_AGAIN = """\
define k = Character("Kit")
default pick = 0
default roll = 0

label start:
    k "We have the evening to ourselves."
    jump kisses

label kisses:
    $ pick = renpy.random.randint(1, 3)
    if pick == 1:
        jump kiss_soft
    if pick == 2:
        jump kiss_long
    if pick == 3:
        jump evening_end

label kiss_soft:
    k "A soft kiss."
    jump kisses

label kiss_long:
    k "A long kiss."
    jump kisses

label evening_end:
    k "Time to walk home."
    jump road

label road:
    $ roll = renpy.random.randint(1, 10)
    if roll > 5:
        jump road_fox

    k "Home at last."
    return

label road_fox:
    k "A fox crosses the road ahead of us."
    jump road_after

label road_after:
    k "It is gone as fast as it came."
    jump road
"""


def test_scenes_drawn_again_and_a_chance_event_are_not_lost_rounds(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, SCENES_AGAIN)
    assert chance_reports(ledger) == []
    assert losing(ledger) == {}
    assert "A soft kiss." in texts(manifest)


# Draws that would keep a scene from the reader: one before a dream that
# returns when it holds, one beside a story value before the stars, and
# one whose arm shows nothing while the other shows an owl. Each draw is
# taken as failing, so every scene is read.
HIDDEN_SCENES = """\
define k = Character("Kit")
default night = 2

label start:
    k "Night falls over the cabin."
    call dream
    call stars
    call owl
    k "Morning comes."
    return

label dream:
    if renpy.random.randint(1, 100) > 30:
        return
    k "I dream of the sea."
    return

label stars:
    if night >= 2 and renpy.random.randint(1, 10) > 3:
        return
    k "I count the stars until I sleep."
    return

label owl:
    if renpy.random.randint(1, 10) > 1:
        pass
    else:
        k "An owl calls from the pines."
    return
"""


def test_a_draw_never_keeps_a_scene_from_the_reader(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, HIDDEN_SCENES)
    assert texts(manifest) == [
        "Night falls over the cabin.", "I dream of the sea.",
        "I count the stars until I sleep.", "An owl calls from the pines.",
        "Morning comes."]
    assert not ledger["coverage"]["unreachedLines"]
    assert losing(ledger) == {}


# Two pictures drawn at random, each with a line: the first is read, the
# other dropped.
PICTURES = """\
define g = Character("Gil")
image room a = "#334455"
image room b = "#554433"

label start:
    g "Morning."
    if renpy.random.randint(1, 2) == 1:
        scene room a
        g "The red curtains are drawn."
    else:
        scene room b
        g "The blue curtains are open."
    g "Later."
    return
"""


def test_a_draw_between_pictures_takes_the_first(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, PICTURES)
    assert texts(manifest) == ["Morning.", "The red curtains are drawn.",
                               "Later."]
    assert not manifest.get("branches")
    assert losing(ledger) == {"game/script.rpy": "12"}
    (report,) = [r for r in ledger["report"]
                 if r["source"] == "game/script.rpy:7"]
    assert report["reason"] == ("roll: its first arm read, the arms after "
                                "it dropped")


# A harbour town's docks: a stranger met once, then met again only by a
# chance roll, which opens the way out.
ENCOUNTER = """\
define m = Character("Mara")
define t = Character("Tobin")
default day = 1
default tobin_step = 0

label start:
    m "A week in the harbour town."
    jump town

label town:
    call screen town_map

label docks:
    if tobin_step == 0:
        t "New in town? I mend nets here."
        $ tobin_step = 1
        jump town
    if tobin_step == 1 and renpy.random.randint(1, 100) <= 13:
        t "You again. Fancy helping with the nets?"
        $ tobin_step = 2
        jump town
    m "Gulls, nets, nobody I know."
    jump town

label sleep:
    $ day += 1
    jump town

label leave:
    m "The ferry leaves at noon. I take it."
    return

screen town_map():
    vbox:
        textbutton "Docks" action Jump("docks")
        textbutton "Sleep" action Jump("sleep")
        if tobin_step >= 2:
            textbutton "Take the ferry" action Jump("leave")
"""

# The harbour town again, Tobin met only when a draw beside a story
# value does not send the walk straight back to the map: the draw is
# taken as failing, in the parser and in the world, so the scene it
# guards is read.
ENCOUNTER_GUARDED = ENCOUNTER.replace(
    """    if tobin_step == 1 and renpy.random.randint(1, 100) <= 13:
""", """    if tobin_step >= 2 or renpy.random.randint(1, 10) > 3:
        jump town
    if tobin_step == 1:
""")

# A shuffle bag: three chores shuffled once, one drawn each morning.
SHUFFLE_BAG = """\
define n = Character("Nell")
default day = 1
default chores = ["sweep", "water", "feed"]
default chore = None

label start:
    n "Three days on my aunt's farm."
    $ renpy.random.shuffle(chores)
    jump morning

label morning:
    if day > 3:
        jump home
    $ chore = chores.pop()
    call expression "chore_" + chore
    $ day += 1
    jump morning

label chore_sweep:
    n "I sweep the barn until the dust settles."
    return

label chore_water:
    n "I carry water to the far field."
    n "My arms ache by noon."
    return

label chore_feed:
    n "The hens crowd round the feed pail."
    return

label home:
    n "The cart takes me home."
    return
"""


def test_an_encounter_chance_happens_the_first_time_it_can(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, ENCOUNTER)
    (record,) = ledger["hubs"]
    assert "kept" not in record
    assert texts(manifest) == [
        "A week in the harbour town.", "New in town? I mend nets here.",
        "You again. Fancy helping with the nets?",
        "The ferry leaves at noon. I take it."]
    parsed = parse_file(ENCOUNTER, "game/script.rpy")
    (report,) = [r for r in parsed.reports
                 if r.source == "game/script.rpy:18"]
    assert report.reason == ("roll: a draw taken as holding the first "
                             "time the rest of its test does")


def test_a_roll_guarding_a_world_scene_lets_the_scene_play(
        tmp_path: Path) -> None:
    assert "randint(1, 10) > 3" in ENCOUNTER_GUARDED
    manifest, ledger = synthetic(tmp_path, ENCOUNTER_GUARDED)
    (record,) = ledger["hubs"]
    assert "kept" not in record
    assert texts(manifest) == [
        "A week in the harbour town.", "New in town? I mend nets here.",
        "You again. Fancy helping with the nets?",
        "The ferry leaves at noon. I take it."]


def test_a_shuffle_bag_draws_each_member_once_by_day(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, SHUFFLE_BAG)
    (record,) = ledger["hubs"]
    assert record.get("dispatcher") and "kept" not in record
    # A shuffle leaves the written order; `pop()` takes the last.
    assert texts(manifest) == [
        "Three days on my aunt's farm.",
        "The hens crowd round the feed pail.",
        "I carry water to the far field.", "My arms ache by noon.",
        "I sweep the barn until the dust settles.",
        "The cart takes me home."]
    assert ledger["coverage"]["placed"] == 6


def test_random_pool_fixture_draws_each_tale_once(tmp_path: Path) -> None:
    manifest, ledger = fixture("random_pool", tmp_path)
    (record,) = ledger["hubs"]
    assert record.get("dispatcher") and "kept" not in record
    assert record["simulation"]["played"] == 3
    story = texts(manifest)
    assert story[:2] == ["Three nights at the inn while the road is mended.",
                         "The fiddler in the corner plays a waltz."]
    sailor = story.index(
        "Did I ever tell you about the whale that followed us home?")
    baker = story.index(
        "My grandmother baked a loaf so big they had to widen the door.")
    twins = story.index(
        "We swapped places for a whole year and nobody noticed.")
    assert sailor < baker < twins
    assert len(story) == 12
    assert not manifest.get("branches")
