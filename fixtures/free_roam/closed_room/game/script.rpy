# A closed room: a storm keeps the reader in a cabin until every
# activity is used up. The book has two chapters, the card game two
# rounds and the radio one fix; the door refuses the reader, more
# sharply each time, until all of them are done.

define y = Character("Yan")
define o = Character("Oona")

image bg cabin = "#3e2723"
image bg armchair = "#6d4c41"
image bg table = "#8d6e63"
image bg radio = "#455a64"
image bg door = "#212121"
image bg morning = "#ffe0b2"

default book_reads = 0
default card_games = 0
default radio_done = False
default door_tries = 0
default let_her_win = False

screen cabin():
    add "bg cabin"
    vbox:
        align (0.5, 0.5)
        spacing 12
        if book_reads < 2:
            textbutton "Read the book" action Jump("cabin_book")
        if card_games < 2:
            textbutton "Play cards with Oona" action Jump("cabin_cards")
        if not radio_done:
            textbutton "Fix the radio" action Jump("cabin_radio")
        textbutton "Open the door" action Jump("cabin_door")

label start:
    scene bg cabin
    o "That's the road gone. We're here until the storm blows out."
    y "Then we'd better find something to do."
    jump cabin_room

label cabin_room:
    call screen cabin
    jump cabin_room

label cabin_book:
    scene bg armchair
    $ book_reads += 1
    if book_reads == 1:
        y "A sea story with the first page missing. I start on the second."
        y "The captain has already lost his ship by chapter one."
    else:
        y "Chapter two. He builds a raft out of the ship's doors."
        y "I like him better now."
    jump cabin_room

label cabin_cards:
    scene bg table
    $ card_games += 1
    if card_games == 1:
        o "Gin rummy. A penny a point."
        menu:
            "Let her win":
                $ let_her_win = True
                y "I throw away the card I need."
            "Play to win":
                y "I keep the queen and say nothing."
        o "Again later. I want my pennies back."
    else:
        if let_her_win:
            o "You let me win last time. Don't think I didn't notice."
        else:
            o "Rematch. I've been practising in my head."
        y "We play until the candle gutters."
    jump cabin_room

label cabin_radio:
    scene bg radio
    y "A loose valve. I wiggle it until the hiss becomes a voice."
    o "\"...clearing by morning.\" Thank goodness."
    $ radio_done = True
    jump cabin_room

label cabin_door:
    if book_reads == 2 and card_games == 2 and radio_done:
        jump storm_ends
    scene bg door
    $ door_tries += 1
    if door_tries == 1:
        y "The wind nearly tears the door off its hinges."
    elif door_tries == 2:
        o "Sit down. You'll get soaked."
    else:
        o "I'm not telling you again. Sit."
    jump cabin_room

label storm_ends:
    scene bg morning
    y "By morning the storm has blown itself out."
    o "Same time next year?"
    return
