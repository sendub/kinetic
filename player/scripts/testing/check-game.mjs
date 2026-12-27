#!/usr/bin/env node
// The quick check of a built game folder (CREATE.md, "Testing your game"),
// and kinetic.mjs's example in use: open the folder with no window on
// screen and press Space (taking each choice's highlighted route, as Play
// all routes does), printing `  N: <summary>` on stdout each time the
// screen changes, until the story ends or the steps run out; then how the
// walk stopped, a summary and any console or page errors. walk.mjs makes
// the decisions.
//
//   node player/scripts/testing/check-game.mjs <folder> [--engine webkit|chrome|auto]
//       [--steps N|all] [--start-at ID] [--until ID] [--no-media-check]
//       [--trace FILE] [--lang TAG] [--http | --url URL]
//   node player/scripts/testing/check-game.mjs --version
//
// The first line names the engine, the folder and the folder's player
// version, read from its app.js's stamp (`webkit: <folder> (Kinetic
// 1.8.0)`; `Kinetic unknown` for a player built before the stamp).
// --version prints this checkout's Kinetic version (`Kinetic <VERSION>`)
// and exits 0, opening nothing.
//
// --steps N    presses at most N times (default 10); `all` presses until the
//              story ends, giving up (exit 1) after twice the manifest's
//              item count, segment count (every video item's `segments`,
//              each step a press) and part count (every `{w}`, `{w=N}`,
//              `{p}` and `{p=N}` in an item's text), plus two for each
//              route and for each item of a `between` scene read again
//              (walk.mjs againAllowance), plus 1,000 presses. Either
//              way the walk stops at the story's end: a Space that changes
//              nothing (item, line, picture, choice, screen, video
//              segment) while the player's end card shows or at the
//              manifest's last item. It prints `story ended at step N`, N
//              the step that first showed that screen, else `stopped after
//              N steps`. Elsewhere, Space changing nothing 5 times over 2 s
//              is a stuck player: the walk stops, naming the screen (exit
//              1). A Space that steps a video's segment (docs/content-
//              format.md "Video segments") changes the screen: its line
//              ends `view n of m`, so a segment item steps all its views
//              before the walk moves on or, last in the story, ends at the
//              step of its last view. So does a Space that shows the next
//              part of a line (docs/content-format.md "Text tags", `{w}`
//              and `{p}`): its line ends `part n of m` and reads the line
//              so far. A timed item (docs/content-format.md
//              "Timing", `moveOn`) moves on by itself: a step is still one
//              Space (which ends a timed item on screen, as a reader's
//              does), and the timed items the stage showed between two
//              readings count as shown by the later step, whose line ends
//              `(after N timed items: <ids>)`; --until, the media check and
//              the items never shown count them so too.
// --start-at   opens the game at that item (index.html#start=<id>), as step 0.
// --until      stops when that item first shows; exit 1 if the walk ends
//              (the story's end, the steps, the cap) without it. It walks
//              with --steps all unless --steps is given. Reaching it, the
//              summary reports the span from the start (the opening or
//              --start-at): `span: X of Y items shown from <start> to
//              <until>`, the items in manifest order between them,
//              leaving out the other routes of each decision the start
//              lies inside (walk.mjs untilSpan), then `not shown in the
//              span: ...` (up to ten ids); exit 3 when any was not shown.
//              The routes that Play all routes reads only after the --until
//              item (walk.mjs laterRoutes, from the player's saved state:
//              docs/content-format.md "Whole routes") are left out too.
//              A --until before the start in manifest order is walked to
//              all the same (a returning route can lead back there), its
//              span `none`.
// --no-media-check  skips the media check: the summary says `media files
//              not checked (--no-media-check)`, and only failed loads the
//              page's own elements report (the console) can fail the run.
// --trace FILE opens the game with the player's item trace on (openGame's
//              `trace`; src/render/trace.ts) and writes every record of
//              the walk to FILE (created or emptied, before any browser
//              starts; one it cannot write is a bad argument), one JSON
//              object per line in the order the player made them: `n`
//              from 0 with no gap unless the player dropped some. The
//              trace is drained every TRACE_DRAIN_STEPS steps and after
//              the walk, so the page's array stays far below its cap
//              (KINETIC_CHECK_GAME_TRACE_DRAIN_STEPS sets that interval,
//              for tests). Before each visit of a route going back
//              (below), a record of check-game's own, with no `n`:
//              `{"kind": "visit", "visit": N, "decisionId", "routeId",
//              "returnTo", "filler", "from": <after item>}`; the visit's
//              load then traces afresh, `n` from 0 again. The summary
//              says `trace: N records written to FILE, D dropped`, N
//              every line, visit records included. A drain that fails
//              leaves its records in the page for the next one, and on
//              WebKit one that times out is read again (trace()). When
//              the last drain fails (a WebKit driver that stopped
//              answering), the file keeps what earlier drains wrote and
//              the line ends `;
//              partial: the records after step S were not read (<why>)`
//              (exit 1). A folder whose player keeps no trace (an older
//              one) fails the run before the walk, exit 1, naming its
//              version and that rebuilding with a current player fixes it.
// --lang TAG   walks with that game language shown (docs/content-format.md
//              "Translations"): the manifest's base `language` or one its
//              `languages` lists, as a reader whose system language it is
//              would see it, the player's own words following it where its
//              catalogue has the language (openGame's `language`). The
//              first line ends `, language TAG`; a game that opens in
//              another language fails (exit 1). After the walk, for a
//              translation, two lines count the lines met (shown items
//              with text): `TAG fallback lines: N of M met (no translation,
//              the base text shown): ids` and `TAG stale lines: N of M met
//              (translated from an older base text): ids` (`none` for 0,
//              up to ten ids each, in manifest order); neither changes the
//              exit code (the validator's warnings). For the base:
//              `language TAG: the game's own, no translation to check`.
// --http       serves the folder over HTTP on 127.0.0.1 (openGame's
//              `http`; serve.mjs), as a web host would, and walks it
//              there in place of its file:// address. The first line
//              ends `, over HTTP at <url>`.
// --url URL    walks the copy of the folder already served at URL (http
//              or https, ending in "/"), such as one on a web host, as
//              --http does with no server of its own (openGame's
//              `http: { url }`); the manifest and the media check's list
//              come from the folder on disk, the files from URL.
//
// The window is the manifest's `width` x `height`, as the macOS app first
// opens it, scaled with its shape kept to fit within 1920 x 1200 or to
// reach 480 x 270 (walk.mjs windowFor; 1280 x 720 without a size). Each
// time a line first shows, the walk measures it in the page
// (TEXT_OVERFLOW): a line whose text runs past an edge of the screen (the
// band grows upward, so a long line runs off the top) or wider than its
// column (a word too long to wrap) prints `warning: <id>: its line
// overflows at W x H: ...`, saying by how many pixels and where (a line
// in a text box is judged against its box, which the warning names), below
// the step that showed it; after the walk, `line overflow at W x H: none`
// or the count and ids (up to ten). Overflow never changes the exit code.
//
// After the walk, how it stopped (`story ended at step N`, `stopped after
// N steps...`). Then every media file the walk passed is checked
// (game.checkMedia(): on Chrome in 4 pages of their own, on WebKit 8 at a
// time in the game's page): each file the page did not see load, and each
// file a shown item references that the page was never given (an
// animation's later frames, each audio track's script); stderr says first
// how many (`checking N media files the walk did not see load...`, from
// 100).
//
// Then the routes going back to an enclosing decision (`returnTo`,
// docs/content-format.md "Branches"; walk.mjs goingBackRoutes) that the
// walk did not show are visited, one visit each (docs/plan.md Phase 64
// item 5): filler ones, which Play all routes never picks, and any with
// content the walk missed. Once the walk stopped at the story's end, its
// --until item or its --steps (not on a failure, a stuck player, the cap
// or an --until not reached), each route whose decision's `after` item the
// walk showed and some of whose items it did not is visited
// (walk.toVisit); after reaching --until, only those whose first item
// lies in the span. A visit opens the game again at the decision's
// `after` item (game.openAt: a reload at index.html#start=<id>, the saved
// progress kept), presses Space until the decision's choice opens there,
// picks the route's row (its digit, or the arrows and Enter past row 9)
// and presses Space through the route until the screen leaves it, going
// back (walk.mjs startVisit). It prints `visit N of T: route R of choice
// D, going back to B[ (filler)], from <after>`, then `  visit N.S:
// <summary>` each time the screen changes, measures each new line for
// overflow, and checks the media of its load and of the items it showed,
// as for the walk (files an earlier load answered are not checked or
// counted again). The items it showed count as shown. A visit that cannot
// go through its route (no choice opens, no row for the route, the pick
// shows something else, a stuck player, more than twice its items,
// segments and line parts plus 20 presses) prints `go-back route R of choice D not shown:
// <why>` and exits 3; one that fails on an error (the page went away, a
// player too old to open at an item) exits 1.
//
// On WebKit, a key press or screen read whose driver request times out
// (30 s, a page stalled under load) is tried once more (retry.mjs): a key
// is sent again only if the page never received it, so a press that lands
// late is not a second step. A second timeout in the same press or read
// ends the walk (exit 1) with `the walk stopped: WebKit driver timed out
// twice at item <id> (step N); resume with --start-at <id>`, <id> the
// latest item read on screen, and below it the `kinetic check` command
// that resumes there (walk.mjs resumeCommand: the same options, the
// --steps left, a --trace file of its own). No route going back is
// visited after it.
//
// On WebKit, when the page's web content process dies (its memory limit,
// on a walk of tens of thousands of steps), the walk goes on in a new page
// (docs/plan.md Phase 69 item 2c). Every KEEP_STEPS steps
// (KINETIC_CHECK_GAME_KEEP_STEPS, for tests), on a screen a load shows just
// as it is, the walk keeps its place: the player's saved state, its own
// counts and how far the --trace file has come (keepPlace). After a death
// the game is opened again there (game.reopen), the --trace file cut back
// to that point, and the steps from it taken again, not printed or counted
// twice, so the walk's steps, summary and trace are those of one with no
// death. `the page died at step N (item <id>), using M MB or more: going on
// in a new page from step K (item <id>), ...` says so, once per death. One
// that dies again with no step gained ends the walk (exit 1) with `the walk
// stopped: the page died again at item <id> (step N) with no step gained;
// resume with --start-at <id>` and that command. A page that dies during a
// media check or a visit is opened again and the check or visit begun
// again, once.
//
// Then the summary: the items visited (by the walk and the visits) out of
// the manifest's count; `went back for a choice's next route N times,
// jumped to another part of the story N times, N items read again` (the
// parts above 0, by the stage's `data-jump` and `data-skip`; what a skip
// passed is not read again); for an older player (no item id on the page), how
// many steps were named from the screen and how many of those were
// guesses; for a game with routes going back, when visits were due,
// `go-back routes: N visited after the walk` (`R of N` when some could not
// be shown, or `none left to visit after the walk`); after a walk from the
// opening (no --start-at) that reached the end, up to ten ids never shown,
// in manifest order; the --until span. The media line then says `media: N
// files: L loaded during the walk, C checked after it (R never
// requested)`, the walk's and the visits' counts added. Every 30 s a
// heartbeat on stderr names the step, the items seen so far and the
// screen (during a visit, the route and its step), and while the media
// check runs, says `media check: C of T files checked`;
// KINETIC_CHECK_GAME_HEARTBEAT_MS sets that interval in milliseconds for
// both (for tests).
//
// Exit codes: 0 passed; 1 console or page errors, a game that would not
// open (or opened in another language than --lang), a WebKit driver that
// timed out twice, a page that died twice with no step gained, a stuck
// player, the
// --steps all cap, an --until not reached, a media check that stalled, or
// a --trace the folder's player cannot keep or that could not be read or
// written; 2 bad arguments (a bad --engine or --steps, an id the manifest
// lacks, a --trace FILE missing or not writable, a --lang the game does
// not offer), all checked before any browser starts; 3 a
// walk from the opening reached the story's end with items never shown, a
// walk reached its --until with items of its span not shown, or a route
// going back could not be shown on its visit. 1 wins over 3 (a visit that
// failed on an error is 1).
import { closeSync, openSync, truncateSync, writeSync } from "node:fs";
import { resolve } from "node:path";
import { performance } from "node:perf_hooks";
import { KINETIC_VERSION } from "../version.mjs";
import {
  choiceAnswered,
  isTimedItem,
  openGame,
  readLanguageFile,
  readManifestFile,
  summary,
} from "./kinetic.mjs";
import {
  againAllowance,
  exitCode,
  goingBackRoutes,
  headerLine,
  languageLines,
  languageProblem,
  laterRoutes,
  mediaCheckLine,
  mediaSummaryLine,
  overflowSummaryLine,
  overflowWarning,
  partCount,
  passedTimed,
  readArgs,
  resumeCommand,
  segmentCount,
  startVisit,
  startWalk,
  timedNote,
  traceSummaryLine,
  USAGE,
  untilSpan,
  windowFor,
} from "./walk.mjs";

