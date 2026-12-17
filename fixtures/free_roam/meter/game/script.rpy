# A reader-fed meter: each day's choice makes the reader kinder or
# harder, and the last scene tests the total: an option shown only above
# one threshold, and an ending chosen by another. The days are looked up
# by a computed label name.

define h = Character("Hale")
define g = Character("Gran")
define y = Character("Boy")
define k = Character("Shopkeeper")
define m = Character("Farmer")

image bg cottage = "#bc6c25"
image bg well = "#606c38"
image bg shop = "#dda15e"
image bg field = "#283618"

default day = 1
default kindness = 0

label start:
    scene bg cottage
    h "Three days minding Gran's village while she's laid up."
    jump next_day

label next_day:
    if day > 3:
        jump gran_returns
    jump expression "day_%d" % day

label day_1:
    scene bg well
    y "My cap! It's down the well!"
    menu:
        "Climb down for it":
            $ kindness += 1
            h "Cold, wet, and one cap the richer."
        "Tell him to be more careful":
            $ kindness -= 1
            h "He sniffs and walks off bareheaded."
    $ day += 1
    jump next_day

label day_2:
    scene bg shop
    k "That's four pennies change. Or was it three?"
    menu:
        "Let it go":
            $ kindness += 1
            h "Three is fine. She looks tired."
        "Count it out on the counter":
            $ kindness -= 1
            h "Four. I watch her count it twice."
    $ day += 1
    jump next_day

label day_3:
    scene bg field
    m "The fence is down and the sheep know it."
    menu:
        "Help him mend it":
            $ kindness += 1
            h "We finish at dusk, both of us muddy to the knee."
        "Walk on":
            $ kindness -= 1
            h "I hear the sheep long after I've passed."
    $ day += 1
    jump next_day

label gran_returns:
    scene bg cottage
    g "Well? How did the village treat you?"
    menu:
        "Tell her about the boy's cap" if kindness >= 2:
            g "Down the well? You always were the brave one."
        "Say it was quiet":
            g "Quiet. Hm."
    if kindness >= 1:
        g "They've asked if you'll stay on for the harvest."
        h "I think I might."
    else:
        g "Nobody's asked after you. Funny, that."
        h "I'll catch the early cart."
    return
