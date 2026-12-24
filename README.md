# Kinetic

Kinetic plays kinetic visual novels: stories you read rather than steer,
told in pictures, animation, video, text and sound. A game is a folder.
A reader double-clicks its `index.html` and it plays from disk in a
browser such as Safari or Chrome, or opens the game's own Mac or Windows
app beside it. There is nothing to install, no server and no network. An
author converts an existing Ren'Py game with one command, or writes the
folder by hand.

**[Try it in your browser](https://sendub.github.io/kinetic/)**: the
demo tour, where every line explains what it shows.

![A speaker's line in her own colours, with italic and bold from Ren'Py text tags](docs/images/reading.png)

## Why not Ren'Py?

Ren'Py is an engine for interactive visual novels: menus, variables,
save slots, scripting. A kinetic novel needs little of that and gains
from what Kinetic does instead:

- **Nothing to install.** The folder is the game. `kinetic apps` adds a
  Mac app and a Windows program to it, with no compiler, Xcode or Go on
  the author's machine.
- **Every step within a frame.** Space, the wheel, a jump or a click on
  the map shows the next screen within 1/24 s, measured in
  [docs/perf.md](docs/perf.md).
- **The wheel goes everywhere you have been.** Scroll back and forward
  through everything you have read, across routes and across restarts.
  Ren'Py's rollback keeps a limited history, 128 steps by default.
- **A map of the story.** `m` shows every decision and route, what you
  have played, where you are, your bookmarks and the story's chapters.
  Click a decision, route or chapter you have reached to go there.
- **No save slots.** Progress saves as you read, and `b` bookmarks a
  moment, which waits on the map where you took it.
- **Every route, hands off.** Play all routes, on by default, reads each
  route in turn, shortest first, so a reader sees the whole story
  without choosing.
- **Many languages, and spoken lines.** One folder holds a game in
  several languages, and the player's own words come in 39, following
  the reader's system language ([Languages](docs/player.md#languages)).
  In the apps, a game whose characters have voices can speak every line,
  generated on the reader's computer.
- **A conversion you can check without watching.** `kinetic extract`
  reads a Ren'Py game as Ren'Py runs it (`.rpy`, compiled `.rpyc`,
  `.rpa` archives) and keeps its speaker colours, dissolves, fades, text
  tags, translations (their pictures too) and sound, and its look:
  sprites and layered images over the scene and over its videos and
  animations, ATL motion such as pans and zooms, screen shakes, every
  built-in Ren'Py transition, NVL pages, and a game's own statements,
  such as phone chats, drawn in its own text boxes through a small
  hook. It keeps the game's pace too: timed pauses and flip-books move
  on by themselves, lines the game paused come in parts, and the reader
  stops only where the game waits for a click. Its menus, and
  choices made on picture buttons, become decisions whose routes meet
  again where the game's do, a scene several choices lead to shows once,
  and its `if` tests on the story's variables become decisions too. A
  free-roam game, played on a map over many days, becomes one story,
  though most large ones still come in the order of their scripts, not
  the order they play.
  Converting a game again with `--previous` keeps readers' places and
  bookmarks. `kinetic report`, `routes`, `validate` and `check` print what
  you, or an AI agent doing the conversion, need to compare it with the
  original, and `kinetic media rebuild` remakes every media file byte
  for byte from the original game.

What Kinetic leaves out: game logic, variables, and title or menu
screens. The converter fills a `[name]` in a line with the variable's
value where it knows it. A title card or credits are pictures and text
in the story.

## A look around

![The Esc screen: the keys on the left, the settings on the right](docs/images/esc-screen.png)

**Esc** opens the keys and every setting, over anything, a choice
included. Esc or Space closes it.

![The branch map at Fit: three decisions in three states](docs/images/map.png)

**m** opens the branch map. The first decision reads 2/2: both its
routes played, a bookmark on each, and the blue line over the top is the
way back to the choice. Hovering route 2 lights its whole path, the way
back included, and dims the rest. The second reads 1/2, the route you
picked last marked in gold, with "you are here" on it. The third, not
reached yet, is a faded "?" whose question and routes stay hidden while
Spoilers is off.

![Bookmarks on both routes of a fork, the newest hovered](docs/images/bookmarks.png)

**b** bookmarks the moment. Each bookmark is a picture on the map where
you took it, here one on each route of a fork; the newest has a gold
outline, and hovering one shows when you took it and its delete button.
Click one to read on from there.

## For players

Double-click the game's `index.html`, or its app. The browser goes
fullscreen on your first key. Space reads on, the wheel moves back and
forth, and Esc lists everything else. Your place, what you have seen and
your bookmarks are kept for next time; Export and Import on the Esc
screen carry them to another machine.

[docs/player.md](docs/player.md) describes every key, screen and setting
in full.

## For authors

Kinetic's tools are one command, `kinetic`, installed from the Python
wheel on each [GitHub
release](https://github.com/sendub/kinetic/releases) (Python 3.12 or
later). `kinetic setup` then fetches the pinned media tools once:

```sh
python3 -m venv ~/kinetic-venv
~/kinetic-venv/bin/pip install https://github.com/sendub/kinetic/releases/download/v1.23.0/kinetic-1.23.0-py3-none-any.whl
~/kinetic-venv/bin/kinetic setup
```

With `~/kinetic-venv/bin` on your PATH, convert a Ren'Py game, check it
and make the folder readers get:

```sh
kinetic extract ~/games/MyGame my-game
kinetic report my-game
kinetic assemble my-game my-game-play
kinetic check my-game-play --steps all
kinetic apps my-game-play --mac --windows
```

Converting runs on an Apple silicon Mac and on 64-bit Windows or Linux
on Intel or AMD. `kinetic check` also needs Node.js 22.12 or later, and
the Mac app needs a Mac to make it.

[CREATE.md](CREATE.md) is the full guide: every check, episodes, writing
a folder by hand (text tags, speaker colours, transitions, sound),
giving characters voices, translating, the apps and testing.
[docs/content-format.md](docs/content-format.md) specifies the folder,
and [CHANGELOG.md](CHANGELOG.md) lists what each release changed.

## License

Kinetic (the player, the Mac and Windows apps, the converter and the
tools) is under the MIT License, in [LICENSE](LICENSE). The converter's
copy of unrpyc keeps its own MIT notice
(`converter/vendor/unrpyc/LICENSE`); it stays in this repo and never
goes into a game folder.

A game folder carries the notice itself: its `index.html` and `app.js`
open with it as a comment. The Mac app holds it in
`Contents/Resources/LICENSE` and shows a one-line copyright in Finder's
Get Info. The Windows program holds it in its resources, beside Go's
BSD-3-Clause notice for the Go runtime built into it, and shows the
copyright line in its file properties. An author who ships the folder
and apps as built owes nothing more.
