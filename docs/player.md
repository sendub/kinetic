# Playing a Kinetic Game

How the Kinetic player behaves for a reader: every key, control, screen
and setting, in full. README.md is the short overview; CREATE.md is the
author's guide. This file records the intended behaviour, so a change to
the player changes this file in the same commit. The key list on the Esc
screen comes from the player's own key table
(`player/src/render/keys.ts`), and its words from the catalogue
(`player/src/i18n/en.ts`).

## Opening a game

A game is a folder. In a browser, double-click its `index.html`: it
plays from disk, with no install, no server and no network. A game may
also come as its own app beside the folder, `<title>.app` on a Mac and
`<title>.exe` on Windows (The apps, below).

The first time a game opens, and again after Reset progress, the Esc
screen shows before anything starts, listing the keys; Esc or Space
closes it and the story begins. After that a game resumes on the screen
you left. The browser tab shows the game's `title`.

In a browser the player goes fullscreen on the first key press or click
other than Esc or a ⌘, Ctrl or Alt shortcut, so that first key can
simply be Space; whenever you have left fullscreen, the next such key or
click goes back, unless Window is chosen on the Esc screen. It does not
when the window already fills the screen.

To look at one item without reading up to it, an author adds
`#start=<id>` to the page's address (CREATE.md, "Playing the folder").

## Reading

- **Space**: next item. Manual is the default: one press, one item (on a
  line shown in parts, its next part). In auto-forward, Space turns
  auto-forward off and stays on the item.
- **h**: hide or show the text.

Text sits over the picture: dialogue with the speaker's name above it,
thoughts (drawn differently), and narration with no name. A run of text
items keeps the previous picture or video on screen, a video playing on.
A character who changes over a playing video or animation as you read
on leaves it playing on from where it is (since 1.20.0); going back,
the wheel, a jump or a reload start it again.
Where routes meet again after a choice, the lines go on over the picture
your own route left on screen, and rewinding to them, a bookmark of
them (its card on the map too) and a reload show that same picture.
A game can mark a picture as one that does not carry on, such as a
title card between scenes (since 1.16.0): it shows while it is the
current screen, and the lines after it go back to the picture before
it on your path.
A speaker can have colours of their own, one for the name and one for
the lines; a coloured thought stays italic and is drawn dimmer. A line
can carry emphasis (italic, bold, underline, strike-through) and line
breaks, written with Ren'Py's own text tags (`{i}`, `{b}`, `{u}`, `{s}`,
`{p}` and the rest); `{fast}` and `{cps}`, which only time Ren'Py's
typing, are left out.
A line can come in parts, where the game paused it (since 1.21.0):
reading on shows the text up to a `{w}` or a `{p}`, and Space shows the
rest, after `{p}` on a new line. The line is laid out whole from its
first part, so the words already shown never move as the rest comes in.
A part the game timed (`{w=1}`) shows the rest by itself after that
time, or at once on Space, and a line marked to move on (`{nw}`) goes on
to the next screen by itself once you have had its reading time, or
after the time the game gave it. Only reading on shows a line in parts:
the wheel, a bookmark, `e`, `u`, a jump on the branch map, a reload, a
resume and skip show it whole, and a line that moves on by itself waits
there. A translated line shows in its own language's parts. A player
older than 1.21.0 shows every line whole and waits.
Some lines can sit in a text box of the game's own instead of the band
at the bottom (since 1.19.0): a phone's chat, say, its messages in the
game's own bubbles on the phone's screen, the other person's at the left
and yours at the right, each name above its bubble. The chat's earlier
messages stay above the newest one, which is at the bottom, and the
oldest leave off the top as the screen fills, as on a phone. Rewinding
shows the chat as it was at that line, and a jump, a bookmark or a
reload shows the messages you read on your way there, never another
route's. A game written in Ren'Py's NVL mode shows its lines as a page
over the whole screen, darkened, filling from the top with the text set
in from the edges; a line spoken outside the page shows in the band with
the page hidden, and the page comes back with its earlier lines at its
next line. A title card a game shows with `show text` sits alone in the
middle of the screen. The band
is hidden while such a line shows; **h** hides the
box too, and so do a choice and a skip. Everything else treats these
lines as any line: Space, the wheel, skip, auto-forward, bookmarks,
languages and spoken lines. The text is your own system font, scaled
with the picture.

