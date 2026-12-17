# A minigame of skill: a bar sweeps back and forth and the reader reels
# in when it crosses the middle. A miss loses the fish and plays again;
# a catch moves the story on.

define f = Character("Fen")
define u = Character("Uncle")

image bg lake = "#4a7c59"
image bg jetty = "#8fb996"
image bg supper = "#f4a261"

default bar_pos = 0
default misses = 0

screen reel_in():
    timer 0.05 repeat True action SetVariable("bar_pos", (bar_pos + 4) % 100)
    bar value bar_pos range 100 xalign 0.5 yalign 0.4 xsize 600
    textbutton "Reel in!" action Return(40 <= bar_pos <= 60) xalign 0.5 yalign 0.7

label start:
    scene bg jetty
    u "Supper's whatever you catch. Wait for the tug, then reel."
    f "No pressure."
    jump fishing

label fishing:
    scene bg lake
    call screen reel_in
    if _return:
        jump caught
    $ misses += 1
    f "The line goes slack. It got away."
    u "Again. The lake's full of them."
    jump fishing

label caught:
    f "A silver trout, as long as my arm!"
    u "Supper, then."
    scene bg supper
    u "You can gut it, too. Fair's fair."
    return
