# Orrin Light, a small free-roam game: the demo of what the converter
# makes of one (fixtures/build_island_demo.py; docs/extracting.md,
# "Free-roam games"). It plays in Ren'Py as written. Mara, an engineer of
# 34, comes to an island to mend its lighthouse lamp; everybody she meets
# is an adult too.
#
# The forms it holds, in the order the story meets them:
# - a set of people to talk to, in any order, before the way on opens
#   (label deck);
# - a menu whose pick changes later scenes (lodging);
# - a map of places the story comes back to (label island), on a clock of
#   days and two parts of a day, with two people's scenes, each a step at
#   a time; an odd job that pays; a shut cafe, a quiet harbour and a
#   locked door for the visits that move nothing on;
# - a pick on a screen (label who_climbs) that a later line remembers;
# - letters the game's own code opens, one after another (label post).

define config.name = "Orrin Light"
define config.version = "1.0"
define config.save_directory = "orrin-light-demo"
define config.screen_width = 1280
define config.screen_height = 720

define m = Character("Mara", color="#ffd9a0")
define t = Character("Tobias", color="#9fd0ff")
define i = Character("Ines", color="#ffb3a7")
define w = Character("Wil", color="#b9e6b0")

image bg deck = "images/deck.png"
image bg quay = "images/quay.png"
image bg island = "images/island.png"
image bg harbour = "images/harbour.png"
image bg cafe = "images/cafe.png"
image bg office = "images/office.png"
image bg night = "images/night.png"
image bg door = "images/door.png"
image bg lamp dark = "images/lamp-dark.png"
image bg lamp lit = "images/lamp-lit.png"
image bg desk = "images/desk.png"

image ines = "images/ines.png"
image wil = "images/wil.png"
image tobias = "images/tobias.png"

default met_ines = False
default met_wil = False
default met_tobias = False

default lodging = None
default promised_supper = False
default companion = None

default day = 1
default slot = 0
default tobias_step = 0
default tobias_day = 0
default ines_step = 0
default ines_day = 0
default coins = 0
default work_day = 0
default first_shift = True
default has_glass = False
default slept_once = False

default letters = []

init python:
    class Letter(object):
        def __init__(self, sender, label):
            self.sender = sender
            self.label = label

    def open_next_letter():
        letter = letters.pop(0)
        renpy.call(letter.label)

define letter_from_ines = Letter("Ines", "ines_writes")
define letter_from_wil = Letter("Wil", label="wil_writes")

screen ferry_deck():
    vbox:
        align (0.5, 0.5)
        spacing 16
        if not met_ines:
            textbutton "The woman with the flask" action Jump("deck_ines")
        if not met_wil:
            textbutton "The man with the radio" action Jump("deck_wil")
        if not met_tobias:
            textbutton "The man at the rail" action Jump("deck_tobias")
        if met_ines and met_wil and met_tobias:
            textbutton "Go ashore" action Jump("ashore")

screen island_map():
    add "bg island"
    text "Day [day]" xalign 0.5 ypos 24
    vbox:
        align (0.5, 0.5)
        spacing 16
        textbutton "The harbour" action Jump("harbour")
        textbutton "The cafe" action Jump("cafe")
        if slot == 0 and work_day < day and not has_glass:
            textbutton "The post office" action Jump("post_office")
        if coins >= 30 and not has_glass:
            textbutton "The ship's store" action Jump("ships_store")
        textbutton "The lighthouse" action Jump("lighthouse")
        textbutton "Let time pass" action Jump("time_passes")

screen climbers():
    vbox:
        align (0.5, 0.5)
        spacing 16
        textbutton "Tobias" action [SetVariable("companion", "tobias"), Jump("climb_tobias")]
        textbutton "Ines" action [SetVariable("companion", "ines"), Jump("climb_ines")]

label start:
    scene bg deck with fade
    "The ferry to Orrin takes an hour, and it only goes on Mondays."
    m "One lighthouse, one broken lamp, and not a soul on the island I know."
    "Three other passengers are out on deck."
    jump deck

