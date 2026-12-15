# Synthetic Ren'Py project for the kinetic extractor tests.
# Exercises the statement subset from docs/stack.md; Cyrillic lines included.
# Sound: music by its automatic audio name, an ambience loop on a registered
# channel, a one-shot, a voice line, music and a stop inside a choice block,
# and a movie with an audible soundtrack.

define a = Character("Ana")
define d = Character("Dmitri")
define g = Character("Гостья")

image bg-room "data/bg-room.png"
image bg-yard "data/bg-yard.png"
image mislabel-bmp "data/mislabeled.png"
image mislabel-png "data/mislabeled.jpg"
image bg-reprise "data/bg-room.png"
image photo-noise "data/photo-noise.png"
image bg-gif "data/anim.gif"

init python:
    renpy.music.register_channel("ambience", "sfx", True)

label start:
    $ greeting = "Are you ready"
    play music theme fadein 2.0
    play ambience "audio/rain.webm"
    scene bg-room
    a "Welcome to the house."
    voice "voice/viktor-01.mp3"
    Viktor "The lights are dim. [greeting]?"
    play sound "audio/door.wav"
    d "The fire is low, but the room is warm."
    window show
    with dissolve

    movie "data/clip.mp4"
    a "The screen flickers to life."
    d "Тени танцуют на стене."
    stop movie

    show layer master at 0.5
    scene black
    show bg-yard
    "Тишина в саду. [wind]"
    g "It almost feels like home."
    hide bg-yard

    menu "The evening is yours to spend.":
        "Warm the room again":
            $ warmth += 1
            scene bg-room
            a "The fire crackles as the room warms."
            d "Tea, then. The strong kind."
        "Walk the garden path":
            stop ambience fadeout 1.0
            play music "<from 0.5 loop 1.0>audio/theme.mp3"
            show bg-yard
            g "The gravel sounds louder at night."
            "Somewhere past the hedge, water runs."
    with dissolve

    "The night settles over the house."

    menu:
        "Go back inside":
            jump inside
        "Stay under the stars":
            d "The sky is impossibly wide."

    imgfl 12345
    call distant_scene
    jump inside

label inside:
    scene bg-room
    if persistent.seen_ending:
        d "Good night."
    a "Back inside, where it is quiet."
    d "Good night."
    scene mislabel-bmp
    a "A small painting on the wall."
    show mislabel-png
    "The frame beside it hides its true format too."
    show bg-reprise
    d "The same room again, seen from the hall."
    scene photo-noise
    a "A photograph, grainy and warm."
    scene bg-gif
    "A tiny paper lantern blinks by the door."
    movie "data/talk.mp4"
    d "The television hums along."
    extend " Then it falls silent."
    stop movie
    scene bg-room
    $ drink = ""

label ask_drink:
    a "Something warm before bed?"
    menu:
        "Tea, please":
            $ drink = "tea"
            jump nightcap
        "Cocoa":
            $ drink = "cocoa"
            $ warmth += 1
            d "I will melt the chocolate slowly."
            jump nightcap
        "Not yet":
            d "Take your time."
            jump ask_drink

label nightcap:
    "You settle by the window with your cup."
    if drink == "tea":
        d "The tea is strong and dark."
    elif drink == "cocoa":
        d "The cocoa is sweet and thick."
    a "The rain has stopped."
    if warmth >= 2:
        a "The whole house feels warm now."
    elif warmth == 1:
        a "One warm corner is enough."
    else:
        a "The cold creeps back in."
    scene candle
    a "A candle gutters on the sill, then holds still."
    "The house sleeps."
    jump night_noise

# The nightcap (Phase 60): a menu whose choices jump to a label they share
# (one an empty choice, one a refusal jumping back through its lead-in);
# an `if` chain on the drink chosen, `drink` reset in label flow before the
# menu; a counter chain on `warmth`, which the first menu's "Warm the room
# again" and the cocoa raise; and an ATL frame list with mixed pauses,
# played twice and held, with a line said over it.
default warmth = 0

image candle:
    "data/candle-1.png"
    pause 0.3
    "data/candle-2.png"
    pause 0.15
    "data/candle-3.png"
    pause 0.15
    repeat 2