// After the walk and its media check, before reading the errors: a script
// the last step started can fail a moment later.
const SETTLE_MS = 500;
// Before the next press after one that changed nothing, as a reader would
// wait: a stuck player is then a few dozen presses, not thousands.
const STILL_GAP_MS = 100;
// checkMedia() says on stderr how many files it has to check from this many.
const MANY_MEDIA = 100;
// A whole number above 0 from the environment variable `name`, else `fallback`.
const envCount = (name, fallback) => {
  const raw = process.env[name];
  const n = Number(raw);
  return raw !== undefined && Number.isInteger(n) && n > 0 ? n : fallback;
};
const HEARTBEAT_MS = envCount("KINETIC_CHECK_GAME_HEARTBEAT_MS", 30000);
// --trace drains the page's trace every this many steps: a press makes a
// few records at most (an item, a choice), so the player's array, capped
// at 200,000, never nears its cap. KINETIC_CHECK_GAME_TRACE_DRAIN_STEPS
// sets it (for tests).
const TRACE_DRAIN_STEPS = envCount("KINETIC_CHECK_GAME_TRACE_DRAIN_STEPS", 100);
// On WebKit the walk keeps its place every this many steps, to go on from
// should the page die (keepPlace). KINETIC_CHECK_GAME_KEEP_STEPS sets it
// (for tests).
const KEEP_STEPS = envCount("KINETIC_CHECK_GAME_KEEP_STEPS", 20);

