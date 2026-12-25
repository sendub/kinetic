// check-game.mjs's decisions (docs/plan.md Phase 46, item 5), apart from
// the browser so they can be tested on made-up steps and times
// (walk.test.mjs): its arguments, when a walk stops (the story's end, a
// stuck player, `--steps`, the `--steps all` cap, `--until`), the lines it
// prints after the walk (with `--trace`, docs/plan.md Phase 54, item 2,
// the trace summary line), the media check's progress line, its exit code
// and, with `--lang` (docs/plan.md Phase 56, item 10), the language checks;
// and the visits of routes going back after the walk (docs/plan.md Phase
// 64, item 5): which routes, and each visit's steps. check-game.mjs opens
// the game, presses Space and hands each step's current() reading to the
// walk, and each visit's to its visit.
import { createHash } from "node:crypto";
import { isTimedItem, summary } from "./kinetic.mjs";

// Away from the story's end, Space changing nothing STUCK_PRESSES times
// running, over at least STUCK_MS since the screen first showed, is a
// stuck player.
export const STUCK_PRESSES = 5;
export const STUCK_MS = 2000;
// The summary names at most this many items never shown (in the whole
// game, or in a --until span).
const NEVER_SHOWN_NAMED = 10;

export const USAGE =
  "usage: node check-game.mjs <game-folder> [--engine webkit|chrome|auto] [--steps N|all] [--start-at ID] [--until ID] [--no-media-check] [--trace FILE] [--lang TAG] [--http | --url URL]\n       node check-game.mjs --version";

/**
 * check-game's first line: the engine, the folder and the folder's player
 * version (`version`, null for an older player's app.js with no stamp),
 * then, for a `--lang` walk, the game language shown (`language`), and for
 * an `--http` walk the page's address (`served`).
 */
export const headerLine = (
  engine,
  folder,
  version,
  language = null,
  served = null,
) =>
  `${engine}: ${folder} (Kinetic ${version ?? "unknown"})${language === null ? "" : `, language ${language}`}${served === null ? "" : `, over HTTP at ${served}`}`;

/**
 * The presses `--steps all` makes at most: twice the manifest's item count,
 * segment count and part count (segmentCount and partCount: each segment
 * step, and each Space that shows a part of a line, is a press of its own),
 * plus `again`, what going back can read again (againAllowance), plus
 * 1,000.
 */
export const capFor = (itemCount, segments = 0, parts = 0, again = 0) =>
  2 * (itemCount + segments + parts) + again + 1000;

const listOf = (value) => (Array.isArray(value) ? value : []);
/** Each item id's first index among the manifest's items. */
function indexesOf(manifest) {
  const index = new Map();
  listOf(manifest?.items).forEach((it, n) => {
    if (!index.has(it?.id)) index.set(it?.id, n);
  });
  return index;
}

/**
 * The presses a walk of `manifest` with Play all routes on can take beyond
 * twice its items (docs/content-format.md "Whole routes"): two for every
 * route, the choice's screen that comes back for it and the item that
 * leads into it; and two for each item of a `between` scene each time the
 * scene is read after the first (once fewer than its choice has routes).
 */
export function againAllowance(manifest) {
  const index = indexesOf(manifest);
  let presses = 0;
  for (const branch of listOf(manifest?.branches)) {
    const routes = listOf(branch?.routes).length;
    presses += 2 * routes;
    for (const span of listOf(branch?.shared)) {
      const first = index.get(span?.start);
      const last = index.get(span?.end);
      if (span?.between === true && first <= last)
        presses += 2 * (last - first + 1) * Math.max(0, routes - 2);
    }
  }
  return presses;
}

/**
 * At least how many more presses than lines the lines of `items` (the
 * manifest's) take to read in parts (docs/content-format.md "Text tags"):
 * one for each `{w}`, `{w=N}`, `{p}` or `{p=N}` in an item's text, which
 * counts every press a part can take and more (a pause the player folds
 * into another counts too). Language files are not read: a translation's
 * own parts beyond the manifest's fall in the cap's slack.
 */
export const partCount = (items) =>
  (Array.isArray(items) ? items : []).reduce(
    (sum, it) =>
      sum +
      (typeof it?.text === "string"
        ? (it.text.match(/\{[wp](?:=[^}]*)?\}/g)?.length ?? 0)
        : 0),
    0,
  );

/**
 * How many video segments `items` (the manifest's) carry in all
 * (docs/content-format.md "Video segments"); a `segments` that is not an
 * array counts none.
 */
export const segmentCount = (items) =>
  (Array.isArray(items) ? items : []).reduce(
    (sum, it) => sum + (Array.isArray(it?.segments) ? it.segments.length : 0),
    0,
  );

const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const grouped = (n) => n.toLocaleString("en-US");
// Up to NEVER_SHOWN_NAMED ids, then how many more.
const namedIds = (ids) => {
  const more = ids.length - NEVER_SHOWN_NAMED;
  return `${ids.slice(0, NEVER_SHOWN_NAMED).join(", ")}${more > 0 ? ` and ${more} more` : ""}`;
};

/** A reading's `passed` ids (current()), [] for a reading without them. */
const passedIds = (now) => (Array.isArray(now?.passed) ? now.passed : []);

/**
 * The timed items (docs/content-format.md "Timing", `moveOn`) a step's
 * reading `now` passed on the way to its screen, by id in order: the ids
 * in its `passed` other than its own whose manifest item (`items`) is
 * timed, each once.
 */