Pictures, animations (a few pictures looped) and videos fill the screen
without stretching. A picture can be a scene with characters drawn over
it (since 1.19.0): the scene and its characters scale together, so each
stays in its place at any window size, in fullscreen and with bars
beside or above the scene, and anything reaching past the scene's edge
is cut off there. Such a scene appears only once the scene and every
character have loaded, never half-built, its line with it; the picture
and line before stay on screen until then (at most 2 seconds). A
dissolve to the same scene with one character changed shows only that
character changing. An animation or a video loops under the lines said
over it, or plays its loops (a video, its passes) and then holds its
last picture under them; skipping, rewinding, reloading or jumping onto
one of those lines shows that last picture.
Any picture you reach before it has loaded, by pressing Space quickly,
say, comes in with its line once it has (since 1.24.0): the picture and
line before stay until then, for a second at most, so no black shows
between them. Another Space meanwhile goes on to the next line at once.
An animation whose frames load slower than it plays keeps the frame
before on screen in the same way, and stays in time.
A picture can dissolve in over the one before, or fade through black,
and an animation's frames can dissolve one into the next (under a
reduced-motion setting they cut) and play a sound as a frame shows
(since 1.16.0).
Since 1.20.0 a picture can come in as the game's other built-in
transitions draw it: a fade through another colour (a white flash), a
wipe from one edge, the new scene sliding in over the old, the old
sliding away off the new, the new pushing the old off, a rectangle
opening from the centre or closing to it, a zoom from or to a
point, the new scene coming in through a pattern's shades (a sweep, a
circle, the game's own pattern), in squares or through blinds, and the
old scene breaking into ever larger blocks and the new one coming back
out of them; and several in a row, such as two white flashes. Each
stays inside the scene, the black bars beside it untouched. A browser
that cannot draw the pattern, square, blind or block kinds cuts.
A transition never holds up the text: the line shows at once, any key
ends the transition and does its own job, and skip, the wheel, jumps, a
reload and a reduced-motion setting cut.
A picture or a character can move while it shows (since 1.20.0), as
the game moves it: a slow zoom into a scene that keeps growing over
several lines, a pan back and forth, a fade-in, a white flash, a
character fading out as the scene changes. Motion never holds up the
text either, and a key that ends a transition leaves it moving. Reading
on keeps a motion going from line to line, and on into a changed
picture or expression where the game keeps the same movement running;
the wheel, going back, a
jump, a bookmark and a reload start it again from its beginning, as the
game would. The Esc screen and the branch map pause it, and behind
the help screen of a first visit it waits to start until that closes.
With the
system's reduced-motion setting (macOS: System Settings, Accessibility,
Display, Reduce motion) nothing moves: a motion that ends shows how it
ends (a fade-in shows the picture whole) and one that goes on for ever
shows its start, after any lead-in (a fade-in before a sway shows the
picture whole). A player older than 1.20.0 shows the pictures still.
A character or a sign over the picture may be animated too (since
1.20.0): a blink or a flicker plays its frames while it shows, under
reduced motion as well (frames cut rather than dissolve there, as an
animation's do), going on as reading moves on and starting again on
the wheel, a jump, a bookmark or a reload; a group of pictures over
the scene, such as clouds scrolling, moves together, each with its own
motion inside the group's.
The scene can shake for a moment (since 1.20.0), as a game shakes the
screen at a blow: the picture and everything on it move, a dissolve
under way included, while the line and its box stay still. A shake can
also start after the picture's transition (since 1.22.0), as a game
shakes the screen once a dissolve ends: the picture dissolves in with
the scene still, then it shakes. It shakes
when you read on to the line or jump to it (the branch map, a
bookmark, `e`, `u`), not when the wheel brings you back to it, a skip
passes it or a reload opens it, and with the reduced-motion setting it
never shakes; moving on, skipping or opening the Esc screen or the
branch map ends a shake at once, or one still waiting for its
transition. A bookmark's picture is never shaken.

Some screens move on by themselves (since 1.21.0), where the game
moved on with no click: a moment of black between scenes, a picture held
for a second, a flip-book of pictures drawn one after another. Reading
on to one shows it for its time, then goes on to the next screen as
Space would, the next picture's transition included, in manual reading
as in auto-forward. Space ends it at once. Such a screen is never a
place to stop: the wheel passes over it, and `e`, `u`, a bookmark, a
jump on the branch map, a reload and a resume land on the screen before
it (with none before it in its route, the first one after), from which
reading on plays it again. The Esc screen and the branch map pause its
time, and closing them runs the rest. A player older than 1.21.0 stops
on each one until you press Space.

## Moving through the story

- **Mouse wheel**: move back and forward through the story in story
  order, from wherever you are (a bookmark too), through the content you
  have seen. At a branch it follows the route you picked last there (with
  no pick known, the longest route you have seen part of, both ways);
  choice screens are steps it passes through, the route it takes
  highlighted. Forward stops at the furthest point you have read. One
  notch back and one forward always bring you back to the screen you
  left, with the same routes open (since 1.16.0), also where a route
  joins the story far on, past the end of the route or scene around its
  choice. Reading on from before a choice plays it again as the first time
  (routes already seen stay marked), so with Play all routes on every
  route plays again. It passes over the screens that move on by
  themselves (Reading).
- **e**: jump to the furthest point you have read in the story (on a
  screen that moves on by itself, the screen before it).
- **u**: go to the next unseen content wherever it is: an unplayed route
  (entered as if picked) or content earlier in the story, such as a
  prequel added by an update. Reading on from there plays the choices
  after it again as the first time, as from a chapter (since 1.18.0).
  On a resume, when such earlier content exists, a quiet notice says
  so: "Earlier content you haven't seen - press U."

Space plays an animation or a video each time you read onto it, content
read before included: where routes meet again, past a decision that
reads on, and into a route you or Play all routes pick. The wheel, a
jump (`e`, a bookmark, the branch map) or skip onto one you have read
shows it still instead: an animation's first picture, a video's
poster.

Navigation shows the new screen within 1/24 s (docs/perf.md).

## Auto-forward

- **a**: auto-forward on or off (Space also turns it off). A brief pill
  says "Auto-forward on" or "Auto-forward off" each time the mode
  changes, whichever key changed it.

Turning it on counts the time the item has already been on screen, so an
item already read moves on at once. It works on a choice screen too: the
choice waits for your answer, and the route you pick then plays in the
mode you set. Items advance at the auto-forward speed set on the Esc
screen; animations play a few times, and videos play out (or follow
their loop count or display duration). A video with a minimum play time
holds the dialogue over it until the clip has played that long. A voice
line you can hear holds auto-forward until it ends. A line shown in
parts holds each part for its own reading time and a timed part for its
time; a voice line starts with the first part and holds the last. Space
on a timed part, or on a line that moves on by itself, turns
auto-forward off and shows the rest or goes on. A screen that moves
on by itself (Reading) keeps its own time in auto-forward, with no
minimum; Space on it turns auto-forward off and goes on to the next
screen.

## Skip

- **Tab**: skip through content you have already seen, showing one still
  of each picture. It stops on the last seen item, and Space stops it on
  the current one.

A brief pill says "Skip on" when it starts and "Skip off" whenever it
stops, however it stops. Tab with nothing seen ahead, or at the end of
the story, does nothing and shows nothing. A skip stops at a choice; Tab
on a choice screen turns skip on (or off) without answering it, and once
you pick, it skips through the route if you have read it before (or says
"Skip off" if there is nothing seen to skip). Skip changes no sound
until it stops, and shows a line that comes in parts whole.

Each picture shows whole and at once: no dissolve or fade, a picture
that fades or moves in already in place, an animation or a video as one
still. A picture still loading is waited for, up to a second, with the
one before it left on screen. A black screen with no line is passed
without being shown (a browser playing a folder from your disk, and the
Windows app, cannot tell that a picture is black and show it as any
other). Of pictures that move on by themselves one after another
(Reading) you see one, and of one that shows for no time none. Where a
skip stops the picture stays whole, and the next Space plays on as ever.

Two settings under "When Tab skips" on the Esc screen change how it
skips: "Skip unseen content too" lets it run through unseen content, and
with "Play videos in full" on, videos play out during a skip and Space
cuts one short.

## Camera views in one video

- **← →** (Left and Right): on a video that marks several camera views
  (`segments`), after its last line, Space shows the views one by one
  before it moves on; Right steps to the next view without ever leaving
  the item, and Left to the view before. Each step shows "View n of m"
  in a brief pill. Elsewhere, and in auto-forward or skip, the arrows do
  nothing.

## Decisions

A decision shows a prompt and its routes; a shared lead-in and aftermath
play once. A route continues the story, comes back to the decision, or
ends. After a route ends you can pick another, and "Return to main
route" appears once the continuing route has been finished. A route
that comes back, or a shared scene that does (below), shows the choice
as you first saw it, over the line and picture it was asked on (since
1.18.0; before, over the route's last line); one wheel notch back
returns to the route's last line. After a
route that ends, the choice shows over its ending. Decisions
can nest; picking a route again plays the choices inside it as the
first time did (since 1.18.0). A route already played is marked "seen".
A route can also go
back to an earlier choice around it (a "Choose again" at a
confirmation inside a door's route): at its end that earlier choice is
offered again as you first saw it. Such a route that holds only its
choice's own words is marked filler by the game (since 1.19.0): Play
all routes never picks it, and the end card and **u** leave it alone.
Any other counts as a route like the rest (below).

- **1-9**: pick a route (or click it).
- **0**: "Return to main route", when that row is shown.
- **↑ ↓** move a highlight over every row and **Enter** picks it, which
  reaches routes past 9. Where pictured routes stand side by side,
  **← →** move it across them too (since 1.18.0).

Some content depends on an earlier choice: a game can mark a decision
as following an earlier one, each of its routes belonging to picks
there, or to picks at a choice inside one of its routes (the house, then
the attic). Such a decision asks nothing (before 1.24.0, only with Play
all routes off): the
route that goes with what you picked earlier starts at once, named by
its "Route: <label>" pill, or, when nothing goes with that pick, the
story simply reads on. If the player does not know an earlier pick it
needs (you came in by a bookmark), it shows its choice as any decision
does.
Walking back past it and reading on takes the same route again, or the
one for a new earlier pick. Its other routes stay reachable from its
choice screen with the mouse wheel, from the branch map and with `u`,
and Play all routes reads them as it goes back for the other routes of
the earlier choice (Play all routes, below).

A game converted from Ren'Py can carry the converter's own words, in
the game's language rather than the player's. A decision the game makes
from what happened earlier asks "Which fits your story so far?", its
routes named by what decides them ("If you chose: <choice>", "love 3 or
more", "met is set"); a choice the game offers only sometimes names its
condition in brackets ("Kiss her (love 3 or more)"); and a choice that
comes straight after another has a line before it, "Another choice
follows.", or "Your earlier choice decides what follows." before a
decision that follows an earlier one.

Several routes can end in one shared scene (a failure scene, say,
reached from a choice and from a choice inside another route), written
once. After such a route's end the story reads on into that scene with
no choice between, and you are still in the route you picked: no new
route pill shows, and the route is finished when the scene is. The
scene's end then carries on as a route's end does: back to the
decision, on past it, or the end. A scene that comes back shows the
choice as you first saw it, as a route that comes back does (since
1.18.0; before, over the scene's last line); one wheel notch back
returns to the scene's last line. The route you came into the scene by
stays your way in (since 1.16.0): the mouse wheel walks the scene and
back out of it by that route, and the map's jump into the scene, `u`,
a bookmark and a reload inside it keep it, so the scene's end goes on
as it would have. Walking or jumping into a route that leads to the
scene makes that route your way in; if nothing has led you into the
scene yet, it is the route you last picked that leads there. A shared
scene can hold a choice of its
own (since 1.16.0): it comes up inside the scene whichever route led
there, also when you have read all its routes by another way in (since
1.24.0, with Play all routes off; before, the story then ran on past
it, or into its first route), and it is one choice, so its seen marks
and your last pick there are the same from every route; the route you
picked into the scene stays yours under it, for a bookmark, a reload or
`u` too. A shared scene can also go on into another shared scene at its
end, with no choice between. The converted Ren'Py demo has both kinds:
after "The house sleeps.", "Call out from bed" and, inside "Creep down
the stairs", "Feel for the light switch" both read on into the scene of
the spilled honey with no new route pill; and on its night walk, "Cut
through the orchard" and the lane's "Turn into the orchard" both lead
into the orchard scene, whose own choice ("Fill a pocket with apples"
or "Head home") comes up there whichever way you came, and "Head home"
from the orchard or the lane reads on into the porch scene.

A list too long for the window scrolls inside the choice screen: with
the pointer over it the mouse wheel scrolls the list; elsewhere on the
screen the wheel moves through the story as usual.

A choice a game makes with picture buttons can show a picture on each
route (since 1.16.0), in the game's language when the language has its
own picture. Since 1.18.0 the pictures are large, and their shape sets
the layout:

- Landscape pictures: one row per route, as on any choice, the picture
  between the number and the label. Each picture is as tall as the
  window allows with every row still on screen, with room around the
  sheet.
- Portrait or square pictures: the routes stand side by side, each
  picture over its number and label, as wide as the window allows with
  all of them on screen. When that would make them small (many routes,
  a narrow window) they wrap onto balanced lines, the last line centred.
  On a phone held upright, landscape pictures stack this way too, each
  label under its picture.

A choice whose pictures mix shapes follows the shape most of them have
(rows on a tie). Every picture of a choice gets one frame size, so the
labels line up; a picture of another shape is drawn whole inside its
frame, and a small picture is scaled up to fill it. A route without a
picture, or whose picture fails to load, keeps an empty frame. "Return
to main route" is a plain row under the pictures. The choice appears
once its pictures have loaded, so it never jumps from one layout to the
other. A long label wraps beside or under its picture, and a list that
still does not fit scrolls as any long list does. A pictured route is
picked, highlighted and marked "seen" as any route is: by its number,
a click, or the arrows and Enter, where Left and Right also move across
side-by-side pictures. Right to left, the layout runs from the right.
Play all routes gives a picture no extra time: its label's words and
the second each row gets already time it. The branch map shows the
labels only.

### Play all routes

Kinetic plays interaction-free kinetic novels, so the "Play all routes"
setting is on by default. It plays every route, shortest first, with no
interaction: each choice still shows, with the route it will take
highlighted, counts down long enough to read the whole screen ("Play all
routes picks in n s"), then picks for you. After a route ends, the
choice's status line names it ("Back in time: “<route>” is done.").
Space picks at once, ending any skip; a number picks another route. A
route you pick once every route of the choice has played in this run
through it offers the choice again at its end when that end is an
ending (an ending route or scene), the countdown starting over from the
shortest route, instead of going on past the choice (since 1.18.0). A
shared scene that an earlier route of the same run through the decision
already read is not read again: a skip runs through it on its own, as
Tab's does, under the pill "Read already: skipping" (Space stops it and
you read the scene there), then the story carries on from the scene's
end. A scene a game plays between one route and the next (time passing
between two storylines) is read each time it comes, and not after the
last route, with Play all routes on or off. When the route that went on to the scene was one of a choice
inside another route, that inner choice comes back first for its routes
not yet played, then each choice around it, before the scene's end
carries on. A choice inside a shared scene plays all its routes the
first time the scene is read in a run; when a later route skips through
the scene, the skip passes that choice without showing it, and where
nothing comes after the choice the story ends there, with the end card
(since 1.24.0; before, its first route was read again). When a route
of that choice goes on into another shared scene, the way back out from
that scene goes through the route you came into the first one by: if
that was a route of an inner choice, that choice comes back for its
routes not yet played too (since 1.16.0). With Play all routes off the
scene is read every time. It
picks even with auto-forward off: you still press Space through the
text, but no decision waits for an answer. The auto-forward speed also
times the countdown. Turn it off on the Esc screen to choose every route
yourself; that choice is saved, and Reset progress turns it back on.

**Whole routes** (since 1.24.0). When later parts of the story depend on
a choice, Play all routes follows each of its routes to the last place
the choice matters before going back for the next, so you read one way
through the story whole, then the other:

- The choice's screen says so: "Later scenes depend on this choice, so
  each route is read whole."
- The route it takes reads on past the point where the routes meet. Each
  later decision that depends on the choice takes the way that goes with
  it, and is never asked again.
- After the last place the choice matters, its screen comes back with the
  routes you have read ticked, and counts down to the next one: "Back to
  this choice: 1 of 3 routes read. Next: “<route>”."
- That route is then read by what is different in it: its own part, then
  a jump to just before the next place that differs, and so on. What you
  have read already is passed. After the last route the story goes on.
- Something that depends on two choices is read once with each pair of
  picks that has something of its own to show, not in every combination.
  When it needs another pick than the one you are following, that pick is
  used for that part only.
- A choice nothing later depends on plays all its routes where it stands,
  as it always has.

Each time the reading goes somewhere else by itself, a pill at the top of
the screen says why:

- "Back to “<choice>”: <route>, 2 of 3": back at a choice, its next route
  begins. Where the choice has no question of the game's own it says
  "Back to an earlier choice" instead.
- "Next part of “<route>”": what you have read is passed, on to the next
  part that differs.
- "As if you picked “<route>”": a part that depends on another choice,
  read as if you had picked that route there.
- "Another outcome: <route>": a way a later scene can go that none of the
  choice's routes leads to in turn.
- "The story goes on": the routes gone back for are read.

It stays long enough to read, longer at a slower auto-forward speed, and
goes on your next key, click or wheel notch. It keeps clear of the
story's line, and long questions and routes are cut short with "…". A
reload where it stood does not show it again, nor does the wheel.

To read every route from the choice on in full instead, turn off **Skip
what you have read when going back** on the Esc screen (on by default,
since 1.24.0). Only the pill for going back shows then.

The wheel goes back over a jump the way you came, and forward again. Pick
a route you have read already and it reads in full. You can move about as
you like on the way: what you had not finished reading, in the route you
left by the wheel, a jump on the branch map or a bookmark, is come back to
before the story ends. You can turn Play all routes off and on again part
way too: on the same screen it goes on as if you had not, and further on
it follows from there the choices that still matter there. One you read
past for good with it off keeps your own answer. In a story you began in
an earlier version it follows whole routes from the next choice you meet.

A route that goes back to an earlier choice and has words of its own
(since 1.19.0; before, Play all routes never picked one) is taken first
at its choice, before that choice's other routes. Going back leaves the
route you came in by unplayed in this run through the earlier choice,
so the countdown comes back to it, and the inner choice then plays its
other routes: a confirmation's "Choose again", then the door again to
"Go on". Each such route is taken once in a run through the earlier
choice, so the reading never goes round for ever. Where the earlier
choice is one later parts depend on (Whole routes, above), the countdown
stays at the inner choice for its other routes, and the earlier one comes
back at the end of its route as ever (since 1.24.0). A filler one (only
its choice's words) is never taken. With Play all routes off, picking
"Go on" at such a confirmation goes on as before: the route going back
is not a route left to play there.

### Seen content and the end card

Seen tracking is per item and per route; skip, resume and `u` respect
it. An ending shows a small end card: how many routes are still unseen,
with `u` for the next one, or "You have seen everything.". It shows only
where the story ends: a route that goes on, or goes back to a choice, has
none at its last line, also where the route around it is an ending (since
1.24.0). A route
going back to an earlier choice counts there as any route does, unless
the game marks it filler (since 1.19.0; before, none counted); a game
converted for 1.18.0 marks none, so its routes going back count until it
is converted again.

## Bookmarks

- **b**: bookmark the current moment. A brief pill says "Bookmarked".
  Its thumbnail is the picture on screen, a scene's characters included.
  On a screen that moves on by itself (Reading) it bookmarks the screen
  before it, with that screen's picture. On a line shown in parts it
  bookmarks the line, which the bookmark shows whole.

Your bookmarks are on the branch map (**m**), each a thumbnail sitting
on the story line at the very place you took it, in story order; one
inside a route sits on that route's line. The newest has a gold outline,
and hovering one shows when you took it. Click a thumbnail to continue
from there (dragging on one scrolls the map instead).

Hover a thumbnail for its **×** (shown in both views, Fit included) to
delete it. It stays as a dashed outline you can click to bring it back,
and a "Bookmark deleted" note offers **Undo** (or press **Z**) until the
map closes; once the map closes the deletes are final.

## The branch map

- **m**: open or close the branch map. Esc closes it too.

The map shows:

- every decision as a small node showing how many of its routes you have
  played ("1/2", "?" before you reach it);
- its routes as numbered pills, played ones filled and unseen ones
  dashed, the route you picked last at each decision outlined in gold;
- a scene several routes share, drawn once as a box with rounded
  corners after its decision's routes, below them: each route that goes
  on to it has a line running into the box, a route of a decision
  nested in another one included, and from the box its screens lead on
  as a route's would (back to the story, back to the choice, or to an
  ending); the box fills in as a pill does once you have played through
  it. A choice inside the scene is drawn on the box's line, its routes
  below, as a choice inside a route is; a scene that goes on into
  another has a line from its end into that one's box;
- since 1.18.0, every way back to a choice as a soft blue line over the
  top: it leaves where the route or scene ends, climbs, runs left above
  the choice's routes and drops onto the top of the choice's node with
  an arrowhead. That covers a route that comes back to its own choice,
  one that goes back to a choice further out, and a shared scene that
  comes back. Ways back to one choice from one route share a line; a
  choice inside a route keeps its ways back on a lower line than the
  choice around it, so they never cross. Where a story line crosses a
  blue line, the blue line has a small gap. A scene played between
  routes sits on its choice's blue line: each route going on to it forks
  where it ends, its story line going on to what follows the choice and
  the blue line curving up off it into the scene's box and on back to
  the choice; the routes' blue lines meet above the story lines, in one
  climb;
- since 1.24.0, a line of its own colour for every route of a choice
  that later scenes depend on ("Routes later scenes depend on", below);
- the stretches between them as lines with their screen counts;
- in a game with chapters (since 1.16.0), a heading where each chapter
  starts, with the chapter's name (a long one cut short), on the line
  that screen is on: the story line, or since 1.18.0 a route's line or a
  shared scene's;
- your bookmarks on those lines (a stretch holding some grows to fit
  them side by side);
- a gold "you are here" marker;
- decisions you have not reached yet, faded.

How to read the marks: the dot at the far left is where the story
starts; a dot on a line is where lines meet: two or more of a
decision's routes (or shared scenes) going on join there and the story
goes on. Where only one line goes on after a decision (its other routes
go back or end), it runs straight on with no dot, one unbroken line
drawn as read (solid), part read (dashed) or not read (dotted) up to
that point and from it, and the stretches either side of that point
count their screens together. A square ends
a line (an ending, or the story's end), and a route marked an ending
has none where a route inside it goes on or back from the same last
screen (since 1.24.0); a blue line is a way back to a
choice, and a small gap in it is a story line crossing it, never a
meeting; a blue line curving up off a story line is that route going
back as well as on.

Hover a node, pill or box for its full text; a filler route going back
to an earlier choice (above) says "filler" there (since 1.19.0). Since
1.18.0 the hover
also lights its whole path and dims the rest of the map: a route its
line, the choices inside it with all their routes, the shared scene it
goes on to and every way back from any of them, then on past the end of
its choice, along every line the story can take from there (both ways
out of a fork, through the dots where lines meet, onto the next band
where the map wraps), until your path can next change: the next
choice's node (not its routes), an end mark or a way back's arrowhead.
A decision lights all its routes that way, and a shared scene its own
line and on. Chapter headings on a lit line light with it; bookmarks
stay as they are. Lighting changes only brightness and colour (the node
under the pointer takes a gold outline): every line keeps its dashes or
dots and width, and every node, box, dot and end mark its outline, fill
and size. Moving the keyboard focus onto a node lights it too.

Hover a line (a route's line, a join, a fork, a blue way back or its
lane, a shared scene's line, a line going on across a band cut) to see
which choices lead along it: it lights every route whose own highlight
takes that line in, as if you hovered all their pills together, and
its tooltip names them in story order, each with its choice's question,
both cut short (past four routes, how many more). A route holding the
line's own route inside one of its choices gives way to the routes
inside it, which say more: a line inside a nested choice lights the
route it belongs to, not the whole of the route around it. The line
before the first choice belongs to no route and lights nothing. A line
is easy to hover: it answers within about 5 px of it. A node, pill,
box, chapter heading or bookmark over a line keeps its own hover; a
click on a line does nothing, and a touch lights nothing.

Click a decision you have
reached to go to its choice screen, one of its routes to play that
route from its start (a pick, as on the choice screen), or one of its
shared scene boxes to play that scene from its start, as one of the
routes going on to it (the one you are in, if it goes there, else the
one you last came into the scene by, else the one you picked last);
unreached ones
do nothing. Click a chapter heading you have reached to carry on
reading from its first screen (you keep everything you have seen and
played). You have reached a chapter once you have seen its first
screen, or the screen Space shows it after: a chapter added after the
end of a game you finished can be clicked straight away. A chapter
inside a route opens that route, as if you had picked it, so Space reads
on inside it. A chapter you have not reached is faded and does nothing,
unless Spoilers is on: then every chapter can be clicked. A focused node
or heading also answers Enter. You have reached a decision once you have
seen the screen before it or been inside one of its routes, however you
got there (since 1.18.0, a chapter click with Spoilers on counts): the
decisions around that route count as reached too, and **u** goes on into
their other routes.

### Routes later scenes depend on

Some choices matter again much later: the story goes one way or another
by what you picked, without asking. Since 1.24.0 each route of such a
choice has a line of its own on the map, in its own colour, from the
choice to the last place it matters.

- Where the routes share the story, their lines run side by side along
  it, with one count and one row of bookmarks between them. Each keeps
  its place: the first choice's routes at the top, in the order they are
  offered, and a later choice's under them.
- Where a scene depends on the choice the lines part, each through the
  part its route reads, then come together again. Routes that read the
  same part go through it side by side, and a route that has no part
  there runs straight on. Such a scene has no node and no numbered pills,
  as nothing is asked there: each part has a small upright mark across
  its lines, filled in once you have read it. Lines of other choices go
  through every part they can meet.
- A bar across the lines is a place where the lines change: a choice's
  routes begin or end there, or several choices' lines meet. After the
  last place a choice matters its colours end and the plain line goes on.
- Solid, dashed and dotted still mean read, part read and not read. Two
  routes of one choice never share a colour (up to eight routes), and
  gold and the soft blue of the ways back are never a route's colour.
- At most eight lines run side by side, unless one scene tells more
  apart. Where there would be more, the choices that matter again soonest
  keep theirs, and the lines of the others are folded into one grey,
  twisted cord under them, which counts as one of the eight. A line curves
  out of the cord in its own colour before a scene that depends on its
  choice and back in after it, when the next such scene is far off: a line
  that goes into the cord has not ended. A choice always starts with its
  lines out, and all of one choice's lines fold together.

A choice nothing later depends on is drawn as before.

Hover such a route's pill, or its line anywhere, to light the whole line,
and the tooltip lists where the route differs: each part's chapter or
opening words, the first three and how many more. With Spoilers off a
part you have not reached says only that. Hover a part's mark to see
whose it is ("The red scarf: this part differs"). A route whose line is
folded lights the same way, its colour shown along the cord. Hover the
cord to light every line in it; the tooltip says how many choices it
holds and lists their questions. Click a mark you have reached to read
that part as a route that has it, the one you are on if it does, and the
later scenes then go by that route. A map with many such choices is
taller. Where long rows run beside each other it is spread a little, to
leave places to wrap it at the window's width.

### Full size and Fit

The map has two views, picked with the header's **Full size | Fit**
button (the lit half is the view on show) or **F**, which switches:

- **Full size** shows your bookmarks at full thumbnail size with the map
  wrapped to the window's width, and scrolls up and down: the mouse
  wheel or trackpad, the scroll bar at the right, dragging the map, the
  up and down arrows, Page Up / Page Down, Home and End.
- **Fit** shows the whole map at once, as large as fits the window, and
  stays still.

Nothing zooms or moves sideways. **C** shows Full size centred on where
you are and **N** centred on your newest bookmark; the header's Centre
and Newest bookmark buttons do the same (hover a button for its key).

The first time the map opens it is Full size, centred on where you are.
After that it reopens in the view you left it in and, at Full size,
where you scrolled to, even after a reload. If your last move there was
**C** it centres on where you are again, wherever that is by then, as it
does after Reset progress or after adding or deleting a bookmark.
Resizing the window rewraps the map: Full size keeps what was in the
middle of the window there, and Fit fits again.

### Spoilers

**Spoilers** (the header button, or **S**) is off by default: until you
reach a decision, its question and its routes' labels read "Decision not
reached" and "Unseen route" (a decision you have reached shows all its
routes, played or not), and a chapter you have not reached reads
"Chapter not reached" and does nothing. Turn it on to see everything,
and to jump to any chapter, reached or not. The setting is
kept like the Esc screen's settings and travels with exported progress.

### Sound under the map

Music and ambience play on under the map; a voice line pauses until it
closes. On the Esc screen, **m** (or a click on its M row) swaps that
screen for the map, so the next Esc goes back to the game.

## The Esc screen

- **Esc**: open the Esc screen, anywhere, including over a choice (which
  waits underneath; a play-all countdown pauses until you close it).
  Over the branch map, Esc closes the map.

Esc or Space closes the screen and resumes, and a click does not (Space
closes it even with a setting's button focused). Click a setting to
change it.

The screen is headed by the game's name when the manifest has a `title`,
followed, smaller, by the game's `version` when it has one. In a game
with chapters (since 1.16.0), the line under it names the chapter you
are in: the last one starting at or before the screen you are on, in the
game's own order of screens. Inside routes that can be the chapter of a
route listed before yours, or the one your route's decision is in;
before the first chapter there is none. Kinetic's own version sits small in the
bottom-right corner. In a game with
several languages the title bar also has the Language control
(Languages, below).

Below the heading are the keys, laid out across the screen, then every
setting.

### Keys

The key list names Space, ← →, the wheel, E, U, Tab, A, H, V (in a game
with sound), B, M, Esc, and the decision keys 1-9, 0, ↑↓ and Enter, each
with one short line. The M row is a button: a click opens the branch map
in the screen's place.

### Settings

- **Auto-forward speed**, shown as the multiplier and the time each
  character gets (`1.00x (~60 ms/char)`), with - and + buttons and a
  slider. Its **?** says it also times play-all's choice countdown.
- **When Tab skips**: "Skip unseen content too" and "Play videos in
  full", each an On / Off switch (Skip, above).
- **Play all routes**, an On / Off switch. Its **?** says what turning
  it on does: "When on, choices pick themselves on a countdown."
- **Skip what you have read when going back** (since 1.24.0), an On / Off
  switch under it, greyed out while Play all routes is off. On, the
  default, going back to a choice for its next route jumps to what is
  different in it; off, the route plays in full (Play all routes, above).
  Its **?** says so.
- **Sound**, in a game with sound: an On / Off switch (the same setting
  as **v**) and **Volumes...** (Sound, below). A game with no sound has
  no Sound row.
- **Progress · saved automatically**: Export, Import and Reset (below).
- **Game window**: a **Fullscreen | Window** switch and **Exit**
  (below).

Hover over a **?** or give it keyboard focus to read its note; a click
or tap keeps it open or shuts it. Nothing on the screen moves when a
pill shows.

### Progress

Progress saves as you read; Export and Import are only for moving it to
another browser or machine. The Progress **?** says so: in a browser,
"Saved in this browser as you read. Export and Import carry it to
another browser." In a game app (the Mac app, the Windows program) the
player never names a browser: the note reads "Saved as you read. Export
and Import carry it to another device.", and the Import button, its
confirmation box and its failure notice say "the progress saved here" or
"this computer's storage" instead of "this browser".

- **Export** downloads `<storyId>-progress.json` (position, seen items,
  routes, bookmarks, settings) and says "Progress exported" in a pill at
  the top of the screen, naming no file, since the browser or the app
  may save it under another name (the Windows program's `name
  (2).json`).
- **Import...**, on the other browser or machine, takes that file. It
  refuses one from a different story (the pill says why, and stays a
  little longer), asks to confirm, replaces that browser's progress for
  the story and reloads where you were.
- **Reset...** asks to confirm (**y** resets; Esc or **n** cancels),
  then clears the resume position, seen items, routes, bookmarks and
  settings for this game.

### Game window

**Fullscreen | Window** shows how the game is displayed now (the lit
half), and **Exit** ends the game.

- In a browser, Window leaves fullscreen and stays out of it, Fullscreen
  goes back, and the choice is kept with the other settings. Exit closes
  the tab when the browser lets a page do that (a tab opened straight on
  the game); otherwise a pill asks you to close it. In fullscreen in
  Chrome or Edge, Esc still opens the Esc screen, and holding Esc leaves
  fullscreen; Safari and Firefox take the first Esc to leave fullscreen.
- In the Mac app, the switch changes the game's window (the green button
  and ⌃⌘F do too, and the switch follows them; no other key leaves
  fullscreen, so holding Esc only opens the Esc screen). The app reopens
  the way you left it, and Exit quits.
- The Windows program does the same with its own window (F11 switches
  too, and the switch follows it; no other key leaves fullscreen there
  either), and its Exit closes the game.

## Sound

A game's sound is optional: music that crossfades when it changes,
ambience loops (several at once), one-shot effects (delayed, or
cutting each other off on a named channel), voice lines, and a video's
own soundtrack, played in step with the clip and lowering the music
while it plays. Videos themselves stay muted. Since 1.16.0 an effect
can also wait its turn on a channel, played even once you have read
on, an ambience loop can wait for a channel's effects to end before it
starts, and an animation's frames can play effects as they show.

- **v**: sound on or off, in a game with sound; a brief pill says "Sound
  on" or "Sound off". Turning it back on plays the screen's music and
  ambience again, but not its one-shots, and a voice line that was
  playing stays silent. The setting is kept with the Esc screen's
  settings. In a game without sound, v does nothing and the Esc screen
  lists no V row.

What plays follows the way you read: after a decision you hear the music
of the route you read last. A wheel step or a jump plays the music,
ambience and voice line of where you stop once you rest there for a
quarter of a second, never its one-shots, and the one-shots playing fade
out, those waiting their turn with them; an ambience loop that would
wait for them starts at once. Skip changes no sound until it stops.

### Volumes

**Volumes...** on the Esc screen opens a small box over the screen with
a **-** slider **+** row for each kind of sound the game has, in steps
of 10%: Music (music or ambience), Effects (one-shots, frame sounds or
a video's sound) and Voice (recorded voice lines, or lines the app can
speak). A change is heard at once and saved. Music and ambience play
while the box is open, an Effects or Voice change plays a sample of at most 2 s at the
new level, and Esc, Done or a click outside closes the box alone.
Otherwise all sound pauses while the Esc screen is open and plays on
when it closes.

### When sound starts

In a browser the player plays no sound before the first key or click
other than Esc or a ⌘, Ctrl or Alt shortcut, whatever the browser would
allow. After each load or reload a game with sound shows "Press any key
for sound" in a small pill until then, and that key still does its own
job. The Mac app plays sound from the start; the Windows program asks
WebView2 to do the same (not yet verified on Windows). Sound pauses
while the page is hidden (another tab in front, or the window
minimised).

## Spoken lines

In the Mac app and the Windows program, a game that gives its characters
voices has every line spoken in its speaker's voice, generated on the
reader's computer while they read, a few lines ahead. Lines with no
speaker use a narrator voice. A recorded voice line always plays
instead, and a game whose every line is recorded offers no download.

The reader opts in with a one-time download of the voice model: about
3.3 GB on a Mac with Apple silicon and macOS 14 or later, about 6.8 GB
on a Windows PC with an NVIDIA card and driver 570.65 or later. The
model is shared by every Kinetic game on that computer. In the Volumes
box a **Download voice model** button stands in for the Voice slider,
with a **?** explaining it; on any other machine the button is greyed
out and its **?** says why. Once installed, a small **Remove voice
model** button beside the Voice label removes it, after a confirmation.
There is no on/off switch: the Voice volume controls the lines, and at 0
none are made.

A browser plays a game with unrecorded voices silently. Spoken lines
follow the language shown. A line shown in parts (Reading) is spoken
whole from its first part.

## Languages

A game can come in several languages in one folder. It opens in your
system language when it has it, and the Esc screen's title bar then has
a Language control (a globe and the language's name) that switches at
any moment, keeping your place, picks and bookmarks. A line not yet
translated shows in the original. A language may also have its own
pictures (a sign or a letter with its words; since 1.16.0): switching
redraws the picture on screen, and the branch map's cards and bookmark
rows show the language's pictures too, except a bookmark's captured
thumbnail, which keeps the screen it captured.

The player's own words (the Esc screen and its notes, pills,
confirmation boxes, choice hints, the end card, the branch map and the
Mac app's menus) come in 39 languages and follow your system language
when it is one of them, else English. The Language control changes the
story only, and a game cannot set them. Under Arabic, Persian, Hebrew
and Urdu the screens read right to left. The 38 besides English are
unreviewed drafts; corrections are welcome (docs/verify-player.md, "The
player's words"). Authors and translators: CREATE.md, "Translating a
game".

To have the player's words in another language, change the language
your computer, app or browser asks for, then reopen the game:

- **Mac app:** System Settings, General, Language & Region. Put the
  language first under Preferred Languages for the whole Mac, or under
  Applications click + and pick the game's app and a language for it
  alone.
- **Windows app:** the Windows display language (Settings, Time &
  language, Language & region), which needs a sign-out to take effect.
  The exe has no language setting of its own.
- **Browser:** the browser's preferred languages, most wanted first
  (Chrome and Edge: Settings, Languages; Firefox: Settings, General,
  Language). Safari follows the Mac's languages, or its own entry under
  Applications as for the Mac app.

## Keys the player leaves alone

A key held with ⌘, Ctrl or Alt is not one of the player's keys: the
player leaves it to the browser or the app (in the Mac app ⌘Q quits and
⌘R reloads). A key held down acts once, not on each repeat, with two
exceptions: ↑ ↓ (and ← → across side-by-side pictures) keep moving the
highlight on a choice screen, and the
map's scrolling keys keep scrolling.

## Saving and resuming

Position, seen content, routes (including the route last picked at each
choice), bookmarks and settings are saved as you read, under the story's
ID (the manifest's `storyId`), so moving or renaming the folder keeps
them, and the next visit resumes on the screen you left (on a screen
that moves on by itself, the screen before it). A choice you
left open comes back open, waiting for your answer (with Play all routes
on, its countdown starts again). An open Esc screen or branch map is not
kept (the screen beneath comes back), nor is auto-forward (reading starts
manual), and a video comes back from its start: playing, or held on its
poster when you had read past it before. In a browser
they are saved in that browser; the apps keep them on the computer.
Export and Import on the Esc screen move them to another browser or
machine.

## The apps

An author can ship a game as its own app beside the folder:
`<title>.app` for a Mac with Apple silicon and `<title>.exe` for 64-bit
Windows (WebView2, which Windows provides). Each plays the same folder
in its own window, with no browser. Both start fullscreen, reopen the
way the reader left them, and leave Esc to the game. They differ from a
browser in these ways:

- sound plays from the start (Sound);
- the Fullscreen | Window switch and Exit act on the app's window (The
  Esc screen, "Game window");
- the progress notes name no browser (The Esc screen, "Progress");
- spoken lines can be generated (Spoken lines).

Authors build them with `kinetic apps` (CREATE.md, "Building the apps").

## What a game can show

- Images, animations and videos in any format both Safari and Chrome
  play (for example H.264 MP4, WebM, or MKV with VP9). Images may be
  JPEG XL, which needs Chrome or Edge 117+, Safari 17+ or Firefox 133+.
- Pictures with others drawn over them in boxes of their own, such as
  characters standing in a scene (since 1.19.0).
- Pictures and characters that move while they show: zooms, pans,
  turns, fades, blurs and colour changes, once, a few times or for ever,
  and a way of going as they leave (since 1.20.0).
- Lines in text boxes of the game's own over the picture, such as a
  phone's chat in its message bubbles (since 1.19.0).
- Videos can set a loop count, a display duration, a start/end range
  (with that range's own poster), a loop restart point, a minimum play
  time (in auto mode the dialogue over it waits for the clip), playing
  once and holding the last frame under its lines, and
  camera views in one file that the reader steps through after the
  lines. Several items can share one video file.
- Sound tracks are MP3, M4A (AAC), WAV, FLAC or WebM (Vorbis or Opus).
- docs/content-format.md specifies all of it.

## No title or menu screens

Kinetic has no title, menu or credits screen of its own: only the Esc
screen (keys and settings) and the branch map (with the bookmarks)
exist, and opening a game goes straight to its first item. A title card,
credits and content warnings are image and text items at the start or
end of the story (CREATE.md, "Title, credits and content warnings").

## The demos

`fixtures/demo` (built by `.venv/bin/python fixtures/build_demo.py` in a
checkout) is a guided tour: every line of its text explains what is on
screen. Its sections:

- Spoken dialogue, a thought, narration, and a bare picture (try `h`).
- An animation: four pictures at 8 per second, shown twice.
- A video under a chain of text lines (the clip plays on), then a chain
  over a still picture.
- A one-second clip with a loop count of 3, then a WebM clip held for a
  set 4 seconds.
- Two ranges of one video file, the second repeating from a later
  restart point.
- A picture that dissolves in, a speaker with colours of her own, italic
  and bold from text tags, and a fade through black.
- Two people standing in a room, each a picture of their own drawn over
  it; Theo over falling snow, a video (since 1.20.0); a slow push into
  a street over three lines, a line that shakes the scene, and four of
  the newer transitions: a wipe, a rectangle opening from the centre, a
  sweep through a pattern and the picture breaking into blocks (since
  1.20.0); a lamp-lit room that moves on by itself, a ball bouncing as a
  flip-book that plays once and moves on, and a line in four parts, one
  shown by itself (since 1.21.0); the room dissolving in again and
  shaking once its dissolve ends (since 1.22.0); then a chat on a phone: the phone drawn over the picture, the
  lines on its screen in grey bubbles at the left and a blue one at the
  right, the earlier ones staying above (try the wheel), and a line
  back in the band that ends the chat (since 1.19.0).
- A clip with a minimum play time that holds its short dialogue chain in
  auto mode.
- A decision whose rows show pictures: Route 1 continues the story and
  holds a nested decision (1a carries on past a card that does not
  carry on, so the line after it goes back to Route 1's picture; 1b
  comes back to the choice); Route 2 is an ending; Route 3, another
  ending, offers two doors to open in either order, with an interlude
  between them that never plays after the second, the red door's
  confirmation offering "Choose again", which goes back to the doors
  (since 1.18.0) and is marked filler, so Play all routes passes it by
  (since 1.19.0). Every route leads back to the choice, and finishing
  Route 1 reaches the shared aftermath.

Its six chapters (Lines and pictures, Video, Presentation, Decisions,
Route 3: two doors, Aftermath) head the branch map's lines, Route 3's
on Route 3's own line, and name the chapter you are in under the title
on the Esc screen.

`fixtures/demo` has no sound, so it shows no sound controls.
`fixtures/audio-demo` (built by `.venv/bin/python
fixtures/build_audio_demo.py`, which needs ffmpeg on PATH) is a guided
tour of sound: every line says what you should hear at that moment.
Assemble it with the player like any folder (`kinetic assemble
fixtures/audio-demo audio-demo-play`) and open `index.html`;
docs/verify-player.md, "Listening checklist", walks it step by step. Its
sections:

- Music: a calm tune fades in and carries over a line that sets none; a
  4-second crossfade to a brighter tune; a fanfare that plays once and
  stops; a track that starts partway and loops back to an earlier point;
  a 2-second fade to silence.
- Ambience: rain and a hum start together; the rain fades out while the
  hum plays on unbroken; then the hum stops.
- One-shots: a knock 1.5 s after its line; a siren cut off by a bell on
  the same channel; the same two with no channel, overlapping.
- Voice lines (chirps, since no speech can be generated): two speakers
  on a chain of lines, then a line whose 8.4 s voice outlasts its text,
  so auto-forward waits for it.
- A decision whose two routes set different music and join in a scene
  that sets none, where you hear the route you read last.
- A video playing a range of its file with a loop restart point, its own
  sound in step with it and lowering the music, under a chain of lines.
- A closing scene that sets both music and ambience, so it sounds the
  same after either route.

`fixtures/voice-demo` (built by `.venv/bin/python
fixtures/build_voice_demo.py`) is a small game whose characters have
voices (CREATE.md, "Giving characters voices").

`fixtures/showcase-demo` (built by `.venv/bin/python
fixtures/build_showcase_demo.py`) is the short story README.md's
screenshots come from: three decisions in a row, so one partial reading
shows a decision fully played, one partly played and one not reached.

`fixtures/island-demo` (built by `.venv/bin/python
fixtures/build_island_demo.py`) is a small free-roam Ren'Py game,
`fixtures/island_demo`, as the converter unfolds it: a map, a story day,
two chains, decisions made from screens, and letters read after the
story (CREATE.md, "Free-roam games"). The builder needs the pinned media
tools (`kinetic setup`).
