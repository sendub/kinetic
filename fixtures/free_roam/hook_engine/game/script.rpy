# A harbour town on a small engine of its own: rooms of objects, one loop
# that waits for a click and runs the scenes hooked on the clicked
# object, and scenes that hook the next scenes at run time. Mira's
# bakery storyline plays in the mornings, at most a step a day; its
# second step starts Tam's lighthouse storyline, which plays in the
# evenings, also a step a day. Sleeping moves the day on, and the dawn
# runs the scenes hooked on it and on the day's own name (`day_3`). The
# harbour gossip stops once Tam's storyline ends; the fisher's tale waits
# for an evening (a gate function); the festival opens when both
# storylines are done.

define n = Character(None)
define j = Character("Jo")
define m = Character("Mira")
define t = Character("Tam")

image bg quay = "#4a6fa5"
image bg bakery = "#c08552"
image bg lighthouse = "#e9c46a"
image bg home = "#2b2d42"
image bg square = "#e76f51"

default town = {"hooks": {}, "queued": {}}
default here = "quay"
default day = 1
default day_part = "morning"
default current_hook = None
default mira_seen = 0
default tam_seen = 0
default mira_done = False
default tam_done = False

init python:
    rooms = {
        "quay": ["Fisher", "Bed"],
        "home": ["Bed", "Window"],
        "bakery": ["Counter"],
        "lighthouse": ["Door"],
    }

    def add_hook(obj, label, scene=None, priority=0, once=False, group=None):
        place = town["hooks"].setdefault(scene or here, {})
        hooks = [h for h in place.get(obj, []) if h["label"] != label]
        hooks.append({"label": label, "priority": priority, "once": once,
                      "group": group or label})
        hooks.sort(key=lambda h: -h["priority"])
        place[obj] = hooks

    def drop_hook(label=None, group=None, scene=None):
        if label is None and group is None:
            label = current_hook
        for place in town["hooks"].values():
            for obj in place:
                place[obj] = [h for h in place[obj]
                              if h["label"] != label and h["group"] != group]

    def talk_hook(*args, **kwargs):
        label = args[1]
        add_hook(args[0], label, **kwargs)

    def hook_on_day(label, **when):
        add_hook("day_" + str(when["day"]), label, scene="calendar")

    def is_evening(hook):
        global day_part
        if day_part == "evening":
            return True
        return False

    def autorun_to_object(label, scene=None):
        town["queued"][scene or here] = label

    def set_part(part):
        global day, day_part
        if part == day_part:
            return
        if part == "evening":
            day_part = "evening"
        else:
            day_part = "morning"
            day = day + 1
            renpy.call("dawn_hooks")

screen town_view(room):
    for obj in rooms[room]:
        textbutton obj action Return(obj)

label start:
    scene bg quay
    n "The ferry leaves me on the quay with one bag and a letter of work."
    j "First job: find the baker. Second job: find somewhere to sleep."
    $ add_hook("Bed", "sleep_in_bed", scene="home")
    $ add_hook("Window", "wait_for_dusk", scene="home")
    $ add_hook("Counter", "mira_1", scene="bakery")
    $ add_hook("Fisher", "gossip_nets", scene="quay", once=True, group="gossip")
    $ add_hook("Fisher", "gossip_boats", scene="quay", once=True, group="gossip")
    jump town_loop

label town_loop:
    if here in town["queued"]:
        $ queued = town["queued"].pop(here)
        call expression queued
    call screen town_view(here)
    call run_hooks(_return, here)
    jump town_loop

label run_hooks(obj, room):
    $ todo = [h["label"] for h in town["hooks"].get(room, {}).get(obj, [])]
    while todo:
        $ current_hook = todo.pop(0)
        call expression current_hook
        if _return is False:
            return
    return

label walk_to(room):
    $ here = room
    call expression room
    return

label dawn_hooks:
    call run_hooks("Dawn", "everywhere")
    call run_hooks("day_" + str(day), "calendar")
    return