# Translations: game/tl/ holds German (de), Simplified Chinese (zhCN) and an
# unknown language name (klingon). The line inside the `if` of label inside
# repeats a later line of the same label, so Ren'Py suffixes the later one's
# translation identifier with _1. The `extend` line after the television's
# line continues it in one box: one item, whose translation joins both
# lines' translations.

# The noise in the night (Phase 60 item 9j): a failure scene, `spilled`,
# that an outer choice and a choice of a menu nested in another choice
# both reach before the routes meet at `morning`. The converter lays it
# out once, as a shared span of the outer menu that rejoins the story.
label night_noise:
    scene black
    "A crash downstairs wakes the house."
    menu:
        "Creep down the stairs":
            a "Every step creaks louder than the last."
            menu:
                "Feel for the light switch":
                    "Your hand finds the shelf instead."
                    jump spilled
                "Wait for your eyes to adjust":
                    a "Shapes settle out of the dark."
            a "Only the cat, by the empty bowl."
            jump morning
        "Call out from bed":
            d "Hello? Who is there?"
            jump spilled
        "Pull the blanket over your head":
            "Sleep comes back, slowly."
            jump morning

label spilled:
    "The cat bolts, and a jar of honey hits the floor."
    d "Well. Now everyone is awake."
    jump morning

label morning:
    scene bg-room
    a "Morning comes, grey and kind."
    jump day_begins

# The day (Phase 61). Everything below sits after the night's scenes, so
# the ids and line numbers above stay as they were.
# - A queued sound: the bell rings when the knock ends (`queue sound`
#   after a `play` on its channel); its file is used nowhere else.
# - An ATL frame list that dissolves between frames, one frame creaking
#   through a function whose body is one `renpy.sound.play`.
# - The old film again, played by `renpy.movie_cutscene`.
# - A "which path to follow first" menu: each room ends in an `if` on the
#   menu's variable, jumping to the other room or, once both are read,
#   on to `midday`. It becomes a pure choice.
# - A choice made on a screen of picture buttons, the value copied into
#   a `[walk]` field; staying in jumps back to the screen's label (a
#   "return" route). German players see their own lake button
#   (`tl/de/walk_lake.png`, found by the name the screen wrote).
# - Menus nested in a choice that set one variable on every way; the
#   chain after them follows the outer menu through the inner one.
# - A cross-linked cluster: the orchard, reached from the first menu and
#   from the lane's menu, holds a menu of its own, and two of the menus
#   end at the porch. The orchard is laid out once, holding its menu.

init python:
    def creak(trans, st, at):
        renpy.sound.play("audio/door.wav")

image lantern:
    "data/candle-1.png"
    pause 0.4
    "data/candle-2.png" with Dissolve(0.2)
    function creak
    pause 0.4
    "data/candle-3.png" with Dissolve(0.3)
    pause 0.4
    repeat

screen afternoon_walk():
    button:
        add "walk_lake.png"
        text "Down to the lake"
        action Return("lake")
    button:
        add "walk_woods.png"
        text "Into the woods"
        action Return("woods")
    textbutton "Stay in" action Return("stay")

label day_begins:
    play sound "audio/door.wav"
    queue sound "audio/chime.wav"
    d "Someone knocks, and the old bell answers."
    scene lantern
    a "The lantern on the porch breathes slowly in and out."
    $ renpy.movie_cutscene("data/clip.mp4")
    d "The film runs once more, then the reel clicks off."
    menu:
        "Where should the morning start?"
        "The kitchen":
            $ first_room = "kitchen"
            jump kitchen
        "The garden":
            $ first_room = "garden"
            jump garden

label kitchen:
    scene bg-room
    a "Bread rises by the warm stove."
    d "There is flour on every surface."
    if first_room == "kitchen":
        jump garden
    else:
        jump midday

label garden:
    scene bg-yard
    g "Dew on the gravel, cold underfoot."
    "A blackbird watches from the hedge."
    if first_room == "garden":
        jump kitchen
    else:
        jump midday

label midday:
    scene bg-room
    a "Lunch is cleared away."