export function passedTimed(now, items) {
  const timed = new Set(
    (Array.isArray(items) ? items : [])
      .filter((it) => isTimedItem(it))
      .map((it) => it.id),
  );
  return [
    ...new Set(passedIds(now).filter((id) => id !== now.id && timed.has(id))),
  ];
}

/**
 * What a step's line says after its summary when the step passed timed
 * items (passedTimed's ids): ` (after 3 timed items: a, b, c)`, up to ten
 * named; "" for none.
 */
export function timedNote(passed) {
  if (passed.length === 0) return "";
  return ` (after ${plural(passed.length, "timed item")}: ${namedIds(passed)})`;
}

// What "Space changed nothing" compares: the item, its line, its picture,
// an open choice, a screen over it, the active video segment and the part
// of the line on screen (as spaceUntil does): a segment step changes only
// the segment. A reading with no `segment` or `part` (a script's own)
// counts as none.
const screenKey = (now) =>
  JSON.stringify([
    now.id,
    now.text,
    now.file,
    now.choice,
    now.screen,
    now.segment ?? null,
    now.part ?? null,
  ]);

/**
 * check-game.mjs's command line: `{ folder, engine, steps, startAt, until,
 * mediaCheck, trace, language, http }` (`steps` a whole number or "all",
 * default 10; `mediaCheck` false for `--no-media-check`; `trace` the file
 * `--trace` names, else null; `language` the `--lang` tag, else null;
 * `http` true for `--http`, `{ url }` for `--url URL`, else false),
 * `{ version: true }` when `--version` is
 * anywhere on it (print Kinetic's version, nothing else), or `{ error }`
 * for anything else (exit 2 with USAGE).
 */
export function readArgs(argv) {
  if (argv.includes("--version")) return { version: true };
  const options = {
    engine: "auto",
    steps: "10",
    "start-at": null,
    until: null,
    trace: null,
    lang: null,
    url: null,
  };
  let mediaCheck = true;
  let http = false;
  let stepsGiven = false;
  const folders = [];
  for (let at = 0; at < argv.length; at += 1) {
    const arg = argv[at];
    if (!arg.startsWith("--")) {
      folders.push(arg);
      continue;
    }
    if (arg === "--no-media-check") {
      mediaCheck = false;
      continue;
    }
    if (arg === "--http") {
      http = true;
      continue;
    }
    const name = arg.slice(2);
    const value = argv[at + 1];
    if (!(name in options)) return { error: `unknown option ${arg}` };
    if (value === undefined || value.startsWith("--")) {
      return { error: `${arg} needs a value` };
    }
    options[name] = value;
    if (name === "steps") stepsGiven = true;
    at += 1;
  }
  // --until walks to its item, however far, unless --steps says otherwise.
  if (options.until !== null && !stepsGiven) options.steps = "all";
  if (folders.length !== 1) {
    return {
      error: folders.length === 0 ? "no game folder" : "one game folder only",
    };
  }
  if (!["webkit", "chrome", "auto"].includes(options.engine)) {
    return {
      error: `--engine takes webkit, chrome or auto, not ${options.engine}`,
    };
  }
  if (options.trace === "") {
    return { error: "--trace takes a file to write, not an empty name" };
  }
  if (options.url !== null) {
    if (http) return { error: "give --http or --url, not both" };
    if (!/^https?:\/\/[^/]+\/(.*\/)?$/.test(options.url)) {
      return {
        error: `--url takes the folder's http or https address ending in "/", not ${options.url}`,
      };
    }
    http = { url: options.url };
  }
  const steps = options.steps === "all" ? "all" : Number(options.steps);
  if (
    steps !== "all" &&
    !(/^\d+$/.test(options.steps) && Number.isSafeInteger(steps))
  ) {
    return {
      error: `--steps takes a whole number or all, not ${options.steps}`,
    };
  }
  return {
    folder: folders[0],
    engine: options.engine,
    steps,
    startAt: options["start-at"],
    until: options.until,
    mediaCheck,
    trace: options.trace,
    language: options.lang,
    http,
  };
}

// check-game's window when the manifest gives no usable size, as
// openGame's default.
export const DEFAULT_WINDOW = { width: 1280, height: 720 };
// The largest window check-game opens (core.mjs CHROME_SCREEN, a common
// screen), and the smallest (the macOS app's smallest window).
const LARGEST_WINDOW = { width: 1920, height: 1200 };
const SMALLEST_WINDOW = { width: 480, height: 270 };

/**
 * The window check-game opens a game in, `{ width, height }`: the
 * manifest's `width` x `height`, as the macOS app first opens it, scaled
 * with its shape kept to fit within 1920 x 1200 when larger and to reach
 * 480 x 270 when smaller; DEFAULT_WINDOW without a usable size. The
 * overflow check measures each line at this size.
 */
export function windowFor(manifest) {
  const { width, height } = manifest ?? {};
  const usable = (n) => Number.isInteger(n) && n > 0;
  if (!usable(width) || !usable(height)) return { ...DEFAULT_WINDOW };
  let scale = Math.min(
    1,
    LARGEST_WINDOW.width / width,
    LARGEST_WINDOW.height / height,
  );
  if (width < SMALLEST_WINDOW.width || height < SMALLEST_WINDOW.height) {
    scale = Math.min(
      Math.max(SMALLEST_WINDOW.width / width, SMALLEST_WINDOW.height / height),
      LARGEST_WINDOW.width / width,
      LARGEST_WINDOW.height / height,
    );
  }
  return {
    width: Math.max(1, Math.round(width * scale)),
    height: Math.max(1, Math.round(height * scale)),
  };
}

const sizeOf = ({ width, height }) => `${width} x ${height}`;