// In the page: how far the line on screen (#overlay-text) runs past the
// screen's edges and past its own column, in whole pixels, `{ top,
// bottom, left, right, column, box }` (0 for none), measured on the text's
// own boxes (a Range over the line); null when it fits, or when no line
// shows. The band (#overlay) sits at the bottom and grows upward with its
// text, so a line too long for the screen runs off its top; a word too
// long to wrap runs out of its column, sideways. A line drawn in a text
// box (docs/content-format.md, "Text boxes": `#boxes`, its newest line)
// is measured against the box's area in place of the screen, `box`
// naming it (null for the band): a line taller than its box loses its
// top there, as the run's older lines do.
const TEXT_OVERFLOW = () => {
  const band = document.getElementById("overlay");
  const boxes = document.getElementById("boxes");
  const area = document.getElementById("text-box");
  const boxed =
    boxes !== null && !boxes.hidden && area !== null
      ? area.querySelector(".box-line[data-newest] .box-text")
      : null;
  const line = boxed ?? document.getElementById("overlay-text");
  if (line === null) return null;
  if (boxed === null && (band === null || band.hidden)) return null;
  if (line.textContent.trim() === "") return null;
  const range = document.createRange();
  range.selectNodeContents(line);
  const rects = Array.from(range.getClientRects()).filter(
    (box) => box.width > 0 && box.height > 0,
  );
  if (rects.length === 0) return null;
  const text = {
    top: Math.min(...rects.map((box) => box.top)),
    bottom: Math.max(...rects.map((box) => box.bottom)),
    left: Math.min(...rects.map((box) => box.left)),
    right: Math.max(...rects.map((box) => box.right)),
  };
  const column = line.getBoundingClientRect();
  const screen = document.documentElement;
  const edges =
    boxed === null
      ? {
          top: 0,
          bottom: screen.clientHeight,
          left: 0,
          right: screen.clientWidth,
        }
      : area.getBoundingClientRect();
  const past = (px) => (px > 0.5 ? Math.ceil(px) : 0);
  const overflow = {
    top: past(edges.top - text.top),
    bottom: past(text.bottom - edges.bottom),
    left: past(edges.left - text.left),
    right: past(text.right - edges.right),
    column: past(Math.max(column.left - text.left, text.right - column.right)),
  };
  if (!Object.values(overflow).some((px) => px > 0)) return null;
  return { ...overflow, box: boxed === null ? null : area.dataset.box };
};

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const say = (line) => console.error(`check-game: ${line}`);