label pick_walk:
    d "Where shall we walk this afternoon?"
    call screen afternoon_walk
    $ walk = _return
    if _return == "lake":
        g "The [walk], then. The water lies flat and bright."
    elif _return == "woods":
        g "The [walk], then. Pine needles soften every step."
    elif _return == "stay":
        a "Too sleepy to go anywhere. Ask again in a minute."
        jump pick_walk
    "The afternoon slips by."
    a "Supper outside or in?"
    menu:
        "Outside, under the pear tree":
            $ supper = "tree"
            g "The table wobbles on the grass."
        "Inside":
            d "Then which room?"
            menu:
                "The kitchen table":
                    $ supper = "kitchen"
                    d "Close to the stove."
                "By the window":
                    $ supper = "window"
                    a "Where the last light comes in."
            d "Plates and candles, then."
    "Supper is slow and long."
    if supper == "tree":
        g "Pears drop into the grass while we eat."
    elif supper == "kitchen":
        d "The stove ticks as it cools."
    elif supper == "window":
        a "The window goes dark, pane by pane."
    "The dishes can wait until morning."

label night_walk:
    scene black
    a "One more walk before bed?"
    menu:
        "Take the lane":
            jump lane
        "Cut through the orchard":
            jump orchard

label lane:
    "The lane is lit by a single lamp."
    menu:
        "Turn into the orchard":
            jump orchard
        "Head home":
            jump porch

label orchard:
    g "The orchard smells of fallen apples."
    menu:
        "Fill a pocket with apples":
            jump apples
        "Head home":
            jump porch

label apples:
    a "Three apples, still cold from the night."
    jump bedtime

label porch:
    d "The porch light is still on."
    jump bedtime

label bedtime:
    scene bg-room
    a "The house is warm, and the day is done."
    jump next_day

# The next day (Phase 63). Everything below sits after the first day's
# scenes, so the ids and line numbers above stay as they were.
# - Auto-voice files: a literal `config.auto_voice` pattern names a voice
#   file per line by its translation identifier. Three lines below have
#   one under voice/, and German has its own recording of the first
#   (`tl/de/voice/`); Viktor's line above keeps its own `voice` statement.
# - A "which path to follow first" menu whose chains play a short scene
#   (a door, a dark screen, a blank line) before going on to the other
#   storyline, once between the two. The baker's storyline holds a menu
#   whose choices both fall through to its chain.
# - A screen choice of image buttons whose pictures are full-screen
#   canvases, transparent but for one stall each (shipped trimmed). Each
#   route opens with a confirmation: "Go on", or "Choose again", which
#   jumps back to the screen's label (a route going back to the screen).

define config.auto_voice = "voice/{id}.ogg"

screen market_stalls():
    imagebutton idle "stall_fish.png" action Return("The fish stall") focus_mask True
    imagebutton idle "stall_flowers.png" action Return("The flower stall") focus_mask True

label next_day:
    scene bg-yard
    a "Next morning, the whole street is awake."
    menu:
        "Who should we visit first?"
        "The baker":
            $ first_visit = "baker"
            jump baker
        "The potter":
            $ first_visit = "potter"
            jump potter

label baker:
    scene bg-room
    d "The baker slides a warm loaf across the counter."
    menu:
        "The baker waits, smiling."
        "Ask for a second loaf":
            d "He wraps it in paper with a wink."
        "Thank him and go":
            a "We wave from the doorway."
    if first_visit == "baker":
        play sound "audio/door.wav"
        scene black with dissolve
        " "
        jump potter
    else:
        jump market

label potter:
    scene bg-yard
    g "The potter's wheel hums under wet clay."
    "A row of blue cups dries in the sun."
    if first_visit == "potter":
        play sound "audio/door.wav"
        scene black with dissolve
        " "
        jump baker
    else:
        jump market

label market:
    scene bg-yard
    g "The market square is loud with voices."

label pick_stall:
    a "Which stall first?"
    call screen market_stalls
    if _return == "The fish stall":
        menu:
            "Queue at the fish stall?"
            "Go on":
                d "The fishmonger weighs a silver trout."
            "Choose again":
                jump pick_stall
        a "Supper is settled, then."
    elif _return == "The flower stall":
        menu:
            "Queue at the flower stall?"
            "Go on":
                g "Yellow tulips, wrapped in newspaper."
            "Choose again":
                jump pick_stall
        a "The kitchen will smell of spring."
    "The church bell rings noon over the square."
    a "Home, then, with full baskets."
    jump evening