/**
 * The warning check-game prints for a line that overflows (check-game's
 * TEXT_OVERFLOW measures it): `id` names the item, `size` the window, and
 * `overflow` holds how many pixels the text runs past the screen's `top`,
 * `bottom`, `left` and `right` edges and past its own `column` (0 for
 * none). A line drawn in a text box (docs/content-format.md, "Text
 * boxes") is measured against its box, named by `overflow.box`, in place
 * of the screen.
 */
export function overflowWarning(id, size, overflow) {
  const box = typeof overflow.box === "string" ? overflow.box : null;
  const above = box === null ? "above the screen" : `above its box '${box}'`;
  const below = box === null ? "below the screen" : `below its box '${box}'`;
  const edge = (side) =>
    box === null
      ? `past the screen's ${side} edge`
      : `past the ${side} edge of its box '${box}'`;
  const parts = [];
  if (overflow.top > 0) parts.push(`${overflow.top} px ${above}`);
  if (overflow.bottom > 0) {
    parts.push(`${overflow.bottom} px ${below}`);
  }
  if (overflow.left > 0) {
    parts.push(`${overflow.left} px ${edge("left")}`);
  }
  if (overflow.right > 0) {
    parts.push(`${overflow.right} px ${edge("right")}`);
  }
  if (overflow.column > 0) {
    parts.push(
      `${overflow.column} px wider than its column (a word too long to wrap)`,
    );
  }
  return `warning: ${id}: its line overflows at ${sizeOf(size)}: ${parts.join(", ")}`;
}

/** The summary's overflow line: the lines that overflowed, by item id. */
export const overflowSummaryLine = (size, ids) =>
  `line overflow at ${sizeOf(size)}: ${ids.length === 0 ? "none" : `${plural(ids.length, "line")}: ${namedIds(ids)}`}`;

/**
 * The summary's trace line (`--trace`): how many records were written to
 * `file` and how many the player dropped (past its cap, between drains).
 */
export const traceSummaryLine = ({ written, dropped, file, partial = null }) =>
  `trace: ${grouped(written)} ${written === 1 ? "record" : "records"} written to ${file}, ${grouped(dropped)} dropped${partial === null ? "" : `; partial: the records after ${partial.after} were not read (${partial.why})`}`;

// A word the shell reads as itself, else the word in single quotes.
const shellWord = (word) =>
  /^[\w@%+=:,./-]+$/.test(word) ? word : `'${word.replaceAll("'", "'\\''")}'`;

/**
 * The `kinetic check` command that resumes a walk (readArgs's `args`)
 * stopped at item `id` after `step` steps: the same options with
 * `--start-at <id>`, a number of `--steps` less those already taken (at
 * least 1), and a `--trace` file of its own beside the first
 * (`<name>-from-<id><ext>`), since --trace empties its file.
 */
export function resumeCommand(args, id, step) {
  const words = ["kinetic", "check", args.folder];
  if (args.engine !== "auto") words.push("--engine", args.engine);
  words.push(
    "--steps",
    args.steps === "all" ? "all" : String(Math.max(args.steps - step, 1)),
  );
  words.push("--start-at", id);
  if (args.until !== null) words.push("--until", args.until);
  if (!args.mediaCheck) words.push("--no-media-check");
  if (args.trace !== null) {
    const safe = id.replace(/[^\w.-]/g, "_");
    const dot = args.trace.lastIndexOf(".");
    const slash = args.trace.lastIndexOf("/");
    words.push(
      "--trace",
      dot > slash + 1
        ? `${args.trace.slice(0, dot)}-from-${safe}${args.trace.slice(dot)}`
        : `${args.trace}-from-${safe}`,
    );
  }
  if (args.language !== null) words.push("--lang", args.language);
  if (args.http === true) words.push("--http");
  else if (args.http !== false) words.push("--url", args.http.url);
  return words.map(shellWord).join(" ");
}

/**
 * The languages a game offers (docs/content-format.md "Translations"): its
 * base, the manifest's `language` (default `en`), then each tag its
 * `languages` lists.
 */
export function gameLanguages(manifest) {
  const base =
    typeof manifest?.language === "string" ? manifest.language : "en";
  const listed = Array.isArray(manifest?.languages)
    ? manifest.languages.filter((tag) => typeof tag === "string")
    : [];
  return [base, ...listed.filter((tag) => tag !== base)];
}

/**
 * Why `--lang tag` cannot walk `manifest`, or null when the game offers
 * that language (gameLanguages; the tag as the manifest spells it).
 */
export function languageProblem(manifest, tag) {
  const offered = gameLanguages(manifest);
  if (offered.includes(tag)) return null;
  return `this game has no language ${JSON.stringify(tag)} (--lang); it offers ${offered.join(", ")}`;
}

/** A translation's base-text hash: the first 8 hex of its SHA-256. */
export const baseHash = (text) =>
  createHash("sha256").update(text, "utf8").digest("hex").slice(0, 8);

/**
 * The summary's language lines for a `--lang tag` walk: of the lines met
 * (`shown`, the ids shown, whose manifest item has text), those the
 * language file `file` (lang/<tag>.json's content) has no text for, which
 * the player showed in the base language, and those it translated from an
 * older base text (a `from` that is not the base text's hash, as the
 * validator's stale warning has it). Up to ten ids each, in manifest
 * order. For the base language, one line saying there is nothing to check.
 */
