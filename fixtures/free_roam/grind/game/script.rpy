# Grind: diner shifts for the price of a train ticket. Every shift plays
# the same lines but one, the lunch rush, which has its own picture and
# lines. The ticket office turns the reader away until the jar is full.

define d = Character("Dot")
define o = Character("Owner")
define c = Character("Clerk")

image bg street = "#7a6c5d"
image bg diner = "#c44536"
image bg diner rush = "#f2a541"
image bg station = "#283d3b"

default coins = 0
default shifts = 0
default day = 1

screen high_street():
    add "bg street"
    text "Coins: [coins]" xalign 0.95 ypos 20
    vbox:
        align (0.5, 0.5)
        spacing 12
        textbutton "Work a shift at the diner" action Jump("diner_shift")
        textbutton "Buy the train ticket (50 coins)" action Jump("ticket_office")

label start:
    scene bg street
    d "Fifty coins to get out of this town. The diner pays ten a shift."
    jump high_street

label high_street:
    call screen high_street
    jump high_street

label diner_shift:
    $ shifts += 1
    if shifts == 3:
        scene bg diner rush
        o "Coach party! Everyone on the floor!"
        d "Forty plates in ten minutes. I'll be dreaming about this."
    else:
        scene bg diner
        d "Plates, coffee, plates, coffee."
        d "The clock over the door barely moves."
    $ coins += 10
    d "Ten more coins in the jar."
    $ day += 1
    jump high_street

label ticket_office:
    scene bg station
    if coins < 50:
        c "Fifty coins, love. Come back when you've got them."
        jump high_street
    $ coins -= 50
    c "One single, the morning train."
    d "Goodbye, plates. Goodbye, coffee."
    return
