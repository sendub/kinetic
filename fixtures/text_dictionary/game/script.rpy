# An invented story whose say statement looks its lines up in a JSON
# dictionary (docs/plan.md Phase 68 item 15d): the script is written in
# German, the game shows the column of the player's language, English
# by default. Its pictures, waits and music go through statements of
# its own, registered below.

define l = Character("Lena", who_color="#c8e0f0")
define k = Character("Der Kapitän", who_color="#f0d8a8")
define config.name = phrase("Der stille Hafen")

init -10 python:
    import json

    phrasebook = json.loads(renpy.file("phrasebook.json").read())
    phrase_columns = {None: 0, "english": 1, "french": 2}
    last_speaker = "narrator"

    def phrase(text):
        lang = _preferences.language
        if lang not in phrase_columns:
            lang = "english"
        key = last_speaker + "|" + text
        if key not in phrasebook:
            key = text
        if key not in phrasebook:
            return text
        found = phrasebook[key][phrase_columns[lang]]
        if found == "":
            found = phrasebook[key][phrase_columns["english"]]
        return found

    def say_parse(lex):
        who = lex.simple_expression()
        what = lex.simple_expression()
        if what is None:
            return (None, who)
        return (who, what)

    def say_execute(parsed):
        global last_speaker
        who, what = parsed
        what = what[1:-1]
        if who is None:
            last_speaker = "narrator"
        else:
            last_speaker = who
        renpy.say(getattr(store, who) if who else None, phrase(what))

    renpy.register_statement("", parse=say_parse, execute=say_execute,
                             translatable=True)

    # slide N [code]: the slide's picture, with the transition its code
    # names.
    def slide_find(name):
        path = "images/slides/slide_" + str(name) + ".png"
        if renpy.loadable(path):
            return path
        return "images/slides/" + str(name) + ".png"

    def slide_parse(lex):
        return (lex.simple_expression(), lex.rest())

    def slided_parse(lex):
        return (lex.simple_expression(), "d")

    def slide_execute(parsed):
        name, code = parsed
        renpy.scene()
        renpy.show_screen("slide_screen", slide_find(name))
        if code:
            codes = {"d": dissolve, "f": fade}
            if code in codes:
                renpy.with_statement(codes[code])
            else:
                renpy.with_statement(renpy.eval(code))

    renpy.register_statement("slide", parse=slide_parse,
                             execute=slide_execute)
    renpy.register_statement("slided", parse=slided_parse,
                             execute=slide_execute)

    # wait: a click before the story goes on.
    def wait_parse(lex):
        return None

    def wait_execute(parsed):
        renpy.hide_screen("say")
        renpy.pause()

    renpy.register_statement("wait", parse=wait_parse, execute=wait_execute)

    # tune NAME, tune stop: the music.
    def tune_parse(lex):
        return lex.simple_expression()

    def tune_execute(name):
        if name == "stop":
            renpy.music.stop(channel="music", fadeout=1.0)
            return
        renpy.music.play("audio/" + str(name) + ".ogg", channel="music",
                         loop=True)

    renpy.register_statement("tune", parse=tune_parse, execute=tune_execute)

    # darken N: the music stops, the screen goes black for N seconds.
    def darken_parse(lex):
        return lex.rest()

    def darken_execute(seconds):
        tune_execute("stop")
        slide_execute(("black", "d"))
        renpy.pause(float(seconds))

    renpy.register_statement("darken", parse=darken_parse,
                             execute=darken_execute)

    # mood NAME: a game's own state the converter does not read.
    def mood_parse(lex):
        return lex.simple_expression()

    def mood_execute(name):
        while renpy.music.is_playing():
            renpy.pause(0.1)

    renpy.register_statement("mood", parse=mood_parse, execute=mood_execute)

screen slide_screen(path):
    add path

screen say(who, what):
    window id "window":
        if who is not None:
            text phrase(who) id "who"
        text what id "what"

screen choice(items):
    vbox:
        for i in items:
            textbutton phrase(i.caption) action i.action

label start:
    $ boat = phrase("Möwe")
    tune harbour
    slide 1 f
    "Der Hafen liegt still im Morgennebel."
    l "Ich warte seit einer Stunde auf das Boot."
    k "Die [boat] kommt immer zu spät."
    wait
    slided 2
    l "Wohin fahren wir heute?"
    menu:
        "Zur Insel.":
            k "Dann halte dich gut fest."
        "Zurück ins Dorf.":
            k "Wie du willst."
    mood calm
    darken 1.0
    slide 3 d
    "Am Abend ist der Hafen wieder leer."
    return