export function languageLines({ manifest, tag, file, shown }) {
  const [base] = gameLanguages(manifest);
  if (tag === base) {
    return [`language ${tag}: the game's own, no translation to check`];
  }
  const items = Array.isArray(manifest?.items) ? manifest.items : [];
  const wanted = new Set(shown);
  const texts =
    file?.items !== null && typeof file?.items === "object" ? file.items : {};
  const met = [];
  const fallbacks = [];
  const stale = [];
  for (const it of items) {
    if (!wanted.has(it?.id)) continue;
    if (typeof it.text !== "string" || it.text === "") continue;
    met.push(it.id);
    const entry = Object.hasOwn(texts, it.id) ? texts[it.id] : null;
    const text =
      entry !== null && typeof entry === "object" ? entry.text : null;
    if (typeof text !== "string" || text.trim() === "") {
      fallbacks.push(it.id);
    } else if (
      typeof entry.from === "string" &&
      entry.from !== baseHash(it.text)
    ) {
      stale.push(it.id);
    }
  }
  const count = (ids) =>
    `${ids.length === 0 ? "none" : ids.length} of ${grouped(met.length)} met`;
  const listed = (ids) => (ids.length === 0 ? "" : `: ${namedIds(ids)}`);
  return [
    `${tag} fallback lines: ${count(fallbacks)} (no translation, the base text shown)${listed(fallbacks)}`,
    `${tag} stale lines: ${count(stale)} (translated from an older base text)${listed(stale)}`,
  ];
}

/**
 * The summary's media line, from checkMedia()'s counts: how many files
 * loaded during the walk, how many were checked after it and how many of
 * those the player never requested.
 */
export function mediaSummaryLine({ loaded, checked, neverRequested }) {
  const total = loaded + checked;
  return `media: ${grouped(total)} ${total === 1 ? "file" : "files"}: ${grouped(loaded)} loaded during the walk, ${grouped(checked)} checked after it (${grouped(neverRequested)} never requested)`;
}

/** The media check's progress line: `media check: C of T files checked`. */
export const mediaCheckLine = ({ checked, total }) =>
  `media check: ${grouped(checked)} of ${grouped(total)} ${total === 1 ? "file" : "files"} checked`;

/**
 * The items a walk from `start` to `until` (item ids of `manifest`) should
 * show, `{ start, until, indexes }`: the manifest indexes from the start
 * item to the `until` item inclusive, leaving out the items of the other
 * routes of every decision with a route whose span holds the start item
 * (nested decisions too). From a main-line start that is every item
 * between; from inside a route, its sibling routes, which reading on from
 * there need not play, are not counted. When `until` comes before the
 * start in manifest order the span is empty and `before` is true.
 */
export function untilSpan(manifest, start, until) {
  const index = indexesOf(manifest);
  const from = index.get(start);
  const to = index.get(until);
  if (from === undefined || to === undefined) {
    throw new Error(`untilSpan: no item ${from === undefined ? start : until}`);
  }
  if (to < from) return { start, until, before: true, indexes: [] };
  const left = new Set();
  for (const decision of Array.isArray(manifest.branches)
    ? manifest.branches
    : []) {
    const routes = (Array.isArray(decision?.routes) ? decision.routes : []).map(
      (route) => [index.get(route?.start), index.get(route?.end)],
    );
    const holds = ([first, last]) => first <= from && from <= last;
    if (!routes.some(holds)) continue;
    for (const route of routes) {
      if (holds(route)) continue;
      for (let n = route[0]; n <= route[1]; n += 1) left.add(n);
    }
  }
  const indexes = [];
  for (let n = from; n <= to; n += 1) if (!left.has(n)) indexes.push(n);
  return { start, until, indexes };
}

/**
 * The manifest indexes that Play all routes reads only later, from a state
 * record of the player (the handle's savedState()): the choices it is
 * following (`ctx.following`, docs/content-format.md "Whole routes") and
 * has not read past each still have the routes it is not on to come, and
 * so have the decisions that test them, by `follows` or in a path of
 * `when`. Empty for no record, or one from an older player.
 */
export function laterRoutes(manifest, record) {
  const open = new Map(
    listOf(record?.ctx?.following?.choices)
      .filter((choice) => choice.done !== true)
      .map((choice) => [choice.decision, choice.route]),
  );
  const later = new Set();
  const index = indexesOf(manifest);
  for (const branch of listOf(manifest?.branches)) {
    const tests =
      open.has(branch?.follows) ||
      listOf(branch?.routes).some((route) =>
        listOf(route?.when)
          .flat()
          .some((id) => open.has(id)),
      );
    if (!tests && !open.has(branch?.id)) continue;
    for (const route of listOf(branch.routes)) {
      if (open.get(branch.id) === route.id) continue;
      const last = index.get(route.end);
      for (let n = index.get(route.start); n <= last; n += 1) later.add(n);
    }
  }
  return later;
}

/**
 * Every route going back to an enclosing decision (`returnTo`, since
 * 1.18.0; docs/content-format.md, "Branches"), filler or not, as the
 * player resolves it: a route that is not its decision's continuing one,
 * has no `then` and has `result` "return", naming a decision one of whose
 * routes or shared spans holds the route's decision's `after` item, in a
 * decision keeping a route without one. Each is `{ decision, route,
 * routeIdx, label, returnTo, filler, after, afterId, first, last }`: the
 * decision's and the route's ids, the route's index among its decision's
 * routes (its row is number routeIdx + 1 on the choice screen), its label,
 * the decision it goes back to, whether it is marked `filler`, the
 * manifest index and id of its decision's `after` item, and the manifest
 * indexes of its first and last items. In order of their first items.
 */
