# Empty visits and refusals: a house to search room by room. The story
# moves on a chapter counter; rooms with nothing left to show play a
# line of their own, and rooms the story is not ready for turn the
# reader away. The house is a screen shown over a hard pause; each room
# hides it again.

define e = Character("Edda")

image bg hallway = "#4f4a45"
image bg kitchen = "#a3b18a"
image bg study = "#5e503f"
image bg garden = "#588157"
image bg landing = "#3a3a3a"
image bg attic = "#d4a373"

default chapter = 0

screen house():
    add "bg hallway"
    vbox:
        align (0.5, 0.5)
        spacing 12
        textbutton "Kitchen" action Jump("kitchen")
        textbutton "Study" action Jump("study")
        textbutton "Garden" action Jump("garden")
        textbutton "Attic" action Jump("attic")

label start:
    scene bg hallway
    e "Grandmother's house, and a week to clear it."
    e "She said she left something for me. She never said where."
    jump house_hub

label house_hub:
    show screen house
    $ renpy.pause(hard=True)
    jump house_hub

label kitchen:
    hide screen house
    scene bg kitchen
    if chapter == 0:
        e "Her biscuit tin, still on the shelf. There's a key inside."
        e "Too small for a door. A desk, maybe."
        $ chapter = 1
    else:
        e "Just the clock ticking now."
    jump house_hub

label study:
    hide screen house
    scene bg study
    if chapter == 1:
        e "The key fits the desk drawer. A letter, in her hand."
        e "\"The attic, my love. Behind the trunk with the blue lid.\""
        $ chapter = 2
    elif chapter == 0:
        e "The desk drawer is locked. There must be a key somewhere."
    else:
        e "The desk is bare. I've read the letter three times."
    jump house_hub

label garden:
    hide screen house
    scene bg garden
    e "Nothing out here but the wind in the beans."
    jump house_hub

label attic:
    hide screen house
    if chapter < 2:
        scene bg landing
        e "The attic hatch. I'm not ready to go up there yet."
        jump house_hub
    scene bg attic
    e "The trunk with the blue lid. Behind it, a parcel with my name on."
    e "Her recipe book, every page in her writing."
    return