label quay:
    scene bg quay
    return

label home:
    scene bg home
    return

label bakery:
    scene bg bakery
    return

label lighthouse:
    scene bg lighthouse
    return

label sleep_in_bed:
    scene bg home
    menu:
        "Sleep till morning":
            $ set_part("morning")
            return False
        "Not yet":
            return False

label wait_for_dusk:
    $ set_part("evening")
    return False

label gossip_nets:
    n "An old fisher mends a net and tells me the lighthouse has a new keeper."
    menu:
        "Ask about the net":
            call fisher_aside
        "Nod and walk on":
            pass
    return

label fisher_aside:
    n "He holds up a knot no one else in town can tie."
    return

label fisher_tale:
    n "By lamplight the fisher tells the tale of the drowned bell."
    return

label market_day:
    n "Market day: the square fills with carts before the gulls are up."
    return

label gossip_boats:
    n "Another swears the keeper talks to the gulls."
    return

label mira_1:
    call walk_to("bakery")
    m "You must be the new help. Can you knead?"
    menu:
        "I can learn.":
            $ talk_hook("Fisher", "fisher_tale", scene="quay", func="is_evening", once=True)
        "I'd rather fish.":
            $ talk_hook("Fisher", "fisher_tale", scene="quay", func="is_evening", once=True)
    $ drop_hook()
    $ mira_seen = day
    $ add_hook("Counter", "mira_2", scene="bakery")
    $ hook_on_day("market_day", day=3)
    return False

label mira_2:
    call walk_to("bakery")
    if day_part == "evening":
        m "We're closed, love. Come back in the morning."
        return False
    if mira_seen == day:
        m "Enough for one day. Off you go."
        return False
    m "Today you carry the bread up to the lighthouse."
    menu:
        "Ask about the keeper":
            m "Tam? Gruff as a gull, kind as anything."
        "Ask about the bread":
            m "Rye. He won't eat anything else."
    $ drop_hook()
    $ mira_seen = day
    $ add_hook("Door", "tam_1", scene="lighthouse")
    $ autorun_to_object("lighthouse_first_look", scene="lighthouse")
    $ add_hook("Counter", "mira_3", scene="bakery")
    return False

label lighthouse_first_look:
    scene bg lighthouse
    n "The lighthouse leans a little, as if listening to the sea."
    return

label mira_3:
    call walk_to("bakery")
    if day_part == "evening":
        m "We're closed, love. Come back in the morning."
        return False
    if mira_seen == day:
        m "Enough for one day. Off you go."
        return False
    m "The festival loaves are yours to shape. Don't make them square."
    j "They're round. Roughly."
    $ drop_hook()
    $ mira_done = True
    if tam_done:
        jump festival
    return False

label tam_1:
    call walk_to("lighthouse")
    if day_part != "evening":
        t "Come back when the lamp is lit."
        return False
    t "Mira's bread. Put it there, and mind the lens."
    j "It's beautiful up here."
    $ drop_hook()
    $ tam_seen = day
    $ add_hook("Dawn", "storm_morning", scene="everywhere")
    $ add_hook("Door", "tam_2", scene="lighthouse")
    return False

label storm_morning:
    $ drop_hook(label="storm_morning")
    n "A storm in the night. The whole quay is talking about the light that held."
    return

label tam_2:
    call walk_to("lighthouse")
    if day_part != "evening":
        t "Come back when the lamp is lit."
        return False
    if tam_seen == day:
        t "Go home. The lamp doesn't need two of us."
        return False
    t "You kept the lamp going while I slept. The town owes you a festival."
    $ drop_hook(group="gossip")
    $ drop_hook()
    $ tam_done = True
    if mira_done:
        jump festival
    return False

label festival:
    scene bg square
    n "Lanterns on the quay, round loaves on every table."
    m "Roughly round."
    t "The light's on. Eat."
    return