# The evening (Phase 64). Everything below sits after the next day's
# scenes, so the ids and line numbers above stay as they were.
# - A "which path to follow first" menu whose join opens with a sound:
#   the supper bell (`play sound`) comes before the join's first
#   picture, and rings on the join's first item.
# - Sprites over a scene: Ana and Dmitri standing at the left and the
#   right, and the cat, a `layeredimage` whose eyes open and shut by
#   attribute, at the centre between them.
# - A second "which path to follow first" menu whose join opens with a
#   decision: the join's label is a menu whose every way says a line.
# - A choice of songs, each confirmed: the waltz's "Pick another" says
#   a line before going back to the choice (a go-back route with content
#   of its own), the march's goes straight back (filler, as the market's
#   "Choose again" does).
# - Ana's letter as an NVL page (`kind=nvl`), cleared between pages, then
#   a `show text` caption.
# - A phone chat in a statement of the game's own, `chat`, registered
#   below, which the statement hook beside game/ (chat_hook.py) turns
#   into lines in the phone's text box, in the game's own bubbles, with
#   the phone a sprite; its `TEXT_TAGS` maps the game's `{whisper}` tag
#   to italics.

define an = Character("Ana", kind=nvl)

image ana standing = "data/fig-ana.png"
image dmitri standing = "data/fig-dmitri.png"
image phone = "data/phone.png"

layeredimage cat:
    always "data/cat-body.png"
    group eyes:
        attribute open default "data/cat-eyes-open.png"
        attribute shut "data/cat-eyes-shut.png"

python early:
    def parse_chat(lexer):
        who = lexer.simple_expression()
        what = lexer.string()
        return (who, what)

    def run_chat(parsed):
        who, what = parsed
        renpy.show_screen("phone_message", who=who, what=what)
        renpy.pause()

    renpy.register_statement("chat", parse=parse_chat, execute=run_chat,
                             translatable=True)

init python:
    def whisper_tag(tag, argument, contents):
        return [(renpy.TEXT_TAG, "size=-4")] + contents + [
            (renpy.TEXT_TAG, "/size")]

    config.custom_text_tags["whisper"] = whisper_tag

label evening:
    scene bg-room
    a "The evening has two small jobs in it."
    menu:
        "Which job first?"
        "Wind the clock":
            $ first_job = "clock"
            jump wind_clock
        "Feed the cat":
            $ first_job = "cat"
            jump feed_cat

label wind_clock:
    d "The key turns twelve times, and the clock ticks again."
    if first_job == "clock":
        jump feed_cat
    else:
        jump supper_bell

label feed_cat:
    a "The cat eats as if it has never been fed."
    if first_job == "cat":
        jump wind_clock
    else:
        jump supper_bell

label supper_bell:
    play sound "audio/chime.wav"
    scene bg-room
    show ana standing at left
    a "That is the supper bell."
    show dmitri standing at right
    d "Already? I have only just sat down."
    show cat at center
    "The cat settles on the rug between them."
    show cat shut
    "Its eyes close slowly."
    hide ana
    hide dmitri
    hide cat
    a "Who washes up tonight?"
    menu:
        "Who washes up first?"
        "Ana washes":
            $ first_sink = "ana"
            jump ana_washes
        "Dmitri washes":
            $ first_sink = "dmitri"
            jump dmitri_washes

label ana_washes:
    a "I wash, you dry."
    if first_sink == "ana":
        jump dmitri_washes
    else:
        jump after_dishes

label dmitri_washes:
    d "I wash the pans, you put them away."
    if first_sink == "dmitri":
        jump ana_washes
    else:
        jump after_dishes

label after_dishes:
    menu:
        "Put the kettle on":
            d "The kettle sings within a minute."
        "Open the window":
            a "Cold air and the smell of rain come in."