label deck:
    call screen ferry_deck
    jump deck

label deck_ines:
    scene bg deck
    show ines at right
    i "You're green. Drink this. It's coffee, mostly."
    m "Thank you. What's the rest of it?"
    i "Experience. I run the cafe. Come by when it's dark, I'm shut till then."
    $ met_ines = True
    jump deck

label deck_wil:
    scene bg deck
    show wil at right
    w "Hear that? Nothing. That's the island's radio, and I'm the one who mends it."
    m "Is it broken?"
    w "Not any more. That was the sound of it working and nobody calling."
    $ met_wil = True
    jump deck

label deck_tobias:
    scene bg deck
    show tobias at right
    t "You'll be the engineer. I'm the harbourmaster."
    m "Is it that obvious?"
    t "You're the only one looking at the lighthouse instead of the sea."
    $ met_tobias = True
    jump deck

label ashore:
    scene bg quay with dissolve
    "The ferry bumps the quay, and Orrin smells of rope and woodsmoke."
    show tobias at right
    t "There are two beds free on the island. Take your pick."
    menu:
        "Where will I sleep?"
        "The room over the cafe":
            $ lodging = "cafe"
            i "Mind the third stair. It sings."
        "The old keeper's cottage":
            $ lodging = "cottage"
            t "It's cold and it leans, but the view's the best we have."
    m "Then I'll drop my bag and get to work."
    jump island

label island:
    call screen island_map
    jump island

label time_passes:
    if slot == 0:
        $ slot = 1
    else:
        $ slot = 0
        $ day += 1
        if not slept_once:
            $ slept_once = True
            scene bg night with fade
            if lodging == "cafe":
                "The third stair does sing. Two notes, going up."
                m "Below me Ines is humming the same two."
            else:
                "The cottage leans with the wind, and the bed slides an inch."
                m "By morning I'll have crossed the room."
    jump island

label harbour:
    scene bg harbour with dissolve
    if slot == 0 and tobias_day < day:
        if tobias_step == 0:
            $ tobias_step = 1
            $ tobias_day = day
            jump tobias_1
        elif tobias_step == 1:
            $ tobias_step = 2
            $ tobias_day = day
            jump tobias_2
        elif tobias_step == 2 and ines_step == 2 and has_glass:
            $ tobias_step = 3
            $ tobias_day = day
            jump tobias_3
    "Gulls, ropes, and no harbourmaster."
    jump island

label tobias_1:
    show tobias at right
    t "The lamp's been dark since spring. The glass cracked, and glass costs money."
    m "How much money?"
    t "Thirty. The ship's store has one left. The post office pays ten for a morning's sorting."
    m "I came here to mend a lamp, not to sort letters."
    t "On Orrin it's the same job."
    jump island

label tobias_2:
    show tobias at right
    t "My father kept that light for forty years. I kept him company for ten."
    m "You never wanted to be keeper?"
    t "I wanted to be asked. Then they fitted a machine, and nobody was."
    jump island

label tobias_3:
    show tobias at right
    t "So you have the glass. And I hear you've been told about the soup."
    m "Ines told me. Two blinks at nine o'clock."
    if promised_supper:
        t "She's set a place for you already. She set it on the night you said yes."
    else:
        t "She says you've a ferry to catch. There's always another Monday."
    t "Here. The key. It sticks, so swear at it a little."
    jump island

label cafe:
    scene bg cafe with dissolve
    if slot == 1 and ines_day < day:
        if ines_step == 0:
            $ ines_step = 1
            $ ines_day = day
            jump ines_1
        elif ines_step == 1 and tobias_step >= 2:
            $ ines_step = 2
            $ ines_day = day
            jump ines_2
    "The chairs are up on the tables, and the door is shut."
    jump island

label ines_1:
    show ines at right
    i "Fish soup or fish soup?"
    m "What do you recommend?"
    i "The soup. Sit by the stove, everyone does in the end."
    if lodging == "cafe":
        i "And it's on the house. You're a lodger, you get what I get."
    else:
        i "And take some bread back with you. There's nothing in that cottage but wind."
    jump island