const args = readArgs(process.argv.slice(2));
if (args.version) {
  console.log(`Kinetic ${KINETIC_VERSION}`);
  process.exit(0);
}
if (args.error !== undefined) {
  say(args.error);
  console.error(USAGE);
  process.exit(2);
}

// Ids and the language are checked against the folder's own manifest
// before any browser starts.
const asked = [
  ["--start-at", args.startAt],
  ["--until", args.until],
].filter(([, id]) => id !== null);
if (asked.length > 0 || args.language !== null) {
  const read = readManifestFile(resolve(args.folder));
  if (read === null) {
    const options = asked.map(([option]) => option);
    if (args.language !== null) options.push("--lang");
    say(
      `${resolve(args.folder)} has no readable manifest.js or manifest.json to find ${options.join(" and ")} in`,
    );
    process.exit(1);
  }
  if (args.language !== null) {
    const problem = languageProblem(read, args.language);
    if (problem !== null) {
      say(problem);
      process.exit(2);
    }
  }
  const known = new Set(
    (Array.isArray(read.items) ? read.items : []).map((it) => it?.id),
  );
  for (const [option, id] of asked) {
    if (!known.has(id)) {
      say(`this game has no item ${JSON.stringify(id)} (${option})`);
      process.exit(2);
    }
  }
}

