# Synthetic Ren'Py project for the kinetic extractor tests.
# Exercises the statement subset from docs/stack.md; Cyrillic lines included.
# Sound: music by its automatic audio name, an ambience loop on a registered
# channel, a one-shot, a voice line, music and a stop inside a choice block,
# and a movie with an audible soundtrack.

define a = Character("Ana")
define d = Character("Dmitri")
define g = Character("Гостья")

image bg-room "data/bg-room.png"
image bg-yard "data/bg-yard.png"
image mislabel-bmp "data/mislabeled.png"
image mislabel-png "data/mislabeled.jpg"
image bg-reprise "data/bg-room.png"
image photo-noise "data/photo-noise.png"
image bg-gif "data/anim.gif"

init python:
    renpy.music.register_channel("ambience", "sfx", True)

label start:
    $ greeting = "Are you ready"
    play music theme fadein 2.0
    play ambience "audio/rain.webm"
    scene bg-room
    a "Welcome to the house."
    voice "voice/viktor-01.mp3"
    Viktor "The lights are dim. [greeting]?"
    play sound "audio/door.wav"
    d "The fire is low, but the room is warm."
    window show
    with dissolve

    movie "data/clip.mp4"
    a "The screen flickers to life."
    d "Тени танцуют на стене."
    stop movie

    show layer master at 0.5
    scene black
    show bg-yard
    "Тишина в саду. [wind]"
    g "It almost feels like home."
    hide bg-yard

    menu "The evening is yours to spend.":
        "Warm the room again":
            $ warmth += 1
            scene bg-room
            a "The fire crackles as the room warms."
            d "Tea, then. The strong kind."
        "Walk the garden path":
            stop ambience fadeout 1.0
            play music "<from 0.5 loop 1.0>audio/theme.mp3"
            show bg-yard
            g "The gravel sounds louder at night."
            "Somewhere past the hedge, water runs."
    with dissolve

    "The night settles over the house."

    menu:
        "Go back inside":
            jump inside
        "Stay under the stars":
            d "The sky is impossibly wide."

    imgfl 12345
    call distant_scene
    jump inside

label inside:
    scene bg-room
    if persistent.seen_ending:
        d "Good night."
    a "Back inside, where it is quiet."
    d "Good night."
    scene mislabel-bmp
    a "A small painting on the wall."
    show mislabel-png
    "The frame beside it hides its true format too."
    show bg-reprise
    d "The same room again, seen from the hall."
    scene photo-noise
    a "A photograph, grainy and warm."
    show bg-gif
    "A tiny paper lantern blinks by the door."
    movie "data/talk.mp4"
    d "The television hums along."
    extend " Then it falls silent."
    stop movie
    scene bg-room
    $ drink = ""

label ask_drink:
    a "Something warm before bed?"
    menu:
        "Tea, please":
            $ drink = "tea"
            jump nightcap
        "Cocoa":
            $ drink = "cocoa"
            $ warmth += 1
            d "I will melt the chocolate slowly."
            jump nightcap
        "Not yet":
            d "Take your time."
            jump ask_drink

label nightcap:
    "You settle by the window with your cup."
    if drink == "tea":
        d "The tea is strong and dark."
    elif drink == "cocoa":
        d "The cocoa is sweet and thick."
    a "The rain has stopped."
    if warmth >= 2:
        a "The whole house feels warm now."
    elif warmth == 1:
        a "One warm corner is enough."
    else:
        a "The cold creeps back in."
    scene candle
    a "A candle gutters on the sill, then holds still."
    "The house sleeps."
    jump night_noise

# The nightcap (Phase 60): a menu whose choices jump to a label they share
# (one an empty choice, one a refusal jumping back through its lead-in);
# an `if` chain on the drink chosen, `drink` reset in label flow before the
# menu; a counter chain on `warmth`, which the first menu's "Warm the room
# again" and the cocoa raise; and an ATL frame list with mixed pauses,
# played twice and held, with a line said over it.
default warmth = 0

image candle:
    "data/candle-1.png"
    pause 0.3
    "data/candle-2.png"
    pause 0.15
    "data/candle-3.png"
    pause 0.15
    repeat 2

# Translations: game/tl/ holds German (de), Simplified Chinese (zhCN) and an
# unknown language name (klingon). The line inside the `if` of label inside
# repeats a later line of the same label, so Ren'Py suffixes the later one's
# translation identifier with _1. The `extend` line after the television's
# line continues it in one box: one item, whose translation joins both
# lines' translations.

# The noise in the night (Phase 60 item 9j): a failure scene, `spilled`,
# that an outer choice and a choice of a menu nested in another choice
# both reach before the routes meet at `morning`. The converter lays it
# out once, as a shared span of the outer menu that rejoins the story.
label night_noise:
    scene black
    "A crash downstairs wakes the house."
    menu:
        "Creep down the stairs":
            a "Every step creaks louder than the last."
            menu:
                "Feel for the light switch":
                    "Your hand finds the shelf instead."
                    jump spilled
                "Wait for your eyes to adjust":
                    a "Shapes settle out of the dark."
            a "Only the cat, by the empty bowl."
            jump morning
        "Call out from bed":
            d "Hello? Who is there?"
            jump spilled
        "Pull the blanket over your head":
            "Sleep comes back, slowly."
            jump morning

label spilled:
    "The cat bolts, and a jar of honey hits the floor."
    d "Well. Now everyone is awake."
    jump morning

label morning:
    scene bg-room
    a "Morning comes, grey and kind."
    return