label ines_2:
    show ines at right
    i "Tobias talked about his father? He must like you."
    i "The old man used to blink the lamp twice at nine, so my mother knew to put the soup on."
    m "And when the machine came?"
    i "The soup was late every night for a year. Then she stopped waiting for it."
    menu:
        i "Will you stay to supper, when the lamp's mended?"
        "Promise to stay to supper":
            $ promised_supper = True
            m "Set a place for me. I'll be the one covered in lamp oil."
        "Say the ferry won't wait":
            m "The ferry goes on Monday, with me on it. I'm sorry."
    jump island

label post_office:
    scene bg office with dissolve
    $ work_day = day
    if first_shift:
        $ first_shift = False
        show wil at right
        w "You're sorting? Good. I do the radio, the post and the weather, and I'm behind on all three."
        m "Who's this one for? It only says 'the tall one'."
        w "That's me."
    "A morning of other people's handwriting, and ten in my pocket."
    $ coins += 10
    jump island

label ships_store:
    scene bg office with dissolve
    $ coins -= 30
    $ has_glass = True
    "The last lamp glass on Orrin is wrapped in three jumpers and a flag."
    m "I'll carry it as if it were asleep."
    jump island

label lighthouse:
    scene bg door with dissolve
    if tobias_step == 3 and slot == 1:
        jump who_climbs
    if tobias_step == 3:
        "The key is in my pocket. A lamp can wait until it's dark."
    else:
        "The lighthouse door is locked. I try it twice, in case it was only shy."
    jump island

label who_climbs:
    "The key sticks. I swear at it a little, and the door gives in."
    m "A hundred and nine steps. Somebody has to hold the lantern."
    call screen climbers

label climb_tobias:
    show tobias at right
    t "I haven't been up here since they fitted the machine."
    m "Count the steps for me."
    t "I don't need to count them."
    jump lamp_room

label climb_ines:
    show ines at right
    i "I've lived under this thing all my life, and nobody ever let me in."
    m "Count the steps for me."
    i "Forty. Forty-one. Remind me why I agreed to this."
    jump lamp_room

label lamp_room:
    scene bg lamp dark with dissolve
    "At the top the old glass comes out in four pieces, and the new one goes in whole."
    m "Ready? It's one minute to nine."
    scene bg lamp lit with dissolve
    "The lamp turns, and the whole sea has an edge again."
    if companion == "tobias":
        t "Twice, now. Go on. She'd have wanted it to be on time."
    else:
        i "Twice! Do it twice! Oh, my mother would have dropped the ladle."
    jump two_blinks

label two_blinks:
    "Off, on. Off, on. Down in the village, one after another, the windows light."
    w "Orrin Light, this is the radio room. I have a call at last. It's everyone."
    scene bg cafe with fade
    show ines at right
    i "Fish soup or fish soup?"
    m "I thought you'd never ask."
    jump leaving

label leaving:
    scene bg deck with fade
    m "One lighthouse, one mended lamp, and an island where I know everybody."
    "Behind the ferry, in broad daylight, the lamp blinks twice."
    $ letters = [letter_from_ines, letter_from_wil]
    jump post

label post:
    if letters:
        $ open_next_letter()
        jump post
    return

label ines_writes:
    scene bg desk with fade
    "A month later there is a letter on my desk, and it smells of soup."
    i "The lamp is never late. Tobias goes up every night to make sure of it."
    menu:
        i "The island wants a keeper, and he wants to be asked. Shall I ask him?"
        "Write back: ask him tonight":
            m "Ask him tonight. At nine, so he has to be quick."
            return
        "Write back: let him ask himself":
            m "Give him a week. He'll ask himself, and he'll say yes."
            return

label wil_writes:
    scene bg desk
    w "Weather for Orrin: fair. Radio: busy. Post: one letter, for the tall one."
    w "New keeper started Monday. He swears at the door a little."
    m "I pin it over the desk, next to the ferry times."
    return
