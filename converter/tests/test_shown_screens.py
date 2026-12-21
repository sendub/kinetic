"""A shown screen's buttons read after the story goes on past it
(docs/plan.md Phase 68 item 15b; kinetic_extract.flow; docs/extracting.md,
"Screen hubs").

A `show screen` does not wait: the story goes on past it at once, and
its buttons are a way the reader may take later. Item 14 read the buttons
of screens shown with arguments (a door button given the label it opens),
and the walk read a shown screen's buttons first, as for a `call screen`:
the door's scene came before the menu shown with it, so a choice of that
menu opening the same door rejoined content read and the menus stayed
linear, their lines read in a row.

Each case converts a synthetic project and reads the manifest; the walks
to the end are test_shown_screens_walks.py.
"""

from __future__ import annotations

from pathlib import Path

from test_hubs import labels, synthetic, texts

# A door button shown with arguments before a menu, one of whose choices
# opens the same door by waiting on the button.
DOOR = """\
define c = Character("Cass")
define d = Character("Dee")

screen door_button(jump_place):
    imagebutton:
        idle "door.png"
        action [Hide("door_button"), If(jump_place == None, Return(1), Jump(jump_place))]

label start:
    c "Someone knocks at the door."
    show screen door_button("open_door")
    menu:
        "Who's there?":
            c "Who's there?"
            d "A friend of your sister's."
            menu:
                "One moment":
                    c "One moment."
                    call screen door_button("open_door")
                "Go away!":
                    c "Go away!"
                    d "Fine, I'll come back later."
                    jump alone
        "Stay quiet":
            c "I keep still and wait."
            jump alone

label open_door:
    c "I open the door."
    d "Hello there."
    jump alone

label alone:
    c "The evening goes on."
    return
"""

# A shown button to a scene no choice of the menu after it leads to: its
# lines are still read, after the story the menu goes on to.
PHONE = """\
define c = Character("Cass")
define m = Character("Mia")

screen phone_button():
    imagebutton:
        idle "phone.png"
        action Jump("phone_call")

label start:
    c "The bus is late again."
    show screen phone_button
    menu:
        "Wait for it":
            c "I wait at the stop."
        "Walk home":
            c "I start walking."
    c "Either way, I get home."
    jump bed

label phone_call:
    hide screen phone_button
    m "Hey, where are you?"
    c "On my way."
    jump bed

label bed:
    c "I fall asleep at once."
    return
"""


def _menus(manifest: dict) -> list[dict]:
    return [b for b in manifest.get("branches", [])
            if b["id"].startswith("menu-")]


def test_a_door_shown_with_a_menu_keeps_its_decisions(tmp_path: Path
                                                      ) -> None:
    # Before: both menus linear (`choice 1 ("One moment") rejoins content
    # read at ...`), the door's scene read before the menu.
    manifest, _ledger = synthetic(tmp_path, DOOR)
    assert sorted(labels(b) for b in _menus(manifest)) == [
        ["One moment", "Go away!"], ["Who's there?", "Stay quiet"]]
    story = texts(manifest)
    for line in ("Someone knocks at the door.", "Who's there?",
                 "One moment.", "I open the door.", "Hello there.",
                 "Go away!", "I keep still and wait.",
                 "The evening goes on."):
        assert story.count(line) == 1, line
    # The door opens after the choice that opens it, not before the menu.
    assert story.index("One moment.") < story.index("I open the door.")
    assert story.index("Someone knocks at the door.") \
        < story.index("Who's there?") < story.index("I open the door.")


def test_a_shown_button_no_choice_takes_keeps_its_lines(tmp_path: Path
                                                        ) -> None:
    manifest, _ledger = synthetic(tmp_path, PHONE)
    (menu,) = _menus(manifest)
    assert labels(menu) == ["Wait for it", "Walk home"]
    story = texts(manifest)
    for line in ("The bus is late again.", "I wait at the stop.",
                 "I start walking.", "Either way, I get home.",
                 "Hey, where are you?", "On my way.",
                 "I fall asleep at once."):
        assert story.count(line) == 1, line
    # The story goes on past the button first.
    assert story.index("The bus is late again.") \
        < story.index("I wait at the stop.") \
        < story.index("Hey, where are you?")