// The --trace file, created or emptied before any browser starts.
const traceFile = args.trace === null ? null : resolve(args.trace);
let traceFd = null;
if (traceFile !== null) {
  try {
    traceFd = openSync(traceFile, "w");
  } catch (error) {
    say(`cannot write --trace ${traceFile}: ${error.message}`);
    process.exit(2);
  }
}

// The window: the folder's size (windowFor), read before any browser
// starts.
const gameWindow = windowFor(readManifestFile(resolve(args.folder)));

let game;
try {
  game = await openGame(args.folder, {
    engine: args.engine,
    viewport: gameWindow,
    startAt: args.startAt,
    language: args.language,
    mediaChecks: args.mediaCheck,
    trace: traceFd !== null,
    http: args.http,
  });
} catch (error) {
  console.error(error.message);
  process.exit(1);
}

// The records written to the --trace file and those the player dropped;
// `read` names the point of the walk the last drain reached (the trace
// file holds every record up to there, whatever fails later).
const traced = { written: 0, dropped: 0, file: traceFile, read: null };
// The bytes written to it, and what to add to the `n` the player gives its
// records, which starts from 0 again in a page opened after one died.
let traceBytes = 0;
let traceShift = 0;
let traceNext = 0;
/** Appends `records` to the --trace file. */
function writeRecords(records) {
  if (records.length === 0) return;
  const text = `${records.map((record) => JSON.stringify(record)).join("\n")}\n`;
  writeSync(traceFd, text);
  traceBytes += Buffer.byteLength(text);
  traced.written += records.length;
}
/**
 * Appends the trace's records since the last drain to the --trace file;
 * `point` names where the walk is (`step N`, `visit N`).
 */
async function writeTrace(point) {
  const { records, dropped } = await game.trace();
  writeRecords(
    records.map((record) => ({ ...record, n: record.n + traceShift })),
  );
  if (records.length > 0) traceNext = records.at(-1).n + traceShift + 1;
  traced.dropped += dropped;
  traced.read = point;
}
if (traceFd !== null) {
  // An older player fails here, before the walk.
  try {
    await writeTrace("the game opened");
  } catch (error) {
    console.error(error.message);
    await game.close();
    closeSync(traceFd);
    process.exit(1);
  }
}
let traceFailed = false;

let mediaFailed = false;
let errors = [];
const items = Array.isArray(game.manifest.items) ? game.manifest.items : [];
const goingBack = goingBackRoutes(game.manifest);
const walk = startWalk({
  ids: items.map((it) => it.id),
  segments: segmentCount(items),
  parts: partCount(items),
  again: againAllowance(game.manifest),
  steps: args.steps,
  until: args.until,
  fromOpening: args.startAt === null,
  span:
    args.until === null
      ? null
      : untilSpan(game.manifest, args.startAt ?? items[0]?.id, args.until),
  goingBack,
});
// What the heartbeat says: the walk's line, then the visit under way;
// nothing while a media check prints its own progress (null).
let beat = () => walk.heartbeat();
const heartbeat = setInterval(() => {
  if (beat !== null) say(beat());
}, HEARTBEAT_MS);
// The lines measured for overflow (by item id, or by text on a screen no
// item names), and the ids of those that overflowed, in walk order.
const measured = new Set();
const overflowing = [];
/**
 * Measures `now`'s line the first time it shows; warns if it overflows.
 * `where` names a screen no item names (`the line at step N`).
 */
async function checkOverflow(now, where) {
  if (now.text === null) return;
  const key = now.id ?? now.text;
  if (measured.has(key)) return;
  measured.add(key);
  const overflow = await game.page.evaluate(TEXT_OVERFLOW).catch((error) => {
    if (error.pageDied === true) throw error;
    return null;
  });
  if (overflow === null) return;
  const id = now.id ?? `the line at ${where}`;
  overflowing.push(id);
  console.log(overflowWarning(id, gameWindow, overflow));
}

