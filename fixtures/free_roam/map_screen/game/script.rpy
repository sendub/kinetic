# A town map the story calls as a screen. Its buttons go straight to
# labels: an imagebutton that jumps, a textbutton that calls, one that
# returns a value the script tests, and one that sets a variable and
# returns. The lighthouse stays greyed out until every errand is done.

define n = Character("Nell")
define b = Character("Baker")
define l = Character("Librarian")
define h = Character("Harbourmaster")

image bg room = "#3b3f58"
image bg map = "#2f5d50"
image bg bakery = "#c7955a"
image bg library = "#6b4f3a"
image bg harbour = "#3f6f8f"
image bg lighthouse = "#d8d2b0"

default visited_bakery = False
default visited_library = False
default visited_harbour = False
default destination = None

screen town_map():
    add "bg map"
    vbox:
        xalign 0.5
        yalign 0.5
        spacing 16
        if not visited_bakery:
            imagebutton:
                idle "bg bakery"
                hover "bg bakery"
                action Jump("bakery")
        if not visited_library:
            textbutton "Library" action Call("library")
        if not visited_harbour:
            textbutton "Harbour" action Return("harbour")
        textbutton "Lighthouse":
            action [SetVariable("destination", "lighthouse"), Return()]
            sensitive (visited_bakery and visited_library and visited_harbour)
        textbutton "Wait a while" action Jump("town")

label start:
    scene bg room
    n "The ferry leaves at sunset. Until then the whole town is mine."
    n "Three errands first, then the lighthouse."
    jump town

label town:
    call screen town_map
    if _return == "harbour":
        jump harbour
    elif destination == "lighthouse":
        jump lighthouse
    jump town

label bakery:
    scene bg bakery
    b "Two loaves for the keeper, as always?"
    n "And one for the road."
    b "Mind the crust. It bites back."
    $ visited_bakery = True
    jump town

label library:
    scene bg library
    l "The tide tables you asked for. Bring them back dry."
    n "I'll do my best."
    $ visited_library = True
    return

label harbour:
    scene bg harbour
    h "The ferry's running late. Sunset, maybe later."
    n "Then I've time for one more stop."
    $ visited_harbour = True
    jump town

label lighthouse:
    scene bg lighthouse
    n "Bread, tide tables, and news of the ferry."
    n "The keeper waves from the top of the stairs."
    "The lamp turns, and the town goes gold below."
    return
