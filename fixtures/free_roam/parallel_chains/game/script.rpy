# Two storylines side by side on a clock of days and two time slots.
# Ana is at the cafe in the mornings, Bram at the gym in the evenings;
# each moves on at most once a day. Bram's second step waits until
# Ana's storyline is done. Going home moves the clock on. The street is
# an imagemap with a hotspot per place.

define j = Character("Jo")
define a = Character("Ana")
define b = Character("Bram")
define slot_names = ["Morning", "Evening"]

image bg street = "#55606e"
image bg home = "#2b2d42"
image bg cafe = "#9c6644"
image bg gym = "#3d5a80"
image bg square = "#e0a458"

default day = 1
default slot = 0
default ana_step = 0
default ana_day = 0
default bram_step = 0
default bram_day = 0

screen town_hub():
    imagemap:
        ground "bg street"
        hotspot (80, 200, 300, 260) action Jump("cafe")
        hotspot (500, 200, 300, 260) action Jump("gym")
        hotspot (920, 200, 280, 260) action Jump("go_home")
    text "Day [day], [slot_names[slot]]" xalign 0.5 ypos 30
    if ana_step == 3 and bram_step == 3:
        textbutton "The festival" action Jump("festival") xalign 0.5 ypos 620

label start:
    scene bg street
    j "New town, new job, and a week until the harvest festival."
    j "I should get to know people."
    jump hub

label hub:
    call screen town_hub
    jump hub

label go_home:
    scene bg home with fade
    if slot == 0:
        $ slot = 1
    else:
        $ slot = 0
        $ day += 1
    jump hub

label cafe:
    scene bg cafe
    if slot == 0 and ana_step < 3 and ana_day < day:
        $ ana_day = day
        $ ana_step += 1
        jump expression "ana_%d" % ana_step
    j "The cafe hums along without anyone I know."
    jump hub

label ana_1:
    a "You're the new one. You look like you need coffee."
    j "Is it that obvious?"
    jump hub

label ana_2:
    a "I'm painting a mural for the festival. Want to see the sketches?"
    j "It's the whole town, in one wall."
    jump hub

label ana_3:
    a "The mural's done. Come and see it before anyone else does."
    j "It's even better in colour."
    a "Tell Bram. He's been sulking that I won't show him."
    jump hub

label gym:
    scene bg gym
    if slot == 1 and bram_day < day:
        if bram_step == 0:
            $ bram_day = day
            $ bram_step = 1
            jump bram_1
        elif bram_step == 1 and ana_step >= 3:
            $ bram_day = day
            $ bram_step = 2
            jump bram_2
        elif bram_step == 2:
            $ bram_day = day
            $ bram_step = 3
            jump bram_3
    j "Nobody I know is lifting tonight."
    jump hub

label bram_1:
    b "Spot me? The last one dropped the bar on his foot."
    j "No pressure, then."
    jump hub

label bram_2:
    b "Ana showed you the mural first? Of course she did."
    j "You're in it, you know. Top left."
    jump hub

label bram_3:
    b "I'm carrying the festival banner tomorrow. Help me practise."
    j "Left a bit. Your left."
    jump hub

label festival:
    scene bg square
    j "Lanterns, the mural, and Bram with the banner almost straight."
    a "Told you this town was worth staying in."
    b "Next year I'm painting and she's carrying."
    return