// The page's memory on WebKit, in bytes: as the walk began, the most seen
// and the latest, read as the walk keeps its place.
const memory = { start: null, most: 0, last: null };
async function readMemory() {
  // A figure for the summary: one that cannot be read is no failure.
  const now = await game.memory().catch(() => null);
  if (now === null) return;
  memory.start ??= now;
  memory.most = Math.max(memory.most, now);
  memory.last = now;
}
const megabytes = (bytes) =>
  `${Math.round(bytes / (1024 * 1024)).toLocaleString("en-US")} MB`;

const timedIds = new Set(
  items.filter((it) => isTimedItem(it)).map((it) => it.id),
);
// The walk's place, kept every KEEP_STEPS steps on WebKit: the player's
// saved state there (`record`), the walk's counts (`mark`), the line last
// printed and how far the --trace file had come. Null before the first.
let kept = null;
/** Where the --trace file stands, for openAfterDeath. */
const traceMark = () => ({ bytes: traceBytes, next: traceNext, ...traced });
/**
 * The player's saved state, or null when a stalled page did not give it in
 * time (the walk's next press or read is tried again: retry.mjs).
 */
const savedNow = () =>
  game.savedState().catch((error) => {
    if (error.pageDied === true) throw error;
    return null;
  });
/**
 * Keeps the place at `now`, a step's reading, when the last is KEEP_STEPS
 * old and this is a screen a load shows just as it is: a plain item, no
 * choice, view of a video, part of a line, timed item or end card, come to
 * by reading, whose state the player has saved.
 */
async function keepPlace(now, line) {
  if (game.engine !== "webkit") return;
  if (kept !== null && walk.step - kept.step < KEEP_STEPS) return;
  const plain =
    now.id !== null &&
    [now.choice, now.screen, now.segment, now.part, now.endCard].every(
      (part) => part === null,
    ) &&
    !timedIds.has(now.id) &&
    !now.skipped.includes(now.id) &&
    walk.still === 0;
  if (!plain) return;
  const record = await savedNow();
  if (record?.ctx?.lastShown !== now.id) return;
  if (traceFd !== null) await writeTrace(`step ${walk.step}`);
  await readMemory();
  kept = { record, step: walk.step, line, trace: traceMark(), id: now.id };
  kept.mark = walk.mark();
}
/**
 * Opens the page again after it died, at `record`'s place (or the place
 * saved last), and cuts the --trace file back to `mark`: what the page
 * traced since went with it, and is traced again. The load's own record,
 * of the item it opened at, is one the file has, so it is left out, and
 * the next goes on from the last `n`.
 */
async function openAfterDeath(record, mark) {
  await game.reopen(record);
  if (traceFd === null) return;
  closeSync(traceFd);
  truncateSync(traceFile, mark.bytes);
  traceFd = openSync(traceFile, "a");
  traceBytes = mark.bytes;
  traced.written = mark.written;
  traced.dropped = mark.dropped;
  traced.read = mark.read;
  traceNext = mark.next;
  const { records } = await game.trace();
  traceShift = traceNext - ((records.at(-1)?.n ?? -1) + 1);
}
/**
 * Goes on with a walk whose page died, from the last place kept; false
 * when it had died there before with no step gained (walk.died), or no
 * place was kept.
 */
async function recoverWalk() {
  for (;;) {
    const at = { id: walk.lastId, step: walk.step };
    if (!walk.died() || kept === null) return false;
    const used =
      memory.last === null ? "" : `, using ${megabytes(memory.last)} or more`;
    console.log(
      `the page died at step ${at.step} (item ${at.id})${used}: going on in a new page from step ${kept.step} (item ${kept.id}), the routes read so far kept`,
    );
    walk.rewind(kept.mark);
    try {
      await openAfterDeath(kept.record, kept.trace);
      return true;
    } catch (error) {
      if (error.pageDied !== true) throw error;
    }
  }
}

/**
 * The player's saved state once it has saved the item `id` as on screen,
 * which it does as the screen changes; null when it has not in a second.
 */
async function stateAt(id) {
  for (const until = performance.now() + 1000; performance.now() < until; ) {
    const record = await savedNow();
    if (record?.ctx?.lastShown === id) return record;
    await sleep(50);
  }
  return null;
}

// The media check's counts over the walk and the visits.
const media = { loaded: 0, checked: 0, neverRequested: 0 };
/**
 * Checks the media files of the page's load and of `shown` (item ids).
 * Should the page die, once more in a new one (`again` false then).
 */