label pick_song:
    a "Shall I play something?"
    menu:
        "The waltz":
            menu:
                "Play the waltz?"
                "Play it":
                    "The waltz turns slowly around the room."
                "Pick another":
                    d "Not the waltz. It always makes me sleepy."
                    jump pick_song
        "The march":
            menu:
                "Play the march?"
                "Play it":
                    "The march stamps along, much too loud."
                "Pick another":
                    jump pick_song
    d "{whisper}The cat is asleep, keep it soft.{/whisper}"

label letter:
    scene black
    nvl clear
    an "Dear Mira, the house is warm again."
    an "The clock runs, the cat is fed, and we washed up together."
    nvl clear
    an "Come in spring. The pear tree will be in flower."
    show text "Later that night"
    pause 1.0
    hide text

label phone_chat:
    scene bg-room
    show phone at truecenter
    "The phone buzzes on the table."
    chat mira "Got your letter! Spring it is."
    chat ana "The pear tree is waiting for you."
    chat mira "{whisper}Tell Dmitri I said hello.{/whisper}"
    hide phone
    a "I put the phone face down and turn out the lamp."
    jump film_night

# The film night (Phase 65). Everything below sits after the evening's
# scenes, so the ids and line numbers above stay as they were.
# - Sprites over a looping video: the old film as a `Movie` image, Ana
#   and then Dmitri standing in front of it while it plays on.
# - A `hide` of the scene's own tag: the room goes, and the note, an
#   opaque picture smaller than the screen, stands on black. German
#   readers see their own note (`tl/de/data/note.png`), a translated
#   sprite.
# - Timed ATL on a street at night: a slow push-in over three lines,
#   and a Ken Burns loop (a pan back and forth on a zoomed picture, for
#   ever).
# - A white camera flash (a `Fade` through white) and a punch on a line
#   with no picture change (`vpunch`).
# - A firefly in the yard's corner: a frame list shown at `topright`,
#   one frame ticking through a function whose body is one
#   `renpy.sound.play`.
# - Each of Ren'Py's other built-in transitions in turn: a wipe, a
#   slide, a slide away, a push, an iris, a zoom, an `ImageDissolve`
#   with a mask picture, squares, blinds and a pixellation.

image film = Movie(play="data/clip.mp4")
image note = "data/note.png"
image street = "data/street.png"

transform push_in:
    zoom 1.0
    linear 6.0 zoom 1.25

transform ken_burns:
    zoom 1.2 xalign 0.0
    block:
        linear 4.0 xalign 1.0
        linear 4.0 xalign 0.0
        repeat

init python:
    def tick(trans, st, at):
        renpy.sound.play("audio/tick.wav")

image firefly:
    "data/firefly-1.png"
    pause 0.3
    "data/firefly-2.png"
    function tick
    pause 0.3
    repeat

label film_night:
    scene film
    show ana standing at left
    a "Dmitri found the old film again. It runs on a loop."
    show dmitri standing at right
    d "Nobody remembers how it ends."
    scene bg-room
    a "Someone has pinned a note to the door."
    hide bg-room
    show note
    "The note says only: back at nine."
    scene street at push_in
    g "Out in the street, the night leans closer."
    g "The roofs, the moon, the lit windows."
    "Nobody moves."
    scene street at ken_burns
    a "From the doorstep, the windows drift past one by one."
    d "Streets wander when you are tired."
    scene bg-yard with Fade(0.1, 0.0, 0.5, color="#fff")
    "Lightning, white and silent."
    d "Then the thunder." with vpunch
    show firefly at topright
    g "A firefly ticks in the corner of the yard."
    scene bg-room with wiperight
    a "The rain wipes the window clean."
    scene bg-yard with slideleft
    d "The yard slides back into view."
    scene bg-room with slideawayright
    a "And slides away again."
    scene bg-yard with pushup
    g "The storm pushes the clouds up and over."
    scene bg-room with irisout
    a "The lamp opens the room around us."
    scene bg-yard with zoomin
    d "The yard rushes up to meet the door."
    scene bg-room with ImageDissolve("data/mask-sweep.png", 1.0, 8)
    a "Shadow sweeps across the floor."
    scene bg-yard with squares
    g "The yard comes back square by square."
    scene bg-room with blinds
    a "Light through the blinds."
    scene bg-yard with pixellate
    "The film night ends in a blur."
    jump late_night

