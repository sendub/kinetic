# Kinetic Content Format

The directory format the Python converter writes and the TypeScript player
reads. It is the only artifact the two share; everything else is private to
each side. A content folder is self-contained: with the player bundle copied
in, double-clicking `index.html` plays the novel offline.

The machine-readable definition is `docs/content-schema.json`. This document
states the semantics the schema cannot express.

## Folder layout

```text
my-novel/
  index.html      # player shell, copied in at packaging time
  app.js          # player bundle, same copy step
  manifest.json   # source of truth for tools and validation
  manifest.js     # generated shim: window.KINETIC_MANIFEST = {...}
  manifest.schema.json  # kinetic-extract's copy of the schema, for
                  # editors; an assembled folder leaves it out
  media/ab/…      # converter output: media/<h[:2]>/<h>.<ext>
  *.jpg, *.mp4    # or any other legal layout, e.g. flat (hand-authored)
  *.m4a.js        # beside each audio file, its bytes as a script; an
                  # assembled folder ships the script alone (Audio)
  lang/de.json    # a language file per translation (Translations)
  lang/de.js      # generated: window.KINETIC_LANGUAGES["de"] = {...};
  lang.schema.json  # the language files' schema copy, for editors, in a
                  # folder with manifest.schema.json; assembled: left out
```

- Every file the novel needs lives inside the folder. There are no absolute
  paths, no external URLs, and no network access at play time.
- `manifest.json` is the source of truth. Tools and the validator read it.
- `manifest.js` is generated from `manifest.json` and contains exactly
  `window.KINETIC_MANIFEST = <manifest JSON>;`. The player loads it as a
  classic script, so the folder works over `file://` without fetch. Both
  files encode the same JSON; the validator checks this.
- Media paths in the manifest are relative to the manifest's own directory,
  use POSIX separators, contain no `..` segments, and may name a subfolder
  of that directory (`media/ab/window-004.jpg`).
- The player bundle copy is the last packaging step (docs/plan.md Phase 12).
  A content folder without it is still valid input for tools.

## Manifest

```jsonc
{
  "$schema": "./manifest.schema.json",
  "schemaVersion": 1,
  "storyId": "the-lantern-at-low-tide",
  "title": "The Lantern at Low Tide",
  "version": "1.2",
  "width": 1920,
  "height": 1080,
  "items": []
}
```

- `$schema` (optional): any string, the address of the JSON Schema an
  editor checks the manifest against. The player and the validator
  ignore its value. kinetic-extract writes
  `"$schema": "./manifest.schema.json"` as the manifest's first key and
  puts `manifest.schema.json`, a byte copy of `docs/content-schema.json`,
  beside `manifest.json`, so VS Code, and other editors that read
  `$schema`, check and complete a hand-edited `manifest.json` offline,
  against the schema of the Kinetic release that wrote the folder.
  `tools/upgrade_folder.py` replaces a folder's copy with the current
  schema; a hand-written folder gets one by copying
  `docs/content-schema.json` in under that name.
  `tools/assemble_folder.py` leaves the copy out of the folder readers get and keeps the key in
  the manifest as written; an editor that finds no file there checks
  nothing.
- `schemaVersion`: integer, currently 1. Tools reject any other value
  (Schema version below).
- `storyId` (optional): the story's stable identity, independent of where
  its folder lives: lowercase ASCII letters, digits, `-` and `_`, starting
  with a letter or digit, at most 64 characters
  (`[a-z0-9][a-z0-9_-]{0,63}`). The player keys the saved reading
  position, settings, help-seen flag and bookmarks by it, so moving,
  renaming or copying the folder keeps progress in that browser. Two
  folders with one `storyId` share progress; keep it the same across
  content updates. Without it (manifests from before it existed) the
  player keys progress by the folder's URL as before; the first load of
  a manifest that has one carries progress saved under that folder's URL
  over to the story. Adding the field did not change `schemaVersion`: it
  is optional, and a reader that ignores it loses nothing but the
  portability. kinetic-extract derives it from the Ren'Py project:
  `config.save_directory` (Ren'Py's own per-game save id, e.g.
  `"GameName-1234567890"`), else `config.name`, else the project folder
  name, slugified (accents folded to ASCII, lowercased, every other run
  of characters one `-`, trimmed of leading/trailing `-`/`_`, cut to 64;
  a name with no ASCII letter or digit becomes `story-` plus 12 hex
  digits of its sha1).
  `kinetic-extract --story-id ID` sets it instead (ID must already match
  the pattern; anything else is a usage error).
- `title` (optional): the game's name as readers see it, plain text with
  at least one non-space character and at most 200 characters. The
  player shows it as a heading at the top of the Esc help screen and as
  the page (browser tab) title; it is set as text, so markup in it shows
  literally. Without it the help screen has no heading and the page
  title stays `Kinetic`. Like `storyId` it is optional, so
  `schemaVersion` did not change. kinetic-extract takes the Ren'Py
  project's `config.name` string literal (`_()` unwrapped, escaped
  quotes undone), else the project folder name (a `game/` input's
  parent, a macOS bundle without `.app`) with each run of `_`, `-` and
  spaces read as one space (`My_Game-1.0` becomes `My Game 1.0`);
  `--title TEXT` sets it instead, and the game maker may edit it in the
  manifest at any time.
- `version` (optional): the game's own release as its author names it
  (`1.2`, `0.9 beta`, `Episode 3`), plain text with at least one
  non-space character and at most 40 characters. It is the game's
  version, not the format's (`schemaVersion`) or Kinetic's. The player
  shows it on the Esc help screen after the `title` heading, smaller
  and dimmer (with no `title`, the version alone where the heading would
  be); it is set as text, so markup in it shows literally. Without it
  nothing is shown. A value that is blank or not text shows nothing,
  as a bad `title` does. Like `title` it is optional, so `schemaVersion`
  did not change. kinetic-extract takes the Ren'Py project's
  `config.version` when it is a string literal (`_()` unwrapped,
  escaped quotes undone, trimmed, cut to 40 characters), such as the
  `define config.version = "1.0"` in Ren'Py's `options.rpy` template;
  anything else (an expression, a variable, `None`, a blank string)
  gives no `version`. `--game-version TEXT` sets it instead (blank or
  longer than 40 characters is a usage error), and the game maker may
  edit it in the manifest at any time.
- `language` (optional): the language the manifest's own text is
  written in, the base every translation is made from, as a language
  tag (Translations): `"en"`, `"ja"`, `"pt-BR"`. Absent means `"en"`.
- `languages` (optional): the tags of the language files in the
  folder, one `lang/<tag>.json` each (Translations), such as
  `["de", "ja", "ar"]`. The player cannot list a folder opened from
  disk, so this list is how it learns which translations exist. Each
  tag appears once and is never the base `language`. Absent or empty:
  the game has only its base language. An older player ignores both
  fields and plays the base, so neither changed `schemaVersion`.
- `width`, `height`: display resolution in pixels. Every generated image is
  exactly this size, and the player scales its surface to the screen.
- `items`: the ordered sequence. Position in the array is position in the
  novel; the player's cursor and jumps refer to these indexes while it
  runs. Saved state never does: the seen set, the reading position, the
  last pick at each decision, bookmarks, and played / completed routes
  are stored by item
  `id`, decision `id` and route `id`, so a content update (items inserted
  before existing ones, a new route, a reorder, an extension) keeps every
  save valid. A saved id the updated manifest no longer has is dropped on
  its own (a deleted item leaves the seen set, and a bookmark on it is
  no longer listed). Keep ids stable across updates.
  The array may be empty: an empty manifest is a valid,
  honestly-empty folder — a converter run in which no visual resolved to
  a file ships no items rather than placeholders — and the player renders
  its no-content state for it.
- `branches`, `audio`, `voices`, `narrator` (optional): the branch
  decisions over the items (Branches), the sound (Audio) and the
  characters' voices for spoken lines (Voices).
- `characters` (optional): the colours each speaker's name and lines are
  drawn in (Characters).
- `chapters` (optional): the author's bookmarks, each a named start at
  any item, headings on the branch map and a line on the Esc screen
  (Chapters).
- `boxes` (optional): named areas of the stage where the lines naming
  one are drawn in place of the usual text band, such as a phone's chat
  screen with its message bubbles (Text boxes).

### Schema version

A new optional field, at the top level or on an item, never changes
`schemaVersion`: a folder without it means what it meant before. That
is how `audio`, video `segments`, the game's `version`, `$schema`,
`voices`, `narrator`, `language`, `languages`, `characters`,
`chapters`, `boxes` and an item's `transition`, `carries`, `layers`,
`keepLayers`, `continues`, `motion`, `motionContinues`, `box`, `side`
and `boxClear` arrived after
Kinetic 1.0.0 with `schemaVersion` still 1. Text tags (Text tags)
needed no field at all: an older player shows them as written.
`schemaVersion` changes only when a folder that was valid stops being
valid or plays differently, and that comes with a major Kinetic
release.

An older player ignores top-level and item fields it does not know: it
reads the fields it was built for and plays the rest of the folder
without the new feature (an older player given a manifest with
`audio`, for example, plays it silently). It still refuses any
`schemaVersion` but 1. An older validator rejects those fields, because
the schema it carries allows no key it does not list. The one new value
of a known field that an older player cannot pass over is a
`transition` kind after `dissolve` and `fade`, or an array of
transitions (since 1.20.0): a player from 1.12.0 to 1.19.x stops
drawing the item that has one (Transitions).

## Items

Every item carries `id`, `type`, and optional overlay fields:

- `id`: unique ASCII slug matching `[A-Za-z0-9][A-Za-z0-9_-]{0,63}`, used
  for stable reference by tools (validator reports, converter logs) and
  by `branches` (Branches below). It contains no dot, so derived
  filenames parse unambiguously. Array position remains the only
  ordering the player reads.
- `type`: `image`, `animation`, `video`, or `text`.
- `speaker`: optional name drawn above the text, in its `characters`
  colour when it has one (Characters).
- `text`: optional line drawn below the speaker. Empty or absent `text`
  means a bare visual: nothing is drawn and `speaker` is ignored. It may
  hold Ren'Py's text tags, such as `{i}` (Text tags).
- `thought`: optional boolean, default `false`, on every item type
  above, since all four can carry text. `thought: true` marks `text`
  as `speaker`'s unspoken thought rather than spoken dialogue, so the
  overlay draws the two differently. Without a non-empty `text` a
  `thought` is meaningless, and the validator rejects it.
- `box`, `side`, `boxClear`: optional, on every item type above. `box`
  names a text box of the manifest's `boxes` that the line is drawn in
  instead of the usual band; `side` (`"in"`, the default, or `"out"`)
  says which of its bubbles; `boxClear: true` starts a new run of the
  box at this line. Text boxes below covers them; a `box` needs a
  non-empty `text`, and `side` and `boxClear` need a `box`. A player
  older than 1.19.0 ignores all three and shows the line in the band.
- `shake`: optional, on every item type above (since 1.20.0): the stage
  shakes as the item comes in, or its `delay` after (since 1.22.0),
  Ren'Py's `with hpunch` and `with vpunch` among them, on a line with no
  picture change too, while the text box stays still. Shakes below
  covers it; a player older than 1.20.0 ignores it.
- `moveOn`: optional, on every item type above (since 1.21.0), only on
  an item with no non-empty `text`: the item moves on by itself, as
  Ren'Py moves on after a timed `pause` or a `with`. A number of
  seconds, at least 0, counted from when the item shows, its transition
  included; or `"media"`, on an animation or a video only, which moves
  on when its counted loops or passes end. A timed item is never a place
  to stop: Timing, "Timed items", covers it. A player older than 1.21.0
  ignores it and waits there for the reader.

Per type:

- `image` with `file`: one display-resolution image, as `.png`, `.jpg`,
  `.jpeg`, `.webp`, `.gif`, or `.jxl`. JXL decode needs Chrome/Edge
  117+, Safari 17+, or Firefox 133+; the converter ships `.jxl` only
  after probing an encoder and confirming the encode is smaller than
  the compatible original, else it keeps the compatible original.
  Optional `layers` (a non-empty array of `{file, x, y, width,
  height}`) draws pictures over `file`, such as characters standing in
  a scene; Layered pictures below covers it. A player older than
  1.19.0 ignores it and shows `file` alone.
- `animation` with `frames` (ordered display-resolution frames, at least
  two), `fps` (frames per second, greater than 0), and `loopCount` (how
  many times the sequence plays before auto-advance, at least 1).
  Optional `frameSeconds` (an array of numbers greater than 0, exactly
  one per entry of `frames`) gives each frame its own display time in
  seconds, in place of even timing at `fps`; `fps` stays required, and
  a player older than 1.15.0 ignores `frameSeconds` and plays the frames
  evenly at `fps`, so a converter writes an `fps` near their average.
  Optional `holdLastFrame` (boolean, default false), when true, holds
  the last frame once `loopCount` loops have played, under the `text`
  items after the animation too, instead of looping on (Text items); an
  older player loops it on there.
  Optional `frameDissolveSeconds` (an array of numbers at least 0,
  exactly one per entry of `frames`, each at most that frame's time, its
  `frameSeconds` entry or else `1 / fps`) dissolves into frame i from
  the frame before it over the first that many seconds of frame i's
  time; 0 is a cut. Frame 0's entry applies where a loop restarts from
  the last frame, not where the animation first shows, which the item's
  own `transition` covers. A frame cuts in instead while the item's
  `transition` still plays and when the reader asks for reduced motion.
  Optional `frameSounds` (an array, exactly one entry per entry of
  `frames`, each `null` or a non-empty array of track ids, Audio) plays
  that frame's tracks as one-shots without a channel each time the frame
  shows: every loop, and on under the `text` items after it while the
  animation plays there. They follow the one-shot rules (Audio): they
  overlap, and sound off, a skip, the Esc screen, the branch map or a
  hidden window plays none (a frame that shows meanwhile stays silent;
  nothing is saved for later). A last frame held after the loops (`holdLastFrame`) plays its
  sounds once, as it first shows, not again while it holds. A frame
  passed over because the page was busy for longer than a frame sounds
  just before the frame shown, when that frame has no sounds of its own
  and the one passed over began within the last second (since 1.20.0). A player
  older than 1.16.0 ignores both: its frames cut and play no sound.
  Optional `layers` draws pictures over the frames as they play
  (Layered pictures); a player older than 1.20.0 ignores it and shows
  the frames alone. Optional `continues` (boolean, default false), when
  true, plays the frames on from where they are when the reader reads
  on to the item from one showing the same frames, rather than from the
  first (Playing on); an older player starts them again.
- `video` with `file` (a video file with any extension: there is no
  video extension list, and playability is the browser's call; the
  converter ships `.mp4`, `.mov`, `.m4v`, `.3gp`, `.webm` or `.mkv`),
  `poster` (still image shown
  for instant first paint), and the required `durationSeconds`
  (runtime of the encoded video, greater than 0; the converter fills
  it via ffprobe, and skip-mode timing needs it). Optional
  `loopCount` (integer, at least 1, default 1) plays the video
  repeatedly; optional `holdSeconds` (number greater than 0) sets an
  explicit display duration; optional `minPlaySeconds` (number
  greater than 0) is a chain-exit floor, covered under Timing;
  optional `startSeconds` (number, at least 0, default 0) and
  `endSeconds` (number greater than `startSeconds`, default
  `durationSeconds`) play a sub-range of the file; optional
  `loopStartSeconds` (number, at least 0, default
  `startSeconds`) sets where a loop restarts. Video playback ranges
  below covers all three. Optional `segments` (a non-empty array of
  `{startSeconds, loopStartSeconds?, endSeconds}`) lists the file's
  camera views, which Space steps through after the item's lines;
  Video segments below covers it, and no other item type takes it.
  Optional `holdLastFrame` (boolean, default false), as an animation's,
  when true holds the video paused at the end of its `loopCount`-th
  pass, under the `text` items after it too, instead of looping on
  (Text items); it needs `lastFrame` (a still image of the range's last
  frame, the frame before `endSeconds`, or the file's last frame without
  one), which comes only with it, and it takes no `segments`. An older
  player loops it on there and never shows `lastFrame`.
  Optional `layers` draws pictures over the video as it plays, and over
  its `poster` and held `lastFrame` (Layered pictures); a player older
  than 1.20.0 ignores it and shows the video alone. Optional `continues`
  (boolean, default false), when true, plays the video on from where it
  is when the reader reads on to the item from one showing the same file
  and range, rather than from `startSeconds` (Playing on); an older
  player starts it again.
  Measured 2026-11-02 (Safari 26.6.2 on an
  M2, headless Chrome 156; a probe page of container x codec samples
  counting decoded frames), video track only, since the player plays
  videos muted (a video's sound is a separate track, `videoSound` under
  Audio):

  | Video codec | Both play it in | Fails in at least one |
  | --- | --- | --- |
  | H.264 | MP4, MOV, M4V, 3GP | MKV, AVI, MPEG-TS |
  | HEVC (`hvc1`) | MP4, MOV, M4V | MKV, MPEG-TS; any `hev1` |
  | VP9 | MP4, WebM, MKV | |
  | VP8 | WebM, MKV | Ogg |
  | AV1, MPEG-4 Part 2, MPEG-2, MJPEG, ProRes, H.263, Theora, FFV1 | none | every container |

  Chrome plays HEVC only through the platform decoder (not with
  `--disable-gpu`); Safari on an M2 decodes no AV1; Firefox was not
  probed. The picture played next to every audio codec tried. The
  converter keeps what both play byte-identical, remuxes H.264/HEVC/
  VP9 from a refused container (or `hev1`) into MP4 without
  re-encoding, and transcodes every other codec to H.264 MP4
  (docs/extracting.md, Video policy), so no video ships that either
  browser cannot play.
- `image`, `animation` and `video` items take an optional `motion`, how
  the picture moves while it shows, such as a slow push-in or a pan
  (Motion below; since 1.20.0, a player older than that shows the
  picture still), and an optional `transition`,
  how the item's picture replaces the one before it (Transitions below),
  and an optional `carries` (boolean, default true): `carries: false`
  marks a picture that does not carry on, such as a title card between
  scenes, which the `text` items after it never show (Text items). A
  player older than 1.16.0 ignores it.
- `text` takes no media fields. `id` and `type` are required, `speaker`,
  `text`, `thought`, `box`, `side`, `boxClear`, `shake`, `moveOn` (in
  seconds) and `audio` are optional,
  and so are `layers`, `keepLayers` and a `transition` with them (since
  1.20.0): sprites drawn over the picture on the reader's path (Sprites
  over the reader's picture, below). No other fields are accepted: a
  `text` item shows the picture already on screen.
  On a `text` item `thought` behaves as elsewhere: a thought line in a
  dialogue chain. See Text items below.

Example:

```jsonc
{
  "schemaVersion": 1,
  "width": 1280,
  "height": 720,
  "items": [
    {
      "id": "title-001", "type": "image", "file": "title-001.jpg",
      "speaker": "Mei", "text": "You're early today."
    },
    {
      "id": "rain-002", "type": "animation", "fps": 12, "loopCount": 3,
      "frames": ["rain-002.f000.jpg", "rain-002.f001.jpg",
                 "rain-002.f002.jpg"],
      "text": "Rain began against the window."
    },
    {
      "id": "intro-003", "type": "video", "file": "intro-003.mp4",
      "poster": "intro-003.poster.jpg", "durationSeconds": 18.4
    },
    // intro-003 loops under both text items
    {
      "id": "line-004", "type": "text", "speaker": "Mei",
      "thought": true,
      "text": "The street glowed under the awning."
    },
    {
      "id": "line-005", "type": "text",
      "text": "Neither of us spoke for a while."
    }
  ]
}
```

### Text items