async function checkMedia(shown, again = true) {
  let progress = null;
  const progressBeat = setInterval(() => {
    if (progress !== null) say(mediaCheckLine(progress));
  }, HEARTBEAT_MS);
  try {
    const counts = await game.checkMedia({
      items: shown,
      onWaiting: (count) => {
        if (count >= MANY_MEDIA) {
          say(
            `checking ${count.toLocaleString("en-US")} media files the walk did not see load...`,
          );
        }
      },
      onProgress: (now) => {
        progress = now;
      },
    });
    media.loaded += counts.loaded;
    media.checked += counts.checked;
    media.neverRequested += counts.neverRequested;
  } catch (failed) {
    let error = failed;
    if (error.pageDied === true && again) {
      clearInterval(progressBeat);
      console.log(
        "the page died during the media check: checking again in a new page",
      );
      try {
        await openAfterDeath(null, traceMark());
        await checkMedia(shown, false);
        return;
      } catch (reopening) {
        error = reopening;
      }
    }
    // Says what failed: a WebKit driver error, say, names no check.
    say(`media check: ${error.message.replace(/^checkMedia: /, "")}`);
    mediaFailed = true;
  } finally {
    clearInterval(progressBeat);
  }
}

/**
 * Visits `route` (walk.toVisit()'s), visit `number` of `total`: opens the
 * game at its decision's `after` item, picks the route there and presses
 * Space through it (walk.mjs startVisit), printing `  visit N.S:
 * <summary>` each time the screen changes; with --trace, a visit record
 * then the load's own records; then the media check of what it showed. A
 * page that dies on the visit is opened again and the visit begun again,
 * once (`again` false then).
 */
async function visitRoute(route, number, total, again = true) {
  console.log(
    `visit ${number} of ${total}: route ${route.route} of choice ${route.decision}, going back to ${route.returnTo}${route.filler ? " (filler)" : ""}, from ${route.afterId}`,
  );
  const ids = items.map((it) => it.id);
  const visit = startVisit(route, {
    segments: segmentCount(items.slice(route.after, route.last + 1)),
    parts: partCount(items.slice(route.after, route.last + 1)),
    indexOf: new Map(ids.map((id, index) => [id, index])),
    timed: new Set(items.flatMap((it, n) => (isTimedItem(it) ? [n] : []))),
  });
  let step = 0;
  let last = null;
  let began = null;
  beat = () =>
    `go-back route ${number} of ${total} (${route.route}), step ${step}; on screen: ${last ?? "nothing yet"}`;
  try {
    if (traceFd !== null) {
      await writeTrace(`visit ${number} began`);
      began = traceMark();
      writeRecords([
        {
          kind: "visit",
          visit: number,
          decisionId: route.decision,
          routeId: route.route,
          returnTo: route.returnTo,
          filler: route.filler,
          from: route.afterId,
        },
      ]);
      // The visit's load traces afresh, `n` from 0.
      traceShift = 0;
    }
    let now = await game.openAt(route.afterId);
    for (;;) {
      const next = visit.see(now, performance.now());
      const line = `${summary(now)}${timedNote(passedTimed(now, items))}`;
      if (line !== last) console.log(`  visit ${number}.${step}: ${line}`);
      last = line;
      await checkOverflow(now, `visit ${number}.${step}`);
      if (next.done) break;
      if (next.pick !== undefined) {
        const picking = now;
        if (next.pick < 9) await game.press(String(next.pick + 1));
        else {
          await game.press("ArrowDown", { times: next.pick + 1 });
          await game.press("Enter");
        }
        await game
          .waitForItem((after) => choiceAnswered(picking, after), {
            timeout: 5000,
          })
          .catch(() => {});
      } else {
        if (visit.still > 0) await sleep(STILL_GAP_MS);
        await game.press(next.press);
      }
      step += 1;
      now = await game.current();
    }
    beat = null;
    if (traceFd !== null) await writeTrace(`visit ${number}`);
    walk.recordVisit(route, visit.result);
  } catch (error) {
    beat = null;
    if (error.pageDied === true && again) {
      console.log(
        `the page died on visit ${number}: going on with it in a new page`,
      );
      const opened = await openAfterDeath(null, began).then(
        () => true,
        () => false,
      );
      if (opened) return visitRoute(route, number, total, false);
    }
    walk.recordVisit(route, {
      reached: false,
      why: error.message,
      shown: visit.result?.shown ?? [],
      error: true,
    });
  }
  if (args.mediaCheck) {
    const shown = new Set(visit.result?.shown ?? []);
    await checkMedia(ids.filter((_, n) => shown.has(n)));
  }
}