# The late night (Phase 66). Everything below sits after the film night's
# scenes, so the ids and line numbers above stay as they were. Each shape
# is one where Ren'Py moves on by itself:
# - A `hide` of the scene's picture with a dissolve, then Ren'Py's
#   `black` and a line: the dissolve to black is the line's fade out,
#   with no stop on black before it.
# - A timed pause over a picture: the room moves on by itself after its
#   dissolve and the pause, and the line after it is said over it.
# - A flip-book drawn in label flow over the room, `show`, `pause` and
#   `hide` of three clock pictures, the tick at the second: one
#   animation that plays once and moves on by itself, then the line over
#   the room again.
# - A line in parts: `{w}` waits for a key, `{w=1.0}` shows the rest by
#   itself after a second, and `{nw}` moves the line on by itself.
#   German readers get the line with their own tags.
# - A double space in a line, which Ren'Py's lexer shows as one.

image clock-1 = "data/clock-1.png"
image clock-2 = "data/clock-2.png"
image clock-3 = "data/clock-3.png"

label late_night:
    scene bg-yard
    g "The storm has passed. The yard drips in the dark."
    hide bg-yard with dissolve
    show black
    "The yard lamp goes out."
    scene bg-room with dissolve
    pause 1.0
    a "Inside, the lamp still burns."
    show clock-1
    pause 0.1
    hide clock-1
    show clock-2
    play sound "audio/tick.wav"
    pause 0.1
    hide clock-2
    show clock-3
    pause 0.1
    hide clock-3
    d "The hall clock ticks round to midnight."
    a "Listen.{w} The clock has stopped.{w=1.0} No, there it goes.{nw}"
    d "Time  for bed, then."
    jump small_hours

# The small hours (Phase 67). Everything below sits after the late
# night's scenes, so the ids and line numbers above stay as they were.
# Each shape is one where Ren'Py never stops on a screen with no line:
# - The street shown before an `if` on the choice just made, with no
#   choice screen of its own: the arm's first line is said over the
#   street, which moves on at once (the `follows` decision's `after`).
# - The yard shown, then shown again at once with a transform before
#   its line: one item, the yard as it ends up.
# - The street shown just before a `scene` with a `with` clause: Ren'Py
#   starts the dissolve from the street, an item shown for no time.
# - Two transitions in a row: the room dissolves out, the game's own
#   black picture (`dark`), then the yard fades in: one fade, its fade
#   out the dissolve.
# - A route ending in a `hide` and a `jump` to a join that hides the
#   other route's picture and shows its own: the screen the `hide`
#   leaves is never a stop.
# - A shake after a dissolve (`with vpunch` after `scene ... with
#   dissolve`): the yard shakes once its dissolve ends.
# The yard here is its own picture (`yard`, a shed, a tree and a
# fence), not the plain `bg-yard` of the scenes above, so the zoom and
# the shake show.

image dark = "data/dark.png"
image yard = "data/yard.png"

label small_hours:
    scene bg-room
    a "Something woke me. The window, or the door?"
    menu:
        "Check the window":
            $ checked = "window"
            a "I cross to the window in the dark."
        "Check the door":
            $ checked = "door"
            d "I go down to the door."
    scene street
    if checked == "window":
        a "Only the wind, pressing at the glass."
    else:
        d "Locked tight. Nobody on the step."
    show yard
    show yard at push_in
    g "Out the back, the yard lies still."
    scene street
    scene bg-room with Dissolve(0.3)
    a "Back in, and the door shut behind me."
    hide bg-room with dissolve
    show dark
    show yard with fade
    g "I doze, and dream of the yard."
    scene bg-room
    a "Awake again. The note, or the yard?"
    menu:
        "Read the note again":
            show note
            "Back at nine, it still says."
            hide note
            jump first_light
        "Look out at the yard":
            show yard
            g "Still dark out there."
            jump first_light

label first_light:
    hide yard
    show street
    d "Grey light comes up along the street."
    scene yard with dissolve
    with vpunch
    g "The gate bangs shut in the wind."
    return