export function goingBackRoutes(manifest) {
  const items = Array.isArray(manifest?.items) ? manifest.items : [];
  const branches = Array.isArray(manifest?.branches) ? manifest.branches : [];
  const index = new Map();
  items.forEach((it, n) => {
    if (!index.has(it?.id)) index.set(it?.id, n);
  });
  const spansOf = (branch) =>
    [
      ...(Array.isArray(branch?.routes) ? branch.routes : []),
      ...(Array.isArray(branch?.shared) ? branch.shared : []),
      ...(Array.isArray(branch?.sharedHolding) ? branch.sharedHolding : []),
    ].map((span) => [index.get(span?.start), index.get(span?.end)]);
  const byId = new Map();
  for (const branch of branches)
    if (typeof branch?.id === "string" && !byId.has(branch.id))
      byId.set(branch.id, branch);
  const out = [];
  for (const branch of branches) {
    const routes = Array.isArray(branch?.routes) ? branch.routes : [];
    const after = index.get(branch?.after);
    const back = routes.filter((route) => {
      if (typeof route?.returnTo !== "string") return false;
      if (route.id === branch.continuingRoute) return false;
      if (route.then !== undefined || route.result !== "return") return false;
      const named = byId.get(route.returnTo);
      return (
        named !== undefined &&
        named !== branch &&
        after !== undefined &&
        spansOf(named).some(([first, last]) => first <= after && after <= last)
      );
    });
    if (back.length === routes.length) continue;
    for (const route of back) {
      const first = index.get(route.start);
      const last = index.get(route.end);
      if (first === undefined || last === undefined || first > last) continue;
      out.push({
        decision: branch.id,
        route: route.id,
        routeIdx: routes.indexOf(route),
        label: typeof route.label === "string" ? route.label : route.id,
        returnTo: route.returnTo,
        filler: route.filler === true,
        after,
        afterId: branch.after,
        first,
        last,
      });
    }
  }
  return out.sort((a, b) => a.first - b.first);
}

/**
 * The manifest indexes inside a filler route going back to an enclosing
 * decision (goingBackRoutes with `filler: true`, since 1.19.0), which Play
 * all routes never picks: a Space walk with it on never shows them. A
 * route going back without `filler` is content Play all routes takes.
 * check-game counts both kinds (it visits the routes the walk did not
 * show, goingBackRoutes); the scenarios use this for what a Play all
 * walk itself shows.
 */
export function goingBackIndexes(manifest) {
  const out = new Set();
  for (const { filler, first, last } of goingBackRoutes(manifest)) {
    if (!filler) continue;
    for (let n = first; n <= last; n += 1) out.add(n);
  }
  return out;
}

// A visit presses at most this many more than twice its items, segments
// and line parts (startVisit).
const VISIT_SLACK = 20;

/**
 * One visit of a route going back (goingBackRoutes' `route`) after the
 * walk: check-game opens the game at the decision's `after` item
 * (openAt), presses Space until the decision's choice opens there, picks
 * the route's row, and presses Space through the route's items until the
 * screen leaves them (going back) or the visit fails. Hand it each
 * reading with see(now, ms); it answers what to do next: `{ press:
 * "Space" }`, `{ pick: routeIdx }` (pick that row, then read again) or
 * `{ done: true }`. `segments` is how many video segments the items from
 * the `after` item to the route's last carry, and `parts` their partCount
 * (for the press limit: twice those items, segments and parts, plus 20).
 * `timed` holds the indexes of the story's timed items (`moveOn`): when
 * the `after` item is one, the player opens at its stop, the item before
 * it that waits for the reader (docs/content-format.md, "Timing"), and
 * the visit presses Space from there, through timed items only, to the
 * choice. It fails, ending the visit, when no choice opens at the `after`
 * item (Space goes on elsewhere), the choice has no row for the route,
 * the pick shows something other than the route's first item, Space
 * changes nothing STUCK_PRESSES times over STUCK_MS, or the presses run
 * out. `result` is then `{ reached, why,
 * shown }`: whether it went through the route and out (why null) or
 * failed (why says how), and the manifest indexes of the route's items
 * it showed either way, in order.
 */
export function startVisit(
  route,
  { segments = 0, parts = 0, indexOf = null, timed = new Set() } = {},
) {
  const limit =
    2 * (route.last - route.after + 1 + segments + parts) + VISIT_SLACK;
  const shown = new Set();
  // Where the visit opened, when that is a timed `after` item's stop.
  let stop = null;
  let phase = "open";
  let presses = 0;
  let still = 0;
  let key = null;
  let shownMs = 0;
  let result = null;
  const finish = (why) => {
    result = {
      reached: why === null,
      why,
      shown: [...shown].sort((a, b) => a - b),
    };
    return { done: true };
  };
  const press = (now, ms) => {
    if (still >= STUCK_PRESSES && ms - shownMs >= STUCK_MS) {
      return finish(
        `Space changed nothing ${still} times in ${((ms - shownMs) / 1000).toFixed(1)} s (a stuck player), on screen: ${summary(now)}`,
      );
    }
    if (presses >= limit) {
      return finish(
        `gave up after ${plural(presses, "press", "presses")}, on screen: ${summary(now)}`,
      );
    }
    presses += 1;
    return { press: "Space" };
  };
  return {
    /** Presses in a row that changed nothing. */
    get still() {
      return still;
    },
    /** `{ reached, why, shown }` once the visit has ended, else null. */
    get result() {
      return result;
    },
    /** Records a reading at `ms` and says what to do next. */
    see(now, ms) {
      if (result !== null) throw new Error("visit: see() after it ended");
      const nowKey = screenKey(now);
      if (nowKey === key) still += 1;
      else {
        still = 0;
        shownMs = ms;
      }
      key = nowKey;
      if (stop === null) {
        stop = timed.has(route.after) ? now.index : route.after;
      }
      const inside = now.index >= route.first && now.index <= route.last;
      if (phase === "open" && (!inside || now.index === stop)) {
        if (
          now.index !== route.after &&
          (now.choice !== null || (now.index !== stop && !timed.has(now.index)))
        ) {
          return finish(
            `no choice opened at ${route.afterId}: on screen: ${summary(now)}`,
          );
        }
        if (now.choice === null) return press(now, ms);
        const number = route.routeIdx + 1;
        if (!now.choice.rows.some((row) => row.number === number)) {
          return finish(
            `the choice "${now.choice.prompt}" at ${route.afterId} has no row ${number}`,
          );
        }
        phase = "pick";
        return { pick: route.routeIdx };
      }
      if (phase === "pick" && !inside) {
        return finish(
          `picking row ${route.routeIdx + 1} ("${route.label}") showed ${summary(now)}, not the route`,
        );
      }
      phase = "inside";
      // The route's timed items shown since the last reading count too.
      for (const index of passedIds(now).map((id) => indexOf?.get(id))) {
        if (index >= route.first && index <= route.last) shown.add(index);
      }
      if (!inside) return finish(null);
      shown.add(now.index);
      return press(now, ms);
    },
  };
}

