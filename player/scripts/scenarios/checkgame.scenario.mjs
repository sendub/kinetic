// The creators' quick check, check-game.mjs (player/scripts/testing/;
// CREATE.md, "Testing your game"), run as a creator runs it: a child
// process on the run's engine, on the assembled demo and on copies of it
// (docs/plan.md Phase 46, item 5). Each part reads only the CLI's stdout,
// stderr and exit code.
//
// - The whole demo with `--steps all` stops with `story ended at step N`
//   at the demo's last screen, its walk showing every item but Route 3's
//   going back (`returnTo`, marked filler, which Play all routes never
//   takes), which it then visits (docs/plan.md Phase 64 item 5): opened at
//   the red door, "Choose again" picked, its line shown and the doors
//   offered again, so every item is visited, `go-back routes: 1 visited
//   after the walk`, exit 0, and a heartbeat on stderr (its interval
//   shortened through KINETIC_CHECK_GAME_HEARTBEAT_MS); `--steps 1000`
//   stops at the same step.
// - Routes going back (Phase 64 item 5): a copy whose Route 3 doors each
//   open with a confirmation, Red's "Choose again" content (Play all
//   routes reads it) and Blue's filler: the walk shows all but Blue's,
//   the visit shows it, every item counted, exit 0; an `--until` span
//   holding Blue's is visited and counted the same way. A copy whose
//   page swallows the digit keys on a load opened at an item (`#start=`):
//   the visit's pick never lands, so the route is reported not shown and
//   its item never shown, exit 3.
// - A linear copy (no branches, so no end card) stops at its last item.
// - A copy whose story ends on a route's last item before the manifest's
//   last item (a pure choice closing, the end card up) stops there.
// - A copy with an item no route reaches (between the last route's end and
//   the join, which the validator accepts) exits 3 naming it; with a
//   picture missing as well, exit 1.
// - `--start-at` a late item prints it as step 0 and `--until` stops at its
//   item; a walk from `--start-at` that reaches the end is not judged for
//   coverage; an `--until` the walk never reaches exits 1.
// - `--until` (Phase 48, item 4) walks with `--steps all` unless `--steps`
//   is given, and on reaching its item reports the span from the start:
//   `span: X of Y items shown from <start> to <until>`. From inside route
//   1 to the aftermath the span leaves out routes 2 and 3 (7 of 7); from a
//   main-line start, past 10 steps, it is every item between; a copy with
//   an item no route reaches inside the span exits 3 naming it; an
//   explicit `--steps 3` still stops the walk short (exit 1).
// - A symbolic link in the folder that resolves outside it fails the run on
//   both engines, exit 1, naming it (Phase 48, item 5): Chrome loads the
//   file through it, but WebKit and the macOS app cannot. A link inside
//   the folder passes.
// - An id the manifest lacks, for either option, exits 2 before any browser
//   starts, as does a bad `--steps`.
// - A copy whose page swallows Space after three presses is a stuck player:
//   exit 1, naming the screen.
// - The media check after the walk (docs/plan.md Phase 48, item 1), run in
//   parallel: a copy with a missing and an undecodable picture, video and
//   poster, walked with `--steps all`, names each file once with why
//   (`Failed to load resource: <url> (not found)` or `(could not decode)`,
//   item 3) and exits 1; while it checks, a progress line on
//   stderr says how many files are checked out of how many (its interval
//   shortened through KINETIC_CHECK_GAME_HEARTBEAT_MS).
// - `--no-media-check` on a copy with a broken poster picture (which only
//   the media check finds: a poster fires no event) says media were not
//   checked and exits 0; the same copy without it exits 1.
// - The media check covers every file a walked item references (Phase 48,
//   item 2): the whole demo's summary counts each file its items reference
//   once (`media: N files: L loaded during the walk, C checked after it (R
//   never requested)`); an undecodable later frame of an animation, which
//   a fast walk never shows, fails the run naming it once; on the audio
//   demo the summary counts each track's script, and a copy with one
//   undecodable script and one missing names each once with why.
// - Video segments (docs/plan.md Phase 49, item 4): a Space that steps a
//   video item's segment is a change, its line ending `view n of m`. On a
//   copy whose range-a (no lines after it, held at the end of its 0-1 s
//   range) carries six segments past its range, the walk prints all six
//   steps and goes on, exit 0, no stuck player; on one whose video-chain
//   loops 0-1 s under its two lines and carries three segments past that,
//   the steps come on its last line; on one with a segment item appended
//   as the manifest's last item, the walk steps all three and ends with
//   `story ended at step N`, N the step of the last view.
// - The item trace (docs/plan.md Phase 54, item 2): `--trace FILE` on the
//   whole demo with `--steps all`, drained every 3 steps
//   (KINETIC_CHECK_GAME_TRACE_DRAIN_STEPS), writes one JSON record per
//   line: the walk's, `n` from 0 with no gap, the item records' ids the
//   walk's own steps in order, an end record last; then the visit of
//   Route 3's going back, check-game's `visit` record naming it, then that
//   load's records, `n` from 0 again: the red door, its choice, "Choose
//   again", the doors; the summary says `trace: N records written to FILE,
//   0 dropped`, N the file's lines, exit 0. A copy whose player keeps no
//   trace (stamped 1.9.1) exits 1 before the walk, naming its player and
//   the fix; `--trace` with no file, or a folder for FILE, exits 2 before
//   any browser starts.
// - The folder's player version (docs/plan.md Phase 51, item 2): the first
//   line is `<engine>: <folder> (Kinetic <VERSION>)` on the demo and
//   `(Kinetic unknown)` on a copy whose app.js has no version stamp (an
//   older player), which still walks, exit 0; `--version` prints `Kinetic
//   <VERSION>` and exits 0 with no browser started.
// - `--lang TAG` (docs/plan.md Phase 56, item 10) on a copy of the language
//   demo: `--lang de --steps all` walks in German (its lines as the German
//   file has them, the missing floor-2 in English), its first line ending
//   `, language de`, and reports floor-2 as the one fallback and
//   text-thought as the one stale line met, exit 0; `--lang ja` reports
//   none of either; `--lang en` (the base) says there is nothing to check;
//   without `--lang` the output has no language lines; a tag the game
//   lacks exits 2 before any browser starts; a copy whose German script is
//   gone opens in English, which fails the run (exit 1), saying so.
// - Overflowing lines (docs/plan.md Phase 57, item 5): the window is the
//   demo's own 960 x 540, and the whole demo's summary says `line overflow
//   at 960 x 540: none`. On a copy with a line too long for the screen and
//   one holding a word too long to wrap, the walk prints a warning below
//   each one's step, naming it and saying where it runs past (above the
//   screen; wider than its column), once each, the summary names both, and
//   the exit code stays 0. A line in a text box (Phase 64 item 10) is
//   judged against its box: one taller than its box warns that it runs
//   above it, naming the box, and a short line there does not.
// - Closing lets the process go (docs/plan.md Phase 62, item 1): a child
//   that opens the demo through openGame on the run's engine and closes it
//   exits within 0.5 s of printing `closed`, and check-game.mjs within
//   0.5 s of its last line (the WebKit close once held the process 3 s on a
//   timer it never cleared).
// - A WebKit driver key that times out (docs/plan.md Phase 64 item 6;
//   WebKit only, through the test-only KINETIC_TEST_DRIVER_TIMEOUT): a key
//   request given up on at once but still sent, which the driver then
//   delivers late, is not sent again, the note on stderr says so, and the
//   walk's lines and end are those of a walk with no timeout, exit 0. A
//   driver that stops answering from a key on ends the walk, exit 1, with
//   `the walk stopped: WebKit driver timed out twice at item <id> (step
//   N); resume with --start-at <id>`, <id> the last item line's, and the
//   `kinetic check` command that resumes there below it; the --trace file
//   keeps the records drained before, `n` from 0 with no gap, and the
//   summary says it is partial and after which step; the media check
//   after the stop fails as `check-game: media check: WebKit driver: ...`.
// - Whole routes (docs/plan.md Phase 69 item 2c) on an invented story of a
//   shared scene of pictures and two overlapping choices later items test:
//   the walk lets the player skip what a later route has read already, so
//   the scene is read once, and the summary counts the times it went back,
//   the other jumps and the items read again (the lead-ins); an `--until`
//   between a choice and its last effect does not count the routes still
//   to come as missed; a `--start-at` inside a route goes back too.
// - A page whose web process dies (Phase 69 item 2c; WebKit only, through
//   the test-only KINETIC_TEST_PAGE_DEATH): the walk goes on in a new page,
//   says so once per death, and its steps, summary and --trace file are
//   those of a walk with no death; one that dies again with no step gained
//   ends the walk, exit 1; one that dies on a visit is visited again.
// - A trace drain that times out (Phase 64 item 6b; WebKit only): a drain
//   given up on at once but run in the page late is read again, and the
//   --trace file is that of a walk with no timeout, `n` with no gap.

