# A job board: two days, one job a day, three jobs on the board. Each
# job can be taken once, so one is always left over, and payday mentions
# the one the reader missed.

define q = Character("Quill")
define f = Character("Foreman")

image bg board = "#5c4a32"
image bg docks = "#2d4b5e"
image bg kitchen = "#8a5a3c"
image bg garden = "#3f6b3a"
image bg office = "#40404a"

default day = 1
default did_courier = False
default did_kitchen = False
default did_garden = False

screen job_board():
    add "bg board"
    text "Day [day] of 2" xalign 0.5 ypos 40
    vbox:
        align (0.5, 0.5)
        spacing 12
        if not did_courier:
            textbutton "Courier run" action Jump("job_courier")
        if not did_kitchen:
            textbutton "Kitchen shift" action Jump("job_kitchen")
        if not did_garden:
            textbutton "Garden work" action Jump("job_garden")

label start:
    scene bg board
    q "Two days until rent is due. Two days of work, then."
    q "The board has three jobs on it. I can only do one a day."
    jump board

label board:
    if day > 2:
        jump payday
    call screen job_board
    jump board

label job_courier:
    scene bg docks
    q "A parcel for the lighthouse, and another for the bell tower."
    q "By noon my legs are made of string."
    $ did_courier = True
    $ day += 1
    jump board

label job_kitchen:
    scene bg kitchen
    q "Onions. A mountain of onions."
    q "The cook says I chop like a poet. I don't think it's praise."
    $ did_kitchen = True
    $ day += 1
    jump board

label job_garden:
    scene bg garden
    q "Weeds, mostly, and one very angry goose."
    q "The goose wins, but the beds get done."
    $ did_garden = True
    $ day += 1
    jump board

label payday:
    scene bg office
    f "Two days, two jobs. Here's your pay."
    if not did_courier:
        f "Somebody else took the courier run. Faster legs, I suppose."
    elif not did_kitchen:
        f "Cook was asking after you. Shame you missed the onions."
    else:
        f "That goose has been asking after you."
    q "Rent paid. Just."
    return
