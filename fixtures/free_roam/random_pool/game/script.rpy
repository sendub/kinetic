# A random pool: three nights at an inn, and each night a regular tells
# a tale drawn at random from those not yet told. The fiddler's tune is
# a random choice that changes nothing.

define w = Character("Wren")
define s = Character("Old sailor")
define b = Character("Baker")
define t = Character("The twins")

image bg inn = "#5d4037"
image bg taproom = "#795548"
image bg road = "#a1887f"

default day = 1
default tales_left = ["tale_sailor", "tale_baker", "tale_twins"]
default tale = None
default song = None

label start:
    scene bg inn
    w "Three nights at the inn while the road is mended."
    $ song = renpy.random.choice(["a waltz", "a sea shanty", "something slow"])
    "The fiddler in the corner plays [song]."
    jump evening

label evening:
    if day > 3:
        jump road_open
    scene bg taproom with dissolve
    $ tale = renpy.random.choice(tales_left)
    $ tales_left.remove(tale)
    call expression tale
    $ day += 1
    jump evening

label tale_sailor:
    s "Did I ever tell you about the whale that followed us home?"
    s "Three weeks it swam beside the boat. Then it waved."
    w "Whales don't wave."
    s "This one did."
    return

label tale_baker:
    b "My grandmother baked a loaf so big they had to widen the door."
    w "And did they eat it?"
    b "The whole village, for a week."
    return

label tale_twins:
    t "We swapped places for a whole year and nobody noticed."
    t "Not even us, in the end."
    return

label road_open:
    scene bg road
    w "The road is mended. I take the three tales with me."
    return