/**
 * A walk's bookkeeping. `ids` are the manifest's item ids in order;
 * `segments` how many video segments its items carry (segmentCount, for
 * the cap), `parts` how many pause tags their lines hold (partCount) and
 * `again` what going back can read again (againAllowance); `steps` is a whole number or "all"; `until` an item id or null; `fromOpening`
 * false for a walk from `--start-at`; `span` the walk's untilSpan, reported
 * once the walk reaches `until`; `goingBack` the manifest's routes going
 * back (goingBackRoutes), which toVisit() picks from once the walk has
 * stopped and recordVisit() records. Hand it every step's reading with see();
 * after the first stop it takes no more.
 */
export function startWalk({
  ids,
  segments = 0,
  parts = 0,
  again = 0,
  steps,
  until = null,
  fromOpening = true,
  span = null,
  goingBack = [],
}) {
  const count = ids.length;
  const limit = steps === "all" ? capFor(count, segments, parts, again) : steps;
  const seen = new Set();
  const indexOf = new Map(ids.map((id, index) => [id, index]));
  let naming = { steps: 0, screen: 0, guess: 0, none: 0 };
  // How often Play all routes took the walk elsewhere by itself: back at a
  // choice for its next route, and to a part of the story or on from it.
  let wentBack = 0;
  let jumped = 0;
  // The items read, not only passed by a skip, those read more than once,
  // and what each gained since the mark (undone by a rewind).
  const read = new Set();
  const reread = new Set();
  let gained = [];
  let prevId = null; // the item on screen before the next
  // The span's items that whole routes read only later (leaveOut).
  let later = new Set();
  let diedAt = null; // `{ step, id }` where the page last died
  let step = -1;
  let key = null;
  let last = null; // the latest reading
  let lastId = null; // the latest item id read on screen
  let shownStep = 0; // the step that first showed the screen on now ...
  let shownMs = 0; // ... and when
  let still = 0; // presses in a row that changed nothing
  let stop = null;
  // The visits of routes going back after the walk, in order: `{ route,
  // reached, why, error }`.
  const visits = [];

  /** How the walk ended, or null while it goes on. */
  function decide(now, ms) {
    if (until !== null && (now.id === until || passedIds(now).includes(until)))
      return { reason: "until", step };
    const carded = now.endCard !== null && now.endCard !== undefined;
    const atEnd = carded || (count > 0 && now.index === count - 1);
    if (still > 0 && atEnd) return { reason: "end", step: shownStep };
    if (still >= STUCK_PRESSES && ms - shownMs >= STUCK_MS) {
      return { reason: "stuck", step, presses: still, ms: ms - shownMs };
    }
    if (step >= limit)
      return { reason: steps === "all" ? "cap" : "steps", step };
    return null;
  }

  const missed = (index) => !seen.has(index);
  // Whether routes going back are visited after this walk (toVisit).
  const visiting = () =>
    stop !== null &&
    ["end", "until", "steps"].includes(stop.reason) &&
    !(until !== null && stop.reason !== "until");
  const neverShown = () => ids.filter((_, index) => missed(index));
  // The span's items not shown, once the walk has reached `until`.
  const spanItems = () =>
    span.indexes.filter((n) => seen.has(n) || !later.has(n));
  const spanMissed = () =>
    span !== null && stop?.reason === "until"
      ? spanItems()
          .filter(missed)
          .map((n) => ids[n])
      : [];
  const gain = (set, index) => {
    if (set.has(index)) return;
    set.add(index);
    gained.push([set, index]);
  };
  /**
   * Counts the items a reading read: those it passed, in order, then the
   * one on screen. A choice's screen drawn over its item again, an item
   * still on screen and one a skip passed are not read.
   */
  const countRead = (now) => {
    const skipped = new Set(listOf(now.skipped));
    for (const id of [...passedIds(now), now.id]) {
      if (id === null || id === undefined || id === prevId) continue;
      prevId = id;
      const index = indexOf.get(id);
      if (index === undefined || skipped.has(id)) continue;
      if (id === now.id && now.choice !== null) continue;
      if (read.has(index)) gain(reread, index);
      else gain(read, index);
    }
  };
  const named = namedIds;

  const stopLine = () => {
    if (stop.reason === "end") return `story ended at step ${stop.step}`;
    const after = `stopped after ${plural(stop.step, "step")}`;
    switch (stop.reason) {
      case "until":
        return `${after}: reached ${until} (--until)`;
      case "stuck":
        return `${after}: Space changed nothing ${stop.presses} times in ${(stop.ms / 1000).toFixed(1)} s (a stuck player), on screen: ${summary(last)}`;
      case "cap":
        return `${after}: gave up without reaching the story's end (--steps all presses at most twice the ${count} items${segments > 0 ? ` and ${plural(segments, "segment")}` : ""}${parts > 0 ? ` and ${plural(parts, "line part")}` : ""}${again > 0 ? `, plus ${again} for going back,` : ""} plus 1000)`;
      case "failed":
        return `${after}: the walk failed: ${stop.message}`;
      case "page":
        return stop.id === null
          ? `the walk stopped: the page died again at step ${stop.step} with no step gained, with no item id on screen to resume from`
          : `the walk stopped: the page died again at item ${stop.id} (step ${stop.step}) with no step gained; resume with --start-at ${stop.id}`;
      case "driver":
        return stop.id === null
          ? `the walk stopped: WebKit driver timed out twice at step ${stop.step}, with no item id on screen to resume from`
          : `the walk stopped: WebKit driver timed out twice at item ${stop.id} (step ${stop.step}); resume with --start-at ${stop.id}`;
      default:
        return after;
    }
  };

  return {
    /** The latest step (0 is the screen before any press). */
    get step() {
      return step;
    },
    /** Presses in a row that changed nothing. */
    get still() {
      return still;
    },
    /** How many distinct items have shown. */
    get visited() {
      return seen.size;
    },
    /** `{ reason, step, ... }` once the walk has stopped, else null. */
    get stop() {
      return stop;
    },
    /**
     * Records the next step's reading: current() (with `endCard`), read at
     * `ms` (any clock in milliseconds). Returns the stop it makes, or null.
     */
    see(now, ms) {
      if (stop !== null) throw new Error("walk: see() after the walk stopped");
      step += 1;
      last = now;
      if (now.id !== null && now.id !== undefined) lastId = now.id;
      const nowKey = screenKey(now);
      if (step > 0 && nowKey === key) still += 1;
      else {
        still = 0;
        shownStep = step;
        shownMs = ms;
      }
      key = nowKey;
      if (now.index >= 0) seen.add(now.index);
      // What the stage showed since the last step's reading: a timed item
      // that moved on by itself was shown by this step.
      for (const id of passedIds(now)) {
        const index = indexOf.get(id);
        if (index !== undefined) seen.add(index);
      }
      countRead(now);
      for (const kind of listOf(now.jumps)) {
        if (kind === "route") wentBack += 1;
        else jumped += 1;
      }
      naming.steps += 1;
      if (now.foundBy === "screen" || now.foundBy === "saved place") {
        naming.screen += 1;
      } else if (now.foundBy === "guess") {
        naming.screen += 1;
        naming.guess += 1;
      } else if (now.foundBy !== "player") naming.none += 1;
      stop = decide(now, ms);
      return stop;
    },
    /**
     * Where the walk stands, for rewind() should the page die later on.
     * Only the latest mark can be gone back to.
     */
    mark() {
      gained = [];
      return {
        ...{ step, key, last, lastId, shownStep, shownMs, still, prevId },
        ...{ wentBack, jumped, naming: { ...naming } },
      };
    },
    /**
     * Goes back to `mark` (the latest mark()), the page opened again there:
     * the steps from it are taken again, and count once. What was shown
     * stays shown.
     */
    rewind(mark) {
      ({ step, key, last, lastId, shownStep, shownMs, still } = mark);
      ({ prevId, wentBack, jumped } = mark);
      naming = { ...mark.naming };
      for (const [set, index] of gained) set.delete(index);
      gained = [];
    },
    /**
     * The page died: true to go on in a new one (rewind()), or false with
     * the walk ended, when it had died before and no step was gained
     * since. The stop then names the furthest item read on screen,
     * `stop.id`, as driverTimedOut()'s does.
     */
    died() {
      if (diedAt !== null && step <= diedAt.step) {
        stop = { reason: "page", ...diedAt };
        return false;
      }
      diedAt = { step: Math.max(step, 0), id: lastId };
      return true;
    },
    /** The latest item id read on screen, null if none. */
    get lastId() {
      return lastId;
    },
    /** Leaves the items `indexes` not shown out of the span (laterRoutes). */
    leaveOut(indexes) {
      later = indexes;
    },
    /** Ends the walk on an error (the page went away), with its message. */
    fail(message) {
      stop = { reason: "failed", step: Math.max(step, 0), message };
    },
    /**
     * Ends the walk on a WebKit driver that timed out twice in one press
     * or read (retry.mjs): its stop line names the step and the latest
     * item read on screen, `stop.id` (null if none), where --start-at
     * resumes.
     */
    driverTimedOut(message) {
      stop = { reason: "driver", step: Math.max(step, 0), message, id: lastId };
    },
    /** Whether the walk stopped without reaching its `--until` item. */
    get untilMissed() {
      return until !== null && stop !== null && stop.reason !== "until";
    },
    /** Whether coverage counts: a walk from the opening that reached the end. */
    get judged() {
      return fromOpening && stop?.reason === "end";
    },
    /** The ids never shown, in manifest order. */
    neverShown,
    /** The --until span's ids not shown, once it is reached (else []). */
    spanMissed,
    /** The ids shown so far, in manifest order (checkMedia's `items`). */
    shown: () => ids.filter((_, index) => seen.has(index)),
    /** The heartbeat's line: the step, the items seen, the screen. */
    heartbeat() {
      const of = steps === "all" ? "" : ` of ${grouped(limit)}`;
      const items = `${grouped(seen.size)} ${seen.size === 1 ? "item" : "items"}`;
      const shown = last === null ? "nothing yet" : summary(last);
      return `step ${grouped(Math.max(step, 0))}${of}; ${items} seen; on screen: ${shown}`;
    },
    /**
     * The routes going back (`goingBack`) to visit after the walk, in
     * order: once the walk stopped at the story's end, its `--until` item
     * or its `--steps` (not a failure, a stuck player, the cap or an
     * `--until` not reached), each route whose decision's `after` item the
     * walk showed and some of whose items it did not; after reaching
     * `--until`, only those whose first item lies in the span.
     */
    toVisit() {
      if (!visiting()) return [];
      const inSpan =
        stop.reason === "until" && span !== null ? new Set(span.indexes) : null;
      return goingBack.filter((route) => {
        if (!seen.has(route.after)) return false;
        if (inSpan !== null && !inSpan.has(route.first)) return false;
        for (let n = route.first; n <= route.last; n += 1) {
          if (!seen.has(n)) return true;
        }
        return false;
      });
    },
    /**
     * Records the visit of `route` (one toVisit() gave): `reached` false
     * with `why` when it could not go through the route, `error` true when
     * it failed on an error (the page went away), and `shown` the manifest
     * indexes it showed, which count as shown.
     */
    recordVisit(route, { reached, why = null, shown = [], error = false }) {
      for (const index of shown) seen.add(index);
      visits.push({ route, reached, why, error });
    },
    /** The visits recorded, `{ route, reached, why, error }`, in order. */
    get visits() {
      return [...visits];
    },
    /** The lines after the walk: how it stopped, then the summary. */
    lines() {
      return [...this.stopLines(), ...this.summaryLines()];
    },
    /** How the walk stopped (and an --until it never reached). */
    stopLines() {
      const out = [stopLine()];
      if (this.untilMissed) {
        out.push(
          `never reached ${until} (--until)${stop.reason === "steps" ? "; raise --steps or use --steps all" : ""}`,
        );
      }
      return out;
    },
    /**
     * The summary after the walk and its visits: the items visited, how
     * steps were named, how often the walk went back and jumped and what it
     * read again, the routes going back visited, the items never shown and
     * the span.
     */
    summaryLines() {
      const out = [`visited ${seen.size} of ${count} items`];
      if (naming.screen + naming.none > 0) {
        const guesses =
          naming.guess === 1
            ? "1 of them a guess"
            : `${naming.guess} of them guesses`;
        let line = `${naming.screen} of ${naming.steps} steps named from the screen, not by the player (an older player), ${guesses}`;
        if (naming.none > 0)
          line += `; ${plural(naming.none, "step")} named no item`;
        out.push(line);
      }
      const again = [];
      if (wentBack > 0)
        again.push(
          `went back for a choice's next route ${plural(wentBack, "time")}`,
        );
      if (jumped > 0)
        again.push(
          `jumped to another part of the story ${plural(jumped, "time")}`,
        );
      if (reread.size > 0)
        again.push(`${plural(reread.size, "item")} read again`);
      if (again.length > 0) out.push(again.join(", "));
      if (goingBack.length > 0 && visiting()) {
        const reached = visits.filter((visit) => visit.reached).length;
        if (visits.length === 0) {
          out.push("go-back routes: none left to visit after the walk");
        } else if (reached === visits.length) {
          out.push(`go-back routes: ${reached} visited after the walk`);
        } else {
          out.push(
            `go-back routes: ${reached} of ${visits.length} visited after the walk`,
          );
        }
        for (const { route, reached: through, why } of visits) {
          if (!through) {
            out.push(
              `go-back route ${route.route} of choice ${route.decision} not shown: ${why}`,
            );
          }
        }
      }
      if (this.judged) {
        const missing = neverShown();
        if (missing.length > 0) out.push(`never shown: ${named(missing)}`);
      }
      if (span !== null && stop.reason === "until") {
        if (span.before) {
          out.push(
            `span: none: ${until} comes before ${span.start} in manifest order`,
          );
        } else {
          const missing = spanMissed();
          const count = spanItems().length;
          out.push(
            `span: ${count - missing.length} of ${plural(count, "item")} shown from ${span.start} to ${until}`,
          );
          if (missing.length > 0) {
            out.push(`not shown in the span: ${named(missing)}`);
          }
        }
      }
      return out;
    },
  };
}

/**
 * The exit code for a stopped walk with `errors` console or page errors: 1
 * for errors, a failed walk, a page that died twice with no step gained, a
 * stuck player, the cap, an `--until` not
 * reached or a visit of a route going back that failed on an error; else
 * 3 when a visit could not go through its route, a walk from the opening
 * reached the end with items never shown, or a walk reached its `--until`
 * with items of its span not shown; else 0. (2, bad arguments, is
 * check-game's before any walk.)
 */
export function exitCode(walk, errors) {
  const { stop } = walk;
  if (errors > 0 || stop === null) return 1;
  if (["failed", "driver", "page", "stuck", "cap"].includes(stop.reason))
    return 1;
  if (walk.untilMissed) return 1;
  const visits = walk.visits ?? [];
  if (visits.some((visit) => visit.error)) return 1;
  if (visits.some((visit) => !visit.reached)) return 3;
  if (walk.judged && walk.neverShown().length > 0) return 3;
  if (walk.spanMissed().length > 0) return 3;
  return 0;
}
