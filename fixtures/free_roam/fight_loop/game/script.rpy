# A sparring match the reader drives: each punch moves a counter and
# plays the line for that count; three clean hits win, and the reader
# may give up at any count. The way out decides the next scene's line.

define r = Character("Rook")
define t = Character("Trainer")

image bg ring = "#7f1d1d"
image bg ring cheer = "#b91c1c"
image bg locker = "#374151"

default hits = 0
default passed = False

screen spar_controls():
    hbox:
        align (0.5, 0.9)
        spacing 40
        textbutton "Punch" action [SetVariable("hits", hits + 1), Return("punch")]
        textbutton "Give up" action Return("give_up")

label start:
    scene bg ring
    t "Three clean hits and you pass. Or tap out. No shame in it."
    r "Gloves up."
    jump spar

label spar:
    call screen spar_controls
    if _return == "give_up":
        jump spar_give_up
    if hits == 1:
        r "A jab. It lands, more or less."
        t "Again."
    elif hits == 2:
        r "A hook. He staggers back a step."
        t "One more."
    elif hits >= 3:
        jump spar_won
    jump spar

label spar_give_up:
    if hits == 0:
        t "Not one swing? Come back when you mean it."
    else:
        t "You landed some. Come back when you can finish it."
    $ passed = False
    jump after_spar

label spar_won:
    scene bg ring cheer
    r "The third one sends him into the ropes."
    t "That's a pass. Go and get some ice."
    $ passed = True
    jump after_spar

label after_spar:
    scene bg locker
    if passed:
        r "A pass. My hands shake all the way home."
    else:
        r "Not today. My hands shake anyway."
    return
