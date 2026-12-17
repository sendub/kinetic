# Settings that look like story: a content toggle in the preferences,
# a block that repairs saves from an older version after a load, and a
# gallery that replays a scene, one through the story's own label and
# one through a copy kept for the gallery.

define v = Character("Vale")
define r = Character("Reed")

image bg road = "#8d99ae"
image bg field = "#6a994e"
image bg lake = "#4895ef"

default persistent.show_blood = True
default save_version = 2
default met_reed = False

screen content_options():
    vbox:
        label "Content"
        textbutton "Show blood" action ToggleField(persistent, "show_blood")

screen extras_gallery():
    tag menu
    vbox:
        align (0.5, 0.5)
        spacing 12
        textbutton "The duel" action Replay("duel", scope={"met_reed": False})
        textbutton "The lake" action Replay("lake_replay")
        textbutton "Back" action Return()

label start:
    scene bg road
    v "A stranger on the road, and a sword he keeps touching."
    jump duel

label duel:
    scene bg field
    r "First blood ends it."
    if persistent.show_blood:
        v "His blade opens my sleeve, and the arm under it."
        v "Red runs down to my wrist."
    else:
        v "His blade catches my sleeve and tears it."
    r "Yield?"
    v "Never. But I'll stop."
    if _in_replay:
        "The duel ends here in the gallery."
    $ renpy.end_replay()
    $ met_reed = True
    jump lake

label lake:
    scene bg lake
    r "Here. Wash that arm before it stiffens."
    v "You fight like you're angry at the sword."
    r "I am. It was my father's."
    return

label lake_replay:
    scene bg lake
    r "Here. Wash that arm before it stiffens."
    v "You fight like you're angry at the sword."
    r "I am. It was my father's."
    $ renpy.end_replay()
    return

label after_load:
    if save_version < 2:
        $ met_reed = True
        $ save_version = 2
        "This save is from an older version. The duel is marked as seen."
    return
