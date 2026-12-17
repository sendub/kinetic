# A global switch and a local one. Early on the reader sides with the
# guild or the smugglers, which changes scenes across the whole story:
# one place only one side visits, a line in a shared scene, the ending.
# Later Tamsin's two-step storyline has its own choice, which only her
# second step remembers. A story counter offers one place at a time.

define c = Character("Cass")
define t = Character("Tamsin")
define g = Character("Guildmaster")
define x = Character("Smuggler")

image bg port = "#264653"
image bg tavern = "#6b4226"
image bg market = "#e9c46a"
image bg guild = "#2a9d8f"
image bg docks = "#14213d"
image bg workshop = "#f4a261"
image bg ship = "#e76f51"

default side = None
default progress = 0
default tamsin_trust = False

screen port_map():
    add "bg port"
    vbox:
        align (0.5, 0.5)
        spacing 12
        if progress == 0:
            textbutton "Market" action Jump("market")
        if progress == 1 and side == "guild":
            textbutton "Guild hall" action Jump("guild_hall")
        if progress == 1 and side == "smugglers":
            textbutton "Night docks" action Jump("night_docks")
        if progress == 2:
            textbutton "Tamsin's workshop" action Jump("tamsin_1")
        if progress == 3:
            textbutton "Tamsin's workshop" action Jump("tamsin_2")
        if progress == 4:
            textbutton "Set sail" action Jump("set_sail")
        textbutton "Sleep" action Jump("port")

label start:
    scene bg tavern
    c "Two offers on the table, and I can only take one."
    menu:
        "Swear to the guild":
            $ side = "guild"
            g "Welcome. Your badge, your ledger, your oath."
        "Take the smugglers' coin":
            $ side = "smugglers"
            x "Welcome. Forget you ever saw my face."
    jump port

label port:
    call screen port_map
    jump port

label market:
    scene bg market
    c "Fish, rope, and gossip, all at the same price."
    if side == "guild":
        c "The stallholders nod at my badge and lower their voices."
    else:
        c "A stallholder slips me a note with a time and a pier number."
    $ progress = 1
    jump port

label guild_hall:
    scene bg guild
    g "Count these crates against the ledger. Every one."
    c "Forty crates. Forty-one in the ledger. I say nothing yet."
    $ progress = 2
    jump port

label night_docks:
    scene bg docks
    x "Forty-one crates come off the boat. Only forty go in the ledger."
    c "I carry the forty-first myself."
    $ progress = 2
    jump port

label tamsin_1:
    scene bg workshop
    t "You're the one asking about my ship. Why?"
    menu:
        "Tell her the truth":
            $ tamsin_trust = True
            c "I need passage out, and I can't buy it."
        "Say you're just curious":
            c "Just curious. Pretty ship."
    t "Come back tomorrow. I'll think about it."
    $ progress = 3
    jump port

label tamsin_2:
    scene bg workshop
    if tamsin_trust:
        t "You were honest with me. That's rare round here. You can crew."
    else:
        t "Curious people pay full fare. Half up front."
    c "Deal."
    $ progress = 4
    jump port

label set_sail:
    scene bg ship
    c "The port shrinks behind us."
    if side == "guild":
        c "Somewhere back there the guild is counting crates without me."
    else:
        c "Somewhere back there a forty-first crate is waiting for a new carrier."
    return
