# A ladder: each visit to the pier plays the next step of Marlo's
# storyline, and once the steps run out the last one repeats. The second
# step has a choice of its own, which the third step remembers.

define k = Character("Kit")
define m = Character("Marlo")

image bg promenade = "#6a8eae"
image bg pier = "#9bb1c8"
image bg bus = "#3c3c3c"

default pier_visits = 0
default fed_gulls = False

screen seaside():
    add "bg promenade"
    vbox:
        align (0.5, 0.5)
        spacing 12
        textbutton "The pier" action Jump("pier")
        if pier_visits >= 3:
            textbutton "Catch the last bus" action Jump("last_bus")

label start:
    scene bg promenade
    k "Three days at the seaside, and an old man on the pier who talks to me."
    jump seaside

label seaside:
    call screen seaside
    jump seaside

label pier:
    scene bg pier
    if pier_visits == 0:
        m "You're blocking my light. Sit, if you're staying."
        k "What are you fishing for?"
        m "Nothing. That's the trick of it."
    elif pier_visits == 1:
        m "Back again. Here, hold these chips while I bait the hook."
        menu:
            "Feed the gulls":
                $ fed_gulls = True
                k "I toss one to the nearest gull. Twenty more arrive."
            "Keep the chips safe":
                k "I hold the paper close. The gulls glare."
        m "My wife used to sit where you're sitting."
    elif pier_visits == 2:
        if fed_gulls:
            m "The gulls remember you. That's not a compliment."
        m "Last day? Take this. It's the only fish I ever caught."
        k "It's a wooden fish."
        m "I never said it was a good catch."
    else:
        m "Same bench, same boats."
        k "Same as ever."
    $ pier_visits += 1
    jump seaside

label last_bus:
    scene bg bus
    k "The wooden fish rides home on the seat beside me."
    return