try {
  console.log(
    headerLine(
      game.engine,
      game.folder,
      game.kineticVersion,
      args.language,
      args.http === false ? null : game.url,
    ),
  );
  let last = null;
  // The last step printed: those taken again after a death are not.
  let printed = -1;
  /** Takes the walk's next step; true once the walk has stopped. */
  const takeStep = async () => {
    if (walk.step >= 0) {
      if (walk.still > 0) await sleep(STILL_GAP_MS);
      await game.press("Space");
    }
    const now = await game.current();
    if (traceFd !== null && walk.step % TRACE_DRAIN_STEPS === 0) {
      await writeTrace(`step ${walk.step + 1}`);
    }
    const stop = walk.see(now, performance.now());
    const line = `${summary(now)}${timedNote(passedTimed(now, items))}`;
    if (line !== last && walk.step > printed) {
      console.log(`  ${walk.step}: ${line}`);
    }
    last = line;
    printed = Math.max(printed, walk.step);
    await checkOverflow(now, `step ${walk.step}`);
    if (stop === null) await keepPlace(now, line);
    return stop !== null;
  };
  try {
    await readMemory();
    for (;;) {
      try {
        if (await takeStep()) break;
      } catch (error) {
        if (error.pageDied !== true) throw error;
        if (!(await recoverWalk())) {
          if (walk.stop === null) throw error;
          break;
        }
        last = kept.line;
      }
    }
    if (walk.stop.reason !== "page") await readMemory();
    // What whole routes read only past --until is not missing from its span.
    if (args.until !== null && walk.stop.reason === "until") {
      walk.leaveOut(
        laterRoutes(
          game.manifest,
          await stateAt(walk.lastId).catch(() => null),
        ),
      );
    }
  } catch (error) {
    // A WebKit driver that timed out twice in one press or read
    // (retry.mjs): the stop line names where --start-at resumes.
    if (error.driverTimeout === true) {
      say(error.message);
      walk.driverTimedOut(error.message);
    } else walk.fail(error.message);
  }
  beat = null;
  for (const line of walk.stopLines()) console.log(line);
  if (["driver", "page"].includes(walk.stop.reason) && walk.stop.id !== null) {
    console.log(`  ${resumeCommand(args, walk.stop.id, walk.stop.step)}`);
  }
  // The walk's media are checked before any visit reloads the page.
  // One that died twice over has none to check with.
  if (args.mediaCheck && walk.stop.reason === "page") {
    say("media files not checked: the page died");
    mediaFailed = true;
  } else if (args.mediaCheck) {
    // What the walk traced is read first, should the check end the page.
    if (traceFd !== null && walk.stop.reason !== "driver") {
      await writeTrace(`step ${walk.step}`).catch(() => {});
    }
    await checkMedia(walk.shown());
  }
  const visits = walk.toVisit();
  for (const [n, route] of visits.entries()) {
    await visitRoute(route, n + 1, visits.length);
  }
  clearInterval(heartbeat);
  for (const line of walk.summaryLines()) console.log(line);
  console.log(overflowSummaryLine(gameWindow, overflowing));
  if (memory.start !== null) {
    console.log(
      `page memory: ${megabytes(memory.start)} at the start, ${megabytes(memory.most)} at most, ${megabytes(memory.last)} at the end of the walk`,
    );
  }
  if (traceFd !== null) {
    try {
      await writeTrace("the end");
      console.log(traceSummaryLine(traced));
    } catch (error) {
      // What earlier drains wrote stays in the file: the line says it is
      // partial and up to where.
      console.error(`check-game: --trace: ${error.message}`);
      console.log(
        traceSummaryLine({
          ...traced,
          partial: { after: traced.read, why: error.message },
        }),
      );
      traceFailed = true;
    }
  }
  if (args.language !== null) {
    for (const line of languageLines({
      manifest: game.manifest,
      tag: args.language,
      file: readLanguageFile(game.folder, args.language),
      shown: walk.shown(),
    })) {
      console.log(line);
    }
  }
  if (!args.mediaCheck) {
    console.log("media files not checked (--no-media-check)");
  } else if (!mediaFailed) {
    console.log(mediaSummaryLine(media));
  }
  await sleep(SETTLE_MS);
  errors = game.errors();
} finally {
  clearInterval(heartbeat);
  await game.close();
  if (traceFd !== null) closeSync(traceFd);
}
for (const error of errors) console.log(`  ${error}`);
console.log(
  errors.length === 0
    ? "no console or page errors"
    : `${errors.length} console or page error(s)`,
);
process.exitCode =
  mediaFailed || traceFailed ? 1 : exitCode(walk, errors.length);
