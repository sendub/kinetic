# A party the reader works through: talk to each of three guests, in any
# order, then slip out. Each guest's scene knows who came before: the
# first guest greets the reader as the first, and later guests mention
# the ones already met.

define p = Character("Pell")
define i = Character("Ida")
define r = Character("Rowan")
define s = Character("Sefa")

image bg hall = "#4b2e4f"
image bg punch = "#a0475a"
image bg balcony = "#2c3e66"
image bg piano = "#26262b"
image bg lane = "#1b2230"

default met_ida = False
default met_rowan = False
default met_sefa = False
default guests_met = 0

screen party_floor():
    add "bg hall"
    vbox:
        align (0.5, 0.5)
        spacing 12
        if not met_ida:
            textbutton "Ida, by the punch bowl" action Jump("talk_ida")
        if not met_rowan:
            textbutton "Rowan, on the balcony" action Jump("talk_rowan")
        if not met_sefa:
            textbutton "Sefa, at the piano" action Jump("talk_sefa")
        if guests_met == 3:
            textbutton "Slip out the back" action Jump("leave_party")

label start:
    scene bg hall
    p "Three old friends, one long evening."
    p "I promised myself I'd speak to every one of them before I left."
    jump party

label party:
    call screen party_floor
    jump party

label talk_ida:
    scene bg punch
    if guests_met == 0:
        i "You're the first person all night to come over here."
    else:
        i "Finally. I was starting to think the punch bowl was cursed."
    i "Taste this and tell me it isn't mostly lemon."
    p "It's mostly lemon."
    if met_rowan:
        i "Did Rowan tell you about the boat? Don't believe a word of it."
    $ met_ida = True
    $ guests_met += 1
    jump party

label talk_rowan:
    scene bg balcony
    if guests_met == 0:
        r "You came straight to me? I'm flattered."
    else:
        r "There you are. I saw you doing the rounds."
    r "I'm buying a boat. A small one. Mostly a raft."
    if met_ida:
        p "Ida said not to believe a word."
        r "Ida gets seasick in the bath."
    $ met_rowan = True
    $ guests_met += 1
    jump party

label talk_sefa:
    scene bg piano
    if guests_met == 0:
        s "Sit. Nobody else has listened to me play yet."
    else:
        s "Saved the quiet corner for last?"
    s "This one's new. It doesn't have an ending yet."
    if met_ida and met_rowan:
        s "You've heard the others' news, then. Mine's just this tune."
    $ met_sefa = True
    $ guests_met += 1
    jump party

label leave_party:
    scene bg lane
    p "Lemon punch, a raft, and a tune with no ending."
    p "Not a bad evening."
    return