A `text` item adds dialogue over a visual already on screen, so several
lines can advance over one continuous looping video or animation. It
shows the visual of the latest item that bears media (an image file, an
animation, or a video) on the reader's path to it in story order, the
path the wheel walks back (Branches, the timeline note): through the
route last picked at each decision, and with none known (a bookmark or
a jump into content past a decision never picked there, a load into the
middle) the wheel's own choice, the longest route holding seen content.
Without decisions that is the nearest earlier media item in the array.
So the line at a decision's `continueAt` shows the picture the reader's
route left on screen, a shared span's lines the picture the route that
led into it left, a route's first line its decision's `after` item's
picture (after a join, so the picture the reader's route there left),
and a nested join the picture of the nested route taken. A converter
gives such a line its own image item only where every reader sees the
same picture there; where the picture depends on the route taken
before, the line stays a `text` item and the path decides.

A media item with `carries: false` (Items) is passed over on that path:
a `text` item never shows it, and shows the latest media item before it
on the reader's path that carries on. That holds at a join and inside a
route alike: a route ending on a title card that joins in a line shows,
on that line, the picture before the card on the reader's path: the
route's own last picture before the card, not the picture from before
its decision, which shows only when the route has no picture of its own
before the card. A line straight after such a card in the same route
shows the picture before the card too, which the validator warns
about, since an author rarely means it (Rules and
validator invariants). The line cuts back to that picture: a `text`
item takes no `transition` unless it draws sprites over the picture
(`layers`, Sprites over the reader's picture). When the path holds no media item before
the line that carries on (a flagged picture opens the story, say), the
line shows the nearest media item on the path after all, flagged or
not, as a player that knows no flag does, so a line is never without a
picture. The flagged item itself shows its own picture as any media
item does, and it starts no chain (below, and Timing): it plays as a
media item with no `text` item after it.
Rewind, bookmarks and their thumbnails, the branch map's cards and a
reload resolve the same path, so a line shows what it showed when read.
A player older than 1.15.0 shows the nearest earlier media item in the
array everywhere, the last route's picture at a join; the format is the
same either way. That visual keeps playing while the
current item is `text` or the next item is `text` (and the current item
carries on): a video loops, an
animation keeps looping, and an advance within such a chain is never
gated on media end. An animation or a video with `holdLastFrame` is the
exception: from its own item it plays its `loopCount` loops (a video,
its `loopCount` passes) on beneath its lines and then holds its last
frame there, and a line reached while no run of it is under way (after
a still, a reload, a route entry) shows that last frame and plays
nothing. Rewind, skip, and an `e` landing on a `text` item show that
visual as a still: a video's `poster`, an animation's `frames[0]`, the
last frame of an animation with `holdLastFrame`, or the `lastFrame` of a
video with it. The item's own still is `frames[0]` or the poster either
way. The first item may not be `text`, and a `text` item only makes
sense after some media-bearing item.

A held video's last frame comes from two places. While a run of it is
under way the player pauses the video where its last pass ends and
leaves it there, as it holds every counted video (Timing). Everywhere
else it shows the item's `lastFrame` still instead, as it shows a poster:
on such a line after a still or a reload, in rewind and skip, and in a
bookmark's or the branch map's thumbnail. The player cannot show a
video's last frame without seeking to it, so the converter ships that
frame as a still: the frame before `endSeconds` (the last one whose time
is below it), or the file's last frame when the range runs to the file's
end. A range ending inside the file may hold, live, on the frame at
`endSeconds`, one frame later than `lastFrame`, where its pass end is
caught (Video playback ranges). With `loopStartSeconds` every pass after
the first still ends at `endSeconds`, so the last frame is the same. A
`holdSeconds` video that holds its last frame plays its `loopCount`
passes and then holds too, its hold still the clock's. `segments` and
`holdLastFrame` do not combine: the validator refuses the pair, and a
player shown one plays the video as one that loops.

### Video playback ranges

A video item may play a sub-range of its file: `startSeconds` (number,
at least 0, default 0) and `endSeconds` (number greater than
`startSeconds`, default the file's duration, `durationSeconds`). Both
are stored as exact fractional seconds; the schema, the validator, and
the player never round them. Playback duration is `endSeconds -
startSeconds`, and the media gate and skip dwell use the range rather
than the file's duration, as Timing describes. A pass ends when
playback reaches `endSeconds`, not at the file's true end. The player
seeks to `startSeconds` when the item is entered, clamps playback to
`[startSeconds, endSeconds]`, and loops by seeking back when a pass
completes. No video uses the element's own `loop`, which would seek to
0, wrong for a range, and which WebKit holds at a Matroska or WebM
file's end.

A range whose end lies past the start of the file's last frame has no
frame at its end, so its pass ends at the file's end: `endSeconds`
absent or equal to `durationSeconds`, and also, for example, one float
step below `durationSeconds`. The file's end is whichever comes first of
the last frame having shown for one frame interval, a `timeupdate` at
the end while the video plays on (up to about 0.25 s late in WebKit),
and the element's `ended`; the player handles each end once. WebKit
sends `ended` only at a Matroska or WebM file's first end, so no loop
waits for it. A range that runs to the file's end need not set
`endSeconds` to exactly `durationSeconds`.

`loopStartSeconds` (number, at least 0, default `startSeconds`) is the
loop restart point: the first pass runs from `startSeconds` to
`endSeconds`, and every pass after it runs from `loopStartSeconds` to
`endSeconds`, so a clip with an intro plays the intro once and skips
it on the loop-backs. Entering the item again later starts a new first
pass from `startSeconds`. `loopStartSeconds` below `startSeconds` is
legal (a loop may include pre-roll the first pass skipped); above it
is the common case. The validator requires it to be less than the
effective end, `endSeconds` or `durationSeconds` when there is no
`endSeconds`, so a later pass always has length. A chain and a
`holdSeconds` video loop the same way, from `loopStartSeconds`, whose
default falls back to 0 when `startSeconds` is absent too. The poster
is unaffected: it stays the frame at `startSeconds`.

The gate follows the passes rather than the range times `loopCount`:
`firstPass + (loops - 1) * loopPass`, where `firstPass = endSeconds -
startSeconds`, `loopPass = endSeconds - loopStartSeconds`, and `loops
= loopCount`. Without `loopStartSeconds` this is `(endSeconds -
startSeconds) * loopCount` as before, and `holdSeconds` overrides it
as it does now.

Several items may reference the same `file` at different ranges. The
validator checks each item's range against its `durationSeconds` but
neither dedups nor forbids sharing. The file's real duration is the
converter's check (ffprobe); the validator trusts `durationSeconds`.

Posters and stills show the frame at `startSeconds`, including in skip
and rewind, so the converter extracts the poster with `ffmpeg -ss
<startSeconds>`. A hand-authored or test folder that cannot decode to
seek may keep the file's first frame as the poster; the still then
shows the file's start rather than the range's, and the folder's notes
should say so.

As an authoring convenience a range may be expressed as
`startFrame`/`endFrame` at a given fps; the authoring tool converts
each number to fractional seconds (`frame / fps`) and stores that in
the manifest. The manifest field stays fractional seconds, and the
player never sees frame numbers.

Honest caveat: browser `seek` lands on the nearest keyframe, so the
first frame shown after `startSeconds` may be an earlier keyframe;
frame-exact start accuracy depends on the browser and is not
guaranteed. What is guaranteed is that playback stays within the range
and its pass ends at `endSeconds`, or at the file's end for a range
that runs there.

### Video segments

One video file may hold several camera views joined by camera moves. A
video item's optional `segments` lists those views in order, so that
the reader steps through them after the item's lines before leaving
the item. Each segment is an object with `startSeconds`, an optional
`loopStartSeconds` and `endSeconds`, all times in the file in exact
fractional seconds, and no other keys. No other item type takes
`segments`.

The validator checks:

- `segments` is a non-empty array.
- Each `startSeconds` is at least 0.
- Each `endSeconds` is greater than its `startSeconds` and at most the
  item's `durationSeconds`.
- Each `loopStartSeconds` (default the segment's `startSeconds`) is at
  least 0 and less than its `endSeconds`. Below `startSeconds` is
  legal, as for an item: a view whose loop restarts before its camera
  move ends sets `loopStartSeconds` there rather than starting the
  segment earlier, which would overlap the segment before.
- Each segment starts at or after the end of the one before. Segments
  may touch: one ending at `17.04` followed by one starting at `17.04`
  is valid. Comparison is exact, with nothing rounded, so times copied
  as they are from one timing list (`81.03999999999999` included)
  touch, and an overlap of one float step is still an overlap.

Segments may lie outside the item's own `startSeconds`..`endSeconds`
range; they are file times and the range does not bound them.

Space steps segments only on the last item of the video's chain: the
video item itself when no `text` item follows it, else the chain's last
`text` item, so the lines come first. There, when the stage plays that
video (a video a menu holds paused counts; a poster shown as a still
on a `nav` arrival below the seen edge does not), a Space press does
not leave the item. The first press makes the first segment that
starts after the video's current time the active segment, and each
later press steps to the next segment in the list, by index, never by
re-reading the time. With no later segment the press advances as it
would without `segments`, and a decision hanging off the item opens
then. Only a manual Space press steps: auto-forward, skip, an open
choice and an auto-pick never do. Once a segment is active the item's
media gate counts as met, so turning auto-forward on then leaves after
the text hold alone. Every arrival at an item starts with no active
segment.

When the active segment changes, the video seeks once to its
`startSeconds`, plays to its `endSeconds`, then loops
`loopStartSeconds`..`endSeconds` until the next step, counting no
passes. A segment ending past the start of the file's last frame loops
at the file's end, as a range does (Video playback ranges). A
`videoSound` (Audio) follows it: the sound plays the segment and loops
with it. A menu's pause and resume keep the active segment.

Right and Left work on the same item, under the same conditions as
Space's step, and do nothing anywhere else: not in auto-forward or
skip (where an arrow, unlike Space, does not turn the mode off), not
on an open choice, and not while the Esc screen, the Volumes sheet or
the branch map is open, where the arrows keep their own use. A held
arrow steps once. Right steps to the next segment as Space does but
never advances; on the last segment it does nothing. Left steps to
the previous segment: before any step, to the segment before the one
the video's current time is in, or, when the time is in no segment, to
the last one starting before it; after a step, to the one before the
active segment. With no such segment it does nothing.

Each step, by Space, Right or Left, shows "View n of m" for about
1.6 s in the player's notice pill (the route and mode notices' look),
without blocking input: `n` counts from 1 in the item's `segments` and
`m` is their number. A new step replaces a note still showing; leaving
the item lets it fade. Like the other notices it ignores `h`, and a
bookmark's picture does not include it.

Everything else ignores `segments`: the item's own range and its
passes before any step, the poster (still the frame at the item's
`startSeconds`), the media gate until a segment is active,
auto-forward, skip, the wheel, bookmarks, seen marks, the branch map,
a reload and re-entering the item (both play the item's own range from
its `startSeconds`, with no active segment), and the validator's
reachability walk.

Example: the file loops whole under the item's lines, which start at
its second view; after the last line, Space steps through the views
that start after wherever the video then is, then leaves (at once when
the video is already in its last view).

```jsonc
{
  "id": "yard-010", "type": "video", "file": "yard-010.mp4",
  "poster": "yard-010.poster.jpg", "durationSeconds": 30,
  "startSeconds": 10, "loopStartSeconds": 0,
  "segments": [
    {"startSeconds": 0, "endSeconds": 10},
    {"startSeconds": 10, "loopStartSeconds": 12, "endSeconds": 20},
    {"startSeconds": 20, "endSeconds": 30}
  ]
}
```

### Transitions

An `image`, `animation` or `video` item may set `transition`: how its
picture replaces the picture on screen before it. Without one the
picture cuts, as it always has. A transition is one of these kinds:

```jsonc
{ "id": "harbour-012", "type": "image", "file": "harbour-012.jpg",
  "transition": { "kind": "dissolve", "seconds": 1 } }
{ "id": "night-013", "type": "image", "file": "night-013.jpg",
  "transition": { "kind": "fade", "out": 0.5, "hold": 0.25, "in": 0.5 } }
{ "id": "flash-014", "type": "image", "file": "night-013.jpg",
  "transition": { "kind": "fade", "out": 0.1, "hold": 0, "in": 0.5,
                  "color": "#ffffff" } }
{ "id": "dock-015", "type": "image", "file": "dock-015.jpg",
  "transition": { "kind": "wipe", "direction": "right", "seconds": 1 } }
{ "id": "dream-016", "type": "image", "file": "dream-016.jpg",
  "transition": { "kind": "zoom", "direction": "in", "seconds": 0.5 } }
```

- `dissolve`: the new picture fades in over the old one over `seconds`,
  a number above 0 and at most 5.
- `fade`: the old picture goes to black over `out`, the black holds for
  `hold`, and the new picture comes in from black over `in`. All three
  are required, each a number of seconds from 0 to 5, and `out` or `in`
  is above 0. An optional `color` (since 1.20.0, `#rrggbb`, default
  black) is the colour it goes through in place of black, such as
  Ren'Py's white camera flash, `Fade(0.1, 0.0, 0.5, color="#fff")`.
  The colour covers the stage only, not the bars beside it.

Since 1.20.0 there are the kinds of Ren'Py's other built-in transitions
too, each with `seconds` (above 0, at most 5) and a `direction`. They work on the
stage, as Ren'Py's work on its screen: a picture that moves is drawn
only inside the stage, never in the bars beside it, and everything runs
at an even pace.

- `wipe`, `direction` `left`, `right`, `up` or `down`: the new picture
  is uncovered over the old one by an edge moving that way across the
  stage (`right` starts at the stage's left edge). Neither picture moves.
- `slide`, the same directions: the new picture moves in that way over
  the old one, from one stage width or height off (`right` comes in from
  the left), the old one staying still.
- `slideaway`, the same directions: the old picture moves off the new
  one that way, over it, the new one staying still.
- `push`, the same directions: the new picture moves in and pushes the
  old one off, both moving that way together.
- `iris`, `direction` `out` or `in`: `out` opens the new picture over
  the old one as a rectangle of the stage's shape growing from the
  stage's centre; `in` closes the old picture to the centre over the new
  one.
- `zoom`, `direction` `in`, `out` or `inout`: `in` grows the new
  picture from a hundredth of its size to whole, the old one gone at
  once (black around the growing picture); `out` shrinks the old picture
  to a hundredth of its size over the new one, which shows whole at
  once; `inout` does both, the new picture growing over the old one
  shrinking. Each grows from or shrinks to `origin`, optional, a point
  of the stage as fractions of its width and height (`[x, y]`, each 0 to
  1), default `[0.5, 1]`, the bottom centre, where Ren'Py places a
  picture by default.

The mask and tile kinds (since 1.20.0) bring the new picture in pixel by
pixel, as Ren'Py's `ImageDissolve` does, each pixel by the shade of a
mask under it: white comes in first, black last.

- `imageDissolve`: `mask`, a picture in the folder (a path as an item's
  `file`, checked as one), greys from black to white, stretched over the
  stage; `seconds`; an optional `ramp`, an integer from 1 to 256,
  default 8, Ren'Py's `ramplen`: how many of the mask's 256 shades are
  coming in at any moment, 8 a sharp edge sweeping across, 256 every
  pixel coming in at once at a pace set by its shade; and an optional
  `reverse`, default `false`, `true` bringing black in first. Ren'Py
  reads the mask's red channel; the player reads red, green and blue
  each apart, so a mask should be grey (a coloured one tints the
  dissolve).
- `squares`: `seconds` and an optional `tile`: the stage in tiles of
  `tile` stage pixels (default 50, from the top-left corner), each
  coming in from its bottom-right corner to its top-left, Ren'Py's
  `squares` (`ImageDissolve(Tile("squarestile.png"), 1.0, 256)`).
- `blinds`: the same fields: strips `tile` stage pixels wide, each
  opening from its left edge to its right, Ren'Py's `blinds`
  (`ImageDissolve(Tile("blindstile.png"), 1.0, 8)`).
- `pixellate`: `seconds` and `steps`, an integer from 1 to 16: over the
  first half the old picture breaks into blocks of 2, 4, ... `2^steps`
  stage pixels, a step each, and over the second the new picture comes
  back from blocks of `2^steps` to 2, Ren'Py's `Pixellate(time, steps)`.

Ren'Py's tiles are 50 of the game's pixels, so a converter whose stage
is another size than the game's scales `tile`. The player makes its own
tiles for `squares` and `blinds`; nothing ships with the folder.

`transition` may also be an array of 1 to 16 transitions (since 1.20.0),
played one after another, the item's transition lasting their sum: the
first from the picture before to the new one, each later one from the
new picture to itself. A later `fade` dips the picture to its colour and
back; any other later kind draws nothing for its time (the same picture
on both sides), so an array is for Ren'Py's strobes, a run of fades,
and a later `dissolve` holds the new picture still for its `seconds`
within the transition: a converter writes a `Pause` held in a Ren'Py
`MultipleTransition` after its first change as such a step
(`[{"kind": "dissolve", "seconds": 0.5}, {"kind": "dissolve",
"seconds": 1}]` for a dissolve then a 1 s `Pause`), so the transition,
and a `moveOn` counted from it, lasts as long as Ren'Py's:

```jsonc
// Two white flashes: MultipleTransition([False, Dissolve(.1), Solid("#fff"),
//   Dissolve(.1), False, Dissolve(.1), Solid("#fff"), Dissolve(.1), True])
{ "id": "hit-017", "type": "image", "file": "hit-017.jpg",
  "transition": [
    { "kind": "fade", "out": 0.1, "hold": 0, "in": 0.1, "color": "#ffffff" },
    { "kind": "fade", "out": 0.1, "hold": 0, "in": 0.1, "color": "#ffffff" }
  ] }
```

Ren'Py's own transitions as Kinetic writes them (from `renpy/common/
00definitions.rpy`, `renpy/display/transition.py` and
`renpy/display/movetransition.py`, for a converter and a hand
conversion):

| Ren'Py | `transition` |
| --- | --- |
| `dissolve`, `Dissolve(t)` | `dissolve`, `seconds` 0.5 or `t` |
| `fade`, `Fade(out, hold, in)` | `fade`, 0.5, 0, 0.5 or as given |
| `Fade(out, hold, in, color=c)` | `fade` with `color` (`#fff` written `#ffffff`) |
| `wiperight`, `wipeleft`, `wipeup`, `wipedown` | `wipe`, `direction` `right`, `left`, `up`, `down`, 1 s |
| `slideright`, `slideleft`, `slideup`, `slidedown` | `slide`, the same directions, 1 s |
| `slideawayright`, `slideawayleft`, `slideawayup`, `slideawaydown` | `slideaway`, the same directions, 1 s |
| `pushright`, `pushleft`, `pushup`, `pushdown` | `push`, the same directions, 1 s |
| `irisout`, `irisin` | `iris`, `out`, `in`, 1 s |
| `CropMove(t, mode)`, `PushMove(t, mode)` | the kind its `mode` names, `seconds` `t` |
| `zoomin`, `zoomout`, `zoominout` | `zoom`, `in`, `out`, `inout`, 0.5 s |
| `ImageDissolve(image, t, ramplen=8, reverse=False)` | `imageDissolve`, `mask` the image shipped as a picture, `seconds` `t`, `ramp` and `reverse` as given |
| `squares` | `squares`, 1 s |
| `blinds` | `blinds`, 1 s |
| `pixellate`, `Pixellate(t, steps)` | `pixellate`, 1 s and 5 steps, or as given |
| `MultipleTransition`, `ComposeTransition` | an array (and a `shake` for a punch, with a `delay` of the parts before it in a `MultipleTransition`) |

`CropMove`'s `"custom"` mode has no kind, nor has an `ImageDissolve`'s
`time_warp`, so its time runs evenly. An `ImageDissolve` of a `Tile` of
Ren'Py's own tile pictures with their own ramps is `squares` or
`blinds`; any other mask ships as a picture the stage's size. The zooms are Ren'Py's
`OldMoveTransition` with `ZoomInOut`, which zooms each picture that
enters (a tag not shown before) or leaves, about its own `xpos`/`ypos`
point: a whole new scene of a new tag is `zoom` with that point as
`origin`; a scene whose tag stays (`scene bg night` over `bg day`)
moves rather than zooms, so it cuts in Ren'Py; and a sprite zooming in
or out over a scene that stays is a layer's `motion` (a `zoom` track),
not this kind.

Any other `kind`, a missing field, a value out of range or any other key
is an error, and so is a `transition` on a `text` item without
`layers`. A `text` item with `layers` may take one (since 1.20.0): it
brings in the picture on screen with the item's sprites over it as one
picture (Sprites over the reader's picture).

Transitions never delay navigation or text:

- The item's text and speaker show at once; only the picture under them
  changes over time.
- Only reading on runs a transition: Space, auto-forward, and a pick on
  a choice screen entering the route it leads to. Skip (every skip
  mode), the wheel either way, going back, jumps (the branch map, a
  route entered from the map, a bookmark, `e`, `u`, `#start`, and the
  load, so a reload or a resume) and the reader's reduced-motion
  setting (`prefers-reduced-motion`) cut: the new picture shows at once.
- A key, a click or a wheel notch during a transition ends it at once
  (the new picture shows whole) and does what it does anyway, so Space
  moves on. An item reached that way runs its own transition, if it has
  one, from the picture now whole. Skip starting, or the Esc screen or
  the branch map opening, also ends it.
- Reading on to a `text` item over the same picture leaves a transition
  under way running.
- An item whose picture is the same file as the one before still runs
  its transition: a dissolve or a wipe between them shows nothing, a
  fade dips to its colour and back, and a slide or a push moves the
  picture in over or after itself.
- Auto-forward's hold starts when the item shows, as without a
  transition, so a transition never lengthens an item's time (Timing).
- A video starts playing at once, under its transition. A video going
  out stops on its frame.

The player draws a dissolve and a fade with opacity alone, on the
compositor: during a dissolve the old picture stays whole under the new
one, so where the two differ in shape the old one's edges show beside
the new one until the dissolve ends. A fade through a colour lays the
colour over the stage. The moving kinds move and clip the whole
picture, its layers with it, so the layers both pictures share move
too, as Ren'Py's whole screen does.

The mask and tile kinds and a pixellation are drawn on canvases laid
over the stage for the transition's time, the picture going out painted
on them as it stood (a video on its frame) while the new picture plays
beneath. A mask kind needs the `plus-lighter` blend mode
(`mix-blend-mode`), which current Chrome and Safari have; a browser
without it, or without a canvas, cuts. An
`imageDissolve` also cuts when its mask has not loaded by the time the
transition starts: the player loads the masks of the next few items as
each item is reached, so this happens only when an item is reached
another way than reading on through the items before it (a route
entered from its choice, say).

A player older than 1.12.0 ignores `transition` and cuts. A player
from 1.20.0 on cuts for a kind it does not know, alone or as a step of
an array (that step taking no time). A player from 1.12.0 to 1.19.x
knows only `dissolve` and `fade`: it fades through black for a `fade`
with a `color`, but a newer kind or an array stops it drawing the item
(the picture changes while the line and the item before stay), so a
folder that uses them needs a 1.20.0 player (`kinetic upgrade`), as
every folder the 1.20.0 tools assemble has.

### Layered pictures

An `image` item may set `layers`: pictures drawn over its `file`, in
order, each in a box of its own (since 1.19.0). An `animation` or a
`video` item may set them too (since 1.20.0), drawn over the playing
frames or video. A scene with characters
standing in it ships the scene once and each character once, and an
item where one character changes expression names another picture in
that character's box:

```jsonc
{ "id": "garden-020", "type": "image", "file": "media/garden.jpg",
  "layers": [
    { "file": "media/ana-smile.png", "x": 120, "y": 64, "width": 300,
      "height": 476 },
    { "file": "media/ben.png", "x": 610, "y": 40, "width": 330,
      "height": 520 }
  ] }
{ "id": "garden-021", "type": "image", "file": "media/garden.jpg",
  "layers": [
    { "file": "media/ana-frown.png", "x": 120, "y": 64, "width": 300,
      "height": 476 },
    { "file": "media/ben.png", "x": 610, "y": 40, "width": 330,
      "height": 520 }
  ],
  "transition": { "kind": "dissolve", "seconds": 0.5 } }
```

- The stage is the manifest's `width` x `height`, fitted to the screen
  as a picture is (the largest box of that aspect, centred, the rest
  letterboxed). The item's `file`, an animation's frames or a video
  fills the stage, so it should have the manifest's aspect ratio; one
  of another aspect is stretched to it.
- Each layer is `file` (a picture path, as an image item's `file`:
  `.png`, `.jpg`, `.jpeg`, `.webp`, `.gif` or `.jxl`) and its box in
  stage coordinates: `x` and `y` its top-left corner, `width` and
  `height` its size, all numbers, `width` and `height` above 0. The
  picture is scaled to fill its box. A box may lie partly or wholly past
  the stage's edge (`x` or `y` negative, or past `width` or `height`):
  the stage clips what lies outside it. A layer's own transparency
  shows the stage beneath, so sprites are PNG or WebP with alpha.
- Layers are drawn in array order, the first just above `file`, the
  last on top.
- A layer may set `motion` (since 1.20.0): how it moves in its box while
  it shows, such as a white flash pulsing (Motion below). A player older
  than 1.20.0 draws it still in its box.
- **Animated layers** (since 1.20.0). A layer may set `frames` in place
  of `file`: two or more picture paths it shows in turn in its box, a
  blink or a flickering lamp. They are timed as an animation item's
  frames are (Items): `fps` (above 0) or `frameSeconds` (one number
  above 0 per frame, which wins over `fps`), `frameDissolveSeconds` and
  `frameSounds` as there. With no `loopCount` the frames loop for as
  long as the layer shows; with `loopCount` (an integer at least 1) they
  play that many times and the last frame stays. A layer has nothing to
  advance to, so it has no `holdLastFrame`.

  ```jsonc
  { "frames": ["media/eve-open.png", "media/eve-shut.png"],
    "frameSeconds": [2.6, 0.12], "x": 610, "y": 40, "width": 330,
    "height": 520 }
  ```

  The frames play in every mode and under reduced motion, as an
  animation item's do; reduced motion cuts their dissolves. Read on to
  an item whose layer shows the same frames at the same pace (its box
  may differ), the frames go on where they are, the frame on screen not
  sounding its sounds again; on any other arrival (a jump, a step back,
  a reload) they start from the first frame. A bookmark card shows the
  frame the layer rests on (the last with a `loopCount`, else the
  first); `b`'s picture shows the frame on screen.
- **Layers holding layers** (since 1.20.0). A layer may set `layers`:
  an array of layers drawn over its own picture or frames, in order,
  each box in stage pixels from the holding layer's top-left corner
  (`"x": 0, "y": 0` is that corner). A holding layer may have no
  picture of its own (neither `file` nor `frames`): a group, such as two
  copies of a sky picture scrolling side by side. A layer inside may be
  animated, may set `motion`, and may hold layers of its own, at most 4
  layers deep (an item's own layers are the first). The holding
  layer's motion moves, turns, scales and fades everything inside it,
  each inner layer's own motion within that; its box does not clip
  them, the stage does.

  ```jsonc
  { "x": 0, "y": 0, "width": 960, "height": 540,
    "layers": [
      { "file": "media/clouds.png", "x": 0, "y": 0, "width": 960,
        "height": 540, "motion": { "tracks": { "xoffset": { "from": 0,
          "steps": [{ "to": -960, "seconds": 40 }], "repeat": true } } } },
      { "file": "media/clouds.png", "x": 960, "y": 0, "width": 960,
        "height": 540, "motion": { "tracks": { "xoffset": { "from": 0,
          "steps": [{ "to": -960, "seconds": 40 }], "repeat": true } } } }
    ] }
  ```

  Read on to an item showing the same holding layer (the same layers
  inside, each the same), the inner layers' motion and frames go on;
  any other arrival starts them again.
- A player older than 1.20.0 leaves out a layer without `file` (an
  animated layer, a group) and draws a holding layer's own `file`
  without the layers inside it.
- The player draws a layered item only once its picture and every layer
  have loaded (for an animation its first frame shown; for a video its
  `poster`, which shows until the video's first frame is ready, then
  the video plays under the layers), so a half-built scene never
  shows: the picture before it
  stays on screen meanwhile, and the item's line waits with it, so the
  picture and the line go in together as a plain picture's do. The
  player loads the next items' layers ahead as it loads their pictures.
  A layer whose file fails to load is left out and the rest drawn; one
  still loading after 2 seconds no longer holds the item back, and
  shows when it arrives.
- A `transition` brings in the whole stack as one picture: a dissolve
  fades the new scene in over the old one, so the layers the two share,
  being the same pixels, do not change, and only what differs
  dissolves. Without one the new stack cuts in, as a picture does.
- On an animation the frames change under the layers, and a frame
  dissolve (`frameDissolveSeconds`) dissolves the frames only. On a
  video the layers stay over every pass of a loop, every view of its
  `segments` as Space steps them, its `poster` in skip mode, and a held
  last frame: paused at its end under the `text` items after it, and
  as its `lastFrame` where the player shows that still (after a reload
  on one of those lines, and in a bookmark card). The stack stays put
  while the item's lines and views go by; a layer changes only with
  the item.
- `b`'s bookmark picture and a bookmark card's picture show the stack:
  over a video, its frame on screen, or its `poster` when no frame has
  decoded. A layered item's `<id>.thumb.jpg` preview (Naming
  conventions) should show it too.
- A language may replace a layer's picture as it replaces any picture
  (Per-language pictures).
- A sprite that changes over a playing video or animation, after its
  lines, makes a new item with the same media and the new layers. Ren'Py
  plays the movie on under the change, so the converter sets
  `continues: true` on that item, and the player plays the media on from
  where it is with the new layers (Playing on, below).
- A `text` item may set `layers` too (since 1.20.0): sprites over
  whatever picture the reader's path shows there, for a join whose
  routes left different pictures (Sprites over the reader's picture,
  below).
- A player older than 1.19.0 ignores `layers` and shows `file` alone,
  and one older than 1.20.0 ignores them on an animation or a video
  and shows the frames or the video alone.

### Playing on

A video or an animation item may set `continues: true` (since 1.20.0):
reached by reading on from an item showing the same media, it plays that
media on from where it is, rather than from its start, with its own
layers, lines and timing. The converter sets it where a sprite changes
over a looping video or animation after its lines (Layered pictures):
Ren'Py plays the movie on under the change, and so does the player. It
sets it too on a route's first item that repeats the looping video or
animation on screen at the menu, which the pick reads on from, on a
shared span's first item that repeats the looping video or animation
every way into the span left on screen (each route and span going on
to it, a nested decision's routes included), on a picture a say
statement's image attributes change to the same video or frames
(docs/extracting.md, "Sprites and layered images"), and on a Movie image
with no file of its own shown again over the video its channel plays
(docs/extracting.md, "Transitions start where Ren'Py starts them"). `kinetic validate`
warns where it can never apply (the continues warnings, under Rules
and validator invariants): no item a reading enters it from by reading
on shows the same media. Those items are the item before it; for a
route's first item, a decision's `continueAt` item and the item past a
pure choice, the decision's `after` item; and for those and a shared
span's first item, every route and shared span end inside the
decision's region, a nested decision's included.

```jsonc
{ "id": "street-030", "type": "video", "file": "media/street.mp4",
  "poster": "media/street.poster.jpg", "durationSeconds": 8,
  "layers": [
    { "file": "media/ana-smile.png", "x": 120, "y": 64, "width": 300,
      "height": 476 }
  ] },
{ "id": "street-031", "type": "text", "text": "The traffic hums." },
{ "id": "street-032", "type": "video", "file": "media/street.mp4",
  "poster": "media/street.poster.jpg", "durationSeconds": 8,
  "layers": [
    { "file": "media/ana-frown.png", "x": 120, "y": 64, "width": 300,
      "height": 476 }
  ],
  "continues": true, "text": "Ana frowns." }
```

- **Same media.** A video shows the same media as another video with the
  same `file` and the same range: `startSeconds`, `endSeconds` and
  `loopStartSeconds`, each as the player defaults it. An animation shows
  the same media as another animation with the same `frames`, in order,
  at the same pace: `fps` and `frameSeconds`. Layers, lines, `loopCount`,
  `holdSeconds` and the rest do not count.
- **Reading on.** Only reading on plays the media on, the arrivals that
  run a transition (Transitions): Space, auto-forward, and a pick on a
  choice screen entering the route it leads to. The item before is the
  one whose picture was on screen, the last line of its text chain
  included. Every other way in starts the item as without `continues`:
  skip (every skip mode), the wheel either way, going back, jumps (the
  branch map, a bookmark, `e`, `u`, `#start`) and the load, so a reload
  or a resume.
- **Only while it plays.** The media plays on only while it is playing
  as the item comes in. Media that does not play starts as before: a
  still (skip, a wheel step back), a counted video held at the end of
  its last pass, an animation stopped on its last frame after its loops,
  and a video in one of its `segments`' views, which Space stepped to.
- **What goes on.** A video goes on from its time, in the same element,
  so its frames never go back to the poster, and its sound (`videoSound`)
  plays on with it when the new item names the same track. An animation
  goes on from the frame on screen, on its clock. The new item's layers
  replace the old ones at once, or through its `transition`.
- **Passes and loops count afresh.** The pass or loop under way is the
  new item's first: a video with `loopCount` reports its passes, and one
  that holds its last frame (`holdLastFrame`) holds, after that many
  passes from here; an animation plays its `loopCount` loops from here.
  Timing's holds count from the item's arrival, as always.
- **Views.** A video with `segments` plays its own range on; Space after
  its lines then steps its views from the first, as on any video.
- **Frame sounds and dissolves.** The frame on screen does not play its
  `frameSounds` again; the next frames play theirs as they show. A frame
  dissolve under way as the item comes in ends there, on its new frame.
- **Transitions.** An item's `transition` runs as usual. The picture
  going out shows the video's frame as it was when the item came in, a
  still, under the old layers, while the video plays on in the picture
  coming in; where the browser cannot copy the frame, the change cuts.
  An animation's picture going out keeps the frame it was on.
- An older player ignores `continues` and starts the item from its
  start, as it did before 1.20.0.

### Sprites over the reader's picture

A `text` item may set `layers` (since 1.20.0): sprites drawn over the
picture that the reader's path shows at the line (Text items), whichever
picture that is. It is for a join whose routes left different pictures,
where a sprite then shows, changes or goes: Ren'Py draws the change over
each route's own picture, and so does the player, without the converter
having to pick one route's picture for every reader.

```jsonc
// Room's route ends on media/room.jpg, Hall's on media/hall.jpg (with
// Ben standing in it); both continue at line-040.
{ "id": "line-040", "type": "text", "text": "Ana walks in.",
  "layers": [
    { "file": "media/ana-smile.png", "x": 120, "y": 64, "width": 300,
      "height": 476 }
  ] },
{ "id": "line-041", "type": "text", "text": "She looks around." },
{ "id": "line-042", "type": "text", "text": "Ben waves.",
  "layers": [
    { "file": "media/ana-smile.png", "x": 120, "y": 64, "width": 300,
      "height": 476 }
  ],
  "keepLayers": true,
  "transition": { "kind": "dissolve", "seconds": 0.5 } }
```

- **In place of the picture's own, or over them.** The layers replace
  the resolved picture's own `layers`: a reader through Room sees the
  room with Ana, one through Hall the hall with Ana, Ben gone. With
  `keepLayers: true` they are drawn over the picture's own instead,
  so line-042 shows the hall with Ben and Ana, the room with Ana. An
  empty `layers` shows the picture without its own layers, or, with
  `keepLayers`, the picture as it is: either ends the sprites of an
  earlier such line.
- **The lines after keep them.** The `text` items after it, back to the
  next item bearing media or the next `text` item with `layers`, show
  the same stack, on the reader's path as the picture is: a route's
  first line after a decision inside the span, a shared span's lines,
  the line at a nested join. An image, animation or video item ends
  them, as it replaces the picture, `carries: false` or not; another
  `text` item with `layers` replaces them.
- **What plays under them.** The picture is the resolved item's: its
  file, frames or video, its range, views and held last frame as on its
  own lines. A video or an animation under the sprites plays on from
  where it is when reading on reaches the line, as with `continues`
  (Playing on): the same element, its time going on; a counted video's
  passes count afresh from the line. Where reading on did not bring the
  reader there (skip, the wheel, a jump, a reload) it starts as the
  resolved item would.
- **Transitions.** Without a `transition` the new stack cuts in, as a
  layered item's does. With one it brings in the whole stack, the
  picture and the sprites, as one picture, on the arrivals that run
  transitions (Transitions): a dissolve, the picture being the same,
  shows only the sprites that differ changing. Over a playing video the
  picture going out is a still of its frame, as in Playing on.
- **Everywhere the picture is shown.** Rewind, the wheel, a reload and
  a resume, `b`'s capture (a picture of the screen) and a bookmark
  card's picture on the branch map draw the same stack on the reader's
  path, so the line shows what it showed when read.
- **Languages.** A language replaces a sprite's picture as it replaces
  any layer's (Per-language pictures).
- The validator checks the layers as an image item's (38). `keepLayers`
  and `transition` on a `text` item need `layers` (41).
- A player older than 1.20.0 ignores all three: the line shows the
  picture the reader's path resolves to without the sprites, as a plain
  `text` item.

### Motion

An `image`, `animation` or `video` item may set `motion`, and so may
each of its layers and each sprite of a `text` item's `layers` (since
1.20.0): how the picture moves while it shows, a track per property as
Ren'Py's ATL moves a displayable. A slow push-in, a pan that goes back
and forth, a fade-in and a flash:

```jsonc
{ "id": "street-050", "type": "image", "file": "media/street.jpg",
  "motion": {
    "tracks": {
      "zoom":   { "from": 1, "steps": [{ "to": 1.2, "seconds": 25, "ease": "linear" }] },
      "xalign": { "from": 0.5, "steps": [{ "to": 0, "seconds": 8, "ease": "ease" },
                                          { "to": 1, "seconds": 8, "ease": "ease" }],
                  "repeat": true }
    },
    "leave": { "tracks": { "alpha": { "from": 1, "steps": [{ "to": 0, "seconds": 1 }] } } }
  } }
{ "id": "flash-051", "type": "image", "file": "media/room.jpg",
  "layers": [
    { "file": "media/white.png", "x": 0, "y": 0, "width": 1280, "height": 720,
      "motion": { "tracks": { "alpha": { "from": 1, "steps": [
        { "to": 0, "seconds": 0.15 }, { "to": 1, "seconds": 0.15 }],
        "repeat": 3 } } } }
  ] }
```

- **Tracks.** `tracks` maps a property to a track, `{from, steps,
  repeat, loopFrom}`; tracks run side by side, as Ren'Py's `parallel` does, each
  on the same clock. `from` is the value as the clock starts. Each step
  `{to, seconds, ease}` goes from the value before it (the step before's
  `to`, or `from`) to `to` over `seconds` (at least 0; 0 jumps); a step
  with no `to` is a pause, holding the value for `seconds` (Ren'Py's
  `pause`). After the last step the track keeps its last value. A track
  with no `steps` is a still value, such as Ren'Py's `alpha 0.5` on a
  picture.
- **Easing.** `ease` is `linear` (the default) or one of Ren'Py's
  warpers, as `renpy/common/000atl.rpy` defines them, `t` the fraction
  of the step done: `ease` is `0.5 - cos(pi t) / 2`, `easein` is
  `cos((1 - t) pi / 2)` (fast, then slow) and `easeout` is `1 - cos(t
  pi / 2)` (slow, then fast; Ren'Py's names are the reverse of CSS's).
  A game's own warper is an array of at least two samples of its curve
  at even steps of `t` from 0 to 1, the first 0 and the last 1 (values
  between may overshoot), read between samples linearly; the converter
  samples it at conversion time.
- **Repeat.** `repeat` is how many times the steps play in all (2 plays
  them twice, as Ren'Py's `repeat 2` does), or `true` for ever. Each
  pass after the first starts from where the one before ended, as
  Ren'Py runs the block again from the values it left; a pass that should
  jump back starts with a 0-second step to its start. It needs steps
  taking more than 0 seconds.
- **A loop after a lead-in.** `loopFrom` (since 1.20.0) is the index of
  the first step `repeat` covers: the steps before it play once, from
  `from`, then the steps from `loopFrom` on play `repeat` times (a count
  or `true`), the first pass from where the lead-in ended. It is
  Ren'Py's ATL that runs some statements and then a block that repeats
  (`linear 2 alpha 1` then a sway in a `block:` ending `repeat`); tracks
  whose loops start at different times (a `parallel` whose blocks have
  different lead-ins) each pause to their own loop's start. `loopFrom` 0
  is the same as none. It needs `repeat`, names one of the steps, and
  the steps from it on must take more than 0 seconds. The track runs
  the lead-in's seconds and then the repeated steps' seconds times
  `repeat`.
- **Properties.** `zoom` (at least 0), `xzoom` and `yzoom` (multiplying
  `zoom`; a negative one mirrors), `xalign` and `yalign`, `xoffset` and
  `yoffset` (stage pixels, the manifest's `width` x `height`), `rotate`
  (degrees clockwise), `alpha` (0 to 1), `blur` (stage pixels, at least
  0) and `color`: a 4x5 colour matrix, 20 numbers, rows R, G, B, A and
  columns r, g, b, a, 1, applied to straight (not premultiplied) sRGB
  values from 0 to 1, as an SVG `feColorMatrix` does, and interpolated
  entry by entry. Ren'Py's `matrixcolor` works on premultiplied colour,
  so a converter moves the matrix's fourth column (the alpha-scaled
  offset) into the fifth. Any other key is an error. A property with no
  track keeps the picture's or layer's own placement.
- **Where the picture goes.** The picture's box is the stage for an
  item's picture (it fills the stage, Layered pictures) and the layer's
  box for a layer. The picture is zoomed to `zoom * xzoom` by `zoom *
  yzoom` of its box, turned `rotate` degrees about its centre, and
  placed as Ren'Py's `align` places a displayable (`xpos` and
  `xanchor` both `xalign`): its point at `xalign` of its zoomed width
  goes at `xalign` of its box's width, so its left edge lies at `box.x +
  xalign * (box.width - |zoom * xzoom| * box.width)`, and the same down
  with `yalign`. Then `xoffset` and `yoffset` move it. With no `xalign`
  (or `yalign`) track it keeps its centre where its box puts it, so a
  zoom grows from the centre. At zoom 1 an align changes nothing; with a
  zoom above 1, `xalign` 0 shows the picture's left edge at the box's
  left and 1 its right edge at the box's right, a pan. For a layer the
  box stands in for the stage: a sprite moving across the stage is an
  `xoffset` track, and an align on it anchors its zoom in its box
  (`yalign` 1 keeps its feet on the box's bottom). Ren'Py's own default
  placement anchors a picture at its bottom centre, so a converter
  writes a still `yalign` of 1 for a zoom on a picture placed that
  way. A rotated picture turns about its centre; Ren'Py's
  `rotate_pad` growth of the box is the converter's to fold into an
  offset. The stage clips what lies past its edge, as with layers.
- **Leave.** `leave` holds tracks played as the picture or layer goes
  (Ren'Py's `on hide`), from where its motion stood: properties without
  a leave track keep that moment's values. A picture goes when reading
  on brings in a picture that is not the same media (Playing on, "Same
  media"); a layer goes when the picture drawn next has no layer with
  its picture and none in its box (a changed expression in the same box
  stays). The next item shows at once, under it: the going picture
  stays on the stage over the new one, everything of it that does not
  go hidden, until its longest leave track ends, then goes. Under a
  `transition` the leave plays on the picture going out instead, until
  the transition ends. Only reading on plays a leave; any other arrival,
  a skip, the Esc screen or the branch map ends a leave under way, and
  reduced motion plays none. No leave track repeats for ever.
- **One clock across items.** Consecutive items with the same picture
  (the same media, Playing on) and the same `motion` (equal as written)
  continue one clock, timed from the first, when the reader reads on to
  each: a push-in over three lines keeps growing across them, whatever
  their layers. The `text` items under a picture keep its clock too. A
  layer continues the clock of the layer before with the same picture
  and the same motion, so a sprite's motion goes on under a `text`
  item's sprites (Sprites over the reader's picture). A timed item
  (`moveOn`, Timing) moving on by itself, or ended early by Space, is
  reading on: a shake on a timed picture goes on into the next item
  with the same picture and motion, so it plays once (Ren'Py's `show x
  at shake`, `pause 0.2`, `show x`, a line). Reaching an item
  any way but reading on (the wheel either way, going back, a bookmark, a
  map jump, `e`, `u`, `#start`, a resume or a reload) starts its motion
  again, as a Ren'Py rollback does, even where the picture stays on
  screen; a skip step shows it whole instead (Timing). The Esc screen and
  the branch map pause the clock, and a motion first drawn under one (the help screen of a
  story's first load) waits there and starts as it closes.
- **The clock across a new picture.** An item with `motion` may set
  `motionContinues: true`, and so may a layer with `motion` (since
  1.20.0): reached by reading on, its motion goes on from the clock of
  the picture before instead of starting again, even where that showed
  another picture or another motion. It is Ren'Py's transform kept
  running when a `show` changes only the picture inside it (`show bg
  night` after `scene bg day at push`, `show eve sad` after `show eve
  happy at sway`): the converter writes the same tracks for the new
  picture (a layer's worked out against its own box, so they may
  differ in their numbers) and sets the flag. An item's picture takes
  the clock of the picture before when that one moves. A layer takes,
  in turn: the clock of the layer before with its picture and motion,
  as without the flag; else of a moving layer before not yet taken that
  stands in its box; else of the first moving layer before not yet
  taken. A picture or layer whose clock goes on this way does not
  leave (Leave above): its `leave` tracks do not play. Reaching the
  item any other way starts its motion as without the flag; where
  nothing before moves it starts too.

```jsonc
// `scene bg day at push`, a line, then `show bg night` and `show eve sad`
// under the running transforms: the zoom and Eve's sway go on.
{ "id": "day-060", "type": "image", "file": "media/day.jpg",
  "motion": { "tracks": { "zoom": { "from": 1, "steps": [{ "to": 1.2, "seconds": 25 }] } } },
  "layers": [
    { "file": "media/eve-happy.png", "x": 600, "y": 100, "width": 220, "height": 420,
      "motion": { "tracks": { "xoffset": { "from": 0, "steps": [
        { "to": 20, "seconds": 2, "ease": "ease" }, { "to": 0, "seconds": 2, "ease": "ease" }],
        "repeat": true } } } }
  ] }
{ "id": "night-061", "type": "image", "file": "media/night.jpg",
  "motion": { "tracks": { "zoom": { "from": 1, "steps": [{ "to": 1.2, "seconds": 25 }] } } },
  "motionContinues": true,
  "layers": [
    { "file": "media/eve-sad.png", "x": 604, "y": 104, "width": 212, "height": 416,
      "motion": { "tracks": { "xoffset": { "from": 0, "steps": [
        { "to": 20, "seconds": 2, "ease": "ease" }, { "to": 0, "seconds": 2, "ease": "ease" }],
        "repeat": true } } },
      "motionContinues": true }
  ] }
```

```jsonc
// `alpha 0`, `linear 2 alpha 1`, then `block:` swaying and repeating:
// the fade-in once, the sway for ever after it.
{ "id": "dock-070", "type": "image", "file": "media/dock.jpg",
  "motion": { "tracks": {
    "alpha":  { "from": 0, "steps": [{ "to": 1, "seconds": 2 }] },
    "xalign": { "from": 0.5, "steps": [{ "seconds": 2 },
                                       { "to": 0.4, "seconds": 4 },
                                       { "to": 0.6, "seconds": 4 }],
                "repeat": true, "loopFrom": 1 },
    "xzoom":  { "from": 1.25 } } } }
```

- **Never in the way.** Motion never delays text, navigation or
  auto-forward, as transitions do not (Transitions): the item's line
  shows at once and its timing (Timing) ignores the motion. A key that
  ends a transition does not end a motion. The player plays a picture's
  place and opacity on the compositor and its blur and colour matrix
  per frame, so a busy page never stutters a push-in. An item with
  motion is drawn as a layered picture (Layered pictures), even without
  layers, so its moving picture is clipped to the stage.
- **Reduced motion.** With the reader's reduced-motion setting
  (`prefers-reduced-motion`) nothing moves: a track that ends shows its
  end (a fade-in shows the picture whole, a flash that ends is gone), and
  one that repeats for ever the start of its loop: `from`, or with a
  `loopFrom` the value its lead-in ends at, so a fade-in before a sway
  shows the picture whole at the sway's start.
- **Pictures of the moment.** `b`'s bookmark picture paints the stage
  as it is at that moment, every part where its motion has it. A
  bookmark card without one, a converter's `<id>.thumb.jpg` (Naming
  conventions) and a video's `poster` should show the reduced-motion
  pose: each track's end, or its loop's start for one that repeats for
  ever.
- A player older than 1.20.0 ignores `motion` and `motionContinues`
  and shows the picture and its layers still, where they are placed, as
  without them.

### Shakes

Any item may set `shake` (since 1.20.0): the stage, its picture with
its layers or its video, moves about for `seconds` as the item comes
in, or `delay` seconds after, then stands in place again, while the
band and the text boxes (Text boxes) stay still. A line with no picture change shakes the
picture on screen. Ren'Py's `hpunch` and `vpunch`, a `Move` shake that
bounces, one that jumps back, and the cookbook `Shake(...)` class:

```jsonc
// hpunch: Move((15, 0), (-15, 0), .10, bounce=True, repeat=True, delay=.275)
{ "id": "ouch-080", "type": "text", "text": "Ouch!",
  "shake": { "axis": "x", "amplitude": 15, "seconds": 0.275, "period": 0.1 } }
// vpunch: Move((0, 10), (0, -10), .10, bounce=True, repeat=True, delay=.275)
{ "id": "thud-081", "type": "text", "text": "Thud.",
  "shake": { "axis": "y", "amplitude": 10, "seconds": 0.275, "period": 0.1 } }
// Move((4, -6), (-4, 6), .06, bounce=True, repeat=True, delay=.5)
{ "id": "rumble-082", "type": "image", "file": "media/hall.jpg",
  "shake": { "path": [[4, -6], [-4, 6], [4, -6]], "seconds": 0.5, "period": 0.06 } }
// Move((0, 8), (0, -8), .05, repeat=True, delay=.4): no bounce
{ "id": "judder-083", "type": "text", "text": "The floor judders.",
  "shake": { "path": [[0, 8], [0, -8]], "seconds": 0.4, "period": 0.05 } }
// Shake((0, 0, 0, 0), 1.0, dist=15), at 60 frames a second
{ "id": "quake-084", "type": "image", "file": "media/street.jpg",
  "transition": { "kind": "dissolve", "seconds": 0.5 },
  "shake": { "amplitude": 15, "axis": "both", "wave": "random", "seed": 1,
             "decay": "linear", "seconds": 1, "period": 0.0167 } }
// show hall with dissolve, then with hpunch: the shake after the dissolve
{ "id": "blow-085", "type": "image", "file": "media/hall.jpg", "text": "Ouch!",
  "transition": { "kind": "dissolve", "seconds": 0.5 },
  "shake": { "axis": "x", "amplitude": 15, "seconds": 0.275, "period": 0.1,
             "delay": 0.5 } }
```

- **The fields.** `seconds` (above 0, at most 10) is how long the stage
  shakes, and `period` (at least 0.01) the seconds of one pass of its
  wave or path. The stage's offset, in stage pixels (the manifest's
  `width` x `height`, scaled with the stage as drawn), is either a wave
  of `amplitude` (above 0) on `axis` (`x`, `y` or `both`, the default
  `both`, one offset on both), or a `path`; never both, and `axis`,
  `wave` and `seed` come only with `amplitude`. `decay` is `none` (the
  default) or `linear`, which scales the offset by `1 - t / seconds`,
  `t` the seconds since the shake began, down to nothing at its end.
  `delay` (at least 0, default 0; since 1.22.0) is the seconds from when
  the item shows to when the shake starts. Any other key is an error.
- **The triangle wave** (`wave` `triangle`, the default) is Ren'Py's
  punch: at each period's start the offset is `+amplitude`, at its
  middle `-amplitude`, at its end `+amplitude` again, in straight lines
  between. It is Ren'Py's `Move(a, b, period, bounce=True,
  repeat=True, delay=seconds)` from `a` to `b` and back, `a` the offset
  `+amplitude` and `b` `-amplitude`, so `hpunch` and `vpunch`, timed
  with their own `delay` as `seconds`, are exactly the first two
  examples; both end at offset 0 at 0.275 seconds. A converter scales
  the game's pixels to the manifest's size.
- **The random wave** (`wave` `random`) draws an offset at the start of
  each period and holds it for the period: on each moving axis, x before
  y, `(2 r - 1) * amplitude`, `r` the next number from mulberry32 seeded
  with `seed` (an integer from 0 to 4294967295, default 0), times the
  decay at the period's start. The cookbook's `Shake(start, time,
  dist=d)` draws a new offset each frame, up to `d` on both axes times
  `1 - t / time`: the last example, its period a frame at 60 frames a
  second. The same seed draws the same shake every time, so a reader
  sees the same shake on every reading.
- **A path** is two to 64 offsets `[x, y]` in stage pixels, spread
  evenly over one period from its start to its end, straight lines
  between; each period starts again from the first offset. It is any
  Ren'Py `Move(a, b, period, repeat=True, delay=seconds)` shake: `[a, b,
  a]` with `bounce=True`, `[a, b]` without, jumping back to `a` each
  period. An ATL shake with equal steps (`linear 0.05 xoffset 10`,
  `linear 0.05 xoffset -10`, `repeat`) is a path too.
- **When it plays.** As the item comes in by reading on (Space,
  auto-forward, a pick on a choice screen) or by a jump (the branch map,
  a route entered from the map, a bookmark, `e`, `u`). The load (a
  reload, a resume, `#start`), the wheel either way, going back and a
  skip play none, as Ren'Py runs no transition (its punches are
  transitions) after a rollback, a roll forward or a load, nor while it
  skips. An item that waits for its layered picture to load (Layered
  pictures) shakes as its picture goes in.
- **After the transition.** A `delay` holds the shake back that long
  after the item shows, the stage in place meanwhile: Ren'Py's `with`
  waits for its transition, so `show hall with dissolve`, then `with
  hpunch`, dissolves the hall in and then shakes it (the last example).
  A punch that is the transition itself (`show hall with hpunch`, or one
  a `ComposeTransition` runs inside its transition) shakes as the item
  comes in. On a timed item (`moveOn`, Timing) the converter counts the
  transition and the shake, so the item moves on as the shake ends, as
  Ren'Py moves on after both. A player older than 1.22.0 ignores
  `delay` and shakes as the item shows, as 1.21.0 does.
- **What ends it.** Reaching another item (or the same one again), a
  skip starting, and the Esc screen or the branch map opening end a
  shake under way, or one waiting its `delay`, which then never starts:
  the stage stands in place at once. A key that moves the reader
  nowhere, such as `h`, leaves it running.
- **With the rest.** A shake never delays text, navigation or
  auto-forward, and moves the whole stage on the compositor: a
  `transition` under way (Transitions) shakes with it, the picture
  going out and the one coming in together, and a picture's `motion`
  (Motion) plays on inside the moving stage. The stage's edge moves
  with it, so the page's black shows past it.
- **Reduced motion.** With the reader's reduced-motion setting
  (`prefers-reduced-motion`) no shake plays.
- **Pictures.** `b`'s bookmark picture and every bookmark card show
  the stage unshaken.
- A player older than 1.20.0 ignores `shake` and shows no shake.

### Text boxes

A game may draw some of its lines in a text box of its own instead of
the usual band at the bottom of the screen (since 1.19.0): a phone's
chat with message bubbles on both sides, a page of narration. The art
stays the game's: the phone is a layer of the item's picture (Layered
pictures), and its lines are ordinary items whose `box` names an area
of the manifest's `boxes`:

```jsonc
"boxes": {
  "phone": {
    "x": 622, "y": 66, "width": 256, "height": 408,
    "size": 16, "color": "#111111", "nameColor": "#6e6e73",
    "history": true, "gap": 8,
    "bubbles": {
      "in": { "file": "media/chat/in.png",
              "border": { "left": 16, "top": 16, "right": 16, "bottom": 16 },
              "padding": { "left": 14, "top": 8, "right": 14, "bottom": 8 } },
      "out": { "file": "media/chat/out.png",
               "border": { "left": 16, "top": 16, "right": 16, "bottom": 16 },
               "padding": { "left": 14, "top": 8, "right": 14, "bottom": 8 },
               "color": "#ffffff" }
    }
  }
}
```

```jsonc
{ "id": "chat-1", "type": "text", "speaker": "Ana",
  "text": "Are you still at the station?", "box": "phone" }
{ "id": "chat-2", "type": "text", "speaker": "Ben",
  "text": "Yes, the train is late again.", "box": "phone", "side": "out" }
{ "id": "chat-3", "type": "text", "speaker": "Ben", "text": "Home safe?",
  "box": "phone", "side": "out", "boxClear": true }
```

To everything but the drawing such a line is a plain line: the wheel,
skip, auto-forward, saves, bookmarks, translations, spoken lines,
`kinetic check` and `kinetic export` treat it as any other.

A box (each key of `boxes` an id, as an item's: letters, digits, `-`
and `_`):

- `x`, `y`, `width`, `height`: its area in stage coordinates, as a
  layer's box (the manifest's `width` x `height`, scaled with the stage
  to the screen). `width` and `height` are above 0, and the area lies
  inside the stage.
- `size` (optional): the text's size in stage pixels, scaled with the
  stage as the area is; default the manifest's `height` / 30. A
  speaker's name is drawn at three quarters of it.
- `color`, `nameColor` (optional, `#rrggbb`): the lines' colour and the
  speakers' names' colour. A line's colour is its bubble's `color`, else
  the box's `color`, else its speaker's `textColor` (Characters), else
  the player's light ink; a name's is its speaker's `nameColor`, else
  the box's `nameColor`, else its `color`, else its speaker's
  `textColor`.
- `align` (optional, `"left"`, `"center"` or `"right"`, default
  `"left"`): how each line's text is aligned. A line with no bubble
  also sits by it, an `out` line by its mirror (left and right swap).
- `valign` (optional, `"top"`, `"center"` or `"bottom"`, default
  `"bottom"`): where the run sits in the area while it fits.
- `names` (optional, default `true`): whether a line's speaker is named
  above it (above its bubble, lined up with its text).
- `history` (optional, default `false`): whether the run's earlier lines
  stay above the newest; without it the box shows its newest line
  alone.
- `maxLines` (optional, an integer at least 1): with `history`, the most
  lines of a run drawn, the newest, older ones dropped as new ones come,
  as Ren'Py's `config.nvl_list_length` keeps its NVL page; default every
  line of the run (below).
- `gap` (optional): the room between lines in stage pixels; default
  half of `size`.
- `padding` (optional, `left`, `top`, `right` and `bottom`, each at
  least 0, as a bubble's): the room from the area's edges to its lines,
  in stage pixels; default none. The lines sit in the area less its
  padding, and a run too tall loses its oldest lines at the padding's
  edge; the shade still covers the whole area. `left` + `right` is less
  than `width`, and `top` + `bottom` less than `height`.
- `shade` (optional, 0 to 1, default 0): black of that opacity drawn
  under the lines while a line shows in the box, for text over a busy
  picture.
- `shadeArea` (optional, `"box"` or `"stage"`, default `"box"`): what
  the shade covers, the box's area or the whole stage, as Ren'Py's NVL
  window darkens the whole screen.
- `throughBand` (optional, default `false`): whether a run passes over
  lines in the band. With it a band line does not end the run: while
  one shows the box is hidden and the band shows the line, and at the
  box's next line its earlier lines are back, as Ren'Py shows an NVL
  page again with its earlier lines after an ADV line. A line in
  another box, `boxClear`, `maxLines` and the 50-line limit still end
  the run as below.
- `bubbles` (optional): `in` and `out`, each the bubble that side's
  lines are drawn in. A side with none draws its lines bare, with the
  band's text shadow.

A page of narration over the whole screen, darkened, its text inset from
the edges, that an aside in the band does not end (the converter's own
`nvl` box, docs/extracting.md, "NVL mode and show text", is one):

```jsonc
"page": {
  "x": 0, "y": 0, "width": 960, "height": 540,
  "padding": { "left": 180, "top": 27, "right": 180, "bottom": 27 },
  "valign": "top", "history": true, "throughBand": true,
  "shade": 0.6, "shadeArea": "stage"
}
```

A bubble:

- `file`: a picture path, drawn nine-slice as Ren'Py's
  `Frame(file, left, top, right, bottom)` draws it: `border` (`left`,
  `top`, `right` and `bottom`, each at least 0) are its corners' sizes
  in the picture's own pixels, each drawn at that many stage pixels;
  the corners keep their size and shape, the edges stretch along their
  length and the middle both ways. Draw a bubble at the size it is in
  the game's art, and its corners match the game's.
- `padding` (optional, the same four fields): the room from the
  bubble's edge to its text, in stage pixels; default the border.
- `color` (optional, `#rrggbb`): this side's text colour, white on a
  dark bubble, say.
- `maxWidth` (optional, above 0): the widest a bubble grows, in stage
  pixels; default four fifths of the box's width. A bubble is as wide
  as its text needs up to that, and its text wraps there.
- An `in` bubble sits at the box's left edge and an `out` bubble at its
  right, as a phone shows the other person's messages and the reader's
  own.

A run is the consecutive lines of one box on the reader's own path:
from the line on screen back, along the path the wheel walks (Text
items: through the route last picked at each decision), to a line with
`boxClear: true` (which starts the run), a line in the band (unless the
box has `throughBand`, which passes over band lines) or in another box,
or the story's start. Items with no line, a bare picture say, are
passed over. So a run that crosses a decision holds the lines
of the route the reader took, never another's, and going back with the
wheel, a bookmark, the branch map, `u`, a `#start` link or a reload
each shows the run as reading left it at that line. The newest line is
at the bottom; while the run fits it sits by `valign`, and once it no
longer fits the oldest lines go off the top of the area, as a phone's
do. A player draws at most the run's last 50 lines.

- The text uses the reader's own system fonts, as the band does: a
  folder ships no fonts. Text tags (Text tags) are read as in the band,
  and a thought is italic.
- The band is hidden while a line in a box shows; `h`, a choice screen
  and a skip burst hide the box as they hide the band.
- A line whose `box` names no box of `boxes` is a validator problem; a
  player shows such a line in the band.
- `kinetic check` judges a boxed line's overflow against its box
  (`N px above its box 'phone'`), not the screen.
- A language translates a boxed line as any line, and may replace a
  bubble's picture (Per-language pictures).
- A player older than 1.19.0 ignores `boxes`, `box`, `side` and
  `boxClear` and shows every line in the band.

## Branches

`branches` is an optional top-level array of decision objects laid over
the same item array. The lead-in (everything before a decision's
`after` item) and the aftermath (from `continueAt`) are ordinary
items: they play once, not per route. A decision fires when its
`after` item settles on a forward advance: the player shows an overlay
with the `prompt` above a numbered list of route labels, and a pointer
click, a 1..9 press, or the arrow keys and Enter (which reach routes
past nine) selects. References between decisions, routes,
and items always use ids, never array positions.

- `id`: the decision's id, unique across `branches` and distinct from
  every item id.
- `after`: the item id the decision hangs off. Every route of the
  decision starts after it in array order.
- `prompt`: non-empty question above the route list, shorter than 200
  characters.
- `routes`: at least two route objects — more than two is required,
  exactly like Ren'Py menus. Each route has an `id` unique within its
  decision, a non-empty `label` shorter than 120 characters, and
  `start`/`end`: an inclusive, contiguous span of items in array
  order, `start` not after `end`. A route may also give `picture` (see
  below). The spans of one decision are
  pairwise disjoint and none contains that decision's `after` item.
  A route may contain other decisions (nested branches): the nested
  decision's `after` and routes lie inside the enclosing route's
  span, and returning from a nested decision resumes the enclosing
  route.
- `result`: what happens when a route's span completes. `"ending"`,
  the default, means the route's last item IS the ending: afterwards
  the overlay offers route reselection. `"return"` means that after
  its end the overlay offers route reselection through to the
  decision's join (see the return-row rule below), drawn as when the
  reader first came to the decision: over its `after` item, with that
  item's line, picture and sound, as the wheel's walked-to choice screen
  draws it (since 1.18.0; before, over the route's last item, so going
  back read as staying put). The screen still stands at the route's end
  for the wheel: one notch back returns to the route's last item. A
  re-offer after an `"ending"` route or a `"continue"` route stays over
  that last item; one after a shared span is drawn by the span's
  `result` the same way (`shared`, below). `"continue"` means
  that after its end flow proceeds to the decision's `continueAt`, as
  the continuing route's does, with no choice screen: the shape for
  alternatives that all lead into one shared scene, written once. It
  needs `continuingRoute`/`continueAt` (a pure choice has no join).
  Stepping off its last item completes that route only, so the return
  row below still waits for the continuing route; for every "flow has
  passed this decision" rule (`u`, the end card) a completed
  `"continue"` route counts as the continuing route's completion does,
  and its last item is not an ending. Under `Play all routes` its end
  re-offers the choice, as a `"return"` route's end does, while a route
  of the decision is unplayed this pass, and joins at `continueAt` once
  none is, so every route still plays once and the shared scene once
  (see below). A route counts as
  played once it is ENTERED - its first content becomes current, by
  any means - so the seen mark appears immediately and an abandoned
  route still counts as seen. The ENTERED mark and the return row are
  DIFFERENT things (docs/plan.md Phase 18): "return to main route" -
  which proceeds to `continueAt` - appears on a decision's re-openings
  and replayed choice screens only once that decision's CONTINUING
  route has
  COMPLETED at least once, been played through to its route end.
  Entered-and-abandoned does not count, and no OTHER route's completion
  opens the row: a continuation the reader has not reached the end of
  is not a place to "return" to. Until the continuing route finishes,
  re-openings offer routes only and picking it is the way forward; its
  own end joining at `continueAt` opens the row, as does finishing it
  from any re-offer. Once it has completed, every re-opening carries
  the row, so an ending is escapable rather than a loop. Completion is
  of the route as it now ends: a restored completion counts only if
  the route's `end` item has been seen, or flow left the route past
  that end through a passed decision nested in it, so a reader who
  finished a route since extended to a new end has not completed it
  until they read to the new end (its seen mark stays). A decision
  with no `continuingRoute` is never offered it. There is
  NO implicit join: an unmarked route never silently merges into the
  main line, because an alternate's later state is not the main
  route's. A continuing route's own `result` is moot — it proceeds to
  `continueAt`.
- `continuingRoute` and `continueAt`: an optional pair naming the one
  route that continues the story and the item id where its aftermath
  begins. `continuingRoute` must name a route of the same decision;
  `continueAt` is required with it and resolves to an item after
  every route's `end`. Without `continuingRoute` the decision is a
  pure-choice decision: `continueAt` is not allowed, "return to main
  route" is never offered, and a completed route returns to the
  decision until every route of it has played — then the decision
  CLOSES and flow continues past the whole menu region (the max route
  `end` plus one, the Ren'Py fall-through), never inside another
  route's span. A region running to the last item ends the story on
  the route just finished, where Space moves nothing, as at the last
  item. Come to again at its `after` item with every route played this
  pass (in a shared span a second route goes on into), it is asked
  again with `Play all routes` off; with it on it closes there,
  unshown, and where that ends the story, the story ends on the `after`
  item (since 1.24.0; before, it closed unasked whatever the setting,
  and Space went on into its first route). Route replay stays possible
  by navigating into the route. "return to main" exists only when
  `continuingRoute` does - and then only once that route has COMPLETED
  (the rule above), not merely entered. kinetic-extract gives a decision
  it makes from a Ren'Py menu or `if` chain the pair whenever its walk
  proves where the paths meet: the last route reaching the join is
  `continuingRoute`, the join's first item `continueAt`, and the other
  routes reaching it are `"continue"`; it writes a pure choice only when
  no item follows the join (since 1.15.0; before, every converted menu
  was a pure choice; docs/extracting.md, "The walk follows labels"), or
  for a menu that picks which storyline to read first, each storyline
  going on to the others before the join: its routes are the storylines
  and the join's first item comes straight after the last (since 1.16.0;
  docs/extracting.md, "Which path to follow first").
- `follows` (optional): the id of another decision this one follows,
  for content an earlier pick chose (a Ren'Py `if` on what a menu
  set). The followed decision's `after` item comes before this
  decision's `after` item in array order, and it does not enclose this
  decision (this decision's `after` item lies in none of its route
  spans). Each route of a following decision may give `when`, a
  non-empty array of the OUTCOMES of the followed decision that this
  route takes. An entry is a route id of the followed decision (the
  reader picked that route), or, since 1.16.0, a PATH: an array of an
  odd number of ids, at least three, alternating route and decision ids
  and ending on a route id, `["house", "rooms", "attic"]`: route `house`
  of the followed decision, then decision `rooms`, whose `after` item
  lies in that route's span (at any depth), and its route `attic`; a
  longer path goes on inwards the same way. A path is for content an
  earlier pick chose where the pick was made at a menu nested in a route
  of the followed one (a variable set at nested menus). The paths
  through one route all name the same decision next: a route's outcomes
  are refined by one nested decision. No outcome is named twice: not the
  same route id or path in two places (one route's `when` or two), and
  not a route id together with a path below it, since a route id covers
  every outcome under it. At most one route has no `when`; that route
  takes every outcome no other route names: each route of the followed
  decision no entry names, and each route of a nested decision that
  paths refine into and no path names. An outcome that no route takes
  passes the decision (below), so a decision where one does, with no
  route without `when`, needs `continuingRoute` and `continueAt`. `when`
  is allowed only on a decision with `follows`. `follows` names one
  decision; the decisions a path names inside it are not followed in
  their own right.

  A following decision that fires while the reader's outcome is known
  shows no choice screen, whatever `Play all routes` is (since 1.24.0;
  before, only with it off). The outcome is
  resolved from the outside in from the reader's last picks (the
  timeline's LAST PICK, below): the last pick at the followed decision;
  where paths refine the route picked there, the last pick at the
  decision they name next; and so on until a route a plain id names, or
  no path refines, decides. The route taking that outcome is entered at
  once, as a pick (played, made the last pick, its frame open, the
  "Route: <label>" pill shown as for any entry); an outcome no route
  takes passes the decision and flow goes on at `continueAt`, as if a
  continuing route had joined there. A skip burst carries on through it
  as through a join, stopping before it when what it would show is
  unseen. With no pick known at a level the outcome needs (the reader
  came by a bookmark or a jump), it shows its choice screen as an
  ordinary decision. A nested decision whose every route goes to the
  same route of this one needs no pick there: that route decides. With
  `Play all routes` on, its other routes are read as the reading goes
  back for the followed decision's other routes ("Whole routes", below).
  Its routes are routes like any other:
  seen marks, the return row, `u`, the end card and a reload treat them
  as any decision's, and a route's `result` acts at its end as ever. A
  player older than 1.15.0 ignores both fields and shows an ordinary
  choice; a player of 1.15.x shows an ordinary choice for a decision
  whose `when` holds a path, as for any table it cannot read. Saved
  progress needs nothing new for paths: the last pick at each decision,
  nested ones included, is saved already.

  On the branch map (since 1.24.0) a following decision that a route of
  the followed one can reach has no node of its own: the routes of the
  followed decision each have a line in their own colour from it to the
  last decision that depends on them, parting here through the routes
  they take, each drawn as a small mark (docs/player.md, "Routes later
  scenes depend on"). Its `prompt` is not shown there.
- `picture` (optional, on a route, since 1.16.0): a picture drawn on the
  route's row of the choice screen beside its label, for a choice a game
  makes on a screen of picture buttons. A picture path (Naming
  conventions) with a picture extension (`.png`, `.jpg`, `.jpeg`,
  `.webp`, `.gif` or `.jxl`); the file must exist. The `label` stays
  required: the branch map, the "Route: <label>" pill, the countdown's
  reading time, the translations and an older player use it, and the
  row shows it beside the picture. A language file's `files` may
  replace the picture (Per-language pictures). Routes only: a shared
  span and the return row have no row picture of their own. Any number
  of a decision's routes may have one; in a choice that mixes pictured
  and plain rows every row keeps an empty frame, so the labels line up.
  No pixel size: the player reads each picture's own size once it has
  loaded and lays the choice out by the shape most of its pictures have
  (since 1.18.0): landscape pictures as rows, each beside its label;
  portrait and square ones side by side, each over its label (rows on a
  tie). Every picture of the choice is drawn whole in one frame size,
  scaled up or down to fit the window (docs/player.md, "Decisions",
  gives the layout). Give one choice's pictures one shape, ideally one
  aspect ratio, so none is letterboxed, and big enough to be drawn
  large: a small picture is scaled up.
  A picture adds no countdown time under `Play all routes`: the label's
  words and each row's comprehension second already time its row. A
  player older than 1.16.0 ignores `picture` and shows the label alone.
- `shared` and `then` (optional, since 1.15.0): a scene that several
  routes go on to (a failure scene, say, reached from a choice and from
  a choice nested in another route), laid out once. `shared` is a
  non-empty array of span objects: an `id` unique among the decision's
  route ids and span ids; `start`/`end`, an inclusive, contiguous span
  of items in array order, as a route's; and an optional `result`,
  `"ending"` (the default), `"return"` or `"continue"`. Each span lies
  after the decision's `after` item, overlaps none of the decision's
  routes and none of its other spans, and ends before its `continueAt`
  when it has one; the usual place is after the last route. A span in
  `shared` holds no decision: no decision's `after` item lies inside
  one. A route's `then` names a span of its own decision or of a
  decision enclosing it (one whose route span or shared span holds this
  route's decision, and so on outwards), the nearest one with that id.
  The continuing route's `then` names a span of its own decision whose
  `result` is `"continue"`, or one whose span `then`s (below), each
  naming a span of that decision, lead to such a span, so that the
  continuing route still joins at `continueAt`.

  After the end of a route with `then`, flow enters the span in place
  of acting on the route's `result`. At the span's end the span's
  `result` acts as the result of a route of the span's decision would:
  `"ending"`, the span's last item is the ending and the overlay offers
  that decision's routes again, over the span's last item; `"return"`,
  the same with the return row by its rule, drawn over the decision's
  `after` item as after a `"return"` route (since 1.18.0; before, over
  the span's last item), the wheel standing at the span's last item, so
  one notch back returns to it; `"continue"`, flow proceeds to that decision's
  `continueAt`, and under `Play all routes` the choice is offered again
  first while a route of that decision is unplayed this pass, as at a
  `"continue"` route's end. A route naming an enclosing decision's span
  leaves its own decision and the enclosing routes holding it there:
  the span's `result` acts at the span's decision, and those enclosing
  routes are left, not completed (under `Play all routes`, unless a
  re-offer below carries one on to its own end). Through the span the reader stays in
  the route they picked: the "Route: <label>" pill, `u`, the PLAYED
  mark and completion are that route's. A span adds no row to the
  choice screen and has no mark of its own; its items are ordinary
  items, seen when shown. A route with `then` completes when its span
  completes, stepping off the span's last item having entered it from
  that route, and its own `result` is moot (give it the result an older
  player should act on). For every "flow has passed this decision" rule
  (`u`, the end card) a span completed with `"continue"` counts at its
  decision as a completed `"continue"` route does; the return row still
  opens only on the continuing route's own completion. A pure choice's
  menu region runs to its last route or span end, and its close
  continues past both.

  Under `Play all routes` the first route of a pass to reach a span
  reads it. A later route of the same pass reaching it runs a skip
  through it on its own, as Tab does (Space stops it), under a pill
  saying it was read already, and then the span's `result` acts.

  Under `Play all routes` the end of a span entered from a route of a
  nested decision first goes back to the decisions that route left
  (since 1.15.0): from the route's own decision outwards, short of the
  span's decision, going out from a decision inside a span to the
  decision of the route that led into that span in this reading (since
  1.16.0; before, to the span's own decision, which skipped a nested
  decision whose route led in), the innermost that has a route
  unplayed this pass is offered again, as at a route's end (the
  countdown, its status line naming the route that led into the span),
  with the routes holding it open again. Its other routes then end as
  ever: one reaching its join carries on in the enclosing route, which
  ends by its own rules, and one going on to the span again skips
  through it as read already. A
  pure choice there whose every route has played and whose close past
  its menu region lies inside the route holding it closes instead, as
  at its last route's end, and the enclosing route reads on. Only where
  no decision between does either does the span's `result` act at its
  own decision. So a chain of menus each with a route into one span
  plays every route once a pass, the innermost menu's first. The
  re-offer stands over the span's last item, drawn there whatever the
  span's `result`: the wheel steps back from it onto that item, and a
  reload with it open reopens it there. With
  `Play all routes` off the span's `result` acts at once, as above. A
  player older than 1.15.0 ignores both fields: a route with `then`
  acts on its own `result`, and flow never enters a span, whose items
  only a bookmark or `u` reaches, except that a pure choice's close
  past its last route falls through into a span laid after it.

  The route that led into a span stays the reader's way in through a
  wheel walk, a jump and a reload (since 1.16.0; before, a walk or a
  jump went by the last picks alone, so where an outer route and a
  route of a decision nested in it both go on into one span, both last
  picks, it could take the outer route and skip the nested decision's
  other routes at the span's end). A walk inside the span, back out of
  its first or last item, or back from a decision offered again over
  its end keeps the route that led in; so do the map's jump into the
  span, `u`, and a reload inside it or on a decision offered again
  over its end, and a bookmark inside it keeps the route that led in
  when it was taken. A walk or a jump into a route leading into the
  span (the URL start and a reload included), or a jump into the span
  from inside such a route, makes that route the way in from then on,
  the innermost where an outer route and a route nested in it both
  lead in. Where nothing has led into a span yet, the way in is the
  route reaching it whose end is the way the reader last came by the
  last picks, else one played, else the first.
- `sharedHolding` (optional, since 1.16.0): shared spans that may hold
  decisions of their own, a scene with its own menu laid out once. Its
  spans are span objects as `shared`'s and follow every rule above,
  ids unique across the decision's routes and both lists, but a
  decision's `after` item may lie inside one. Such a decision lies
  inside its span: its routes, its own spans and its join
  (`continueAt`) or close; a join past the span's last item ends the
  span there, as a join past the end of the route holding a nested
  decision ends that route. A route of a decision inside a span may
  name in `then` a span of any decision enclosing it, through spans as
  through routes; no `then` may name a span holding the route or span
  that names it, or one that leads back into such a span through the
  `then`s inside or of the spans it reaches (a reading would go round
  for ever). `sharedHolding`'s spans resolve after `shared`'s. A player
  older than 1.16.0 ignores the field and so never enters these spans:
  a route whose `then` names one acts on its own `result`, and a
  decision inside one is reached only as content no route holds is
  (a bookmark, `u`, or a pure choice's close falling through).

  A decision inside a span (since 1.16.0) fires when its `after` item
  is read, as a nested decision does, its route frames over the route
  that led into the span. It is one decision whichever route led in:
  its seen marks, its last pick and its played-this-pass state are its
  own. Its routes end by its own rules; once its frames have closed, at
  the span's end, the span's `result` acts (or its `then` goes on).
  Under `Play all routes` the pass's first route into the span reads it
  with the decisions inside it, each playing its routes as any
  decision does; a later route's skip through the span passes each
  decision inside as `Play all routes` passes one every route of which
  has played this pass: on to its join, or past its menu region for a
  pure choice, with no choice screen. A decision inside with a route
  unplayed this pass stops the skip and is offered. The wheel walks
  back through the inner decision's last pick to the route that led
  into the span; `u` enters an unplayed inner route with the span's way
  in open around it; the end card counts the inner decision's routes
  as a nested decision's; and a save, reload, bookmark or resume
  inside an inner route keeps both the route that led in and the inner
  route.
- A span's own `then` (optional, since 1.16.0), on a span of either
  list: the id of another span, of its own decision or of one
  enclosing it as a route's `then` resolves, never itself. At the
  span's end the reading goes on into that span in place of acting on
  this span's `result`, the route that led in still the reader's; the
  last span of such a chain acts on its own `result`. A player older
  than 1.16.0 ignores it and acts on this span's `result`, so give it
  the result that player should act on.
- `between` (optional, on a `shared` span, since 1.18.0; default false):
  a scene played between one route and the next, never after the last,
  such as time passing between two storylines of a "which path to
  follow first" menu (docs/extracting.md, "Which path to follow
  first"). It is laid out once as a shared span of the pure choice
  (no `continuingRoute`) whose storylines are its routes, and every
  route of that decision names it in `then`. When such a route ends
  while another route of the decision is unplayed this pass, the span
  plays, as any span, and its end offers the choice again (Play all
  routes on: the countdown and the next route in its order; off: the
  reader picks); when it ends with every route of the decision played
  this pass, the span is skipped and the route's own end acts: the
  choice closes and the story goes on past the region, ending the story
  on that route's last item when the region runs to the last item. A
  route picked again from the re-offer counts once, so with N routes the
  span plays N - 1 times a pass whatever the order. Under Play all
  routes it is read at each entry, never skipped through as read
  already. It has no `then` of its own, and its `result` is moot: its
  end always offers the choice again when reading entered it (give it
  the default, `"ending"`, which a player older than 1.18.0 acts on in
  the same way); its last item is never an ending, so no end card shows
  there. Through the span the reader stays in the route that led in, as
  in any span. The wheel walks in story order as reading on would go:
  from a route's end into the span while a route of the decision is
  unplayed this pass, past it to the choice screen and on past the
  region once none is, so a walk back from past the region comes by the
  last route read, not the scene; and from the route the reader is
  inside the span from (a `u` landing or a jump into it), it walks into
  the span again, so a notch back out of the span and one forward return
  to it. That exception lasts only while the reader stays in the span or
  has stepped back out of it to that route's last item: reading on, a
  jump (a chapter, a bookmark, the map) or a wheel step anywhere else
  ends it, so once every route has played, the walk from any route's end
  goes past the scene as Space would, whichever route the reader jumped
  into. `u` and the end card treat its items as any
  span's: after a normal reading they are seen, and a reader who never
  read them (one who jumped into the last route before the scene ever
  played, say) finds them unseen, reachable by `u` with the route that
  led in open around them; at their end the choice closes as at any
  span's end once every route has played. A reload inside the span
  keeps the route that led in, and its end offers the choice again or
  closes it, by the routes played this pass, which the save keeps. The
  branch map, `kinetic routes`, `report` and `export` draw and list it
  as any shared span, except that its end is drawn going back to its
  choice, as a `"return"` route's is (outcome `returns`), never as an
  end mark, and is not counted among the endings; `routes`, `report`
  and `export` say "between routes" (in place of its moot `result`)
  and their JSON gives `between`; `kinetic report`'s shortest
  reading counts it once fewer than its decision has routes. A player
  older than 1.18.0 ignores the field and plays the span after the last
  route too (and, under Play all routes, skips through it as read
  already at every entry of a pass after the first).
- `returnTo` (optional, on a route, since 1.18.0): the id of a decision
  enclosing this route's decision, one whose route or shared span holds
  it at any depth, for a choice that lets the reader go back and choose
  again at an earlier menu, such as a door's "Choose again" at a
  confirmation inside the door's route. The route's `result` must be
  `"return"`, it is not its decision's continuing route, it has no
  `then`, and its decision keeps a route without `returnTo`. At the
  route's end the reader leaves its decision and every route and span
  holding it, up to the named decision (left, not completed: their
  return rows wait as before), and the named decision's choice screen is
  offered again as at the end of one of its own `"return"` routes, drawn
  over its `after` item as when the reader first came to it (since
  1.18.0, as this field), its return row by its own rule. With `Play all
  routes` off the choice waits for a pick, even at a pure choice with
  every route played this pass. With it on the countdown takes the next
  route of the named decision unplayed this pass; with none left the
  pass starts afresh there, as a walked-to choice screen does, so the
  countdown takes its shortest route again. The route counts as played
  once entered, as any route (its row's seen mark), and its last item is
  never an ending.

  A route going back is content unless it is marked `filler` (since
  1.19.0, below). Under `Play all routes` one with content is taken once
  a pass, before every other route of its decision (the shortest of them
  first). Going back from it leaves unplayed this pass the routes the
  reader came in by, from the named decision's route inwards (through a
  shared span, the route that led into it), so the countdown comes back
  through them to its decision, whose other routes then play: a
  confirmation's "Choose again" is read first, then the door again to
  "Go on". It stays played this pass while the named decision's pass
  lasts (entering again a route that holds its decision does not play it
  afresh), so it is not taken twice and the pass ends. With `Play all
  routes` off it counts as a filler one does for whether a decision has
  played every route (a reader's "Go on" closes the confirmation), and
  going back leaves the routes as they were. `u` and the end card count
  its items as unseen and the route as unplayed, as any route's. A
  folder written for 1.18.0 marks none, so every route going back in it
  counts as content until it is converted again.

  A filler route going back (`filler: true`) is never picked by Play all
  routes: a decision whose only unplayed routes are filler counts as
  every route played (a pure choice closes, a continuing route's end
  joins). `u` and the end card do not count its items as unseen or the
  route as unplayed. This is how 1.18.0 treats every route going back.
  The wheel walks from its end to the named decision's choice
  screen (drawn over that decision's `after` item, standing at the
  route's last item) and on along that decision's last pick, so one
  notch back and one forward come back to the same screen; walking back
  from the screen returns into the route. A reload or a reopen on the
  screen offered again shows it again (Play all routes on: counting down
  again). The branch map draws the route going back: its line runs into
  the named decision's join, as that decision's own `"return"` routes'
  do, never an end mark, and a filler one's tooltip adds "filler";
  `kinetic routes` says "goes back to the choice <id>" with "(filler)"
  after a filler one (JSON `returnTo` and `filler`, a dashed "back" edge
  in DOT, "back, filler" for a filler one), `export` the same, and
  `report` names it ("goes back to <id>", "(filler)" after a filler
  one; JSON `filler`) and counts its items for the route, while the
  shortest reading leaves them out, and Play all routes' total a filler
  one's. A filler one's items are not unreached content: the
  validator's never-shown warning skips them, and `check-game` visits
  every route going back its walk did not show, filler or not, picking
  it at its choice (since 1.19.0; CREATE.md, "Routes that go back"), so
  its items count as any; one with content Play all routes reads, so
  the validator counts its items too. A player older than 1.18.0 ignores the field and
  acts on the `"return"`: the route's own choice is offered again, so
  the reader picks the other way on there.
- `filler` (optional, on a route, since 1.19.0): `true` on a route with
  `returnTo` that holds only its choice's own text, which a converter
  writes when the choice's block shows nothing before it goes back (a
  confirmation's "Choose again"). It makes the route filler: Play all
  routes never takes it, and `u` and the end card leave it alone
  (`returnTo` above). It is allowed only on a route with `returnTo`
  (rule 37), and the validator warns when a filler route holds more than
  one item. A player older than 1.19.0 ignores it, as 1.18.0 treats
  every route going back as filler.

Player-side notes, the format's promises (machine rules in
docs/plan.md Phase 13):

- Showing a decision does not mark its routes' items seen: a route is
  ordinary items, seen when shown.
- The `seen` mark on a route ROW is narrower than that item set: it means
  the route was PLAYED — the reader was routed into it by `choose()` or
  a play-all auto-pick. Navigating or jumping through a route's items,
  or resuming inside one, shows those items and leaves the row unmarked;
  merely firing, viewing or dismissing a decision marks nothing
  (docs/plan.md Phase 16, Branches). The two differ where a jump (a
  bookmark, a restore) lands inside a route the reader never chose.
- Timeline (docs/plan.md Phase 27): the wheel walks the STORY ORDER,
  one screen per notch, back and forth - not a record of what was shown.
  The player remembers the LAST PICK at each decision (a reader's pick, a
  play-all auto-pick, a following decision's entry or a `u` landing;
  saved with the progress), and the walk follows the last-picked route
  through each decision; with no pick known it takes, at a following
  decision, the route matching the outcome at the decision it follows
  (resolved from the outside in, as above), else the longest route (most
  items) holding seen content. A following decision passed for an
  outcome no route takes, with no pick of its own, is a step from its
  `after` item straight to `continueAt` and back. A
  decision's choice screen is a step of its own that the wheel passes
  through like any screen, never halting there: it shows the current seen
  marks and return-row rule with the walk's route highlighted (the look
  of play-all's next pick) - going back, the route that had been taken
  from it; going forward, the route about to be taken. A returning
  route's end leads back to its choice screen, drawn over the decision's
  `after` item (`result`, above), and on along the continuing route; a
  continuing route's end, and a `"continue"`
  route's, joins at `continueAt` (story order, whatever `Play all
  routes` does there); an ending route's end stops the walk. Walking
  back from a `continueAt` follows the decision's last-picked route when
  that route joins there and holds anything read, to its last read item
  even when its end is not seen (docs/plan.md Phase 39); else, with no
  pick known there, the route the walk forward takes (the longest route
  holding seen content, or at a following decision the route matching
  the pick it follows) when its end was read (Phase 60 item 9r: before,
  the continuing route's); else the continuing route's end, else another
  joining route end that was read. Where several ends that each follow
  the last picks join there (one reading's way out of a route and a later
  reading's way through a span, say), the walk back comes by the end
  reading last stepped from in this load, and in story order after a
  reload; it never comes back through a between-only span reading now
  skips (`between`, above), nor by a route's own end where a nested route
  or span ending on that item steps elsewhere (since 1.18.0; before, it
  could take the earlier way, or walk back into a scene reading skipped).
  Into and out of a shared span the walk goes by the route that led into
  it (`shared`, above; since 1.16.0): back from the span's first item to
  that route's end, and back from the item after its end into the span
  only when that route is the last pick there. A `"return"` span's end
  leads back to its decision's choice screen as a returning route's
  does, drawn over the decision's `after` item (since 1.18.0).
  A pure choice (no continuing route)
  closes past its menu region once every route has played, so each of
  its routes, whatever its `result`, leads back to its choice screen and
  on past the region (that screen highlights nothing); a region running
  to the last item stops there. An item comes back inside its enclosing
  route spans, except a route or span the reader is inside without
  having entered it, by a far join (a `continueAt` landing on or inside
  a later route or span): there the walk opens the routes reading had
  and steps off that route's or span's end as reading does (since
  1.16.0). A choice screen reached by a nested join or close that passes
  the end of the route or span holding its decision stands over the item
  the step left, as reading's offer there does, and where such closes
  pass the ends of several routes at once (a pure choice nested at the
  end of a route of another pure choice, both closing) each closing
  choice's screen is a step of its own, the inner first, both ways
  (since 1.18.0; before, the walk forward stopped on the item before
  them); under Play all routes the end of a span led into from inside
  its decision's continuing route joins at `continueAt`, as reading does
  once every route has played. One notch back and one forward always come back to the same
  screen with the same routes open (since 1.16.0; play-all's offers
  again in reading order are not steps of the walk, which is in story
  order). The wheel shows only seen screens and answers, marks and
  plays nothing. Going back it passes over screens not seen, such as
  content added since or skipped by a jump, to the nearest seen one
  (docs/plan.md Phase 39), and with none behind it stays; forward it
  stops before the first unseen screen. Reading on (Space, auto, a
  pick) from where it stopped simply continues from there, and a pick
  from a walked choice screen is a real pick. Route
  flow rewinds with the walk (docs/plan.md Phase 22): a walked-to screen
  counts every decision at or after it, other than the ones enclosing
  it, as unplayed THIS PASS, so reading on from before a decision fires
  it again and plays its routes again as the first time did (under `Play
  all routes`: the countdown, shortest first, the continuing route
  last), while the rows' seen marks and the return row, which are
  cumulative, stay. Walking forward again or `e` puts the pass back as it
  was. Entering a route by a pick (the reader's, play-all's or a
  following decision's) counts every decision whose `after` item lies in
  the route's span, at any depth, as unplayed this pass in the same way
  (since 1.18.0; before, a route picked again passed the decisions in it
  that had played every route, unshown), so a second reading of the
  route plays them as the first did; a decision inside a shared span
  the route goes on into keeps its record, one decision whichever route
  led in, and is asked again all the same with `Play all routes` off
  (since 1.24.0). `e` goes to the furthest screen read in story order -
  the highest seen item, inside its enclosing route spans - and moves
  only when reading passes it; a no-op there. It does not look for
  unseen content. `u` does (docs/plan.md Phase 18, "Reach unseen content
  from anywhere"): it lands on the next unseen item in array order after
  the cursor, wrapping to earlier content, skipping the reader's own
  continuation (what Space shows next, including the routes of a
  decision none of whose routes has been played), items inside a route
  whose enclosing decision was never reached (reached: its `after` item
  seen, a route of it entered, or a decision nested in it reached, the
  branch map's rule, so after a chapter landing inside an unread
  decision's route `u` reaches that decision's other routes), and
  content past a decision flow has not passed yet (no route joining at its
  `continueAt` completed - its continuing route or a `"continue"`
  route - or a pure choice with a route unplayed; a following decision
  passed for a pick no route takes counts as passed once its
  `continueAt` is read). Landing inside routes opens
  their frames and marks them PLAYED, exactly as picking them would, so
  Space reads on inside the route. Like a bookmark jump it is appended
  to the record. The routes played this pass keep only the decisions
  before the landing, as at a chapter's (Chapters), so reading on plays
  the later decisions' routes afresh; the branch map's jump into a
  shared span and the URL start (`#start`) land the same way (since
  1.18.0; before, a later decision every route of which had played this
  pass stayed so after `u` or a span jump: a pure choice there closed
  unshown, and Play all routes passed it).
- End card: on an ending (the array end on the main line, the last item
  of a route or shared span whose `result` is `"ending"` but not under
  play-all while a route is left to play, or a route's last item where a
  pure choice's close ended the story, whatever its `result`), with no
  choice open. Where a route and the route holding its decision end on
  one item, the inner one decides: with `then`, `"return"` or `returnTo`
  the story goes on from there and no card shows, whatever the outer
  route's `result` (since 1.24.0; before, either one showed it, and so
  did the array's last item in a route going back). The branch map draws
  its end marks by the same rule. A choice that `Play all routes` passes
  with every route played shows the card on its `after` item where its
  close ends the story (since 1.24.0). A
  small card counts the
  unplayed routes that still hold unseen items, across every decision
  (reached or not: a route nested in one not entered counts too),
  mentions other unseen content (main line, an aftermath, the rest of
  an abandoned route), and offers `u`. With everything seen it reads
  "You have seen everything." in a manifest with branches; a linear one
  shows nothing. A resume with passed-over unseen content before the
  landing (not counting routes declined at an answered decision) shows
  a quiet notice pointing at `u` until the next key.
  A reload lands on the item that was showing, its choice screen open
  again when one was up, however it opened (by reading, at a route's
  end, or by the wheel walking onto it), as a live choice that play-all
  counts down. A choice offered again at a `"return"` route's or
  `"return"` shared span's end is saved at that route's or span's last
  item, where the wheel stands, and reopens drawn over its decision's
  `after` item, a save from before 1.18.0 included. Saves from before the timeline (with a reading
  history) load as they are: the last pick at each decision comes from
  that record and the open route frames, and the record is dropped.
- `Play all routes` (a persisted setting, default on since Phase 24:
  Kinetic is interaction-free; a saved Off is kept, and Reset progress
  restores On) is zero-interactivity, with or without auto-forward
  (manual reading still needs Space for each item, but no decision
  waits): every decision still shows its choice screen (first fire and
  each re-offer), with a status line and a draining bar
  counting down. The countdown is the reading time of every word the
  screen draws (prompt, status line with its "Back in time" lead, each
  route label with its `seen` marker, the return row when drawn; not the
  key hint or row numbers) plus comprehension time of 1.5 s and 1 s per
  row, all at the reader's speed (the Esc screen's "Auto-forward speed")
  and never under 2.5 s. The row it will
  pick is marked from the countdown's start; then it is highlighted as
  picked for about 0.7 s and the route starts. The highlight is the only
  change at the pick: the status line keeps its last "picks in 1 s" (the
  seconds never show 0) and the hint keeps "Space picks now". It picks the shortest route not yet played this
  pass (fewest items; see the timeline on rewinding), the
  continuing route last, never the return row (a route going back with
  content first, never a filler one, `returnTo`), repeats until every route
  has played once this pass, then continues via `continueAt` (a pure choice: past
  the region end, per the rule above). So a `"continue"` route's end
  re-offers the choice while a route is unplayed this pass, and joins at
  `continueAt` once none is. The end of an ending route, or of an
  ending shared span not led into from inside the continuing route, at
  a decision with a continuing route never joins: the wheel's walk
  stops there.
  Reached with every route played this pass (only by a digit or click
  picking a route played already, as play-all plays the continuing
  route last), the choice is offered again over that end and the pass
  starts afresh from the decision, as at a route going back with none
  left (`returnTo`), so the countdown takes its shortest route again
  (since 1.18.0; before, it joined at `continueAt`). A re-offer's status line leads
  with "Back in time: “<route>” is done.". Space takes the pick at once; a
  digit or click picks another route. Inside a skip-all burst there is
  no countdown, only the highlight, and the burst carries on. A choice
  screen the wheel walks onto waits for a pick, while a reload onto a
  live one counts down again. Turning the setting on over a live choice
  starts its countdown; turning it off cancels it. The journey is
  announced by the render layer: entering a route flashes a "Route:
  <label>" pill — manual pick or auto-pick alike — led by "Back to try
  another route" when a manual pick jumped back in time. Landing on a
  jump of `Play all routes` (below) flashes one pill for it instead,
  `jumpMessage` in `render/routes.ts`; a prompt that is the converter's
  own question, in any of its languages, is not quoted there.
- Whole routes (since 1.24.0): with `Play all routes` on, a decision
  some later one tests, by `follows` or by a path in `when`, is FOLLOWED
  to its last effect, so a reader keeps to one route of it to the end and
  then reads the next. A decision no later one tests plays as above, to
  the item, and so does a decision whose `follows` cannot be read. The
  words are those of `kinetic routes` (CREATE.md): a decision's REACH
  runs from its first route to the last item a test of it holds, and its
  PARTS are the spans that differ by the route picked there. The rules:
  - A followed choice shows its screen and counts down as any does. The
    route picked reads on through its join, whatever its `result` says
    of offering the choice again, and each later decision that tests it
    takes the route the pick gives, or passes, with no choice screen.
  - At the end of the reach, with a route unplayed this pass, the choice
    screen comes back as any re-offer does and counts down to the next.
    A route that ends the story or returns goes back from its own end.
  - Every route after the first is read by its parts: its own span, then
    a jump to one item before the next part, that part, and so on. The
    item before a part leads into it; there is none where it is on screen
    already. What lies between was read this pass and is passed. A scene
    two routes end in is read after the first of them only.
  - After the last part of the last route the story goes on past the
    reach, with that route's pick in force. The picks at other choices
    stay as they are.
  - Reaches may nest or overlap. Each choice goes back at its own end,
    and where several end together the one met last goes back first.
  - A part that needs a pick at two choices is read once with each
    pairing that has content of its own, not in every combination: with
    the route of whichever of the two goes back later. One that no
    route's reading comes to with the picks in force is read by a DETOUR:
    a jump to it with the picks it needs put in force, which go back to
    what they were at its end.
  - A route of a test that no route of the followed choice comes to is
    read by a detour too, straight after the route the test took first.
  - A choice met on the way that no later decision tests plays all its
    routes there, before the route round it goes on. One met again on
    the way back takes its last pick without asking.
  - A route going back (`returnTo`) to a followed choice offers that
    choice again when the reader picked it. Taken by the countdown, it
    offers the next route of its own decision instead, and the followed
    route goes on.
  - What a route led on to beyond its choice's reach, and no later route
    came to, is read at the end from there. Nothing any pick leads to is
    left out.
  - The reader's own pick of a route read already this pass reads all of
    it again, passing nothing. So does every route where the machine
    setting `skipReadGoingBack` is off: going back then reads on from the
    choice in full, to the end of its reach.
  - The wheel goes back and forward across the last 100 jumps the way the
    reading came. A jump of the reader's own (`e`, `u`, a bookmark, the
    branch map) starts from the routes open where it lands.
  - Nothing is lost by moving about. A place walked back to is read on
    from as it was then, with what was read past there unread again. After
    a click on the branch map each route left part way is offered again,
    and so is a choice with routes left that the landing is past; so is
    the choice under a bookmark taken on its screen. What the reader
    answers for themself stands: a `filler` route, or a continuing route
    of a choice no later one tests, picked with others unread.
  - A save holds what is being followed, by ids. One without it, from an
    earlier version, goes on by its last picks and follows whole routes
    from the next choice met. An older player ignores the field.
  - With `Play all routes` turned off the record is kept, saves included,
    for turning it on again: on the same screen it goes on as it was.
    Elsewhere the choices still in reach are followed on from there, each
    by the pick in force, and one whose reach was passed meanwhile is not
    gone back to.
- Decisions fire only on a forward settle of `after`: a wheel step or
  a bookmark jump onto `after` fires nothing. Walking back to `after`
  and pressing forward again re-opens the overlay.
- A pick from a walked choice screen is a real pick: it enters the
  route exactly like a route-end re-selection, and "return to main
  route" works there too where the return-row rule offers it.
- The wheel is never trapped by a choice overlay: a notch in either
  direction leaves any choice screen for the neighbouring screen in
  story order, answering nothing. Space and bookmark jumps do not act
  on a choice screen, and tab and `a` only switch skip or auto-forward
  for after the answer; only its own keys and rows answer it. Skip set
  on a choice starts on the first item the answer shows when it has
  seen content to run through, and is off otherwise.
- Author-written interludes between routes need no schema mechanism:
  put a `text`-only item or a title image at a route span's start or
  end.

## Chapters

`chapters` (optional) are the author's bookmarks: each names the item a
stretch of the story starts at, so a reader can find their way about a
long game (docs/plan.md Phase 61 item 3, Phase 63 item 1). A chapter
may start at any item: on the main line, inside a route or inside a
shared span. An episode that opens after a choice can have one chapter
per route, each at its own item, with the same label:

```jsonc
{
  "chapters": [
    { "id": "ch-1", "label": "Chapter 1: The pier", "start": "pier-001" },
    { "id": "ch-2", "label": "Chapter 2: The island", "start": "island-001" },
    { "id": "ch-3-boat", "label": "Chapter 3", "start": "boat-014" },
    { "id": "ch-3-swim", "label": "Chapter 3", "start": "swim-009" }
  ]
}
```

- `id`: unique among the chapters and distinct from every item id and
  decision id. A language file keys its translation of the label by it.
- `label`: the chapter's name as readers see it, plain text with a
  non-space character, shorter than 120 characters. It is shown as
  written: markup and text tags show literally. Name the chapter in it
  ("Chapter 2: The island"); the player adds no number or prefix.
  Labels may repeat.
- `start`: the id of the chapter's first item, any item, one chapter
  per item.
- The entries may come in any order. A chapter runs, in array (story)
  order, from its start to the next chapter's start, or to the story's
  end; items before the first chapter's start belong to none. Inside
  routes that order is the array's, so a chapter in one route runs on
  over the routes after it in the array until the next chapter starts.

The player:

- Branch map: draws a heading, a plate with the label in it, at each
  chapter's start on the line that item is on (the main line, a route's
  line, a shared span's), between the stretch before it and the one it
  opens. A label too long for the plate is cut with "…"; hovering or
  focusing the heading shows the whole label. A start no line holds (an
  item between a choice's routes that no route covers, which no reading
  shows) gets no heading.
- A chapter is reached when its start item has been seen, or when its
  start is what reading would show next after an item the reader has
  seen. The items reading shows a start after (its leads) are, by the
  story's structure:
  - the item before it, when the step between them is a plain one: that
    item is no decision's `after` item (Space opens the choice there)
    and no route's or shared span's last item, and the start is no
    route's or shared span's first item (a route is entered by a pick);
  - the last item of each route or shared span whose end goes on to the
    start: one with `then` to its span's first item; the continuing
    route, a `"continue"` route or a `"continue"` shared span to its
    decision's `continueAt`; for a pure choice, any route or shared span
    without `then` to the item after the choice's region (where the
    choice closes once every route has played). A place past the end of
    the route or span holding the decision is that route's or span's
    own end, followed the same way.

  A following decision's routes, entered with no choice by an earlier
  pick, do not count. So a chapter added after the old last item of a
  game the reader finished is reached: its start is what Space shows
  after that item.
- A click (or Enter on the focused heading) on a reached chapter lands
  on its start: the routes around it open as a `u` landing opens them
  (each marked played and made its decision's last pick), so Space reads
  on inside them; the seen set and routes played stay the reader's, and
  the routes played this pass keep only the decisions before the start,
  so reading on plays the later decisions' routes afresh. With Spoilers
  off a chapter not reached is faded, does nothing and reads "Chapter
  not reached". With Spoilers on every chapter shows its label and can
  be clicked, reached or not, landing the same way. On the branch map
  and for `u` a decision is reached once its `after` item is seen, a
  route of it entered, or a decision nested in it reached, so after such
  a landing every decision whose route opened shows reached (its choice
  screen and routes clickable) though its `after` item is unread, and
  `u` lands in its other routes.
- Esc screen: names the chapter the reader is in under the game's title
  and version: the last chapter whose start is at or before the item on
  screen in array order. Inside routes this can name a neighbouring
  route's chapter: a chapter in route 1 is still named in route 2 when
  route 2 comes after it in the array and has no chapter of its own
  before the item on screen. Before the first chapter, or in a game
  without chapters, nothing is shown.
- A label is translated by a language file's `chapters` table
  (Translations).

A player older than 1.16.0 ignores `chapters`. A 1.16.0 or 1.17.0
player shows only the chapters that start on the main line, in story
order, and skips the rest (one off the main line, one not after the
chapter before it), so a folder using chapters in routes still plays
there, with fewer headings; list the chapters in story order so such a
player keeps every main-line one. `kinetic report` gives each chapter's
reading time, `kinetic routes` shows the chapters on their lines in its
outline, DOT and JSON, and `kinetic export` writes a heading for each,
naming the route or shared span it lies in.

## Characters

`characters` (optional) is an object from speaker name to the colours
that speaker is drawn in:

```jsonc
{
  "characters": {
    "Mei": { "nameColor": "#e6b566", "textColor": "#f6dca8" },
    "Old Theo": { "nameColor": "#7FD6C2" }
  }
}
```

- A key is a speaker name exactly as items' `speaker` gives it, case and
  spaces included, and is not empty, as in `voices`.
- `nameColor` (optional): the colour of the speaker's name.
- `textColor` (optional): the colour of the speaker's lines, thoughts
  included; the thought style (Items, `thought`) still sets a thought
  apart from speech. The player draws a coloured thought in the
  speaker's colour in place of its own thought colour, still italic,
  and dimmer, so it reads apart in the scripts it draws upright too.
- Each colour is `#` and six hex digits, in either case: `#7fd6c2` and
  `#7FD6C2` are one colour. There is no alpha and no short `#rgb` form.
  An absent colour is the player's own: the gold name and the light
  ink of the text band. An entry has no other keys.
- A language file's `speakers` table changes only the name drawn
  (Translations), so a translated name keeps its colours.
- Lines with no speaker, narration, are never coloured.

An older player ignores `characters` and draws every speaker alike.

The validator warns, without failing, about a key no item's `speaker`
names, and about a colour whose contrast with the text band is below
4.5:1, the WCAG level for body text. The contrast is computed by WCAG
2's formula against `#292929`: the band's black at its densest, 84%
(`.overlay` in `player/index.html`), over a white picture, the lightest
the band gets behind its lines. It is a floor, not a promise: near the
top of the band, where its black fades out, a bright picture shows
through more, and the text's shadow helps there.

## Text tags

Item `text`, decision `prompt`s, route `label`s, and their translations
in language files may hold Ren'Py's text tags, as the lines of a
converted game already do: the converter keeps them as written. A tag
is `{name}`, `{name=value}`, or `{/name}` to close one. The player reads
them as it draws the text; an older player shows them as written.
Speaker names, `title` and `version` are drawn as written, with no tags
read.

| Written | What the player does |
| --- | --- |
| `{i}` ... `{/i}` | italic |
| `{b}` ... `{/b}` | bold |
| `{u}` ... `{/u}` | underlined |
| `{s}` ... `{/s}` | struck through |
| `{w}`, `{w=N}` | left out; reading on ends a part there (Parts), the rest shown by a key, or after N seconds |
| `{nw}` | left out; reading on moves the line on by itself (Parts) |
| `{fast}` | left out; the text before it shows at once, its pauses ending no part |
| `{cps=N}` ... `{/cps}` | left out, its text kept (Ren'Py's typing speed) |
| `{p}`, `{p=N}` | a line break; reading on ends a part before it, as `{w}` does |
| `{alt}` ... `{/alt}` | left out with its text, as in Ren'Py (screen readers) |
| `{done}` | left out with all the text after it, as in Ren'Py |
| `{#...}` | left out: a comment |
| Ren'Py's other tags | left out, their text kept |
| an unknown tag | left out, its text kept, and a validator warning |
| `{{` | one literal `{` |
| `}` or `}}` outside a tag | shown as written, as in Ren'Py |

- Ren'Py's other tags are `a`, `alpha`, `axis`, `clear`, `color`,
  `feature`, `font`, `image`, `instance`, `k`, `noalt`, `outlinecolor`,
  `plain`, `rb`, `rt`, `shader`, `size`, `space` and `vspace`, and the
  style tag `{=name}`. A self-closing one, such as `{image=...}` or
  `{space=10}`, leaves nothing, and ruby text (`{rt}`) shows inline
  after its base.
- A game's own custom tags are unknown tags here. The converter keeps
  them as written unless its statement hook's `TEXT_TAGS` maps each to
  one of the tags above or leaves it out (docs/extracting.md, "Custom
  text tags").
- Tags inside `{alt}` and after `{done}` are still read, so a closer
  after `{done}` still closes; their text is not shown, and an `{alt}`
  never closed hides the rest of the text.
- A tag runs from `{` to the next `}`; its name runs to the first `=`
  and is case-sensitive, so `{I}` is unknown. A `{` with no `}` after it
  starts no tag: it and the rest of the text show as written.
- Emphasis counts. Each `{i}` turns italic on and each `{/i}` turns one
  off, so `{i}` inside `{i}` needs two closers, and a crossed pair such
  as `{i}a{b}b{/i}c{/b}` draws `a` italic, `b` bold italic and `c` bold.
  A closer with nothing open is left out, and a tag still open at the
  end of the text styles the rest of it.
- Emphasis is drawn as elements built from the parsed tags, never as
  HTML, so a `<` in the text shows as `<`.
- Reading time counts what is shown (Timing): tags read, `{p}` counts
  one code point and `{{` one; a line in parts holds each part (Timing).
- A spoken line (Voices) says what is shown: tags read, so no tag is
  spoken, nor the text inside `{alt}` or after `{done}`, and a `{p}` is a
  newline, which the voice engine reads as a space; the pause there comes
  from the punctuation before it. Spoken lines are a voice reading the
  line, not a screen reader, so `{alt}` text is never what is said. A
  line whose tags leave nothing shown is not spoken.

The validator warns, and never fails, about an unknown tag, an `{i}`,
`{b}`, `{u}`, `{s}` or `{alt}` never closed, a closer with nothing
open, a closer that closes a tag while one opened after it is still
open, a `{` that starts no tag, and a `{w=N}` or `{p=N}` whose N is not
a number of seconds (digits with an optional fraction, such as `1`,
`0.5` or `.25`), which waits for a key as `{w}` does, and about a `{w}`,
`{w=N}`, `{p}`, `{p=N}` or `{nw}` in a decision prompt or a route label,
which shows whole (Parts), so the pause is lost there, and about a
speaker name holding a tag, which shows as written. A tag never makes a
text invalid.

### Parts

Since 1.21.0 the player shows a line in the parts Ren'Py pauses it in,
as Ren'Py's own `{w}`, `{p}` and `{nw}` do. No item is split: the
pauses are read from the line's text as drawn, so each language's text
has its own parts, and ids, saves and language files stay as they were.
A player older than 1.21.0 shows the whole line and waits.

- Each `{w}`, `{w=N}`, `{p}` or `{p=N}` in an item's `text` ends a part:
  the part shows the text up to the tag. After a `{w}` or `{p}` the
  rest waits for a key; after a `{w=N}` or `{p=N}` it shows by itself
  after N seconds, or at once on a key. After a `{p}` the rest starts on
  a new line in the same box.
- The last part waits for a key, as any line does. With a `{nw}` that
  has nothing shown after it, the line moves on by itself once its last
  part has had its text hold (Timing), or, when a `{w=N}` or `{p=N}`
  ends the text, after those N seconds.
- The text before the last `{fast}` shows at once: its pauses end no
  part and a `{nw}` before it moves nothing. Pauses after `{done}` end
  no part, as nothing after it shows.
- Pauses with nothing shown between them are one: a key's wait if any
  of them waits for a key, else their seconds added. A part always shows
  something new: a pause with only spaces or line breaks shown since the
  part before it, or since the text's start or its `{fast}`, ends no
  part, and nor does one with only those after it.
- A `{nw}` with text shown after it moves nothing. The converter joins
  an `extend` line to the line before it (one item, the text as written
  added), and Ren'Py shows such a continuation of a `{nw}` line at once.
- Only reading on shows a line in parts: the step Space or auto-forward
  makes onto it, and a route entered from its choice. Every other
  arrival shows it whole and, for a `{nw}` line, waits there as at any
  line: the wheel both ways, `e`, `u`, a bookmark and its restore, a
  branch-map jump, `#start=`, a resume, a reload, and skip, including the
  line Space stops a skip on. The wheel onto a line read in parts shows
  it whole, as Ren'Py's rollback treats a say statement as one place.
- The player lays the line out whole from its first part, the rest drawn
  hidden after the part shown, so the text shown never moves and the
  box keeps the line's size. Parts show at once; the player has no
  typing effect.
- Decision prompts, route labels and speaker names show whole: a pause
  tag in a prompt or a label is left out (a `{p}` a line break), with a
  validator warning, and a speaker name is drawn as written, its tags
  shown as text, with a validator warning too.

`converter/kinetic_extract/text_tags.py` is the Python reading of these
rules, which the validator and the converter use, and the player has
its own. Both pass the shared cases in `docs/text-tags.json`.

## Timing

The manifest describes content; pacing belongs to the player. Reading speed
("Auto-forward speed" on the Esc screen), skip dwell, and skip-all live in
the player's settings (IndexedDB), never in the manifest. The format defines how the player derives per-item timing from
content:

- Text hold time, in milliseconds, is `textHoldMs = max(minHoldMs,
  codepoints(text) * msPerChar / readingSpeed)`. `codepoints` counts
  the Unicode code points of the text as shown, after its text tags are
  read (Text tags), so a tag counts nothing, `{p}` one and `{{` one; it
  excludes the speaker; `readingSpeed` is the
  player setting (default 1.0); `minHoldMs` and `msPerChar` are
  millisecond-denominated player settings whose defaults are
  `minHoldMs = 1500` and `msPerChar = 60`. An item with no `text`
  holds for `minHoldMs`.
- The player scales `msPerChar` per language (Translations): `text` is
  the text as shown, and its `codepoints` are multiplied by a factor
  for the language that text is in, so the hold is `max(minHoldMs,
  codepoints(text) * msPerChar * factor / readingSpeed)`. Chinese,
  Japanese and Korean say as much in far fewer code points than
  English, so their factors come from the player's own table, measured
  from parallel translations (Simplified Chinese 2.85, Traditional
  Chinese 2.82, Japanese 2.17, Korean 1.96); every other language,
  English included, uses 1, as an alphabetic script's longer text
  already gets its longer hold. A line the chosen language file lacks
  shows the base text and keeps the base language's factor.
- `thought` changes no timing: a thought line holds exactly as the
  same `text` would as dialogue.
- A line shown in parts (Text tags, "Parts", since 1.21.0) holds part by
  part. A part ended by `{w=N}` or `{p=N}` shows for its N seconds, in
  manual reading and in auto-forward alike, with no minimum; Space ends
  it at once (in auto-forward also turning auto-forward off, as on a
  timed item). Every other part holds, in auto-forward, for the text
  hold of the code points it shows that no hold before it counted: its
  own, and those of the timed parts just before it. Only the last part
  holds for what the item's hold adds to the text hold (an animation's
  or a video's gate, a chain's `minPlaySeconds` floor, the voice line,
  which plays from the first part, less the time the parts before took).
  A `{nw}` line's last part holds that same way in manual reading and
  then steps on as Space would; Space on it in auto-forward turns
  auto-forward off and steps on. The Esc screen and the branch map pause
  a timed part's clock and a `{nw}` line's, as a timed item's. Space on a
  part waiting for a key in auto-forward turns auto-forward off and stays,
  as on any item. A line's reading time (`kinetic report`) is the sum of
  its parts' holds.
- An image auto-advances when its text hold time elapses. A `text`
  item holds for its text hold time and nothing else.
- An item's `voice` line (Item audio) holds auto-forward while the
  reader can hear it: sound on, the Voice volume above 0, and sound
  unlocked, which in a browser happens at the reader's first key or
  click other than Esc or a Cmd, Ctrl or Alt shortcut, and in the Mac
  and Windows apps at launch. Every hold above then lasts at least as
  long as the line, the track's `durationSeconds` less its
  `startSeconds`. Manual advance and skip never wait for a voice.
- An animation's loop time, in milliseconds, is one loop times
  `loopCount`, one loop being `sum(frameSeconds) * 1000` when
  `frameSeconds` is given, else `len(frames) * 1000 / fps`. Each frame
  shows for its `frameSeconds` entry, else `1000 / fps` ms. Auto-advance
  fires at the later of loop time and text hold time, so the loops
  complete before the item advances on its own. `holdLastFrame` changes
  no hold, an animation's or a video's, and nor do `frameDissolveSeconds`
  and `frameSounds`: a dissolve runs within its frame's time.
- A video's media gate is `holdSeconds` when present: the hold is
  time driven only, its pass ends are ignored, and the video plays as
  background. Otherwise auto-advance fires at the later of the end of
  the `loopCount`-th pass and the time bound from Video playback
  ranges, `firstPass + (loopCount - 1) * loopPass`, which without
  `loopStartSeconds` is `(endSeconds - startSeconds) * loopCount`, and
  without a range `durationSeconds * loopCount`. A pass ends at
  `endSeconds` or at the file's end, as Video playback ranges
  describes. The text hold always applies alongside the gate.
- After its last counted pass a video holds paused where that pass
  ended, at `endSeconds` or the file's end, until the item is left or a
  segment step plays it again. The Esc screen and the branch map pause
  a playing video, and closing them resumes it from where it stood; a
  held video stays held. If the browser refuses to play a counted
  video, the player reports every pass it still owes, so auto-forward
  does not wait for ends that cannot come; a play cut short by a menu
  opening is not a refusal.
- A media item followed by `text` items, and the `text` items after
  it, form a chain (not one with `carries: false`, whose following
  `text` items show another picture: it keeps its own loops and passes
  as a media item with no `text` after it); the `text` items that show
  its visual on the
  reader's path (Text items) are its lines, so a join's lines belong to
  the chain of the picture the reader's route left. The chain advances
  on text hold times alone. Loop
  completion and pass ends gate nothing while it lasts, and
  the chain's visual plays throughout it, looping in place.
- A video's `minPlaySeconds` is a floor on leaving its chain. When
  the current item is the last of that chain (the next item is not
  `text`) and auto-advance governs the step - normal auto mode, or a
  play-all-routes burst (the zero-interactivity experience is auto) -
  the hold is `max(holdMs, minPlaySeconds * 1000 - chainElapsedMs)`,
  where `chainElapsedMs` is the machine time since the chain's video
  item became current. The chain plays through its dialogue normally
  while the video runs; only leaving the chain waits. Manual advance
  and skip stay immediate - skip's dwell never waits on the floor;
  the floor exists so viewers see the video in auto, and the reader
  who presses tab chose speed. `holdSeconds` remains the whole-item
  display gate for standalone videos; with both on one item, chain
  exit honors both, the max of the requirements. Outside a chain the
  field has no effect beyond the media gate. The floor is per video
  item, not per file: items sharing one file may set different floors.
- A picture goes in once it has decoded (since 1.24.0; a layered one
  since 1.19.0), however the reader came to it: Space, auto-forward, the
  wheel, a jump. Until then the picture before it stays on screen with
  its own line, so nothing black shows between the two; then the next
  goes in with its line, its transition, motion, frames or video starting
  then. The next three media items are decoded ahead, so at an ordinary
  pace a picture goes in with the key press. The item's sounds, holds and
  `moveOn` clock start with the step, not with the picture, and a step
  made meanwhile goes on to the next item at once. The screen waits 1 s
  at most, steps made meanwhile included (2 s for a layered picture);
  then the picture goes in as it is. The first picture after the game
  opens has none before it and draws at once. While the screen waits, the
  picture on it is the item before's: the end of its video counts for no
  other item, and a bookmark made then has no thumbnail.
- An animation goes in once its first frame has decoded; so does an
  animated layer. A later frame not decoded when its time comes (since
  1.24.0) leaves the frame before on screen until it has. The clock and
  `frameSounds` do not wait: a late frame shows for what is left of its
  time, its dissolve as far on as that, and one whose time is over is
  passed. The last frame of the last loop shows whenever it comes.
- Skip mode paces by pictures: each media item shows for a fixed
  player dwell, and a `text` item takes zero time with its line
  hidden. Every line is still stepped onto and marked seen, so skip
  can stop on a line (a decision
  hanging off it, the last seen item) and that line then shows
  normally. An animation contributes `frames[0]` and a video its
  `poster`; both show that still and never play. A `text` item with
  `layers` of its own shows a new picture, so it takes the dwell too.
  Each picture goes in whole (since 1.24.0): every file of it decoded,
  the picture before it staying until then; no transition; a `motion`
  that ends at its end, one that repeats for ever at the first moment it
  is most in view (its layers' motions too); an animated layer at the
  frame it rests on; an animation whose first frame is black at its last.
  The dwell counts from when it is drawn, and the burst waits for a
  picture not painted yet, at most 1 s. An image, animation or video with
  no line of its own or under it, no `layers` and nothing but black in its
  still is passed in no time, not drawn (where the page may read a
  picture's pixels: not from a folder opened from disk in Chrome, nor in
  the Windows app). Where the burst stops the picture stays whole, and a
  motion that repeats goes on from there. A video holds for
  `min(skipDwell, gate)`, the media gate above standing in for the
  file's duration. With "skip plays videos" on, a video plays its
  whole gate instead and its chain's lines still take zero time.
- Timed items (`moveOn`, since 1.21.0) move on by themselves:
  - Reading on to one (an `advance` arrival) starts its clock. When its
    time is up (`moveOn` seconds; with `"media"` an animation's loop time
    or a video's media gate, as above, its pass ends counted whether or
    not a `text` item follows) the player steps forward exactly as Space
    or auto-forward does: an `advance`, so the next item's transition
    runs, and a decision, a route's end or a join settles there as on any
    forward step. The clock runs in manual reading and in auto-forward
    alike, and auto-forward adds nothing to it: no text hold, no
    minimum, no voice. A `"media"` picture plays its counted loops or
    passes even with `text` items after it; a timed picture with `text`
    items after it is their chain's head as any picture is, and in
    seconds its loops or passes gate nothing.
  - A decision's `after` item may be timed: kinetic-extract makes a
    picture with no line just before a menu or an `if` chain one with
    `moveOn` 0, or its transition's seconds (since 1.22.0;
    docs/extracting.md, "Colours and transitions"), as Ren'Py shows the
    menu, or says the arm's first line, over it with no wait. When its
    time is up the decision settles as on Space: a following decision
    with Play all routes off enters its route, or passes on to
    `continueAt`, with no key, and any other decision shows its choice
    screen at once. The choice screen drawn over it waits for a pick, as
    any does, and so do a re-offer over it, a choice the wheel walks to
    over it, a reload with that choice open and the branch map's choice;
    its route rows enter the route. A landing on the `after` item itself
    goes to the stop before (below). A player of 1.21.0 plays such a
    folder the same way.
  - Space on a timed item ends it at once and goes to the next item (in
    auto-forward the press also turns auto-forward off, as any Space
    there does), one made from a Ren'Py `hard` pause too. Skip shows the
    first of a run of them that is not black for a dwell and passes the
    rest, and any with `moveOn` 0, in no time, as a line, marking each
    seen (before 1.24.0 it showed none); a burst that ends on one hands it
    its clock. The Esc screen and the branch map pause the clock, and
    closing them runs the rest of it.
  - A timed item is never a place to stop. A landing goes to "the stop
    before": the nearest item before it on the reader's path back (the
    wheel's path, through the route last picked at each decision) that
    has no `moveOn`. With none before it short of a choice screen (a
    story or a route that opens on timed items), it goes to the first
    item after them that has none, marking the timed items between seen
    as a skip would. The landings are the wheel, back and forward, which
    passes over timed items as over unseen ones; `e`; `u`; a bookmark
    click and its restore; a branch-map jump to a chapter or a shared
    span; `#start=`; a resume and a reload. A bookmark taken, or a save
    written, while a timed item shows names that stop. A route picked on
    its choice screen, the map's route rows included, is reading on: its
    timed opening plays.
  - A timed item is marked seen when shown and counts in routes, the
    end card and `u` as any item. Its sound follows the rules of every
    item (Audio, "What plays at an item"): it plays when reading on shows
    the item; a skip and a landing play what they play anywhere, and
    Space ending it early leaves the item as any step leaves an item.
- Rewind and skip show `frames[0]` and the poster too (on the lines
  after an animation with `holdLastFrame`, its last frame, and after a
  video with it, its `lastFrame`: Text items),
  with the one exception stated next. A `nav` arrival below the seen edge - a wheel
  step, a bookmark jump, an `e` landing - shows a `text` item as the
  still of the visual it displays.
- Media plays again on a forward advance. The player records how the
  current item was reached: a forward step - a space press or the auto
  timer moving one item on, or onto the join, close or route entry that
  step reaches (a route's end at `continueAt`, a decision passing on, a
  route picked on the choice screen, Play all routes' pick, a following
  decision's route) - is an `advance`; every other arrival - the wheel,
  a bookmark jump or restore, an `e` landing, a branch-map jump, skip's
  dwell step, the load landing - is `nav`. An advance plays its media
  wherever the cursor sits, so content read once replays when the
  reader advances back over it, and the visual under a `text` item it
  lands on loops on, as the chain rule says. A `nav` arrival shows the
  stills above while the cursor is below the seen edge; at the edge it
  plays. Skip shows stills either way.
- Because a rewound still never plays, it reports no pass ends: with the
  cursor below the seen frontier on a `nav` arrival - a wheel step, a
  bookmark or `e` landing, a restore - the video gate is the time bound
  alone, the same pass-summed duration, and auto-advance fires when it
  elapses without replaying the clip, the shape an image's gate takes.
  A forward advance below that edge does replay its passes and does
  report them; the bound stays the whole gate there too, because it
  equals that replay, so auto pacing matches playback whether or not the
  element managed to play. At the seen frontier a freshly entered
  video - including one arrived at by navigation - does replay its range
  and counted passes from `startSeconds`, and the pass-end condition
  stays in force there (docs/plan.md Phase 16).

## Audio

Sound is optional. A manifest with no top-level `audio` and no item
`audio` plays silent and validates as before. Every audio field is
optional, and `schemaVersion` stays 1. Tracks are declared once at the
top level, and items name them by id:

```jsonc
{
  "audio": {
    "tracks": {
      "theme": { "file": "media/theme.m4a", "durationSeconds": 184.2,
                 "loopStartSeconds": 12.5 },
      "rain": { "file": "media/rain.webm", "durationSeconds": 30,
                "volume": 0.6 },
      "door": { "file": "media/door.mp3", "durationSeconds": 1.4 },
      "mei-01": { "file": "media/mei-01.mp3", "durationSeconds": 2.8 },
      "hum": { "file": "media/hum.m4a", "durationSeconds": 18.4 }
    }
  },
  "items": [
    {
      "id": "street-001", "type": "image", "file": "street-001.jpg",
      "audio": { "music": "theme", "ambience": ["rain"],
                 "sfx": [{ "track": "door", "delayMs": 400 }] }
    },
    {
      "id": "line-002", "type": "text", "speaker": "Mei",
      "text": "You're early today.", "audio": { "voice": "mei-01" }
    },
    {
      "id": "intro-003", "type": "video", "file": "intro-003.mp4",
      "poster": "intro-003.poster.jpg", "durationSeconds": 18.4,
      "audio": { "music": null, "fadeMs": 2000,
                 "videoSound": { "track": "hum", "duck": 0.3 } }
    }
  ]
}
```

### Tracks

`audio.tracks` is an object from track id to track. A track id has the
item id shape, `[A-Za-z0-9][A-Za-z0-9_-]{0,63}`. A track has:

- `file` (required): a media path (Naming conventions) ending in `.mp3`,
  `.m4a`, `.wav`, `.flac` or `.webm`. Ogg (`.ogg`, `.oga`, `.opus`) is
  accepted with a warning, below.
- `durationSeconds` (required, greater than 0): the track's length.
  It is authoritative: the player plays a track up to it, or to the end
  of its decoded samples if they stop sooner, and never reads a
  duration from the file, because WebKit misreports Ogg durations and
  some decoders add samples past the end (Loop-safe formats).
- `startSeconds` (at least 0, default 0): where a play starts, Ren'Py's
  `<from N>`. It is less than `durationSeconds`.
- `loopStartSeconds` (at least 0, default: the track's `startSeconds`):
  where a loop restarts, Ren'Py's `<loop N>`. Without it a loop restarts
  where the track started, as Ren'Py's `<from N>` without `<loop M>`
  does. It is less than `durationSeconds`.
- `loop` (boolean, default true): whether the track loops. It applies
  only when the track is music or ambience.
- `volume` (0 to 1, default 1): the author's level for the track.

Several ids may share one file, for example to start one file at two
points.

Ogg is accepted with a validator warning: Safari plays Ogg only from
Safari 18.4 on macOS 15.4, and the player decodes every track with
`decodeAudioData`, where Vorbis in Ogg loses its first 128 samples in
WebKit while Opus in Ogg starts on the right sample in both engines
(Loop-safe formats). kinetic-media copies Ogg Vorbis and Opus into WebM
without re-encoding, except a looping Opus source, which it re-encodes
to AAC in M4A (docs/extracting.md, "Audio policy"). The rule to copy
Ogg into WebM came first from audio elements, measured 2026-11-09 with
a 12.000 s Vorbis tone in headless Chrome 157 and the WebKit driver on
macOS 27.2: in WebKit the file reported 12.34 s and its clock ran 4-7%
slower than M4A, MP3 and WebM, and in Chrome it played 0.8 s past its
end, while the same stream copied into WebM played right in both.

### The script beside each audio file

Beside each track file `F` the folder holds `F.js`, a script that hands
the player the file's bytes: `rain.webm` has `rain.webm.js`, and
`media/ab/<h>.m4a` has `media/ab/<h>.m4a.js`. Under `file://`,
Chrome refuses `fetch`, and a media element routed into Web Audio gives
only zeros, so the player adds the script as a classic `<script>` and
decodes the bytes itself. Several tracks sharing one file share its
script.

The script is exactly one ASCII line:

```js
__kineticAudio("media/theme.m4a","AAAAHGZ0eXBNNEEgAAACAE00QSBp...");
```

- `__kineticAudio` is a global function the player defines before it
  adds the script.
- The first argument is the track's `file` exactly as the manifest
  names it, written as a JSON string. The player takes the bytes only
  from the script of the file it asked for, under that name.
- The second is the file's bytes in base64: RFC 4648's standard
  alphabet (`A-Z a-z 0-9 + /`) with `=` padding and no line breaks.
- One line feed ends the line. Nothing else is in the file: no
  comment, no BOM, no other whitespace.

The bytes depend only on the path and the file's bytes, so every writer
makes the same script: kinetic-media and kinetic-extract beside each
audio file they ship, `fixtures/build_audio_demo.py`, and
`tools/assemble_folder.py` for a hand-written folder's tracks. The
script is a third larger than its file.

The player reads only the script. A content folder keeps the audio file
beside it: kinetic-extract's and kinetic-media's output, which the build
ledger and `kinetic-media rebuild` describe, and the audio demo. The
folder `tools/assemble_folder.py` assembles for play ships the script
alone and leaves the audio file out, unless an item also shows that file
(docs/packaging.md). The validator accepts either.

### Loop-safe formats

The player loops a track's decoded samples: at `durationSeconds` it
goes back to `loopStartSeconds`. A decoder that shifts the start of the
samples therefore moves every wrap, and the loop may click. Measured
2026-11-11 with a 2.000 s noise probe against its lossless source,
through `decodeAudioData` in Chrome and WebKit (docs/plan.md Phase 47,
item 16):

| Format | Start | Loop-safe |
| --- | --- | --- |
| AAC in M4A | exact in both | yes |
| Vorbis in WebM | exact in both | yes |
| WAV, FLAC | exact in both | yes |
| Opus in Ogg | exact in both | yes, with the Ogg warning above |
| MP3 | 576 samples late in WebKit | no |
| Opus in WebM | first 24 samples lost in Chrome | no |
| Vorbis in Ogg | first 128 samples lost in WebKit | no |

Some formats add samples at the end (Vorbis in WebM 64, AAC in WebKit
up to one 1024-sample frame). When `durationSeconds` is the track's
true length, those lie past it and the loop never plays them.

A track loops when an item names it as `music` or in `ambience` and the
track does not set `loop: false`, and when it is a video's
`videoSound`. Such a track belongs in a loop-safe format; the validator
warns about one that is not. One-shots and voice lines may use any
accepted format. kinetic-media ships a looping track in a loop-safe
format when its request says it loops (docs/extracting.md, "Audio
policy").

### Item audio

Any item type may carry an `audio` object. Every field is optional:

- `music`: a track id, or `null` to stop the music. One music track
  plays at a time; a change crossfades.
- `ambience`: the whole set of ambience loops from this item on, an
  array of distinct track ids. `[]` stops them all. A loop in both the
  old set and the new one plays on unbroken.
- `ambienceAfter`: loops of this item's own `ambience` that wait for a
  channel's one-shots, an object from track id to channel name, such as
  `{"hum": "door"}`. Each key is in the item's `ambience`. Reached by
  reading on, a loop it names that joins the set here starts once no
  one-shot plays or is queued on that channel, at once if none does, and
  fades in with the item's `fadeMs` from then. While it waits, a later
  item whose set still has it leaves it waiting; one whose set lacks it
  drops it. It is this item's alone, as one-shots are: reached any other
  way (What plays at an item), the loop is simply in the set.
- `fadeMs` (at least 0, default 1000): the fade, in milliseconds, for
  this item's music and ambience changes.
- `sfx`: one-shots, an array of `{track, delayMs?, channel?, after?}`.
  `track` is a track id, and `delayMs` (at least 0, default 0) delays the
  start by that many milliseconds. A one-shot with a `channel` name stops
  the one-shot already playing on that channel and drops those queued
  there, as Ren'Py's `play sound` does. One-shots without a channel
  overlap.
- A queued one-shot names its channel in `after` instead of `channel`
  (not both), as Ren'Py's `queue sound` does: once its `delayMs` has
  passed it joins the channel's queue, and it starts when the one-shots
  playing and queued on the channel before it have ended, at once if
  none do. It then plays on that channel. Several queued one-shots play
  in turn, in the order they join, those of one item in array order.
  Reading on does not drop a queued one-shot, waiting for its delay or
  in its queue, as it drops a delayed one-shot without `after`; a later
  one-shot with that `channel` does, and so does whatever stops the
  one-shots playing (a wheel step or jump away, sound turned off).
  `after: "door"` after `{"track": "knock", "channel": "door"}` on the
  same item plays the knock, then itself; on a later item it waits for
  the knock if the knock still plays.
- `voice`: a track id, the item's voice line.
- `videoSound`: video items only, `{track, duck?}`. Videos play muted,
  so a video's own soundtrack is a separate track. The track's time is
  the video's media time, so it follows the item's range and loop
  restart point (Video playback ranges). The track lasts at least to
  the item's range end, `endSeconds` or else `durationSeconds`, within
  0.05 s. `duck` (0 to 1, default 1) scales music and ambience while it
  plays.

### What plays at an item

Music and ambience are resolved separately. At each item, a channel
plays the value set by the nearest item at or before it, following the
story back the way the reader came: through the route last picked at
each decision, the path the wheel walks back (Branches, the timeline
note). If nothing on the way back to item 0 sets a channel, that
channel is silent.

- A route's first item inherits from its decision's `after` item.
- A join, the decision's `continueAt` item, inherits from the route
  last picked there.
- An item that sets both `music` and `ambience` pins the state, whatever
  the path.
- One-shots and voice belong to their own item and never carry over.
- `ambienceAfter` changes when a loop starts, not which loops are in the
  set, and only on reading on to its item. Reached by the wheel, a jump
  (a bookmark, the branch map, `e`, `u`), a reload or a skip that stops
  there, no one-shot fires, so nothing plays on the channel and the loop
  starts at once.

So no item has to carry a full snapshot, and there is no per-route
table. An example: a decision after `ask` has route `a` (`a-1` to
`a-2`) and route `b` (`b-1`), and both join at `join`.

| Item | Sets | Music there | Ambience there |
| --- | --- | --- | --- |
| `intro` | `music: "theme"`, `ambience: ["rain"]` | theme | rain |
| `ask` | nothing | theme | rain |
| `a-1` | nothing | theme | rain |
| `a-2` | `music: "tense"` | tense | rain |
| `b-1` | `ambience: []` | theme | none |
| `join`, `a` picked last | nothing | tense | rain |
| `join`, `b` picked last | nothing | theme | none |
| `night` | `music: "night"`, `ambience: ["crickets"]` | night | crickets |

`b-1` comes after `a-2` in the item array, but it starts route `b`, so
it inherits from `ask` and `tense` never reaches it. At `join` each
channel walks back through the route last picked: after `a`, the music
is `a-2`'s and the ambience is still `intro`'s. `night` sets both
channels, so it sounds the same whichever route came before it.

How the player applies this, its fades and what it does on a wheel
step, a jump or a skip, is player behaviour (docs/plan.md Phase 47,
items 4 to 6, and Phase 61 item 4 for queued sounds).

A player older than 1.16.0 ignores `after` and `ambienceAfter`: a
queued one-shot plays at once beside the one before it, as a one-shot
without a channel does, and a loop that would wait starts with the
item.

## Voices

A game may give its characters voices: every line is then spoken in
its speaker's voice, generated on the reader's machine while they read
(docs/voice-reading.md; docs/plan.md Phase 52). Generating lines needs
an opt-in install outside the folder, which a Kinetic app offers; the
folder itself still plays without it, silently as before. Both fields
are optional, and `schemaVersion` stays 1:

```jsonc
{
  "voices": {
    "Mei": { "file": "voices/mei.flac",
             "text": "The tide is coming in early tonight, I can hear it.",
             "description": "A bright, quick young woman, warm and wry." },
    "Old Theo": { "file": "voices/theo.flac" }
  },
  "narrator": { "file": "voices/narrator.flac",
                "text": "Evening settled over the harbour." },
  "items": [
    { "id": "line-002", "type": "text", "speaker": "Mei",
      "text": "You're early today." },
    { "id": "line-003", "type": "text",
      "text": "The lamps along the quay came on one by one." }
  ]
}
```

- `voices`: an object from speaker name to voice. A key is a speaker
  name exactly as items' `speaker` gives it, case and spaces included,
  and is not empty. A speaker with no voice is fine: their lines stay
  silent.
- `narrator`: one voice, which speaks the lines that have text but no
  speaker (`speaker` absent or empty).

A voice has:

- `file` (required): the reference clip the voice is cloned from, an
  audio file under a track file's rules (Tracks): a media path (Naming
  conventions) ending in `.mp3`, `.m4a`, `.wav`, `.flac` or `.webm`, or
  Ogg's `.ogg`, `.oga` or `.opus`, with its script beside it (The script
  beside each audio file). An assembled folder ships the script alone,
  as it does a track's, and several voices, or a voice and a track, may
  share one file.
- `text` (optional): what the clip says, word for word. Some engines
  clone better given the transcript.
- `description` (optional): the description the voice was designed
  from, kept so the voice can be designed again.

`text` and `description`, when present, hold at least one non-space
character. A voice has no other keys.

A good reference clip is about 10 to 13 seconds of one person's clean
speech: no music, no effects, no other voice, little room echo. FLAC
or WAV keeps it lossless; the clip is not played to the reader, so its
size matters only once per game, not once per line. Ogg is accepted
without the track warning, because the player never plays the clip: it
hands the clip's bytes to the voice engine.

With the voice model installed and the Voice volume above 0, these lines
are spoken:

- an item with text whose `speaker` has a voice, in that voice;
- an item with text and no speaker, in the narrator's voice, when there
  is a `narrator`;
- a thought (`thought: true`) like any other line, in its speaker's
  voice.

An item with a recorded voice line (`audio.voice`, Item audio) always
plays the recording and is never generated. `tools/record_lines.py`
writes such recordings of every line that would be generated, so a game
whose lines are all recorded needs no voice engine; it names its tracks
`rec-` and 32 hex digits and keeps them in `lines/` (CREATE.md,
"Recording the lines"), spoken in the manifest's `language`. Speaker names are not spoken, only the text.
Lines are spoken as shown, their text tags read (Text tags), and a text
with no tag as written: the format has no direction markup. The words
spoken are what a generated line is cached by and a recorded one is made
from, so a line and its twin that differs only in its tags are one line.
A line is spoken in the engine's language for the manifest's `language`;
with a translation shown, the shown text in that language's
(Translations, "Spoken lines per language").

The validator warns, without failing, about a voice no item's `speaker`
names and about a `narrator` when no item has text without a speaker.

## Translations

A game can be read in more than one language from one folder
(docs/plan.md Phase 56). `manifest.json` stays in its base language,
named by its `language` field (default `"en"`), and each translation
is a language file beside it. The manifest's `languages` lists the
tags of the language files present:

```text
my-novel/
  manifest.json   # "language": "en", "languages": ["de", "ja"]
  lang/de.json    # the German language file
  lang/de.js      # generated: window.KINETIC_LANGUAGES["de"] = {...};
  lang/ja.json
  lang/ja.js
```

- A language file is `lang/<tag>.json`, the path relative to the
  manifest's directory, its name the tag exactly.
- Beside it goes its script, `lang/<tag>.js`, which contains exactly
  `window.KINETIC_LANGUAGES["<tag>"] = <the language file's JSON>;` and
  a newline. The player creates `window.KINETIC_LANGUAGES` and adds
  the chosen language's script as a classic script, so the folder works
  over `file://` as `manifest.js` does. Only the chosen language loads.
  Both files encode the same JSON; the validator checks this. Run
  inside the content folder, one command writes every script:

  ```sh
  for f in lang/*.json; do t=$(basename "$f" .json); printf 'window.KINETIC_LANGUAGES["%s"] = %s;\n' "$t" "$(cat "$f")" > "lang/$t.js"; done
  ```

- A tag is a BCP 47 language tag of the form
  `language[-Script][-REGION][-variant]`, written in canonical casing:
  the language in lowercase (two or three letters), the script in title
  case (four letters), the region in uppercase (two letters) or three
  digits, a variant in lowercase. `de`, `ja`, `zh-Hans`, `pt-BR` and
  `es-419` are tags; `DE`, `pt-br`, `zh_Hans` and `english` are not.

A language file:

```jsonc
{
  "language": "de",
  "name": "Deutsch",
  "title":   { "text": "Die Laterne bei Ebbe", "from": "1a2b3c4d" },
  "version": { "text": "Folge 3", "from": "5e6f7a8b" },
  "speakers": { "Mei": "Mei", "Old Theo": "Der alte Theo" },
  "items": {
    "title-001": { "text": "Du bist heute früh dran.", "from": "9c0d1e2f" }
  },
  "decisions": {
    "outer": {
      "prompt": { "text": "Wohin jetzt?", "from": "3a4b5c6d" },
      "routes": {
        "route1": { "text": "Zum Hafen", "from": "7e8f9a0b" }
      }
    }
  },
  "chapters": {
    "ch-1": { "text": "Kapitel 1: Der Kai", "from": "4c5d6e7f" }
  },
  "files": {
    "media/3f/3f9a.jxl": "lang/de/media/8c/8c21.jxl"
  },
  "voice": {
    "tracks": {
      "rec-01": { "file": "lang/de/lines/rec-01.webm", "durationSeconds": 2.1 }
    },
    "items": { "title-001": "rec-01" }
  },
  "keepOriginalVoice": false
}
```

- `language` (required): the file's tag, equal to its file name
  without `.json`, and one of the manifest's `languages`.
- `name` (optional): the language's name in itself, as the player's
  Language control lists it, at most 40 characters. Absent: the player
  names the language itself (`Intl.DisplayNames`).
- `title`, `version` (optional): the manifest's `title` and `version`
  translated, at most 200 and 40 characters as there.
- `items` (optional): an item id to the translation of that item's
  `text`. Only an item whose base `text` is not blank has an entry.
- `speakers` (optional): a speaker name exactly as the manifest's items
  give it, case and spaces included, to the name drawn in this
  language, which holds a non-space character. The manifest's `speaker`
  stays the speaker's identity, the key of `voices`, `characters` and
  this table; the table changes only what is drawn, so a translated name
  keeps its colours (Characters).
- `decisions` (optional): a decision id to an object with an optional
  `prompt`, the translation of the decision's `prompt`, and optional
  `routes`, a route id of that decision to the translation of its
  `label`. A route id is unique only within its decision, hence the
  nesting. The branch limits hold in every language: a prompt is
  shorter than 200 characters and a label shorter than 120.
- `chapters` (optional): a chapter id to the translation of its
  `label` (Chapters), shorter than 120 characters as there. The player
  shows a chapter label as written, so its text tags are not read.
- `files` (optional): a picture path the manifest uses to the picture
  drawn in its place in this language, a file under `lang/<tag>/`
  (Per-language pictures).
- `voice` (optional): this language's own recorded voice lines.
  `tracks` maps a track id to a track, exactly as the manifest's
  `audio.tracks` does (Tracks): a media path, its `durationSeconds` and
  the rest, with its script beside the file (The script beside each audio
  file). The ids are this file's own namespace: they may equal the
  manifest's or another language's without meeting them. `items` maps an
  item id to one of those track ids: the item's line in this language.
  By convention the files sit under `lang/<tag>/lines/`, where
  `tools/record_lines.py --lang` writes them (CREATE.md, "Recording the
  lines"). An `items` entry names an item with text and a track of this
  file; one for an item this file gives no text is a validator warning,
  since the line would never play.
- `keepOriginalVoice` (optional, default `false`): `true` plays the
  base recordings of voice lines (`audio.voice`, Item audio) under this
  language's text, like subtitles.
- `$schema` (optional): any string, for editors, as in the manifest.
  In a folder whose manifest names its schema copy, a language file
  opens with `"$schema": "../lang.schema.json"` (relative to the
  language file), and `lang.schema.json`, a byte copy of
  `docs/lang.schema.json`, sits beside the manifest:
  `tools/translations.py import` writes both, kinetic-extract's schema
  copy (`converter/kinetic_extract/schema_copy.py`) adds the copy to a
  folder with language files, `tools/upgrade_folder.py` refreshes it and
  `tools/assemble_folder.py` leaves it out, as for the manifest's.

A translation is an object with:

- `text` (required): the translated string, plain text with at least
  one non-space character. It is set as text, so HTML markup shows
  literally; in an item's text, a prompt or a label the player reads
  text tags as in the manifest (Text tags), so a translation keeps the
  base's emphasis by writing its own `{i}` and `{b}`, and an item's
  translated line shows in the parts its own `{w}`, `{p}` and `{nw}`
  make (Text tags, "Parts"), whatever the base's are.
- `from` (optional): the first 8 lowercase hex digits of the SHA-256
  of the base string's UTF-8 bytes, exactly as the manifest has it,
  with no normalisation. It records which base text the translation was
  made from, so the validator can tell a translation made before the
  base changed (stale). Without `from` that cannot be checked.

Rules of meaning:

- What is translatable: item `text`, speaker names, decision prompts,
  route labels, chapter labels, and the manifest's `title` and
  `version`. Nothing else
  is: `thought`, media, timing, audio, branches and every id stay the
  manifest's, the same in every language, apart from voice lines, which
  a language may record for itself (`voice`; Spoken lines per language),
  and pictures, which it may replace (`files`; Per-language pictures).
- One item, one text. A translation never splits an item over several
  screens or merges items, so saves, bookmarks, the seen set and
  progress, all kept by id, hold in every language.
- At play time each string falls back to the base on its own: an item,
  speaker, prompt, label, chapter, title or version the chosen language
  file lacks shows the manifest's text. A stale translation still shows.
- Videos and sounds are the same in every language, a picture is the
  manifest's unless the language replaces it, and a language file can
  neither name nor ship a font.
- The player opens a game in the reader's own pick, saved with their
  settings for that `storyId`, while the game still offers it; else in
  the browser's language when the game has it (a loose match: `de-AT`
  takes `de`, `zh-TW` takes `zh-Hant`, `es-MX` takes `es-419` before
  `es`); else in the base. With `languages` listed, the Esc screen's
  title bar has a Language control to switch, which keeps the place,
  picks, seen set and bookmarks. Each string drawn is marked with the
  language it is in, so a fallback line carries the base's tag.

### Per-language pictures

A language may draw its own picture in place of one the manifest uses
(docs/plan.md Phase 61 item 6): a sign with its words, a letter, a
title card. Its language file's `files` maps the manifest's picture
path to the replacement:

```jsonc
"files": {
  "media/3f/3f9a.jxl": "lang/de/media/8c/8c21.jxl"
}
```

- A key is a picture path the manifest uses: an image item's `file`, a
  layer's `file` on any item (Layered pictures), any frame of an
  animation's `frames`, a video's `poster` or `lastFrame`, a route's
  `picture`
  (Branches), or a text box's bubble `file` (Text boxes). A video's or audio file's path is never a key: a
  language replaces pictures only. Every item that uses the path shows
  the replacement, so one entry replaces a picture wherever it appears.
- A value is a picture file of the folder under `lang/<tag>/`, the
  file's own language: a media path (Naming conventions) with a picture
  extension (`.png`, `.jpg`, `.jpeg`, `.webp`, `.gif` or `.jxl`). The
  tools write content-addressed paths under `lang/<tag>/media/`, as
  `media/` is laid out, and `kinetic media ship` and `rebuild` treat that
  folder as they treat `media/`.
- No pixel-size rule: the player draws a replacement where the base
  picture would be drawn, fitted to the stage as any picture is, so a
  replacement of another size or aspect is letterboxed as such a picture
  would be. Make it the base picture's size to keep the frame the same.
  A layer's replacement fills the layer's box, as the layer's own
  picture does, so it must cover the same area of the sprite: the tools
  cut a sprite's picture and its replacements to one box
  (docs/extracting.md, "Sprites and layered images").
- In the player every place that draws one of the manifest's pictures
  draws the chosen language's: the stage (an image, an animation's
  frames, a video's poster and held `lastFrame`, their layers, and the
  sprites of a `text` item's `layers`), the
  choice screen's
  row pictures, the preloading ahead, and the stills of the branch map's
  cards and bookmark rows. Switching
  language on the Esc screen redraws the picture on screen, a running
  animation from the frame it is on. A bookmark's captured thumbnail is
  a picture of the screen as it was when the bookmark was made, and
  keeps what it captured.
- A player older than 1.16.0 ignores `files` and draws the manifest's
  pictures.
- The validator checks that each key is a picture path the manifest
  uses and each value a picture under `lang/<tag>/` that exists, and
  `kinetic report` counts each language's replaced pictures.

### Spoken lines per language

What voice an item has depends on the language its text is shown in
(docs/plan.md Phase 56 item 6; player/src/render/linevoice.ts). When the
text shown comes from the language file:

1. the file's own recording for the item (`voice.items`), if any;
2. else, with `keepOriginalVoice`, the item's base recording
   (`audio.voice`), if it has one;
3. else a line generated live (Voices) from the translated text as
   shown, its tags read, in the speaker's voice (or the narrator's), in
   the voice engine's language for the file's tag, when the engine
   speaks it and the text shows something;
4. else silence. A base recording never plays under a translation
   without `keepOriginalVoice`.

When the text shown is the base's (no language chosen, the base chosen,
or this item's text missing from the file), the manifest's own rule
holds: its `audio.voice`, else a live line of the base text in the
engine's language for the manifest's `language`.

The engine (Chatterbox multilingual) speaks Arabic, Chinese, Danish,
Dutch, English, Finnish, French, German, Greek, Hebrew, Hindi, Italian,
Japanese, Korean, Malay, Norwegian, Polish, Portuguese, Russian,
Spanish, Swahili, Swedish and Turkish. A tag counts by its primary
language: `pt-BR` and `pt-PT` are Portuguese, `zh-Hans` and `zh-Hant`
Chinese, `nb` and `nn` Norwegian. A line in another language is not
generated: it stays silent, unless the file records it. Recorded lines
play in a browser too; generated ones need a Kinetic app with the voice
model, as in the base. The sound controls follow the language shown,
changing on a switch without a reload: the Esc screen's Sound row, its
Volumes... button, the `v` key and its row in the keys show while that
language has a sound the reader can turn (music, ambience, effects or a
video's sound, the same in every language, or that language's voice,
recorded or generated), and the Volumes sheet shows a row for each kind
it has. So a language with recorded lines in a game with no other sound
brings them, and a language with no sound at all takes them away. The
model's download is offered only while the language shown has a line to
generate: a language whose every line is recorded offers none, and a
game whose every line in every language is recorded (or silent) never
talks to the voice engine at all.

The converter's Python helper for these files is
`converter/kinetic_extract/language_file.py`: the hash
(`base_hash`), tag casing (`canonical_tag`), a writer of a language
file and its script together (`write_language_file`), and the
recorded lines' folder (`voice_lines_dir`).

`tools/translations.py` exports a language to a PO file for
translators (`export`), writes the language file from a translated one
(`import`), and prints each language's coverage (`status`); a
translation marked fuzzy in the PO file imports as stale. Its reference
is docs/translating.md.

## Naming conventions

The converter names every file it ships, posters included, by the
sha256 of the bytes it ships: `media/<h[:2]>/<h>.<ext>`, with `<h>` the
64 lowercase hex digits and `<ext>` the true shipped format (docs/plan.md
Phase 25). `media/` is its one fixed folder, and the two-hex-digit bucket
keeps any one directory small. The same bytes get the same path on every
run, so identical outputs are one file whichever items use them. The
name carries no item id: the manifest says which item uses which file,
and the converter's build ledger records where each file came from.

A manifest media path is therefore a path under the content folder root,
not only a name. Its last segment is an id-shaped stem (a 64-hex digest
qualifies), at most one derivative suffix, then the extension. These
default names suit a hand-authored folder, whose files the converter
did not name; since ids contain no dots, their suffixes parse
unambiguously:

- `<id>.<ext>`: the item's own media file, referenced by `file`: the
  display-resolution image of an image item, or the video of a video
  item. `ext` is the true shipped format, `jpg`, `png`, `webp`,
  `jxl`, or `gif` for images and, for video, the true container's
  usual extension (the converter writes `mp4`, `mov`, `m4v`, `3gp`,
  `webm` or `mkv`; any extension validates). Browser-compatible originals are preserved
  byte-identical, with no forced re-encode.
- `<id>.fNNN.jpg`: animation frame N, zero-based and zero-padded to three
  digits, referenced in `frames`.
- `<id>.poster.jpg`: the video's start frame, the frame at
  `startSeconds`, extracted at conversion with `ffmpeg -ss` and
  referenced by `poster`; without a range this is the file's first
  frame. The poster doubles as the first frame shown in skip mode and
  rewind. (The converter ships the same frame, named by its hash.)
- `<id>.last.jpg`: a video's last frame, the frame before `endSeconds`
  or the file's last frame, referenced by `lastFrame` on a video that
  holds it (`holdLastFrame`, Text items). (The converter ships the same
  frame, named by its hash.)
- `<id>.thumb.jpg`: a preview no wider than 320 pixels, derived from the
  item's first visual (image, frame 0, or poster, with the item's layers
  drawn over it, and a picture or layer with `motion` at its
  reduced-motion pose, Motion). Bookmarks capture the
  visible surface at run time; the thumbnail is the fallback when no surface
  can be captured, such as a video with no decoded frame.

These names are defaults, not a one-file-per-item rule. Multiple items
may reference the same file, and a hand-authored folder may name its
files differently.

The directories in front of that name carry no meaning the manifest does not
state. A path is POSIX-relative to the folder root, its segments separated by
`/` and each made of `[A-Za-z0-9._-]` starting with a letter or digit, so it
can be neither absolute (`/x.jpg`), nor escaping (`media/../x.jpg`,
`../x.jpg`), nor a drive letter or URL scheme, nor contain a backslash, an
empty segment, or whitespace. `media/ab/window-004.jpg` and
`window-004.jpg` are equally valid, and both name a file the player resolves
from the folder root and never parses. Subpaths are an option for a
hand-authoring author, never a requirement: a small folder stays flat.

The manifest stays authoritative: the player reads exactly the files
the manifest references, never a directory scan. A folder may carry
extra unreferenced files, such as the converter's build ledger and its
schema copy (`manifest.schema.json`); the player and the validator ignore
them.

## Rules and validator invariants

Format rules:

- Paths are relative to the content folder, and may name a subfolder of it
  (`media/ab/window-004.jpg`). The schema pattern enforces the character
  set: every segment is `[A-Za-z0-9._-]` starting with a letter or digit, so
  no leading `/`, no drive letters or scheme, no `..`, no empty segment, no
  backslash, no spaces. The last segment stays a flat file name — an
  id-shaped stem (a converter sha256 stem fits), at most one derivative suffix (`.fNNN`, `.poster`,
  `.last`, `.thumb`), then the extension.
- Images carry the extension `.png`, `.jpg`, `.jpeg`, `.webp`, `.gif`,
  or `.jxl` (the schema pins these on image fields); a video file may
  carry any extension.
- Audio track files carry `.mp3`, `.m4a`, `.wav`, `.flac` or `.webm`,
  or Ogg's `.ogg`, `.oga` or `.opus`, which pass the schema with a
  validator warning (Audio). A voice's `file` carries the same
  extensions, Ogg without the warning (Voices).
- Every media value matches the path pattern.

The validator checks the schema plus these invariants:

1. `manifest.json` validates against `docs/content-schema.json`.
2. Every path in the manifest resolves to an existing file in the
   folder, except an audio track file or a voice's `file` whose script
   is there instead (17, 18).
3. Item ids are unique.
4. `schemaVersion` is 1; `storyId`, when present, is a slug as above;
   `title`, when present, is non-blank text of at most 200 characters;
   `version`, when present, is non-blank text of at most 40 characters;
   `items` is an array (an empty one is valid — an
   honestly-empty folder, see Manifest); `frames` has at least two
   entries; `loopCount` is at least 1; `fps` and `durationSeconds` are
   greater than 0; each `frameSeconds` entry is greater than 0, and
   `holdLastFrame` is a boolean; `minPlaySeconds`, when present, is greater than 0;
   `width` and `height` are at least 1; a track's `startSeconds` and
   `loopStartSeconds` are at least 0; `volume` and `duck` are in
   [0, 1]; `fadeMs` and `delayMs` are at least 0. The schema enforces
   all of these.
5. When `manifest.js` is present, the embedded JSON parses equal to
   `manifest.json`.
6. An item sets `thought` true only when its `text` is non-empty, and
   an item with `moveOn` has no non-empty `text` (Timing, "Timed
   items"). The schema cannot express these cross-field rules, so the
   validator reports them. The schema keeps `moveOn` to a number at
   least 0, or `"media"` on an animation or a video.
7. A video's playback range is sound: `startSeconds` is not negative,
   `endSeconds` is greater than `startSeconds`, `endSeconds` does
   not exceed `durationSeconds`, and `loopStartSeconds` is less than
   the effective end `endSeconds ?? durationSeconds`. The schema
   pins `startSeconds` and `loopStartSeconds` to at least 0; the
   validator reports the negative value and the cross-field rules.
   The validator trusts `durationSeconds`; the file's real duration
   is checked by the converter (ffprobe).
8. A video's `segments` are sound (Video segments): each
   `startSeconds` and `loopStartSeconds` is not negative, each
   `endSeconds` is greater than its `startSeconds` and does not exceed
   `durationSeconds`, each `loopStartSeconds` is less than its
   `endSeconds`, and each segment starts at or after the end of the one
   before. Values are compared exactly, so touching segments pass. The
   schema keeps `segments` to video items, non-empty, with no other
   keys; the validator reports the negative values and the cross-field
   rules.
9. Branch ids are unique: a decision `id` appears once in `branches`
   and is distinct from every item id; a route `id` is unique within
   its decision.
10. Branch references resolve: `after`, every route `start`/`end`, and
    `continueAt` name existing item ids, and `continuingRoute` names a
    route of its own decision.
11. Route spans are sound (Branches): `start` is not after `end`;
    one decision's spans are pairwise disjoint and none contains its
    own `after` item; `after` precedes every route `start`; and
    `continueAt` resolves to an item after every route `end`.
12. `continuingRoute` and `continueAt` require each other: the schema
    cannot express this pairing, so a `continuingRoute` without
    `continueAt`, or a `continueAt` without `continuingRoute`, is a
    problem. A route whose `result` is `"continue"` on a decision
    without both is a problem too: there is no join to continue to.
13. A decision `prompt` is shorter than 200 characters and every
    route `label` shorter than 120.
14. A track's `startSeconds` and `loopStartSeconds` are less than its
    `durationSeconds`.
15. Audio references resolve: every track id an item's `audio` names
    (`music`, each `ambience` entry, each `sfx` `track`, `voice`, the
    `videoSound` `track`, each track of an animation's or an animated
    layer's `frameSounds`) is
    a key of `audio.tracks`, and one item's
    `ambience` ids are distinct. An item `audio` with no top-level
    tracks is one problem for that item. A one-shot gives `channel` or
    `after`, not both, and each `ambienceAfter` key is in the same
    item's `ambience`.
16. `videoSound` is only on video items (the schema allows it nowhere
    else), and its track's `durationSeconds` is at least the item's
    range end, `endSeconds ?? durationSeconds`, less 0.05 s.
17. Each audio track file has its script beside it, `<file>.js`, and the
    script is the one line Audio describes for that file: it names the
    file and holds its bytes. A track may ship its script alone, as an
    assembled folder does: the script is then the one line naming the
    file, inside the folder, and the file's format is read from the
    bytes it holds. A track with neither its file nor its script is a
    problem.
18. `voices` and `narrator` (Voices): each `voices` key is a non-empty
    string; each voice is an object with a `file`, optional `text` and
    `description` that hold a non-space character, and no other keys
    (the schema enforces these). Each voice's `file` has its script as
    a track file does (17), checked once per file however many tracks
    and voices name it.
19. `language` and each `languages` entry are language tags in
    canonical casing (Translations; the schema's pattern, which the
    validator reports as a malformed tag or with its canonical
    spelling); `languages` repeats no tag and does not hold the base
    `language` (`"en"` when absent).
20. For each tag in `languages`, `lang/<tag>.json` and `lang/<tag>.js`
    exist with exactly those names, the script is the one line
    Translations describes, and its JSON parses equal to the language
    file's, compared as manifest.js is (5).
21. Each language file validates against `docs/lang.schema.json`: a
    `language` tag, translations with a non-blank `text` and an
    optional 8-hex-digit `from`, non-blank speaker names, a `title` of
    at most 200 characters and a `version` of at most 40, a `chapters`
    table of translations, a `files` table of paths to picture paths,
    and no other keys. Its `language` equals its file name.
22. A language file names only what the manifest has: each `items` key
    is the id of an item whose base `text` is not blank; each
    `speakers` key is the `speaker` of an item with text; each
    `decisions` key is a decision id, and each of its `routes` keys a
    route of that decision; each `chapters` key is the id of a chapter
    in `chapters`. A translated prompt is shorter than 200 characters, a
    translated route label shorter than 120, as in 13, and a translated
    chapter label shorter than 120, as in 32. Each `files` key is a
    picture path the manifest uses (an image's `file` or a layer's, an
    animation frame, a video's `poster` or `lastFrame`, a route's
    `picture`, a text box's bubble `file`),
    never a video's or audio file's path, and each value an existing file under `lang/<tag>/`,
    inside the folder (Per-language pictures).
23. `characters` (Characters): each key is a non-empty string; each
    entry is an object with an optional `nameColor` and `textColor`,
    each `#` and six hex digits in either case, and no other keys. The
    schema enforces all of these.
24. `transition` (Transitions) is only on image, animation and video
    items, and on a text item with `layers` (41). It is one transition
    or an array of 1 to 16. Each has a `kind`: `"dissolve"`, `"fade"`,
    `"wipe"`, `"slide"`, `"slideaway"`, `"push"`, `"iris"`, `"zoom"`,
    `"imageDissolve"`, `"squares"`, `"blinds"` or `"pixellate"`;
    a dissolve has `seconds` above 0 and at most 5 and no other keys; a
    fade has `out`, `hold` and `in`, each from 0 to 5, an optional
    `color` (`#rrggbb`) and no other keys; a wipe, slide, slideaway or
    push has `direction` `left`, `right`, `up` or `down` and `seconds`,
    an iris `direction` `in` or `out` and `seconds`, and a zoom
    `direction` `in`, `out` or `inout`, `seconds` and an optional
    `origin` of two numbers from 0 to 1; an imageDissolve has a `mask`
    (a picture path, which invariant 2 checks is a file in the folder),
    `seconds`, an optional `ramp` (an integer from 1 to 256) and an
    optional `reverse` (a boolean); squares and blinds have `seconds`
    and an optional `tile` (2 to 4096); a pixellate has `seconds` and
    `steps` (an integer from 1 to 16); none has other keys. The
    schema enforces these. A fade's `out` or `in` is above 0, which the
    validator reports.
25. An animation's `frameSeconds`, `frameDissolveSeconds` and
    `frameSounds` each have exactly one entry per entry of `frames`. The
    schema keeps them to animation items, and `holdLastFrame` to
    animation and video items (31), each `frameSeconds` entry above 0,
    each `frameDissolveSeconds` entry at least 0 and each `frameSounds`
    entry `null` or a non-empty array of track ids; the validator
    reports a length that differs (`must have one entry per frame, N
    (found M)`) and a dissolve longer than its frame's time (`must be at
    most the frame's time T s (found D)`).
26. A decision's `follows` (Branches) names a decision of `branches`
    other than itself, whose `after` item comes before this decision's
    `after` item in array order and in none of whose route spans this
    decision's `after` item lies (one enclosing it). The schema keeps
    `follows` to an id.
27. A route's `when` (Branches) is only on a decision with `follows`;
    each entry names a route of the followed decision, or is a path
    (since 1.16.0) of an odd number of ids: a route of the followed
    decision, then a decision of `branches` whose `after` item lies in
    that route's span (`decision 'D' is not nested in route 'R' of
    decision 'F' ...`) and one of its routes, and so on, ending on a
    route id (`a path must end on a route id ...`). No outcome is named
    twice: the same route or path in two places (`... is already taken
    by ...`), a route id and a path below it (`... overlaps ... (a route
    id covers every outcome under it) ...`), or paths through one route
    naming different decisions next (`... (one nested decision per
    route) ...`); at most one route of a following decision has no
    `when`. When an outcome (a route of the followed decision, or of a
    nested decision a path refines into) is named by no `when` and every
    route has one, the decision passes for that pick, so it needs
    `continuingRoute` and `continueAt` (`no route takes outcome
    ['R', 'D', 'r'] of decision 'F' ...`). The schema keeps `when` a
    non-empty array of distinct ids and paths of three ids or more; a
    `follows` that breaks 26 is reported alone, its `when` entries not
    compared.
28. A decision's `shared` and `sharedHolding` spans (Branches) are
    sound: each span `id` is unique among the decision's route ids and
    the span ids of both lists; `start` and `end` name existing item
    ids, `start` not after `end`; each span starts after the decision's
    `after` item, overlaps none of the decision's route spans and none
    of its other spans in either list, and ends before its
    `continueAt` when it has one; and a span whose `result` is
    `"continue"` needs the decision's `continuingRoute` and
    `continueAt`, as a route's does (12). The schema keeps `shared` and
    `sharedHolding` non-empty arrays of objects with `id`, `start`,
    `end`, an optional `result`, one of a route's, an optional `then`,
    an id, and no other keys.
29. A decision a shared span holds (its `after` item inside the span,
    the span the narrowest route span or shared span holding it) lies
    inside that span: each of its route spans and shared spans, which
    reads `route span items[a]..items[b] leaves shared span 'S' of
    decision 'D' (items[s]..items[e]), which holds this decision: a
    decision inside a shared span lies inside it`. The span is a
    `sharedHolding` one: on a `shared` span it reads `shared span 'S'
    holds decision 'H' (after items[a]): a span holding a decision goes
    in sharedHolding, which a player older than 1.16.0 never enters`.
30. A route's or a span's `then` names a span of its own decision or of
    a decision enclosing it: the decision whose narrowest route span or
    shared span holds this decision's `after` item, then the one
    enclosing that, and so on, the nearest with a span of that id
    taken (`names no shared span of this decision or of one enclosing
    it ('X')`); a span's names another span (`names its own span ('X');
    it must name another`). The continuing route's `then` names a span
    of its own decision whose `result` is `"continue"`, or whose span
    `then`s, each naming a span of that decision, lead to one (`the
    continuing route's then must name a shared span of its own decision
    whose result is "continue" (found 'S', which goes on to 'T', whose
    result is "ending")`). The schema keeps `then` an id.
31. A video's `holdLastFrame` (Text items), a boolean the schema keeps to
    video and animation items, comes with the video's `lastFrame` and
    without `segments`, and `lastFrame`, an image path the schema keeps
    to video items, comes only with `holdLastFrame` true. The validator
    reports `holdLastFrame: not allowed with segments`, `lastFrame:
    required when holdLastFrame is true` and `lastFrame: only with
    holdLastFrame true`.
32. `chapters` (Chapters) are sound: each `id` appears once among the
    chapters and is no item's or decision's id; each `label` is shorter
    than 120 characters (labels may repeat); each `start` names an
    existing item, anywhere, and no two chapters start at one item. The
    schema keeps `chapters` an array of objects with an id `id`, a
    `label` holding a non-space character, an id `start` and no other
    keys. A second chapter at an item reads `items[<n>] '<id>' already
    starts chapters[<k>]: one chapter per item`.
33. A route's `picture` (Branches) is a picture path: the schema keeps
    it to routes (on a decision or a shared span it is an unknown key)
    and to the picture extensions, reported as `must be a picture file:
    png, jpg, jpeg, webp, gif or jxl (found '<path>')`; its file exists,
    as 2 requires of every path.
34. No `then` leads back into a span holding the route or span naming
    it (Branches): the span a `then` names is not such a span, and
    neither is any span that one reaches through its own `then` or the
    `then` of a route or span inside it, and so on. It reads `names
    'T', which leads back to shared span 'S' of decision 'D', which
    holds this route: a reading would go round for ever` (`this span`
    for a span, or `which leads back to this span` when the chain comes
    back to the span naming it). The player drops such a `then`.
35. A between-only span (`between: true`, Branches) is a `shared` span,
    never a `sharedHolding` one (`a between-only span goes in shared:
    it holds no decision`), of a decision with no `continuingRoute` (`is
    allowed only on a pure choice`), with no `then` of its own; every
    route of its decision names it in `then` (`must name the
    between-only span 'S': every route of its decision goes on to it`),
    and no route of another decision and no span names it (`names the
    between-only span 'S' of decision 'D': only routes of that decision
    go on to it`). The schema's two-route minimum means it always plays
    at least once a pass. Elsewhere the player reads `between` as false
    and plays the span as any other.
36. A route's `returnTo` (Branches) names a decision enclosing the
    route's decision (`names no decision enclosing this one ('D'): it
    goes back to a decision whose route or shared span holds this
    decision`), on a route whose `result` is `"return"` (`needs result
    "return" on its route (found ...), which a player older than 1.18.0
    acts on`), not the continuing route (`is not allowed on the
    continuing route: its end joins at continueAt`) and without `then`
    (`is not allowed with then: the route either goes on into a shared
    span or goes back`); not every route of a decision has it (`every
    route has returnTo: a decision needs a route that does not go back,
    which Play all routes takes`). The player reads any other `returnTo`
    as absent.
37. A route's `filler` (Branches) lies only on a route with `returnTo`
    (`is allowed only on a route with returnTo: it marks a route going
    back that holds only its choice's text`). The player reads it as
    absent on a route whose `returnTo` it reads as absent.
38. An image, animation or video item's `layers` (Layered pictures) is
    a non-empty array of objects, each with `x`, `y`, `width` and
    `height`, the optional `file`, `motion` and `motionContinues`, and
    since 1.20.0 the optional `frames`, `fps`, `frameSeconds`,
    `frameDissolveSeconds`, `frameSounds`, `loopCount` and `layers`, and
    no other keys; `file` and each of `frames` is a picture path (`must
    be a picture file: png, jpg, jpeg, webp, gif or jxl (found
    '<path>')`), `x` and `y` are numbers, and `width` and `height` are
    numbers above 0; `frames` has at least 2 paths, `loopCount` is an
    integer at least 1, and a layer's `layers` is a non-empty array of
    such layers. A text item's `layers` (Sprites over the reader's
    picture) is such an array too, and may be empty. The schema
    enforces these. The validator adds: a layer sets `file`, `frames`
    or `layers` (`needs "file", "frames" or "layers": a layer draws a
    picture, an animation or layers of its own`), not both `file` and
    `frames` (`must not set both "file" and "frames": a layer is a
    picture or an animation`); `frames` comes with `fps` or
    `frameSeconds` (`needs "fps" or "frameSeconds": the frames' pace`),
    and `fps`, `frameSeconds`, `frameDissolveSeconds`, `frameSounds`
    and `loopCount` only with `frames` (`must not be set without
    "frames": only an animated layer has it`); the frame fields follow
    an animation item's rules (25's lengths and dissolves, and each
    `frameSounds` id a track, as 15 requires); layers nest at most 4
    deep (`layers nest at most 4 deep: this one is N deep`). Each
    layer's file and frame exists, as 2 requires of every path. The
    player leaves out a layer that breaks these and draws the rest.
39. `boxes` (Text boxes) is an object whose keys are ids and whose
    values are boxes: `x` and `y` numbers at least 0, `width` and
    `height` above 0, an optional `size` above 0, `color` and
    `nameColor` colours, `align` one of `"left"`, `"center"` and
    `"right"`, `valign` one of `"top"`, `"center"` and `"bottom"`,
    `names`, `history` and `throughBand` booleans, `maxLines` an
    integer at least 1, `gap` at least 0, a `padding` (insets as a
    bubble's), `shade` from 0 to 1, `shadeArea` one of `"box"` and
    `"stage"`, and `bubbles` with only `in` and `out`, each a bubble
    with a picture `file`, a `border` and an optional `padding` (each
    `left`, `top`, `right` and `bottom`, numbers at least 0), an
    optional `color` and an optional `maxWidth` above 0; none has other
    keys. The schema enforces these; each bubble's file exists, as 2
    requires. A box lies inside the stage (`must lie inside the stage: x
    + width is N, past the manifest's width W`), and its `padding`
    leaves it room both ways (`must leave the box some room: left +
    right is N, not less than its width W`). An item's `box` names a box of
    `boxes` (`no box named '<name>' in boxes`) and comes with a
    non-empty `text`; `side` (`"in"` or `"out"`) and `boxClear` (a
    boolean) come only with `box` (`must not be set without "box"`).
    The player plays a box with an unusable area as absent (its lines in
    the band) and a bad optional field or bubble, or a padding leaving
    no room, as absent.
40. `continues` (Playing on) is a boolean, only on animation and video
    items. The schema enforces both: on an image or a text item it is an
    unknown key. It needs nothing of the item before: an item reached by
    reading on from other media starts as without it. Where no item a
    reading enters it from shows the same media, it can never apply,
    which is a warning, not a problem (the continues warnings, below).
41. `keepLayers` (Sprites over the reader's picture) is a boolean, only
    on text items, which the schema enforces (on a picture item it is
    an unknown key). On a text item `keepLayers` and `transition` need
    `layers` (`must not be set without "layers"`; `must not be set on a
    text item without "layers": a line shows the picture already on
    screen`), which the validator reports.
42. `motion` (Motion) is only on image, animation and video items and
    on layers (on a text item it is an unknown key): an object with
    `tracks` and `leave` and no other keys, not empty; `tracks` (and
    `leave`'s, which is required there) maps only `zoom`, `xzoom`,
    `yzoom`, `xalign`, `yalign`, `xoffset`, `yoffset`, `rotate`,
    `alpha`, `blur` and `color` to tracks, at least one. A track has a
    `from`, optional `steps` (at least one), an optional `repeat` and an
    optional `loopFrom` (an integer at least 0); a
    step has `seconds` (at least 0) and optional `to` and `ease`; no
    other keys. Each value is a number, `alpha` from 0 to 1, `zoom` and
    `blur` at least 0, and `color` an array of 20 numbers. The schema
    enforces these. The validator reports an `ease` that is not
    `linear`, `ease`, `easein` or `easeout` (`must be one of [...] or an
    array of samples`), samples that are fewer than two numbers or do
    not run from 0 to 1 (`samples must run from 0 to 1: the first 0 and
    the last 1`), an `ease` on a pause (`a pause (a step with no "to")
    takes no ease`), a `repeat` that is not `true` or a count of at
    least 1, one over steps taking no time (`needs steps taking more
    than 0 seconds`, with `from loopFrom on` when the steps from
    `loopFrom` take none), a `loopFrom` with no `repeat` (`must not be
    set without "repeat"`) or naming no step (`must name a step: an index
    below N`), and a leave track repeating for ever (`a leave track must
    end: it never repeats for ever`). The player leaves out
    a track that breaks these and plays the rest. `motionContinues` is
    a boolean on the same items and layers (the schema enforces it; on
    a text item it is an unknown key), and needs `motion` (`must not be
    set without "motion"`), which the validator reports.
43. `shake` (Shakes) is on any item, never on a layer (there it is an
    unknown key): an object with a required `seconds` (above 0, at
    most 10) and `period` (at least 0.01), and optional `amplitude`
    (above 0), `axis` (`x`, `y` or `both`), `wave` (`triangle` or
    `random`), `seed` (an integer from 0 to 4294967295), `path` (2 to
    64 pairs of numbers), `decay` (`none` or `linear`) and `delay` (a
    number at least 0, since 1.22.0), and no other keys, which the
    schema enforces. The validator reports a shake with
    both `amplitude` and `path` (`takes "amplitude" or "path", not
    both`) or neither (`needs "amplitude" (a wave) or "path"
    (offsets)`), an `axis`, `wave` or `seed` with a `path` (`must not
    be set with "path": it shapes a wave of "amplitude"`), and a `seed`
    on a wave that is not `random` (`is allowed only with "wave":
    "random"`). The player shows no shake for one that breaks these.

The validator also warns about things that are not problems. There are
ten kinds, printed in this order, each kind's lines followed by a count
(`N <kind> warnings`):

- unreachable item: an item no reading from the opening shows;
- backdrop: a line straight after a card that does not carry on
  (Text items);
- filler: a filler route holding more than its choice's text
  (Branches);
- continues: a `continues` that can never apply (Playing on);
- audio: an Ogg track, a looping track that is not loop-safe, and a
  track no item uses;
- voice: a voice or `narrator` no line uses (Voices);
- character: a `characters` key no speaker names, and a colour too dim
  to read (Characters);
- text tag: an unknown, unclosed or mis-nested text tag (Text tags);
- translation: a language file not listed, and missing, stale and long
  translations (Translations);
- poster, only with `--ledger`: a video whose poster the ledger does
  not record as made at its `startSeconds` (docs/extracting.md, "The
  validator's cheap check").

Each warning is one `warning: manifest.json: <location>: <reason>` line
on stderr, a language file's path in place of `manifest.json` for its
own. Warnings leave stdout alone and, unless `--strict` is given
(below), the exit status. The paragraphs below give each kind's lines.

The audio warnings are three: an Ogg track file (Audio says why), a
looping track in a format that is not loop-safe (Audio, Loop-safe
formats; a WebM or Ogg file's codec is read from its head), and a track
no item uses. A manifest without audio prints none.

After the audio warnings it warns, in the same form, about a voice in
`voices` no item's `speaker` names (`no item's speaker is '<name>'`)
and about a `narrator` when no item has non-blank text without a
speaker (`no item has text without a speaker`), followed by a count
(`N voice warnings`). A manifest without voices prints none.

It also warns, before any audio warning, about each item that no
reading from the opening ever shows: one `warning: manifest.json:
items[N]: item '<id>' is never shown: <why>` line on stderr per item,
in item order, followed by a count (`N unreachable item warnings`).
The validator replays the player's own forward flow under `Play all
routes` (player/src/machine/machine.ts), which shows every item any
reading by choices shows, so these are items only a bookmark or `u`
could land on. An item inside a decision's region, after its `after`
item and before its `continueAt` (for a pure choice, up to its last
route end), that lies in none of its routes reads `inside decision
'<id>' (after '<after>', before '<continueAt>') in none of its routes`,
or, inside one of the decision's shared spans, `inside shared span
'<span>' of decision '<id>' (after '<after>', before '<continueAt>'),
which no reading enters` (no route's `then` reaches it); a nested
decision's region lies inside its enclosing route, so the check holds
at every level. Any other reads `no reading from the
opening reaches it`: the routes of a decision whose `after` item the
flow never settles on, or what lies past a route end the flow reaches
with no decision of it open (a join that lands inside another
decision's route), where the story ends (Branches). The warning leaves
stdout alone, as every warning does, and a manifest without branches
prints none, nor does one where a decision the player keeps breaks the
span rules (a route not after its `after` item, two routes of one
decision overlapping, a `continueAt` not after every route end, or a
shared span breaking the same rules, 28): those
are problems, and such a manifest has no reading to replay.
`check-game` finds the same items by walking (exit 3, "never shown").
Neither counts the items of a filler route going back to an enclosing
decision (`returnTo` with `filler`, Branches): Play all routes never
picks one, so they are reached by a reader's pick only. A route going
back with content Play all routes takes, so both count its items.

After the unreachable item warnings, before any audio warning, it
warns about each `text` item that directly follows, in the same route,
a media item with `carries: false` (Text items): one `warning:
manifest.json: items[N]: text item '<id>' follows '<card>' directly,
which does not carry on (carries false): it shows the picture before
'<card>'` line per such item, followed by a count (`N backdrop
warnings`). The same route means the two items lie in the same route
spans and shared spans, the main line being none, so a card that ends a
route, whose join, next route or shared span then opens with a line, is
the intended use and draws no warning. Nor does a line whose path back,
past the card, reaches different pictures (through a join of routes that
left different ones, along the ways a reading enters each item): it
shows each reader their own route's picture, which no picture item
could, as a converter writes the line after a covering picture's `hide`
at such a join. Decisions that do not resolve count as none.

After the backdrop warnings, before any audio warning, it warns about
each route marked `filler` that holds more than one item (Branches): one
`warning: manifest.json: branches[B].routes[R].filler: route '<id>'
holds N items: a filler route holds only its choice's text, and Play all
routes, u and the end card leave all of them out` line per such route,
followed by a count (`N filler warnings`).

After the filler warnings, before any audio warning, it warns about
each video or animation item with `continues: true` that can never play
on (Playing on): one `warning: manifest.json: items[N].continues:
<type> item '<id>' plays on (continues) only from an item showing the
same media, and no item leading into it shows its file '<file>': it
always starts from its start` line per such item (`its frames` for an
animation), followed by a count (`N continues warnings`). The items
leading in are those a reading enters it from by reading on: the item
before it and, through the branches, a decision's `after` item for its
routes' first items, and every route and shared span end in a
decision's region for its routes' and spans' first items, its
`continueAt` and the item past a pure choice. A media item leading in
stands for its own picture, even one with `carries: false`; a `text`
item for the picture it shows, found back along the items leading into
it and past pictures with `carries: false`. These ways in are a
generous count, so a warning is never wrong, and an item a reading
only rarely enters from the same media draws none. Decisions that do
not resolve count as none.

After the voice warnings it warns about characters (Characters): a key
in `characters` no item's `speaker` names (`no item's speaker is
'<name>'`), and a colour whose contrast with the text band is below
4.5:1 (`'<colour>' has a contrast ratio of <r>:1 with the text band
(#292929), below 4.5:1, so it may be hard to read`, the ratio cut, not
rounded, to two decimals), followed by a count (`N character
warnings`).

Then it warns about text tags (Text tags), in item texts, prompts and
labels, then in those of each listed language file with the file's
path in place of `manifest.json`: one line per problem, at most 20 per
file and then one counting the rest, followed by a count (`N text tag
warnings`). The reasons read:

- `unknown text tag '{shake}': the player leaves out the tag and shows
  its text` (`empty text tag '{}': ...` for `{}`);
- `'{i}' is never closed`;
- `'{/b}' closes a tag that is not open: the player leaves it out`;
- `'{/i}' closes '{i}' while '{b}', opened after it, is still open`;
- `'{oops' starts a text tag that never ends: the player shows it as
  text` (the `{` and at most 19 characters after it).

A manifest without `characters` or tags prints none.

After the text tag warnings it warns about translations, in the same
form with the language file's path in place of `manifest.json`:

- a `lang/*.json` file the manifest's `languages` does not list
  (`not listed in manifest.json languages, so the player never loads
  it`);
- per listed language, each base string its file lacks: the title, the
  version, a speaker, an item with text, a prompt or a route label
  (`no translation (base: '<text>')`);
- each stale translation, whose `from` is not the hash of the base
  text as it is now (`stale: ...`);
- each item text longer than 1.5 times its base text, or longer than
  the game's longest base item text, counted in code points.

Each kind lists at most 20 lines per language, then one line counting
the rest. A count of the warnings follows (`N translation warnings`).
A manifest without `languages` and without language files prints none.

Each language's coverage is not printed: a complete translation is no
news. `kinetic report` has a section for it, and `--json` (below)
carries it: per listed language, the base strings, how many it
translates (the percentage rounded down, so only a complete language
reads 100), how many it lacks, and how many of the translated ones are
stale, carry no `from` and so cannot be checked (which is not a
warning), or are long.

So a clean folder, languages and all, prints nothing at all and exits
0, and a gate can rely on that silence. The exit status is 0 without
problems, 1 with problems and 2 for unusable arguments, schema or
`--ledger` file. Warnings leave it 0 unless `--strict` is given: then a
folder with warnings of any kind (the ten above, poster only with
`--ledger`) and no problems exits 3; problems still exit 1. `--json`
prints one JSON object on stdout and nothing else (stderr stays empty
unless the folder cannot be read, exit 2): `problems`, the problem
lines; `warnings`, the warning lines under `unreachable`, `backdrop`,
`filler`, `continues`, `audio`, `voice`, `character`, `textTag`,
`translation` and `poster`, in that order, each a list, empty when
there are none, count lines left out; `coverage`, each listed
language's counts as `{"strings", "translated", "missing", "stale",
"unchecked", "long", "percent"}` (`{}` without languages); and
`exitStatus`, the status the run exits with, as without `--json` and
respecting `--strict`.