import { execFile, spawn } from "node:child_process";
import {
  cpSync,
  existsSync,
  mkdirSync,
  readFileSync,
  rmSync,
  symlinkSync,
  writeFileSync,
} from "node:fs";
import { dirname, join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { goingBackIndexes } from "../testing/walk.mjs";
import { buildDoorsFolder } from "./branches.scenario.mjs";
import { runsOn } from "./engines.mjs";
import {
  audioDemoDir,
  demoDir,
  engine,
  item,
  keepNoTrace,
  kineticVersion,
  manifest,
  playerDir,
  removeVersionStamp,
  scenarioRoot,
} from "./harness.mjs";
import {
  HINT as LANG_HINT,
  built as langDemoBuilt,
  langFolder,
} from "./languages.scenario.mjs";

// Route 3's "Choose again" goes back to the doors (`returnTo` with
// `filler`, docs/content-format.md "Branches"); Play all routes never
// takes it, so a walk from the opening shows every item but its
// (WALKED), and check-game then visits it, so every item counts as shown.
const BACK = goingBackIndexes(manifest);
const WALKED = manifest.items.length - BACK.size;

export const title = "check-game.mjs: the quick check on the demo and copies";

export const parts = [
  wholeDemo,
  goBackVisits,
  goBackUnreachable,
  stepsLimit,
  linearCopy,
  endCardEnd,
  unreachedItem,
  startAndUntil,
  badArguments,
  stuckPlayer,
  mediaFailures,
  noMediaCheck,
  brokenFrame,
  audioFiles,
  untilSpans,
  untilSpanGap,
  symlinks,
  segmentsAlone,
  segmentsAfterLines,
  segmentsAtEnd,
  playerVersion,
  traceFile,
  languageWalks,
  overflowingLines,
  boxedOverflow,
  exitAfterClose,
  wholeRoutes,
  wholeRoutesPart,
  runsOn(["webkit"], pageDies),
  runsOn(["webkit"], pageDiesAgain),
  runsOn(["webkit"], pageDiesOnVisit),
  runsOn(["webkit"], driverTimeoutRetried),
  runsOn(["webkit"], driverTimeoutTwice),
  runsOn(["webkit"], drainTimeoutRetried),
];

const CHECK_GAME = join(playerDir, "scripts", "testing", "check-game.mjs");
const LAST = manifest.items.at(-1);

/**
 * Runs check-game.mjs on `folder` with `args` on the run's engine, `env`
 * added to the environment. Resolves with `{ code, stdout, stderr, ms }`.
 */
function checkGame(folder, args = [], env = {}) {
  const started = Date.now();
  return new Promise((done) => {
    execFile(
      process.execPath,
      [CHECK_GAME, folder, "--engine", engine, ...args],
      {
        cwd: playerDir,
        env: { ...process.env, ...env },
        maxBuffer: 64 * 1024 * 1024,
      },
      (error, stdout, stderr) => {
        const code =
          error === null ? 0 : typeof error.code === "number" ? error.code : -1;
        done({ code, stdout, stderr, ms: Date.now() - started });
      },
    );
  });
}

/** The `  N: <summary>` item lines of a run, as `{ step, id, line }`. */
const itemLines = (stdout) =>
  stdout
    .split("\n")
    .map((line) => /^ {2}(\d+): (\S+)/.exec(line))
    .filter((m) => m !== null)
    .map((m) => ({ step: Number(m[1]), id: m[2], line: m.input }));

/** The step `story ended at step N` names, or null. */
const endStep = (stdout) => {
  const m = /^story ended at step (\d+)$/m.exec(stdout);
  return m === null ? null : Number(m[1]);
};

const lines = (text) => text.split("\n").filter((line) => line !== "");

/** What a check's evidence shows of a run. */
const evidence = (run) => ({
  code: run.code,
  ms: run.ms,
  stdout: lines(run.stdout).slice(-12),
  stderr: lines(run.stderr).slice(-6),
});

/** A fresh copy of the demo at `name`, its manifest replaced by `edit(copy)`'s. */
function demoCopy(name, edit = null) {
  const folder = join(scenarioRoot, name);
  rmSync(folder, { recursive: true, force: true });
  cpSync(demoDir, folder, { recursive: true });
  if (edit !== null) {
    const changed = edit(structuredClone(manifest));
    const json = JSON.stringify(changed, null, 2);
    writeFileSync(join(folder, "manifest.json"), json);
    writeFileSync(
      join(folder, "manifest.js"),
      `window.KINETIC_MANIFEST = ${json};\n`,
    );
  }
  return folder;
}

// The demo's walk with Play all routes on reaches its last item last, after
// every route and choice screen, with the end card up.
async function wholeDemo({ check }) {
  const run = await checkGame(demoDir, ["--steps", "all"], {
    KINETIC_CHECK_GAME_HEARTBEAT_MS: "20",
  });
  const shown = itemLines(run.stdout);
  const last = shown.at(-1);
  const ended = endStep(run.stdout);
  check(
    "--steps all on the demo stops with `story ended at step N` at the demo's last screen, its walk showing all but Route 3's going back, which it then visits: every item visited, exit 0",
    run.code === 0 &&
      last?.id === LAST.id &&
      ended === last.step &&
      new Set(shown.map((s) => s.id)).size === WALKED &&
      run.stdout.includes(
        `\nvisited ${manifest.items.length} of ${manifest.items.length} items\ngo-back routes: 1 visited after the walk\n`,
      ) &&
      !run.stdout.includes("never shown") &&
      run.stdout.trimEnd().endsWith("no console or page errors"),
    { ended, last, ...evidence(run) },
  );
  check(
    "the demo opens at its own 960 x 540 and no line overflows there",
    run.stdout.includes("\nline overflow at 960 x 540: none\n") &&
      !run.stdout.includes("warning: "),
    evidence(run),
  );
  const media = mediaSummary(run.stdout);
  const referenced = referencedCount(manifest);
  check(
    "the summary counts every file the demo's items reference once: those loaded during the walk and those checked after it, the frames after an animation's first, bubbles and transition masks among them never requested",
    media !== null &&
      media.total === referenced.files &&
      media.loaded + media.checked === media.total &&
      media.never <= referenced.laterFrames &&
      media.never <= media.checked,
    { media, referenced },
  );
  check(
    "the item lines are as before: `  N: <summary>` each time the screen changes, from step 0 at the first item",
    shown[0]?.step === 0 &&
      shown[0].id === manifest.items[0].id &&
      shown[0].line.startsWith(`  0: ${manifest.items[0].id} "`) &&
      shown.every((s, n) => n === 0 || s.step > shown[n - 1].step) &&
      shown.some((s) => s.line.includes('with the choice "')),
    shown.map((s) => s.line).slice(0, 6),
  );
  const beats = lines(run.stderr).filter((line) =>
    /^check-game: step \d+; \d+ items? seen; on screen: /.test(line),
  );
  check(
    "a heartbeat on stderr names the step, the items seen and the screen (its interval shortened for the test)",
    beats.length >= 2 && !run.stdout.includes("check-game: step"),
    { beats: beats.slice(0, 3), count: beats.length },
  );
}

// The doors story of branches.scenario.mjs (intro, doors; red-ask
// red-go red-back; blue-ask blue-go blue-back; green; after), Red's
// "Choose again" content and Blue's filler: the walk shows Red's, never
// Blue's, which check-game visits after the walk.
const DOOR_IDS = [
  "intro",
  "doors",
  "red-ask",
  "red-go",
  "red-back",
  "blue-ask",
  "blue-go",
  "blue-back",
  "green",
  "after",
];
const BLUE_VISIT =
  "visit 1 of 1: route back of choice blue-sure, going back to doors (filler), from blue-ask";

/** The `  visit N.S: <summary>` lines of a run, as `{ id, line }`. */
const visitLines = (stdout) =>
  stdout
    .split("\n")
    .map((line) => /^ {2}visit \d+\.\d+: (\S+)/.exec(line))
    .filter((m) => m !== null)
    .map((m) => ({ id: m[1], line: m.input }));

async function goBackVisits({ check }) {
  const folder = join(scenarioRoot, "checkgame-goback");
  buildDoorsFolder(folder, ["blue"]);
  const run = await checkGame(folder, ["--steps", "all"]);
  const walked = new Set(itemLines(run.stdout).map((s) => s.id));
  const visited = visitLines(run.stdout).map((s) => s.id);
  check(
    "a copy with a route going back with content (Red's) and a filler one (Blue's): the walk reads Red's, then the visit opens Blue's at its confirmation and shows it, every item counted, exit 0",
    run.code === 0 &&
      endStep(run.stdout) !== null &&
      walked.has("red-back") &&
      !walked.has("blue-back") &&
      walked.size === DOOR_IDS.length - 1 &&
      run.stdout.includes(`\n${BLUE_VISIT}\n`) &&
      JSON.stringify(visited) ===
        JSON.stringify(["blue-ask", "blue-ask", "blue-back", "doors"]) &&
      run.stdout.includes(
        `\nvisited ${DOOR_IDS.length} of ${DOOR_IDS.length} items\n1 item read again\ngo-back routes: 1 visited after the walk\n`,
      ) &&
      !run.stdout.includes("never shown") &&
      run.stdout.trimEnd().endsWith("no console or page errors"),
    { walked: [...walked], visited, ...evidence(run) },
  );
  const until = await checkGame(folder, ["--until", "after"]);
  check(
    "an --until span holding Blue's route going back visits it and counts it: 10 of 10 items shown, exit 0",
    until.code === 0 &&
      until.stdout.includes(`\n${BLUE_VISIT}\n`) &&
      until.stdout.includes("\ngo-back routes: 1 visited after the walk\n") &&
      until.stdout.includes(
        `\nspan: ${DOOR_IDS.length} of ${DOOR_IDS.length} items shown from intro to after\n`,
      ),
    evidence(until),
  );
  const late = await checkGame(folder, [
    "--start-at",
    "blue-ask",
    "--steps",
    "all",
  ]);
  check(
    "a walk from --start-at inside Blue's door, which reaches Blue's confirmation, visits its route going back too, exit 0",
    late.code === 0 &&
      late.stdout.includes(`\n${BLUE_VISIT}\n`) &&
      late.stdout.includes("\ngo-back routes: 1 visited after the walk\n"),
    evidence(late),
  );
}

// On a load opened at an item (`#start=`, as a visit opens one), a
// listener the copy's page adds before the player's own takes every digit
// key first and stops it, so a visit's pick never lands.
const SWALLOW_DIGITS = `if (location.hash.startsWith("#start=")) {
  window.addEventListener("keydown", (event) => {
    if (!/^[0-9]$/.test(event.key)) return;
    event.preventDefault();
    event.stopImmediatePropagation();
  }, true);
}
`;

async function goBackUnreachable({ check }) {
  const folder = join(scenarioRoot, "checkgame-goback-unreached");
  buildDoorsFolder(folder, ["blue"]);
  writeFileSync(join(folder, "swallow-digits.js"), SWALLOW_DIGITS);
  const index = join(folder, "index.html");
  const html = readFileSync(index, "utf8");
  const at = html.indexOf('<script src="manifest.js">');
  writeFileSync(
    index,
    `${html.slice(0, at)}<script src="swallow-digits.js"></script>\n    ${html.slice(at)}`,
  );
  const run = await checkGame(folder, ["--steps", "all"]);
  const failed = lines(run.stdout).find((line) =>
    line.startsWith("go-back route back of choice blue-sure not shown: "),
  );
  check(
    "a route going back the visit cannot show (its pick swallowed) is reported not shown, its item never shown, exit 3",
    at >= 0 &&
      run.code === 3 &&
      endStep(run.stdout) !== null &&
      run.stdout.includes(`\n${BLUE_VISIT}\n`) &&
      run.stdout.includes(
        `\nvisited ${DOOR_IDS.length - 1} of ${DOOR_IDS.length} items\n1 item read again\ngo-back routes: 0 of 1 visited after the walk\n`,
      ) &&
      failed?.includes('picking row 2 ("Choose again") showed ') === true &&
      run.stdout.includes("\nnever shown: blue-back\n") &&
      run.stdout.includes("\nno console or page errors"),
    { failed: failed ?? null, ...evidence(run) },
  );
}

async function stepsLimit({ check }) {
  const all = await checkGame(demoDir, ["--steps", "all"]);
  const counted = await checkGame(demoDir, ["--steps", "1000"], {
    KINETIC_CHECK_GAME_HEARTBEAT_MS: "20",
  });
  const ended = endStep(all.stdout);
  check(
    "--steps 1000 on the demo stops at the story's end, at the same step as --steps all",
    counted.code === 0 &&
      ended !== null &&
      endStep(counted.stdout) === ended &&
      itemLines(counted.stdout).at(-1)?.id === LAST.id,
    { all: evidence(all), counted: evidence(counted) },
  );
  const beats = lines(counted.stderr).filter((line) =>
    /^check-game: step \d+ of 1,000; \d+ items? seen; on screen: /.test(line),
  );
  check(
    "a --steps N walk's heartbeat names the step out of N",
    beats.length >= 1,
    beats.slice(0, 3),
  );
  const short = await checkGame(demoDir, ["--steps", "3"]);
  check(
    "--steps 3 stops after 3 steps, with the default summary, exit 0",
    short.code === 0 &&
      short.stdout.includes("\nstopped after 3 steps\n") &&
      short.stdout.includes(
        `\nvisited 4 of ${manifest.items.length} items\n`,
      ) &&
      endStep(short.stdout) === null,
    evidence(short),
  );
}

// No branches: no end card (a linear story's all-seen card would only
// repeat "the end"), so the last item ends it.
async function linearCopy({ check }) {
  const folder = demoCopy("checkgame-linear", (copy) => {
    delete copy.branches;
    return copy;
  });
  const run = await checkGame(folder, ["--steps", "all"]);
  const steps = itemLines(run.stdout);
  // A line in parts (fixtures/demo's `pace-parts`) is a step per part:
  // its later parts are the same item again, not the next.
  const shown = steps.filter(
    (s) => !/ part ([2-9]|\d\d+) of \d+$/.test(s.line),
  );
  const inOrder =
    steps.every((s, n) => s.step === n) &&
    shown.every((s, n) => s.id === manifest.items[n].id);
  check(
    "a linear copy stops at its last item: `story ended at step N`, each item in order (a line in parts a step per part), exit 0",
    run.code === 0 &&
      inOrder &&
      shown.length === manifest.items.length &&
      endStep(run.stdout) === steps.length - 1 &&
      run.stdout.includes(
        `\nvisited ${manifest.items.length} of ${manifest.items.length} items\n`,
      ),
    { inOrder, ...evidence(run) },
  );
}

// The outer decision as a pure choice (no continuing route) whose routes
// run to the last item, with no aftermath: Play all routes plays the
// shortest first, route 2, then route 1 and route 3 last, and the decision
// then closes past the region, ending the story on route 3's last item,
// which is not the manifest's last: only the end card says the story has
// ended there.
async function endCardEnd({ check }) {
  const folder = demoCopy("checkgame-pure-choice", (copy) => {
    copy.items = copy.items.filter(
      (it) => it.id !== "after-start" && it.id !== "after-end",
    );
    const outer = copy.branches.find((b) => b.id === "outer");
    delete outer.continuingRoute;
    delete outer.continueAt;
    return copy;
  });
  const run = await checkGame(folder, ["--steps", "all"]);
  const shown = itemLines(run.stdout);
  const count = manifest.items.length - 2;
  check(
    "a story that ends at an end card before the manifest's last item (a pure choice closing on route 3's end) stops there, exit 0",
    run.code === 0 &&
      shown.at(-1)?.id === "route3-end" &&
      endStep(run.stdout) === shown.at(-1).step &&
      run.stdout.includes(`\nvisited ${count} of ${count} items\n`),
    evidence(run),
  );
}

// An item after the last route's end and before the decision's join: in no
// route, and Play all routes joins past it. tools/validate_content.py
// accepts it (route spans need not be contiguous; `continueAt` need only
// come after every route end).
const UNREACHED = {
  id: "aside-unreached",
  type: "text",
  text: "An aside between the last route and the join: no route reaches it.",
};

function unreachedCopy(name) {
  return demoCopy(name, (copy) => {
    const at = copy.items.findIndex((it) => it.id === "route2-end") + 1;
    copy.items.splice(at, 0, UNREACHED);
    return copy;
  });
}

async function unreachedItem({ check }) {
  const folder = unreachedCopy("checkgame-unreached");
  const run = await checkGame(folder, ["--steps", "all"]);
  const count = manifest.items.length + 1;
  check(
    "a copy with an item Play all routes never reaches ends the story, exits 3 and names the item",
    run.code === 3 &&
      itemLines(run.stdout).at(-1)?.id === LAST.id &&
      endStep(run.stdout) !== null &&
      run.stdout.includes(`\nvisited ${count - 1} of ${count} items\n`) &&
      run.stdout.includes(`\nnever shown: ${UNREACHED.id}\n`) &&
      run.stdout.includes("\nno console or page errors"),
    evidence(run),
  );
  const broken = unreachedCopy("checkgame-unreached-missing");
  const missing = item("text-bare");
  rmSync(join(broken, missing.file));
  const failed = await checkGame(broken, ["--steps", "all"]);
  check(
    "the same copy with a picture missing exits 1 (errors win over items never shown), naming the file",
    failed.code === 1 &&
      failed.stdout.includes(`\nnever shown: ${UNREACHED.id}\n`) &&
      lines(failed.stdout).some(
        (line) =>
          line.includes("Failed to load resource") &&
          line.includes(`/checkgame-unreached-missing/${missing.file}`),
      ) &&
      /\n\d+ console or page error\(s\)\n?$/.test(failed.stdout),
    evidence(failed),
  );
}

async function startAndUntil({ check }) {
  const late = item("route1-end");
  const until = await checkGame(demoDir, [
    "--steps",
    "all",
    "--start-at",
    late.id,
    "--until",
    LAST.id,
  ]);
  const shown = itemLines(until.stdout);
  const stop = /^stopped after (\d+) steps?: reached (\S+) \(--until\)$/m.exec(
    until.stdout,
  );
  check(
    "--start-at a late item prints it as step 0, and --until stops when its item first shows, exit 0",
    until.code === 0 &&
      shown[0]?.step === 0 &&
      shown[0].id === late.id &&
      stop !== null &&
      stop[2] === LAST.id &&
      shown.at(-1)?.id === LAST.id &&
      shown.at(-1).step === Number(stop[1]) &&
      shown.filter((s) => s.id === LAST.id).length === 1 &&
      endStep(until.stdout) === null,
    { stop: stop?.[0] ?? null, ...evidence(until) },
  );
  const after = item("after-start");
  const ended = await checkGame(demoDir, [
    "--steps",
    "all",
    "--start-at",
    after.id,
  ]);
  check(
    "a walk from --start-at that reaches the end is not judged for coverage: no list of items never shown, exit 0",
    ended.code === 0 &&
      itemLines(ended.stdout)[0]?.id === after.id &&
      endStep(ended.stdout) === 1 &&
      ended.stdout.includes(
        `\nvisited 2 of ${manifest.items.length} items\n`,
      ) &&
      !ended.stdout.includes("never shown"),
    evidence(ended),
  );
  const first = manifest.items[1];
  const missed = await checkGame(demoDir, [
    "--steps",
    "all",
    "--start-at",
    after.id,
    "--until",
    first.id,
  ]);
  check(
    "--until an item the walk does not reach exits 1, saying so",
    missed.code === 1 &&
      endStep(missed.stdout) === 1 &&
      missed.stdout.includes(`\nnever reached ${first.id} (--until)\n`),
    evidence(missed),
  );
}

async function playerVersion({ check }) {
  const quick = ["--steps", "1", "--no-media-check"];
  const current = await checkGame(demoDir, quick);
  check(
    "the first line names the folder's player version, the repo's VERSION",
    current.code === 0 &&
      lines(current.stdout)[0] ===
        `${engine}: ${resolve(demoDir)} (Kinetic ${kineticVersion})`,
    evidence(current),
  );
  const folder = demoCopy("checkgame-unstamped");
  removeVersionStamp(folder);
  const older = await checkGame(folder, quick);
  check(
    "on a copy whose app.js has no version stamp (an older player) it is `Kinetic unknown`, and the walk still passes",
    older.code === 0 &&
      lines(older.stdout)[0] ===
        `${engine}: ${resolve(folder)} (Kinetic unknown)` &&
      itemLines(older.stdout).length === 2,
    evidence(older),
  );
  const asked = await checkGame(demoDir, ["--version"]);
  check(
    "--version prints `Kinetic <VERSION>` and exits 0, starting no browser",
    asked.code === 0 &&
      asked.stdout === `Kinetic ${kineticVersion}\n` &&
      asked.stderr === "",
    evidence(asked),
  );
}

async function traceFile({ check }) {
  const file = join(scenarioRoot, "checkgame-trace", "walk.jsonl");
  rmSync(dirname(file), { recursive: true, force: true });
  mkdirSync(dirname(file), { recursive: true });
  // Drained every 3 steps, so the walk drains it mid-way many times.
  const run = await checkGame(demoDir, ["--steps", "all", "--trace", file], {
    KINETIC_CHECK_GAME_TRACE_DRAIN_STEPS: "3",
  });
  const written = existsSync(file)
    ? lines(readFileSync(file, "utf8")).map((line) => JSON.parse(line))
    : [];
  // The walk's records, then the visit of Route 3's going back: its
  // `visit` record, then that load's own.
  const mark = written.findIndex((record) => record.kind === "visit");
  const walkRecords = mark < 0 ? written : written.slice(0, mark);
  const visitRecords = mark < 0 ? [] : written.slice(mark + 1);
  // The walk's steps, each item once in a row (a choice opening on the
  // same item is a step of its own).
  const walked = itemLines(run.stdout)
    .map((s) => s.id)
    .filter((id, n, all) => n === 0 || id !== all[n - 1]);
  const traced = walkRecords
    .filter((record) => record.kind === "item")
    .map((record) => record.itemId);
  check(
    "--trace FILE on the whole demo writes one JSON record per line, the walk's first: `n` from 0 with no gap, the item records the walk's own steps in order, an end record last, exit 0",
    run.code === 0 &&
      walkRecords.length > 0 &&
      walkRecords.every((record, n) => record.n === n) &&
      JSON.stringify(traced) === JSON.stringify(walked) &&
      walkRecords.at(-1).kind === "end" &&
      walkRecords.at(-1).itemId === LAST.id,
    { records: written.length, traced, walked, ...evidence(run) },
  );
  const visitShape = visitRecords.map((record) =>
    record.kind === "item" ? record.itemId : `${record.kind}:${record.itemId}`,
  );
  check(
    "then the visit of Route 3's going back: check-game's visit record naming it (no `n`), then that load's records, `n` from 0 again: the red door, its choice, Choose again, the doors offered again",
    mark > 0 &&
      JSON.stringify(written[mark]) ===
        JSON.stringify({
          kind: "visit",
          visit: 1,
          decisionId: "red-confirm",
          routeId: "red-back",
          returnTo: "doors",
          filler: true,
          from: "door-red",
        }) &&
      visitRecords.every((record, n) => record.n === n) &&
      JSON.stringify(visitShape.slice(0, 5)) ===
        JSON.stringify([
          "door-red",
          "choice:door-red",
          "red-back",
          "route3-start",
          "choice:route3-start",
        ]),
    { mark: written[mark] ?? null, visitShape },
  );
  check(
    "the summary says how many records were written to the file and how many dropped",
    run.stdout.includes(
      `\ntrace: ${written.length} records written to ${resolve(file)}, 0 dropped\n`,
    ),
    evidence(run),
  );
  const folder = demoCopy("checkgame-trace-older");
  keepNoTrace(folder, "1.9.1");
  const older = await checkGame(folder, ["--steps", "all", "--trace", file]);
  check(
    "a copy whose player keeps no trace exits 1 before the walk, naming its player and that rebuilding with a current player fixes it",
    older.code === 1 &&
      itemLines(older.stdout).length === 0 &&
      older.stderr.includes(
        "trace: the folder's player (Kinetic 1.9.1) keeps no item trace; rebuilding the folder with a current player fixes this",
      ),
    evidence(older),
  );
  const noFile = await checkGame(demoDir, ["--trace"]);
  const aFolder = await checkGame(demoDir, ["--trace", dirname(file)]);
  check(
    "--trace with no file, or a folder for FILE, exits 2 before any browser starts",
    noFile.code === 2 &&
      noFile.stdout === "" &&
      noFile.stderr.includes("--trace needs a value") &&
      noFile.stderr.includes("[--trace FILE]") &&
      aFolder.code === 2 &&
      aFolder.stdout === "" &&
      aFolder.stderr.includes(`cannot write --trace ${resolve(dirname(file))}`),
    { noFile: evidence(noFile), aFolder: evidence(aFolder) },
  );
}

async function badArguments({ check }) {
  const unknownStart = await checkGame(demoDir, ["--start-at", "no-such-item"]);
  const unknownUntil = await checkGame(demoDir, ["--until", "no-such-item"]);
  const noBrowser = (run) =>
    run.stdout === "" && run.stderr.includes('"no-such-item"');
  check(
    "an id the manifest lacks, for --start-at or --until, exits 2 before any browser starts, naming it",
    unknownStart.code === 2 &&
      noBrowser(unknownStart) &&
      unknownStart.stderr.includes("--start-at") &&
      unknownUntil.code === 2 &&
      noBrowser(unknownUntil) &&
      unknownUntil.stderr.includes("--until"),
    { start: evidence(unknownStart), until: evidence(unknownUntil) },
  );
  const badSteps = await checkGame(demoDir, ["--steps", "lots"]);
  check(
    "a bad --steps exits 2 with the usage line",
    badSteps.code === 2 &&
      badSteps.stdout === "" &&
      badSteps.stderr.includes("usage: node check-game.mjs <game-folder>") &&
      badSteps.stderr.includes("[--steps N|all] [--start-at ID] [--until ID]"),
    evidence(badSteps),
  );
}

// From the fourth Space on, a listener the copy's page adds before the
// player's own takes the key first and stops it.
const SWALLOW_SPACE = `let spaces = 0;
window.addEventListener("keydown", (event) => {
  if (event.key !== " ") return;
  spaces += 1;
  if (spaces > 3) {
    event.preventDefault();
    event.stopImmediatePropagation();
  }
}, true);
`;

async function stuckPlayer({ check }) {
  const folder = demoCopy("checkgame-stuck");
  writeFileSync(join(folder, "swallow-space.js"), SWALLOW_SPACE);
  const index = join(folder, "index.html");
  const html = readFileSync(index, "utf8");
  const at = html.indexOf('<script src="manifest.js">');
  writeFileSync(
    index,
    `${html.slice(0, at)}<script src="swallow-space.js"></script>\n    ${html.slice(at)}`,
  );
  const run = await checkGame(folder, ["--steps", "all"]);
  const held = manifest.items[3];
  const stop =
    /^stopped after (\d+) steps: Space changed nothing (\d+) times in (\d+\.\d) s \(a stuck player\), on screen: (\S+)/m.exec(
      run.stdout,
    );
  check(
    "a player Space no longer moves is stuck: the walk stops after 5 or more unchanged presses over 2 s or more, naming the screen, exit 1",
    at >= 0 &&
      run.code === 1 &&
      stop !== null &&
      Number(stop[2]) >= 5 &&
      Number(stop[3]) >= 2 &&
      stop[4] === held.id &&
      itemLines(run.stdout).at(-1)?.id === held.id &&
      endStep(run.stdout) === null,
    { stop: stop?.[0] ?? null, ...evidence(run) },
  );
}

// Bytes no decoder takes, stable from run to run.
const JUNK = Buffer.from(
  Array.from({ length: 4096 }, (_, n) => (n * 37 + 11) % 251),
);

/** The stdout lines naming a failed load of `file` in the copy `name`. */
/**
 * The reason the one failed-load line for `file` in the copy `name` gives
 * (`not found`, `could not decode`...), or null unless there is exactly
 * one such line, ending in a reason.
 */
const failedReason = (stdout, name, file) => {
  const found = failedLines(stdout, name, file);
  if (found.length !== 1) return null;
  return (
    /^ {2}\[error\] Failed to load resource: file:\/\/\S+ \(([a-z ]+)\)$/.exec(
      found[0],
    )?.[1] ?? null
  );
};

const failedLines = (stdout, name, file) =>
  lines(stdout).filter(
    (line) =>
      line.includes("Failed to load resource") &&
      line.includes(`/${name}/${file}`),
  );

const PROGRESS =
  /^check-game: media check: ([\d,]+) of ([\d,]+) files? checked$/;

async function mediaFailures({ check }) {
  const name = "checkgame-broken-media";
  // The animation slowed so far that the walk never shows a frame after
  // its first, with three more frames: the page is never given these 6
  // files, so the media check after the walk always has them left, as
  // many as the broken files (which a walk slowed by load gives the page
  // time to check in its pauses, leaving the check nothing of its own).
  // checkMedia counts the files it adds as open, so it polls at least
  // once after its first progress and the shortened interval ticks then:
  // the progress check below holds however fast the page answers.
  const anim = item("anim-orbit");
  const later = ["a", "b", "c"].map((n) => `anim-orbit.later-${n}.jpg`);
  const folder = demoCopy(name, (copy) => {
    const slowed = copy.items.find((it) => it.id === anim.id);
    slowed.fps = 0.001;
    slowed.frames = [...slowed.frames, ...later];
    return copy;
  });
  for (const file of later) {
    cpSync(join(folder, anim.frames[1]), join(folder, file));
  }
  // File -> the reason its line should give.
  const expected = {
    [item("text-bare").file]: "not found",
    [item("chain-still").file]: "could not decode",
    [item("floor-clip").file]: "not found",
    [item("video-loops").file]: "could not decode",
    [item("range-a").poster]: "not found",
    [item("video-hold").poster]: "could not decode",
  };
  for (const [file, reason] of Object.entries(expected)) {
    if (reason === "not found") rmSync(join(folder, file));
    else writeFileSync(join(folder, file), JUNK);
  }
  const files = Object.keys(expected);
  const run = await checkGame(folder, ["--steps", "all"], {
    KINETIC_CHECK_GAME_HEARTBEAT_MS: "5",
  });
  const naming = Object.fromEntries(
    files.map((file) => [file, failedReason(run.stdout, name, file)]),
  );
  const errorLines = lines(run.stdout).filter((line) =>
    line.startsWith("  [error]"),
  );
  check(
    "a missing and an undecodable picture, video and poster walked past are each named once, saying not found or could not decode, exit 1",
    run.code === 1 &&
      endStep(run.stdout) !== null &&
      files.every((file) => naming[file] === expected[file]) &&
      errorLines.length === files.length &&
      run.stdout.includes(`\n${files.length} console or page error(s)`),
    { naming, ...evidence(run) },
  );
  const progress = lines(run.stderr)
    .map((line) => PROGRESS.exec(line))
    .filter((m) => m !== null)
    .map((m) => ({
      checked: Number(m[1].replaceAll(",", "")),
      total: Number(m[2].replaceAll(",", "")),
    }));
  check(
    "while the media check runs, a progress line on stderr says how many files are checked out of how many (its interval shortened for the test), never on stdout",
    progress.length >= 1 &&
      progress.every(
        (p, n) =>
          p.total >= files.length &&
          p.checked <= p.total &&
          (n === 0 || p.checked >= progress[n - 1].checked),
      ) &&
      !run.stdout.includes("media check:"),
    { progress: progress.slice(-4), count: progress.length },
  );
}

async function noMediaCheck({ check }) {
  const name = "checkgame-no-media-check";
  const folder = demoCopy(name);
  const badPoster = item("video-hold");
  writeFileSync(join(folder, badPoster.poster), JUNK);
  const skipped = await checkGame(folder, [
    "--steps",
    "all",
    "--no-media-check",
  ]);
  check(
    "--no-media-check on a copy with a broken poster picture walks to the end, says media were not checked, and exits 0 on the walk and the console alone",
    skipped.code === 0 &&
      endStep(skipped.stdout) !== null &&
      skipped.stdout.includes(
        "\nmedia files not checked (--no-media-check)\n",
      ) &&
      failedLines(skipped.stdout, name, badPoster.poster).length === 0 &&
      skipped.stdout.trimEnd().endsWith("no console or page errors"),
    evidence(skipped),
  );
  const checked = await checkGame(folder, ["--steps", "all"]);
  check(
    "the same copy with the media check exits 1, naming the poster",
    checked.code === 1 &&
      failedLines(checked.stdout, name, badPoster.poster).length === 1 &&
      !checked.stdout.includes("not checked"),
    evidence(checked),
  );
}

/** The media summary line's counts, or null when there is none. */
function mediaSummary(stdout) {
  const m =
    /^media: ([\d,]+) files?: ([\d,]+) loaded during the walk, ([\d,]+) checked after it \(([\d,]+) never requested\)$/m.exec(
      stdout,
    );
  if (m === null) return null;
  const [total, loaded, checked, never] = m
    .slice(1)
    .map((n) => Number(n.replaceAll(",", "")));
  return { total, loaded, checked, never, line: m[0] };
}

/**
 * The files `copy`'s items reference, each once (a picture, a video, a
 * poster, every frame, each audio track's script), with the pictures on
 * its choices' routes, which the walk's choice screens show, and how many
 * of them are frames after an animation's first.
 */
function referencedCount(copy) {
  const files = new Set();
  const later = new Set();
  const tracks = copy.audio?.tracks ?? {};
  for (const it of copy.items) {
    for (const file of [it.file, it.poster, ...(it.frames ?? [])]) {
      if (file) files.add(file);
    }
    for (const frame of it.frames?.slice(1) ?? []) later.add(frame);
    const walk = (layers) => {
      for (const layer of layers ?? []) {
        for (const file of [layer.file, ...(layer.frames ?? [])]) {
          if (file) files.add(file);
        }
        walk(layer.layers);
      }
    };
    walk(it.layers);
    // An imageDissolve's mask is a file the media check loads too; the
    // walk may cut its transition, so the player may never request it.
    const steps = Array.isArray(it.transition)
      ? it.transition
      : [it.transition];
    for (const step of steps) {
      if (step?.mask) {
        files.add(step.mask);
        later.add(step.mask);
      }
    }
    const audio = it.audio ?? {};
    for (const id of [
      audio.music,
      audio.voice,
      audio.videoSound?.track,
      ...(audio.ambience ?? []),
      ...(audio.sfx ?? []).map((sfx) => sfx.track),
    ]) {
      if (tracks[id]) files.add(`${tracks[id].file}.js`);
    }
  }
  for (const branch of copy.branches ?? []) {
    for (const route of branch.routes) {
      if (route.picture) files.add(route.picture);
    }
  }
  // Bubble pictures are a CSS border-image, never an <img> the media
  // check sees requested.
  for (const box of Object.values(copy.boxes ?? {})) {
    for (const bubble of Object.values(box.bubbles ?? {})) {
      files.add(bubble.file);
      later.add(bubble.file);
    }
  }
  return { files: files.size, laterFrames: later.size };
}

// The animation's last frame: a walk at check-game's pace moves on before
// the animation cycles to it, so only the check after the walk sees it.
async function brokenFrame({ check }) {
  const name = "checkgame-broken-frame";
  const folder = demoCopy(name);
  const animation = manifest.items.find((it) => it.type === "animation");
  const frame = animation.frames.at(-1);
  writeFileSync(join(folder, frame), JUNK);
  const run = await checkGame(folder, ["--steps", "all"]);
  check(
    "an animation walked past with an undecodable later frame fails the run, naming the frame once, exit 1",
    run.code === 1 &&
      endStep(run.stdout) !== null &&
      failedLines(run.stdout, name, frame).length === 1 &&
      run.stdout.includes("\n1 console or page error(s)"),
    { frame, ...evidence(run) },
  );
}

const AUDIO_HINT =
  "fixtures/audio-demo is missing: build it with .venv/bin/python fixtures/build_audio_demo.py";

// The audio demo: each audio track a walked item names is checked as the
// player reads it, its script (`<file>.js`) decoded; one whose bytes no
// decoder takes fails the run.
async function audioFiles({ check, folders }) {
  if (!folders.audioDemo) {
    check("fixtures/audio-demo is built", false, AUDIO_HINT);
    return;
  }
  const copy = JSON.parse(
    readFileSync(join(audioDemoDir, "manifest.json"), "utf8"),
  );
  const whole = await checkGame(audioDemoDir, ["--steps", "all"]);
  const media = mediaSummary(whole.stdout);
  const referenced = referencedCount(copy);
  check(
    "on the audio demo the summary counts each file its items reference once, each audio track's script among them, exit 0",
    whole.code === 0 &&
      media !== null &&
      media.total === referenced.files &&
      media.loaded + media.checked === media.total,
    { media, referenced, ...evidence(whole) },
  );
  const name = "checkgame-broken-audio";
  const folder = join(scenarioRoot, name);
  rmSync(folder, { recursive: true, force: true });
  cpSync(audioDemoDir, folder, { recursive: true });
  const track = copy.audio.tracks.knock.file;
  const script = `${track}.js`;
  writeFileSync(
    join(folder, script),
    `__kineticAudio(${JSON.stringify(track)},"${JUNK.toString("base64")}");\n`,
  );
  const gone = `${copy.audio.tracks.bell.file}.js`;
  rmSync(join(folder, gone));
  const broken = await checkGame(folder, ["--steps", "all"]);
  const reasons = {
    [script]: failedReason(broken.stdout, name, script),
    [gone]: failedReason(broken.stdout, name, gone),
  };
  check(
    "an audio track's script whose bytes no decoder takes and one missing each fail the run, named once, saying could not decode and not found, exit 1",
    broken.code === 1 &&
      endStep(broken.stdout) !== null &&
      reasons[script] === "could not decode" &&
      reasons[gone] === "not found",
    { reasons, ...evidence(broken) },
  );
}

/** The `span:` line's counts and ends, or null when there is none. */
function spanLine(stdout) {
  const m = /^span: (\d+) of (\d+) items? shown from (\S+) to (\S+)$/m.exec(
    stdout,
  );
  return m === null
    ? null
    : { shown: Number(m[1]), of: Number(m[2]), from: m[3], to: m[4] };
}

async function untilSpans({ check }) {
  const inRoute = await checkGame(demoDir, [
    "--start-at",
    "route1-start",
    "--until",
    "after-start",
  ]);
  check(
    "--start-at route1-start --until after-start reports its span without route 2: 7 of 7 items shown, exit 0",
    inRoute.code === 0 &&
      /^stopped after \d+ steps: reached after-start \(--until\)$/m.test(
        inRoute.stdout,
      ) &&
      inRoute.stdout.includes(
        "\nspan: 7 of 7 items shown from route1-start to after-start\n",
      ) &&
      !inRoute.stdout.includes("not shown in the span"),
    evidence(inRoute),
  );
  const first = manifest.items[1].id;
  const ids = manifest.items.map((it) => it.id);
  // Every item between, Route 3's going back too (visited after the walk).
  const between = ids.indexOf("after-start") - ids.indexOf(first) + 1;
  const mainLine = await checkGame(demoDir, [
    "--start-at",
    first,
    "--until",
    "after-start",
  ]);
  const stop = /^stopped after (\d+) steps: reached after-start/m.exec(
    mainLine.stdout,
  );
  check(
    "--until without --steps walks past 10 steps to its item, and from a main-line start the span is every item between, all shown, exit 0",
    mainLine.code === 0 &&
      stop !== null &&
      Number(stop[1]) > 10 &&
      mainLine.stdout.includes(
        `\nspan: ${between} of ${between} items shown from ${first} to after-start\n`,
      ),
    { between, ...evidence(mainLine) },
  );
  const short = await checkGame(demoDir, [
    "--start-at",
    "route1-start",
    "--until",
    "after-start",
    "--steps",
    "3",
  ]);
  check(
    "an explicit --steps 3 still stops a --until walk short: never reached, no span, exit 1",
    short.code === 1 &&
      short.stdout.includes("\nstopped after 3 steps\n") &&
      short.stdout.includes("\nnever reached after-start (--until)") &&
      spanLine(short.stdout) === null,
    evidence(short),
  );
}

// The copy with an item between route 2's end and the join, which no route
// reaches: a span from a main-line start across it misses it.
async function untilSpanGap({ check }) {
  const folder = unreachedCopy("checkgame-span-gap");
  const run = await checkGame(folder, [
    "--start-at",
    "branch-title",
    "--until",
    "after-start",
  ]);
  const span = spanLine(run.stdout);
  check(
    "a span holding an item no route reaches says how many were shown, names the item and exits 3",
    run.code === 3 &&
      // Route 3's going back counts in the span: its visit shows it.
      span?.shown === 20 &&
      span.of === 21 &&
      run.stdout.includes("\ngo-back routes: 1 visited after the walk\n") &&
      run.stdout.includes(`\nnot shown in the span: ${UNREACHED.id}\n`) &&
      run.stdout.includes("\nno console or page errors"),
    { span, ...evidence(run) },
  );
}

async function symlinks({ check }) {
  const shown = item("text-speech");
  const elsewhere = join(scenarioRoot, "checkgame-link-elsewhere");
  rmSync(elsewhere, { recursive: true, force: true });
  mkdirSync(elsewhere, { recursive: true });
  const out = demoCopy("checkgame-link-out");
  cpSync(join(out, shown.file), join(elsewhere, shown.file));
  rmSync(join(out, shown.file));
  // Absolute: the scenario root may be given as a relative path.
  symlinkSync(resolve(elsewhere, shown.file), join(out, shown.file));
  const inside = demoCopy("checkgame-link-in");
  mkdirSync(join(inside, "real"));
  cpSync(join(inside, shown.file), join(inside, "real", shown.file));
  rmSync(join(inside, shown.file));
  symlinkSync(join("real", shown.file), join(inside, shown.file));

  const outward = await checkGame(out, ["--steps", "all"]);
  const named = lines(outward.stdout).filter((line) =>
    line.startsWith(
      `  [error] 1 symbolic link in this folder points outside it (${shown.file}).`,
    ),
  );
  check(
    "a symbolic link out of the folder fails the run on this engine, exit 1, naming the link once with the fix",
    outward.code === 1 &&
      endStep(outward.stdout) !== null &&
      named.length === 1 &&
      named[0].includes("copy or hard-link the files"),
    { named, ...evidence(outward) },
  );
  const inward = await checkGame(inside, ["--steps", "all"]);
  check(
    "a symbolic link inside the folder passes, exit 0",
    inward.code === 0 &&
      inward.stdout.trimEnd().endsWith("no console or page errors"),
    evidence(inward),
  );
}

// Segments past the item's own range (the stage's time stays inside it,
// at most a frame or a late `timeupdate` past its end), so the first press
// on the item steps the first one; touching, as copied from one timing
// list. range-clip.mp4 and video-chain.mp4 are 2 s long.
const SIX_VIEWS = [1.4, 1.5, 1.6, 1.7, 1.8, 1.9].map((start, n) => ({
  startSeconds: start,
  endSeconds: [1.5, 1.6, 1.7, 1.8, 1.9, 2][n],
}));
const THREE_VIEWS = [
  { startSeconds: 1.4, endSeconds: 1.6 },
  { startSeconds: 1.6, endSeconds: 1.8 },
  { startSeconds: 1.8, endSeconds: 2 },
];

/** The `view n of m` a run's item line ends with, as [n, m], or null. */
const viewOf = (line) => {
  const m = / view (\d+) of (\d+)$/.exec(line);
  return m === null ? null : [Number(m[1]), Number(m[2])];
};

/**
 * Whether `shown` (itemLines) has `id`'s arrival with no view, then its
 * views 1 to `count` on consecutive steps, then `next` (null: nothing
 * after); `{ ok, lines }` with the lines from the arrival on.
 */
function steppedViews(shown, id, count, next) {
  const at = shown.findIndex((s) => s.id === id && viewOf(s.line) === null);
  const run = at < 0 ? [] : shown.slice(at, at + count + 2);
  const views = run.slice(1, count + 1);
  const ok =
    at >= 0 &&
    views.length === count &&
    views.every(
      (s, n) =>
        s.id === id &&
        s.step === run[0].step + n + 1 &&
        viewOf(s.line)?.[0] === n + 1 &&
        viewOf(s.line)?.[1] === count,
    ) &&
    (next === null
      ? run.length === count + 1
      : run[count + 1]?.id === next && viewOf(run[count + 1].line) === null);
  return { ok, lines: run.map((s) => s.line) };
}

async function segmentsAlone({ check }) {
  const folder = demoCopy("checkgame-segments-alone", (copy) => {
    copy.items.find((it) => it.id === "range-a").segments = SIX_VIEWS;
    return copy;
  });
  const run = await checkGame(folder, ["--steps", "all"]);
  const shown = itemLines(run.stdout);
  const views = steppedViews(shown, "range-a", 6, "range-b");
  const count = manifest.items.length;
  const visited = count;
  check(
    "a video item with no lines after it and six segments: the walk prints its six steps, `view 1 of 6` to `view 6 of 6` on consecutive steps, then moves on; no stuck player, the story's end reached, exit 0",
    run.code === 0 &&
      views.ok &&
      endStep(run.stdout) === shown.at(-1)?.step &&
      shown.at(-1)?.id === LAST.id &&
      run.stdout.includes(`\nvisited ${visited} of ${count} items\n`) &&
      !run.stdout.includes("stuck player"),
    { views: views.lines, ...evidence(run) },
  );
}

async function segmentsAfterLines({ check }) {
  const folder = demoCopy("checkgame-segments-lines", (copy) => {
    const chain = copy.items.find((it) => it.id === "video-chain");
    chain.startSeconds = 0;
    chain.endSeconds = 1;
    chain.segments = THREE_VIEWS;
    return copy;
  });
  const run = await checkGame(folder, ["--steps", "all"]);
  const shown = itemLines(run.stdout);
  const views = steppedViews(shown, "video-chain-3", 3, "chain-still");
  const early = shown.some(
    (s) =>
      (s.id === "video-chain" || s.id === "video-chain-2") &&
      viewOf(s.line) !== null,
  );
  check(
    "a video item with lines after it and three segments: the steps come on its last line, `view 1 of 3` to `view 3 of 3`, then the walk moves on to the end, exit 0",
    run.code === 0 &&
      views.ok &&
      !early &&
      endStep(run.stdout) === shown.at(-1)?.step &&
      shown.at(-1)?.id === LAST.id,
    { views: views.lines, ...evidence(run) },
  );
}

async function segmentsAtEnd({ check }) {
  const id = "segments-end";
  const folder = demoCopy("checkgame-segments-end", (copy) => {
    const range = copy.items.find((it) => it.id === "range-a");
    copy.items.push({
      ...structuredClone(range),
      id,
      text: "The last item: a video whose views Space steps.",
      segments: THREE_VIEWS,
    });
    return copy;
  });
  const run = await checkGame(folder, ["--steps", "all"]);
  const shown = itemLines(run.stdout);
  const views = steppedViews(shown, id, 3, null);
  const count = manifest.items.length + 1;
  check(
    "a segment item last in the story is no end while its segments remain: the walk steps all three, then the press past the last ends it with `story ended at step N`, N the step of `view 3 of 3`, exit 0",
    run.code === 0 &&
      views.ok &&
      shown.at(-1)?.id === id &&
      viewOf(shown.at(-1).line)?.[0] === 3 &&
      endStep(run.stdout) === shown.at(-1).step &&
      run.stdout.includes(`\nvisited ${count} of ${count} items\n`),
    { views: views.lines, ...evidence(run) },
  );
}

/** The `TAG fallback lines:` and `TAG stale lines:` summary lines of a run. */
const languageReport = (stdout, tag) => ({
  fallbacks:
    lines(stdout).find((line) => line.startsWith(`${tag} fallback lines: `)) ??
    null,
  stale:
    lines(stdout).find((line) => line.startsWith(`${tag} stale lines: `)) ??
    null,
});

async function languageWalks({ check }) {
  if (!langDemoBuilt) {
    check("the language demo is built", false, LANG_HINT);
    return;
  }
  const folder = langFolder("checkgame");
  const read = (file) => JSON.parse(readFileSync(join(folder, file), "utf8"));
  const base = read("manifest.json");
  const german = read(join("lang", "de.json"));
  const lineOf = (id) => base.items.find((it) => it.id === id).text;
  const quick = ["--no-media-check"];

  const de = await checkGame(folder, ["--lang", "de", "--steps", "all"]);
  const shown = itemLines(de.stdout);
  const deReport = languageReport(de.stdout, "de");
  // Every line is met, Route 3's going back on its visit after the walk.
  const met = base.items.filter((it) => it.text).length;
  check(
    "--lang de --steps all walks the language demo to its end, the first line ending `, language de`, exit 0",
    de.code === 0 &&
      lines(de.stdout)[0] ===
        `${engine}: ${resolve(folder)} (Kinetic ${kineticVersion}), language de` &&
      endStep(de.stdout) === shown.at(-1)?.step &&
      de.stdout.includes(
        `\nvisited ${base.items.length} of ${base.items.length} items\n`,
      ),
    evidence(de),
  );
  const startsWith = (id, text) =>
    shown.some((s) => s.id === id && s.line.includes(`"${text.slice(0, 20)}`));
  check(
    "its steps show the German lines, and floor-2, which German lacks, in English",
    startsWith("intro-title", german.items["intro-title"].text) &&
      startsWith("text-thought", german.items["text-thought"].text) &&
      startsWith("floor-2", lineOf("floor-2")) &&
      !startsWith("intro-title", lineOf("intro-title")),
    shown.map((s) => s.line).slice(0, 4),
  );
  check(
    "the summary reports floor-2 as the one fallback and text-thought as the one stale line met",
    deReport.fallbacks ===
      `de fallback lines: 1 of ${met} met (no translation, the base text shown): floor-2` &&
      deReport.stale ===
        `de stale lines: 1 of ${met} met (translated from an older base text): text-thought`,
    { ...deReport, met },
  );

  const ja = await checkGame(folder, [
    "--lang",
    "ja",
    "--steps",
    "3",
    ...quick,
  ]);
  check(
    "--lang ja reports no fallbacks and no stale lines among the lines it met, exit 0",
    ja.code === 0 &&
      lines(ja.stdout)[0].endsWith(", language ja") &&
      languageReport(ja.stdout, "ja").fallbacks ===
        "ja fallback lines: none of 4 met (no translation, the base text shown)" &&
      languageReport(ja.stdout, "ja").stale ===
        "ja stale lines: none of 4 met (translated from an older base text)",
    evidence(ja),
  );

  const en = await checkGame(folder, [
    "--lang",
    "en",
    "--steps",
    "1",
    ...quick,
  ]);
  const plain = await checkGame(folder, ["--steps", "1", ...quick]);
  check(
    "--lang en, the base, says there is nothing to check; without --lang there are no language lines and the first line is as before",
    en.code === 0 &&
      lines(en.stdout)[0].endsWith(", language en") &&
      en.stdout.includes(
        "\nlanguage en: the game's own, no translation to check\n",
      ) &&
      itemLines(en.stdout)[0]?.line.includes(
        lineOf("intro-title").slice(0, 20),
      ) &&
      plain.code === 0 &&
      lines(plain.stdout)[0] ===
        `${engine}: ${resolve(folder)} (Kinetic ${kineticVersion})` &&
      !/language|fallback lines|stale lines/.test(
        lines(plain.stdout).slice(1).join("\n"),
      ),
    { en: evidence(en), plain: evidence(plain) },
  );

  const unknown = await checkGame(folder, ["--lang", "xx"]);
  check(
    "a tag the game lacks exits 2 before any browser starts, naming the languages it offers",
    unknown.code === 2 &&
      unknown.stdout === "" &&
      unknown.stderr.includes(
        'this game has no language "xx" (--lang); it offers en, de, ja, ar',
      ),
    evidence(unknown),
  );

  const broken = langFolder("checkgame-nofile");
  rmSync(join(broken, "lang", "de.js"));
  const lost = await checkGame(broken, [
    "--lang",
    "de",
    "--steps",
    "1",
    ...quick,
  ]);
  check(
    "a copy whose German script is gone opens in English, which fails the run (exit 1), saying so",
    lost.code === 1 && lost.stderr.includes("opened in en, not de"),
    evidence(lost),
  );
}

// A line too long for the demo's screen (the band grows upward, so it runs
// off the top) and one with a word too long to wrap (it runs out of its
// column, sideways): each warned of once, below its step; exit 0.
async function overflowingLines({ check }) {
  const folder = demoCopy("checkgame-overflow", (copy) => {
    for (const it of copy.items) {
      if (it.id === "text-thought") {
        it.text = Array(120).fill("A line far too long to fit.").join(" ");
      }
      if (it.id === "text-narration") it.text = `Then ${"W".repeat(300)}`;
    }
    return copy;
  });
  const run = await checkGame(folder, [
    "--until",
    "text-bare",
    "--no-media-check",
  ]);
  const out = lines(run.stdout);
  const warned = (id) =>
    out.filter((line) => line.startsWith(`warning: ${id}: `));
  const below = (id) => {
    const at = out.findIndex((line) => line.startsWith(`warning: ${id}: `));
    return at > 0 && new RegExp(`^ {2}\\d+: ${id} `).test(out[at - 1]);
  };
  const [top] = warned("text-thought");
  const [wide] = warned("text-narration");
  check(
    "a line too long for the screen warns once, below its step, that it runs above the screen at 960 x 540",
    warned("text-thought").length === 1 &&
      below("text-thought") &&
      /^warning: text-thought: its line overflows at 960 x 540: \d+ px above the screen$/.test(
        top,
      ),
    evidence(run),
  );
  check(
    "a word too long to wrap warns once that the line is wider than its column",
    warned("text-narration").length === 1 &&
      below("text-narration") &&
      /\d+ px wider than its column \(a word too long to wrap\)$/.test(wide),
    { wide },
  );
  check(
    "only those lines warn, the summary names both, and the exit code stays 0",
    run.code === 0 &&
      out.filter((line) => line.startsWith("warning: ")).length === 2 &&
      out.includes(
        "line overflow at 960 x 540: 2 lines: text-thought, text-narration",
      ),
    evidence(run),
  );
}

// Lines in a text box (docs/plan.md Phase 64 item 10) are judged against
// their box, not the screen: a line taller than its small box warns that
// it runs above the box, naming it; a short line in the same box, which
// the walk reads as any line, does not.
async function boxedOverflow({ check }) {
  const folder = demoCopy("checkgame-boxes", (copy) => {
    copy.boxes = {
      note: { x: 80, y: 60, width: 300, height: 60, size: 18, history: true },
    };
    for (const it of copy.items) {
      if (it.id === "text-thought") {
        it.text = Array(6).fill("A line taller than its box.").join(" ");
        it.box = "note";
      }
      if (it.id === "text-narration") {
        it.text = "Short.";
        it.box = "note";
      }
    }
    return copy;
  });
  const run = await checkGame(folder, [
    "--until",
    "text-bare",
    "--no-media-check",
  ]);
  const out = lines(run.stdout);
  const warnings = out.filter((line) => line.startsWith("warning: "));
  check(
    "a line taller than its text box warns once that it runs above its box, naming the box; the short line in the box does not; exit 0",
    run.code === 0 &&
      warnings.length === 1 &&
      /^warning: text-thought: its line overflows at 960 x 540: \d+ px above its box 'note'$/.test(
        warnings[0],
      ) &&
      out.includes("line overflow at 960 x 540: 1 line: text-thought") &&
      itemLines(run.stdout).some((l) => l.id === "text-narration"),
    evidence(run),
  );
}

// How long a process may live on after its last line once its browser is
// closed.
const EXIT_AFTER_CLOSE_MS = 500;

/**
 * Runs node with `args`; resolves with `{ code, stdout, stderr, after }`,
 * `after` the ms from the stdout chunk ending in `last` to the exit (null
 * if no chunk did).
 */
function timeExit(args, last) {
  return new Promise((done) => {
    const child = spawn(process.execPath, args, { cwd: playerDir });
    let stdout = "";
    let stderr = "";
    let printed = null;
    child.stdout.on("data", (chunk) => {
      stdout += chunk;
      if (stdout.trimEnd().endsWith(last)) printed = performance.now();
    });
    child.stderr.on("data", (chunk) => {
      stderr += chunk;
    });
    child.on("exit", (code) => {
      const after =
        printed === null ? null : Math.round(performance.now() - printed);
      done({ code, stdout, stderr, after });
    });
  });
}

// A child opening the demo through the testing library on the run's engine
// and closing it, then check-game.mjs itself: each exits promptly once its
// browser is closed, with no timer of the close holding it up.
async function exitAfterClose({ check }) {
  const library = pathToFileURL(
    join(playerDir, "scripts", "testing", "kinetic.mjs"),
  ).href;
  const script = `import { openGame } from ${JSON.stringify(library)};
const game = await openGame(${JSON.stringify(demoDir)}, { engine: ${JSON.stringify(engine)}, log: null });
await game.close();
console.log("closed");`;
  const opened = await timeExit(
    ["--input-type=module", "-e", script],
    "closed",
  );
  check(
    `a process that opens the demo through openGame and closes it exits within ${EXIT_AFTER_CLOSE_MS} ms of closing`,
    opened.code === 0 &&
      opened.after !== null &&
      opened.after < EXIT_AFTER_CLOSE_MS,
    {
      code: opened.code,
      after: opened.after,
      stderr: lines(opened.stderr).slice(-6),
    },
  );
  const run = await timeExit(
    [
      CHECK_GAME,
      demoDir,
      "--engine",
      engine,
      "--steps",
      "1",
      "--no-media-check",
    ],
    "no console or page errors",
  );
  check(
    `check-game.mjs exits within ${EXIT_AFTER_CLOSE_MS} ms of its last line`,
    run.code === 0 && run.after !== null && run.after < EXIT_AFTER_CLOSE_MS,
    { after: run.after, ...evidence({ ...run, ms: null }) },
  );
}

// A key request the adapter gives up on at once, though the driver gets
// it and delivers it: the retry must find the key already received.
async function driverTimeoutRetried({ check }) {
  const args = ["--steps", "all", "--no-media-check"];
  const [plain, late] = await Promise.all([
    checkGame(demoDir, args),
    checkGame(demoDir, args, { KINETIC_TEST_DRIVER_TIMEOUT: "key:15" }),
  ]);
  const notes = lines(late.stderr).filter((line) =>
    line.startsWith("WebKit driver: key timed out; "),
  );
  const steps = (run) => itemLines(run.stdout).map((s) => s.line);
  check(
    "a key the driver delivers after its request timed out is not sent again (the note on stderr says so), and the walk is step for step a walk with no timeout, exit 0",
    plain.code === 0 &&
      late.code === 0 &&
      notes.length === 1 &&
      /the page received its key(down|up) late, so it was not sent again$/.test(
        notes[0],
      ) &&
      JSON.stringify(steps(late)) === JSON.stringify(steps(plain)) &&
      endStep(late.stdout) === endStep(plain.stdout) &&
      endStep(late.stdout) !== null,
    { notes, plain: evidence(plain), late: evidence(late) },
  );
}

// A driver that stops answering from a key on: the press, its retry and
// every later request time out.
async function driverTimeoutTwice({ check }) {
  const file = join(scenarioRoot, "checkgame-driver-timeout", "walk.jsonl");
  rmSync(dirname(file), { recursive: true, force: true });
  mkdirSync(dirname(file), { recursive: true });
  const run = await checkGame(demoDir, ["--steps", "all", "--trace", file], {
    KINETIC_TEST_DRIVER_TIMEOUT: "key:15+",
    KINETIC_CHECK_GAME_TRACE_DRAIN_STEPS: "3",
  });
  const shown = itemLines(run.stdout);
  const last = shown.at(-1);
  const stop =
    /^the walk stopped: WebKit driver timed out twice at item (\S+) \(step (\d+)\); resume with --start-at (\S+)\n {2}(.*)$/m.exec(
      run.stdout,
    );
  const fileFrom = file.replace(/\.jsonl$/, `-from-${last?.id}.jsonl`);
  check(
    "a driver that stops answering ends the walk, exit 1: `the walk stopped: WebKit driver timed out twice at item <id> (step N); resume with --start-at <id>`, <id> the last item shown, then the command that resumes there",
    run.code === 1 &&
      stop !== null &&
      stop[1] === last?.id &&
      stop[3] === last.id &&
      Number(stop[2]) >= last.step &&
      stop[4] ===
        `kinetic check ${demoDir} --engine webkit --steps all --start-at ${last.id} --trace ${fileFrom}` &&
      run.stderr.includes(
        "WebKit driver timed out twice (key timed out, then eval timed out)",
      ) &&
      !run.stdout.includes("visit 1 of"),
    { stop: stop?.slice(1) ?? null, last, ...evidence(run) },
  );
  const written = existsSync(file)
    ? lines(readFileSync(file, "utf8")).map((line) => JSON.parse(line))
    : [];
  const partial =
    /^trace: (\d+) records? written to (.+), 0 dropped; partial: the records after step (\d+) were not read \(WebKit driver timed out twice \(eval timed out, then eval timed out\)\)$/m.exec(
      run.stdout,
    );
  check(
    "the --trace file keeps the records drained before the driver stopped, `n` from 0 with no gap, and the summary says it is partial and after which step",
    written.length > 0 &&
      written.every((record, n) => record.n === n) &&
      partial !== null &&
      Number(partial[1]) === written.length &&
      partial[2] === resolve(file) &&
      Number(partial[3]) >= 3,
    {
      records: written.length,
      partial: partial?.[0] ?? null,
      ...evidence(run),
    },
  );
  const mediaLine = lines(run.stderr).filter((line) =>
    line.startsWith("check-game: media check: "),
  );
  check(
    "the media check after the stop fails saying what failed, `check-game: media check: WebKit driver: ... timed out`, and the run still exits 1",
    run.code === 1 &&
      mediaLine.length === 1 &&
      /^check-game: media check: WebKit driver: \w+ timed out$/.test(
        mediaLine[0],
      ) &&
      !lines(run.stderr).some((line) =>
        /^WebKit driver: \w+ timed out$/.test(line),
      ),
    { mediaLine, ...evidence(run) },
  );
}

/** A --trace file's lines, parsed. */
const traceLines = (file) =>
  existsSync(file)
    ? lines(readFileSync(file, "utf8")).map((line) => JSON.parse(line))
    : [];

/**
 * Whether the trace records `written` (check-game's visit records among
 * them) number each page load's records from 0 with no gap: the walk's,
 * then each visit's after its visit record.
 */
const contiguous = (written) => {
  let n = 0;
  for (const record of written) {
    if (record.kind === "visit") n = 0;
    else if (record.n !== n++) return false;
  }
  return true;
};

// A trace drain the adapter gives up on at once, though the driver runs it
// in the page (docs/plan.md Phase 64 item 6b): the drain read again must
// return the records the late one saw, so the file has no gap in `n`.
async function drainTimeoutRetried({ check }) {
  const dir = join(scenarioRoot, "checkgame-drain-timeout");
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  const plainFile = join(dir, "plain.jsonl");
  const lateFile = join(dir, "late.jsonl");
  const args = ["--steps", "all", "--no-media-check", "--trace"];
  const every = { KINETIC_CHECK_GAME_TRACE_DRAIN_STEPS: "3" };
  const [plain, late] = await Promise.all([
    checkGame(demoDir, [...args, plainFile], every),
    checkGame(demoDir, [...args, lateFile], {
      ...every,
      KINETIC_TEST_DRIVER_TIMEOUT: "drain:3",
    }),
  ]);
  const notes = lines(late.stderr).filter((line) =>
    line.startsWith("WebKit driver: eval timed out; "),
  );
  const shape = (written) =>
    written.map((record) =>
      record.kind === "visit"
        ? `visit ${record.routeId}`
        : `${record.n} ${record.kind} ${record.itemId}`,
    );
  const [plainWritten, lateWritten] = [
    traceLines(plainFile),
    traceLines(lateFile),
  ];
  const summary = (run) =>
    /^trace: (\d+) records? written to .+, 0 dropped$/m.exec(run.stdout)?.[1];
  check(
    "a trace drain the driver runs after its request timed out is read again (the note on stderr says so), and the file has every record once, `n` with no gap, as a run with no timeout writes it, exit 0",
    plain.code === 0 &&
      late.code === 0 &&
      notes.length === 1 &&
      notes[0] === "WebKit driver: eval timed out; reading the page again" &&
      lateWritten.length > 6 &&
      contiguous(lateWritten) &&
      JSON.stringify(shape(lateWritten)) ===
        JSON.stringify(shape(plainWritten)) &&
      summary(late) === String(lateWritten.length) &&
      endStep(late.stdout) === endStep(plain.stdout),
    {
      notes,
      records: { plain: plainWritten.length, late: lateWritten.length },
      late: evidence(late),
    },
  );
}

/**
 * Writes the whole-routes story to `dir`, on a copy of the demo's player
 * and pictures: a door whose two routes go on into one shared hall of four
 * pictures, then two overlapping choices (what to pack, which hat), the
 * first tested at a gate and the second, past it, at an inn.
 */
export function buildWholeFolder(dir) {
  rmSync(dir, { recursive: true, force: true });
  cpSync(demoDir, dir, { recursive: true });
  const line = (id) => ({ id, type: "text", text: `Line ${id}.` });
  const picture = (id, file) => ({ ...line(id), type: "image", file });
  const route = (id, item, extra = {}) => ({
    id,
    label: `Route ${id}`,
    start: item,
    end: item,
    ...extra,
  });
  const json = JSON.stringify({
    schemaVersion: 1,
    storyId: "kinetic-whole-check",
    title: "Kinetic whole routes",
    width: 960,
    height: 540,
    items: [
      line("open"),
      line("door"),
      line("door-oak"),
      line("door-iron"),
      picture("hall-1", "door-red.jpg"),
      picture("hall-2", "door-blue.jpg"),
      picture("hall-3", "door-red.jpg"),
      picture("hall-4", "door-blue.jpg"),
      ...WHOLE_REST.map(line),
    ],
    branches: [
      {
        id: "door",
        after: "door",
        prompt: "Which door?",
        routes: [
          route("oak", "door-oak", { result: "continue", then: "hall" }),
          route("iron", "door-iron", { then: "hall" }),
        ],
        shared: [
          { id: "hall", start: "hall-1", end: "hall-4", result: "continue" },
        ],
        continuingRoute: "iron",
        continueAt: "bag",
      },
      {
        id: "bag",
        after: "bag",
        prompt: "What do you pack?",
        routes: [
          route("map", "bag-map", { result: "continue" }),
          route("lamp", "bag-lamp"),
        ],
        continuingRoute: "lamp",
        continueAt: "road",
      },
      {
        id: "hat",
        after: "hat",
        prompt: "Which hat?",
        routes: [
          route("red", "hat-red", { result: "continue" }),
          route("blue", "hat-blue"),
        ],
        continuingRoute: "blue",
        continueAt: "lane",
      },
      {
        id: "gate",
        after: "gate",
        prompt: "At the gate?",
        follows: "bag",
        routes: [
          route("by-map", "gate-map", { result: "continue", when: ["map"] }),
          route("by-lamp", "gate-lamp", { when: ["lamp"] }),
        ],
        continuingRoute: "by-lamp",
        continueAt: "hill",
      },
      {
        id: "inn",
        after: "inn",
        prompt: "At the inn?",
        follows: "hat",
        routes: [
          route("in-red", "inn-red", { result: "continue", when: ["red"] }),
          route("in-blue", "inn-blue", { when: ["blue"] }),
        ],
        continuingRoute: "in-blue",
        continueAt: "close",
      },
    ],
  });
  writeFileSync(join(dir, "manifest.json"), json);
  writeFileSync(
    join(dir, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
}

const WHOLE_REST = [
  ...["bag", "bag-map", "bag-lamp", "road"],
  ...["hat", "hat-red", "hat-blue", "lane"],
  ...["gate", "gate-map", "gate-lamp", "hill"],
  ...["inn", "inn-red", "inn-blue", "close", "end"],
];
const WHOLE_COUNT = 8 + WHOLE_REST.length;

/** The walk from the bag on, an item with its choice open as `id?`. */
const WHOLE_WALK = [
  ...["bag", "bag?", "bag-map", "road", "hat", "hat?", "hat-red", "lane"],
  ...["gate", "gate-map", "bag?", "bag-lamp", "gate", "gate-lamp", "hill"],
  ...["inn", "inn-red", "hat?", "hat-blue", "inn", "inn-blue"],
  ...["close", "end"],
];
const wholeSteps = (stdout) =>
  itemLines(stdout).map(
    (s) => `${s.id}${s.line.includes(" with the choice ") ? "?" : ""}`,
  );
const WHOLE_LINE =
  "went back for a choice's next route 2 times, jumped to another part of the story 2 times, 2 items read again";

async function wholeRoutes({ check }) {
  const folder = join(scenarioRoot, "checkgame-whole");
  buildWholeFolder(folder);
  const run = await checkGame(folder, ["--steps", "all"]);
  const steps = wholeSteps(run.stdout);
  const halls = steps.filter((id) => id.startsWith("hall-"));
  check(
    "the player's own skip through a scene read already runs its course: the shared hall's pictures are read once, not again on the second route",
    ["hall-1", "hall-2", "hall-3"].every(
      (id) => halls.filter((other) => other === id).length === 1,
    ) && steps.includes("door-iron"),
    steps,
  );
  check(
    "--steps all with two overlapping choices reads each route whole, every item visited, and the summary counts the times it went back, the other jumps and the lead-ins read again, exit 0",
    run.code === 0 &&
      JSON.stringify(steps.slice(steps.indexOf("bag"))) ===
        JSON.stringify(WHOLE_WALK) &&
      run.stdout.includes(
        `\nvisited ${WHOLE_COUNT} of ${WHOLE_COUNT} items\n${WHOLE_LINE}\n`,
      ) &&
      !run.stdout.includes("never shown"),
    { steps, ...evidence(run) },
  );
}

async function wholeRoutesPart({ check }) {
  const folder = join(scenarioRoot, "checkgame-whole-part");
  buildWholeFolder(folder);
  const until = await checkGame(folder, ["--until", "hill"]);
  check(
    "an --until past one choice's last effect and before the other's leaves the other's later routes out of the span, exit 0",
    until.code === 0 &&
      /\nspan: (\d+) of \1 items shown from open to hill\n/.test(
        until.stdout,
      ) &&
      !until.stdout.includes("not shown in the span"),
    evidence(until),
  );
  const inside = await checkGame(folder, [
    "--start-at",
    "bag-map",
    "--steps",
    "all",
  ]);
  check(
    "a --start-at inside a followed choice's route goes back for its other route, exit 0",
    inside.code === 0 &&
      JSON.stringify(wholeSteps(inside.stdout)) ===
        JSON.stringify(WHOLE_WALK.slice(2)),
    { steps: wholeSteps(inside.stdout), ...evidence(inside) },
  );
}

/**
 * What a run printed, less the lines saying a page died and those naming
 * its memory and trace file; of the media line, the count of files (those
 * a dead page loaded are checked after the walk).
 */
const DIED = /^the page died at step /;
const withoutDeaths = (stdout) =>
  lines(stdout)
    .filter((line) => !DIED.test(line) && !/^(page memory|trace): /.test(line))
    .map((line) => line.replace(/^(media: \d+ files): .*/, "$1"));
const readTraceFile = (file) =>
  lines(readFileSync(file, "utf8")).map((line) => JSON.parse(line));

async function pageDies({ check }) {
  const dir = join(scenarioRoot, "checkgame-page-dies");
  rmSync(dir, { recursive: true, force: true });
  const folder = join(dir, "game");
  mkdirSync(dir, { recursive: true });
  buildWholeFolder(folder);
  const walk = (name, env, args = []) =>
    checkGame(
      folder,
      ["--steps", "all", "--trace", join(dir, `${name}.jsonl`), ...args],
      { KINETIC_CHECK_GAME_KEEP_STEPS: "3", ...env },
    );
  const plain = await walk("plain", {});
  // Two keys a press: one death on the first route of both choices, one
  // on the way back for the second.
  const died = await walk("died", { KINETIC_TEST_PAGE_DEATH: "key:41,63" });
  const said = lines(died.stdout).filter((line) => DIED.test(line));
  check(
    "a page that dies twice on a followed route is opened again each time, said once per death, and the walk is step for step a walk with no death, exit 0",
    plain.code === 0 &&
      died.code === 0 &&
      said.length === 2 &&
      JSON.stringify(withoutDeaths(died.stdout)) ===
        JSON.stringify(withoutDeaths(plain.stdout)),
    { said, plain: evidence(plain), died: evidence(died) },
  );
  const plainTrace = readTraceFile(join(dir, "plain.jsonl"));
  const diedTrace = readTraceFile(join(dir, "died.jsonl"));
  check(
    "its --trace file is record for record that of the walk with no death: no gap, no repeat",
    plainTrace.length > 0 &&
      JSON.stringify(diedTrace) === JSON.stringify(plainTrace),
    {
      plain: plainTrace.length,
      died: diedTrace.map((r) => `${r.n}:${r.kind}:${r.itemId}:${r.arrival}`),
    },
  );
  const inside = await walk("inside", { KINETIC_TEST_PAGE_DEATH: "key:25" }, [
    "--start-at",
    "bag-map",
  ]);
  check(
    "a page that dies on a walk from --start-at goes on from where it was, not from the start again",
    inside.code === 0 &&
      lines(inside.stdout).filter((line) => DIED.test(line)).length === 1 &&
      JSON.stringify(wholeSteps(inside.stdout)) ===
        JSON.stringify(WHOLE_WALK.slice(2)),
    { steps: wholeSteps(inside.stdout), ...evidence(inside) },
  );
}

async function pageDiesAgain({ check }) {
  const dir = join(scenarioRoot, "checkgame-page-dies-again");
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  const folder = join(dir, "game");
  buildWholeFolder(folder);
  const file = join(dir, "walk.jsonl");
  const run = await checkGame(folder, ["--steps", "all", "--trace", file], {
    KINETIC_CHECK_GAME_KEEP_STEPS: "3",
    KINETIC_TEST_PAGE_DEATH: "key:41+",
  });
  const stop =
    /^the walk stopped: the page died again at item (\S+) \(step (\d+)\) with no step gained; resume with --start-at (\S+)$/m.exec(
      run.stdout,
    );
  const last = itemLines(run.stdout).at(-1);
  check(
    "a page that dies again with no step gained ends the walk, exit 1, naming the last item shown and where to resume: it never loops",
    run.code === 1 &&
      stop !== null &&
      stop[1] === last?.id &&
      stop[3] === last?.id &&
      Number(stop[2]) === last?.step &&
      lines(run.stdout).filter((line) => DIED.test(line)).length === 1 &&
      run.ms < 30000,
    { stop: stop?.[0] ?? null, last, ...evidence(run) },
  );
  const records = readTraceFile(file);
  check(
    "the --trace file keeps the records up to the last safe place, `n` from 0 with no gap",
    records.length > 0 && records.every((record, n) => record.n === n),
    { records: records.length },
  );
}

// The page dies on the visit after the doors story's walk.
async function pageDiesOnVisit({ check }) {
  const dir = join(scenarioRoot, "checkgame-page-dies-visit");
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  const folder = join(dir, "game");
  buildDoorsFolder(folder, ["blue"]);
  const walk = (name, env) =>
    checkGame(
      folder,
      ["--steps", "all", "--trace", join(dir, `${name}.jsonl`)],
      env,
    );
  const plain = await walk("plain", {});
  const presses = endStep(plain.stdout) + 1;
  // The walk's presses, one more that changes nothing at the end, then the
  // keys that close the visit's Esc screen, its Space and its pick.
  const died = await walk("died", {
    KINETIC_TEST_PAGE_DEATH: `key:${2 * presses + 5}`,
  });
  const said = lines(died.stdout).filter((line) =>
    line.startsWith("the page died"),
  );
  check(
    "a page that dies on the visit of a route going back is opened again and the visit begun again: its route shown, the --trace file that of a run with no death, exit 0",
    plain.code === 0 &&
      died.code === 0 &&
      JSON.stringify(said) ===
        JSON.stringify([
          "the page died on visit 1: going on with it in a new page",
        ]) &&
      died.stdout.includes("\ngo-back routes: 1 visited after the walk\n") &&
      JSON.stringify(readTraceFile(join(dir, "died.jsonl"))) ===
        JSON.stringify(readTraceFile(join(dir, "plain.jsonl"))),
    { said, ...evidence(died) },
  );
}
