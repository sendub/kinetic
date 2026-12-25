// check-game.mjs's walk decisions (walk.mjs; docs/plan.md Phase 46, item
// 5) on synthetic step sequences and times, without a browser: the story's
// end, a stuck player, the `--steps all` cap, `--until`, the summary and
// the exit code. The scenario checkgame.scenario.mjs runs the CLI itself
// on copies of the demo, on both engines.
import { execFile } from "node:child_process";
import {
  mkdirSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import {
  againAllowance,
  baseHash,
  capFor,
  exitCode,
  gameLanguages,
  goingBackIndexes,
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
  STUCK_MS,
  STUCK_PRESSES,
  segmentCount,
  startVisit,
  startWalk,
  timedNote,
  traceSummaryLine,
  USAGE,
  untilSpan,
  windowFor,
} from "./walk.mjs";

const IDS = ["a", "b", "c", "d", "e"];

/** A current() reading of the item `id`, plus anything in `extra`. */
const screen = (id, extra = {}) => ({
  id,
  index: IDS.indexOf(id),
  text: `The line of ${id}.`,
  file: null,
  choice: null,
  screen: null,
  foundBy: "player",
  ambiguous: [],
  endCard: null,
  ...extra,
});

const CARD = "You have seen everything.";

/**
 * Feeds `readings` (each a reading, or [reading, ms]) to a walk made with
 * `options`, one step each, 10 ms apart unless a time is given; stops
 * feeding at the first stop. Resolves with the walk.
 */
function walkThrough(readings, options = {}) {
  const walk = startWalk({ ids: IDS, steps: "all", ...options });
  readings.forEach((entry, n) => {
    if (walk.stop !== null) return;
    const [now, ms] = Array.isArray(entry) ? entry : [entry, n * 10];
    walk.see(now, ms);
  });
  return walk;
}

describe("the story's end", () => {
  it("ends when a Space changes nothing while the end card shows, at the step that first showed that screen", () => {
    const walk = walkThrough([
      screen("a"),
      screen("b"),
      screen("c", { endCard: CARD }),
      screen("c", { endCard: CARD }),
      screen("d"),
    ]);
    expect(walk.stop).toMatchObject({ reason: "end", step: 2 });
    expect(walk.step).toBe(3);
    expect(walk.lines()[0]).toBe("story ended at step 2");
  });

  it("does not end at an end card the next Space moves on from (a route ending, play-all carrying on)", () => {
    const walk = walkThrough([
      screen("a"),
      screen("b", { endCard: "1 route still unseen." }),
      screen("c"),
    ]);
    expect(walk.stop).toBeNull();
    expect(walk.step).toBe(2);
  });

  it("ends when a Space changes nothing at the manifest's last item, with no end card (a linear story)", () => {
    const walk = walkThrough(
      ["a", "b", "c", "d", "e", "e", "e"].map((id) => screen(id)),
    );
    expect(walk.stop).toMatchObject({ reason: "end", step: 4 });
    expect(walk.step).toBe(5);
  });

  it("takes a reading with no endCard field (a script's own) as no end card", () => {
    const { endCard: _, ...bare } = screen("b");
    const walk = walkThrough([screen("a"), bare, bare]);
    expect(walk.stop).toBeNull();
  });

  it("does not end at the last item while Space still changes something there (a choice opening over it)", () => {
    const choice = { prompt: "Which way?", rows: [] };
    const walk = walkThrough([
      screen("d"),
      screen("e"),
      screen("e", { choice }),
      screen("b"),
    ]);
    expect(walk.stop).toBeNull();
  });

  it("counts an end that a --steps N walk reaches before its N, and says so", () => {
    const walk = walkThrough(
      ["a", "b", "c", "d", "e", "e"].map((id) => screen(id)),
      { steps: 1000 },
    );
    expect(walk.stop).toMatchObject({ reason: "end", step: 4 });
    expect(walk.lines()[0]).toBe("story ended at step 4");
  });

  it("stops a --steps N walk after N steps when the end has not shown", () => {
    const walk = walkThrough(
      ["a", "b", "c", "d"].map((id) => screen(id)),
      { steps: 2 },
    );
    expect(walk.stop).toMatchObject({ reason: "steps", step: 2 });
    expect(walk.lines()[0]).toBe("stopped after 2 steps");
  });
});

describe("a stuck player", () => {
  const still = (times) =>
    times.map((ms, n) => [screen(n === 0 ? "a" : "b"), ms]);

  it(`keeps going through ${STUCK_PRESSES} presses that change nothing in under ${STUCK_MS} ms`, () => {
    const walk = walkThrough(still([0, 10, 20, 30, 40, 50, 60, 70, 80, 90]));
    expect(walk.stop).toBeNull();
    expect(walk.still).toBe(8);
  });

  it(`stops after ${STUCK_PRESSES} presses that change nothing over ${STUCK_MS} ms, naming the screen`, () => {
    // b first shows at 100 ms; its fifth unchanged press is at 2,600 ms.
    const walk = walkThrough(still([0, 100, 600, 1100, 1600, 2100, 2600]));
    expect(walk.stop).toMatchObject({
      reason: "stuck",
      step: 6,
      presses: 5,
      ms: 2500,
    });
    expect(walk.lines()[0]).toBe(
      'stopped after 6 steps: Space changed nothing 5 times in 2.5 s (a stuck player), on screen: b "The line of b."',
    );
    expect(exitCode(walk, 0)).toBe(1);
  });

  it(`needs ${STUCK_PRESSES} presses as well as the time`, () => {
    const walk = walkThrough(still([0, 100, 1200, 2300, 3400, 4500]));
    expect(walk.stop).toBeNull();
    walk.see(screen("b"), 5600);
    expect(walk.stop).toMatchObject({ reason: "stuck", presses: 5 });
  });

  it("starts counting again when Space changes something", () => {
    const walk = walkThrough([
      [screen("a"), 0],
      [screen("b"), 100],
      [screen("b"), 1000],
      [screen("b"), 1900],
      [screen("b"), 2800],
      [screen("c"), 3700],
      [screen("c"), 4600],
      [screen("c"), 5500],
    ]);
    expect(walk.stop).toBeNull();
    expect(walk.still).toBe(2);
  });
});

describe("the --steps all cap", () => {
  it("is twice the manifest's item count plus 1,000 presses", () => {
    expect(capFor(5)).toBe(1010);
    expect(capFor(159609)).toBe(320218);
  });

  it("stops a walk that never reaches the end at the cap and fails it, saying so", () => {
    const walk = startWalk({ ids: IDS, steps: "all" });
    for (let step = 0; walk.stop === null; step += 1) {
      walk.see(screen(step % 2 === 0 ? "a" : "b"), step);
    }
    expect(walk.stop).toMatchObject({ reason: "cap", step: 1010 });
    expect(walk.lines()[0]).toBe(
      "stopped after 1010 steps: gave up without reaching the story's end (--steps all presses at most twice the 5 items plus 1000)",
    );
    expect(exitCode(walk, 0)).toBe(1);
  });

  it("does not apply to a --steps N walk", () => {
    const walk = startWalk({ ids: IDS, steps: 2000 });
    for (let step = 0; walk.stop === null; step += 1) {
      walk.see(screen(step % 2 === 0 ? "a" : "b"), step);
    }
    expect(walk.stop).toMatchObject({ reason: "steps", step: 2000 });
  });
});

describe("video segments (docs/plan.md Phase 49, item 4)", () => {
  /** The reading of `id` with segment `index` of `count` active. */
  const view = (id, index, count, extra = {}) =>
    screen(id, { segment: { index, count }, ...extra });

  it("counts a change of segment as a change, not a still press", () => {
    const walk = walkThrough([screen("b"), view("b", 0, 3), view("b", 1, 3)]);
    expect(walk.still).toBe(0);
    walk.see(view("b", 1, 3), 100);
    expect(walk.still).toBe(1);
  });

  it("takes six segment steps in a row, over more than the stuck time, as no stuck player", () => {
    const walk = walkThrough([
      [screen("b"), 0],
      ...[0, 1, 2, 3, 4, 5].map((n) => [view("b", n, 6), 600 * (n + 1)]),
      [screen("c"), 4200],
    ]);
    expect(walk.stop).toBeNull();
    expect(walk.still).toBe(0);
    expect(walk.step).toBe(7);
  });

  it("does not end at the manifest's last item while its segments remain; the press past the last one ends it at that segment's step", () => {
    const walk = walkThrough([
      screen("d"),
      screen("e"),
      view("e", 0, 3),
      view("e", 1, 3),
      view("e", 2, 3),
    ]);
    expect(walk.stop).toBeNull();
    walk.see(view("e", 2, 3), 100); // past the last segment: nothing changes
    expect(walk.stop).toMatchObject({ reason: "end", step: 4 });
    expect(walk.lines()[0]).toBe("story ended at step 4");
  });

  it("does not end at an end card while its item's segments remain", () => {
    const walk = walkThrough([
      screen("c", { endCard: CARD }),
      view("c", 0, 2, { endCard: CARD }),
      view("c", 1, 2, { endCard: CARD }),
    ]);
    expect(walk.stop).toBeNull();
    walk.see(view("c", 1, 2, { endCard: CARD }), 100);
    expect(walk.stop).toMatchObject({ reason: "end", step: 2 });
  });

  it("counts a reading with no segment field (an older player) as none, as before", () => {
    const { segment: _, ...bare } = view("e", 0, 2);
    const walk = walkThrough([
      screen("d"),
      bare,
      screen("e", { segment: null }),
    ]);
    expect(walk.stop).toMatchObject({ reason: "end", step: 1 });
  });

  it("names the segment in the stuck line and the heartbeat", () => {
    const walk = walkThrough([[view("b", 1, 5), 0]]);
    expect(walk.heartbeat()).toBe(
      'step 0; 1 item seen; on screen: b "The line of b." view 2 of 5',
    );
  });

  it("counts every item's segments (segmentCount), the items with none or a bad field adding nothing", () => {
    const seg = { startSeconds: 0, endSeconds: 1 };
    expect(
      segmentCount([
        { id: "a", type: "video", segments: [seg, seg, seg] },
        { id: "b", type: "image" },
        { id: "c", type: "video", segments: [seg, seg] },
        { id: "d", type: "video", segments: "no" },
        null,
      ]),
    ).toBe(5);
    expect(segmentCount([])).toBe(0);
  });

  it("lets the --steps all cap allow two presses for each segment: twice the items and segments plus 1,000", () => {
    expect(capFor(5, 0)).toBe(1010);
    expect(capFor(5, 3)).toBe(1016);
    const walk = startWalk({ ids: IDS, steps: "all", segments: 3 });
    for (let step = 0; walk.stop === null; step += 1) {
      walk.see(screen(step % 2 === 0 ? "a" : "b"), step);
    }
    expect(walk.stop).toMatchObject({ reason: "cap", step: 1016 });
    expect(walk.lines()[0]).toBe(
      "stopped after 1016 steps: gave up without reaching the story's end (--steps all presses at most twice the 5 items and 3 segments plus 1000)",
    );
  });
});

describe("a line shown in parts (docs/plan.md Phase 66, item 6)", () => {
  /** The reading of `id` with part `index` of `count` of its line shown. */
  const part = (id, index, count) =>
    screen(id, {
      text: `Part ${index + 1} of ${id}.`,
      part: { index, count },
    });

  it("counts each Space that shows a part as a step, and the last part's press on", () => {
    const walk = walkThrough([
      screen("a"),
      part("b", 0, 3),
      part("b", 1, 3),
      part("b", 2, 3),
      screen("c"),
    ]);
    expect(walk.stop).toBeNull();
    expect(walk.step).toBe(4);
    expect(walk.still).toBe(0);
  });

  it("names the part in the stuck line and the heartbeat", () => {
    const walk = walkThrough([[part("b", 1, 3), 0]]);
    expect(walk.heartbeat()).toBe(
      'step 0; 1 item seen; on screen: b "Part 2 of b." part 2 of 3',
    );
  });

  it("counts the pause tags of the items' lines (partCount), a part's press each", () => {
    expect(
      partCount([
        { id: "a", type: "text", text: "One{w} two{w=0.5} three{p}four{p=1}." },
        { id: "b", type: "text", text: "No pauses{nw}{fast}{cps=2}x{/cps}" },
        { id: "c", type: "image" },
        { id: "d", type: "text", text: "{{w} is no tag" },
        null,
      ]),
    ).toBe(5);
    expect(partCount([])).toBe(0);
  });

  it("lets the --steps all cap allow two presses for each part", () => {
    expect(capFor(5, 0, 2)).toBe(1014);
    const walk = startWalk({ ids: IDS, steps: "all", parts: 2 });
    for (let step = 0; walk.stop === null; step += 1) {
      walk.see(screen(step % 2 === 0 ? "a" : "b"), step);
    }
    expect(walk.stop).toMatchObject({ reason: "cap", step: 1014 });
    expect(walk.lines()[0]).toBe(
      "stopped after 1014 steps: gave up without reaching the story's end (--steps all presses at most twice the 5 items and 2 line parts plus 1000)",
    );
  });
});

describe("--until", () => {
  it("stops when the item first shows, and passes", () => {
    const walk = walkThrough(
      ["a", "b", "c", "d"].map((id) => screen(id)),
      { until: "c" },
    );
    expect(walk.stop).toMatchObject({ reason: "until", step: 2 });
    expect(walk.lines()[0]).toBe("stopped after 2 steps: reached c (--until)");
    expect(exitCode(walk, 0)).toBe(0);
  });

  it("stops at step 0 when the walk starts there (--start-at the same item)", () => {
    const walk = walkThrough([screen("c")], {
      until: "c",
      fromOpening: false,
    });
    expect(walk.stop).toMatchObject({ reason: "until", step: 0 });
  });

  it("fails a walk that ends without reaching it, saying so", () => {
    const ended = walkThrough(
      ["d", "e", "e"].map((id) => screen(id)),
      { until: "a", fromOpening: false },
    );
    expect(ended.stop).toMatchObject({ reason: "end", step: 1 });
    expect(ended.lines()).toContain("never reached a (--until)");
    expect(exitCode(ended, 0)).toBe(1);
    const counted = walkThrough(
      ["a", "b"].map((id) => screen(id)),
      { until: "e", steps: 1 },
    );
    expect(counted.stop).toMatchObject({ reason: "steps", step: 1 });
    expect(counted.lines()).toContain(
      "never reached e (--until); raise --steps or use --steps all",
    );
    expect(exitCode(counted, 0)).toBe(1);
  });
});

describe("the summary and the exit code", () => {
  const fullWalk = ["a", "b", "c", "d", "e", "e"];
  const missingC = ["a", "b", "d", "e", "e"];

  it("passes a walk from the opening that reached the end with every item shown (0)", () => {
    const walk = walkThrough(fullWalk.map((id) => screen(id)));
    expect(walk.lines()).toEqual([
      "story ended at step 4",
      "visited 5 of 5 items",
    ]);
    expect(exitCode(walk, 0)).toBe(0);
  });

  it("gives 3 for a walk from the opening that reached the end with items never shown, naming them", () => {
    const walk = walkThrough(missingC.map((id) => screen(id)));
    expect(walk.lines()).toEqual([
      "story ended at step 3",
      "visited 4 of 5 items",
      "never shown: c",
    ]);
    expect(exitCode(walk, 0)).toBe(3);
  });

  it("gives 1 for console or page errors, and 1 wins over 3", () => {
    expect(exitCode(walkThrough(fullWalk.map((id) => screen(id))), 2)).toBe(1);
    expect(exitCode(walkThrough(missingC.map((id) => screen(id))), 1)).toBe(1);
  });

  it("gives 1 for a walk that failed (the page went away), with its reason", () => {
    const walk = walkThrough([screen("a"), screen("b")]);
    walk.fail("Target closed");
    expect(walk.lines()[0]).toBe(
      "stopped after 1 step: the walk failed: Target closed",
    );
    expect(exitCode(walk, 0)).toBe(1);
  });

  it("gives 1 for a WebKit driver that timed out twice, naming the latest item on screen and the --start-at that resumes there; no visits follow", () => {
    const walk = walkThrough([screen("a"), screen("b"), screen("c")]);
    walk.driverTimedOut(
      "WebKit driver timed out twice (key timed out, then eval timed out)",
    );
    expect(walk.stopLines()).toEqual([
      "the walk stopped: WebKit driver timed out twice at item c (step 2); resume with --start-at c",
    ]);
    expect(walk.stop).toMatchObject({ reason: "driver", step: 2, id: "c" });
    expect(walk.toVisit()).toEqual([]);
    expect(exitCode(walk, 0)).toBe(1);
    // A screen naming no item keeps the latest item that was named.
    const unnamed = walkThrough([
      screen("a"),
      screen(null, { index: -1, foundBy: "none" }),
    ]);
    unnamed.driverTimedOut("timed out");
    expect(unnamed.stop.id).toBe("a");
    // Before any item was read there is none to resume from.
    const none = startWalk({ ids: IDS, steps: "all" });
    none.driverTimedOut("timed out");
    expect(none.stopLines()).toEqual([
      "the walk stopped: WebKit driver timed out twice at step 0, with no item id on screen to resume from",
    ]);
    expect(exitCode(none, 0)).toBe(1);
  });

  it("does not judge coverage for a walk from --start-at or one stopped before the end", () => {
    const started = walkThrough(
      ["d", "e", "e"].map((id) => screen(id)),
      { fromOpening: false },
    );
    expect(started.lines()).toEqual([
      "story ended at step 1",
      "visited 2 of 5 items",
    ]);
    expect(exitCode(started, 0)).toBe(0);
    const short = walkThrough(
      ["a", "b"].map((id) => screen(id)),
      { steps: 1 },
    );
    expect(short.lines()).toEqual([
      "stopped after 1 step",
      "visited 2 of 5 items",
    ]);
    expect(exitCode(short, 0)).toBe(0);
  });

  it("lists up to ten ids never shown, in manifest order, and how many more", () => {
    const ids = Array.from({ length: 15 }, (_, n) => `i${n}`);
    const walk = startWalk({ ids, steps: "all" });
    const at = (id) => ({ ...screen(id), index: ids.indexOf(id) });
    walk.see(at("i0"), 0);
    walk.see(at("i14"), 10);
    walk.see(at("i14"), 20);
    expect(walk.lines()).toEqual([
      "story ended at step 1",
      "visited 2 of 15 items",
      "never shown: i1, i2, i3, i4, i5, i6, i7, i8, i9, i10 and 3 more",
    ]);
  });

  it("says how many steps an older player left to the screen, and how many of those were guesses", () => {
    const walk = walkThrough([
      screen("a", { foundBy: "screen" }),
      screen("b", { foundBy: "saved place" }),
      screen("c", { foundBy: "guess", ambiguous: ["c", "d"] }),
      screen("d", { foundBy: "screen" }),
      screen("e", { foundBy: "screen" }),
      screen("e", { foundBy: "screen" }),
    ]);
    expect(walk.lines()).toContain(
      "6 of 6 steps named from the screen, not by the player (an older player), 1 of them a guess",
    );
  });

  it("says nothing of naming when the player named every step", () => {
    const walk = walkThrough(fullWalk.map((id) => screen(id)));
    expect(walk.lines().some((line) => line.includes("named"))).toBe(false);
  });
});

describe("routes going back (returnTo, docs/plan.md Phase 63 item 8, Phase 64 items 3 and 5)", () => {
  // intro doors | red-ask red-go red-back | green | end
  //   0     1   |   2       3       4     |   5   |  6
  const ids = [
    "intro",
    "doors",
    "red-ask",
    "red-go",
    "red-back",
    "green",
    "end",
  ];
  const route = (id, start, end, extra = {}) => ({
    id,
    label: id,
    start,
    end,
    ...extra,
  });
  const back = route("back", "red-back", "red-back", {
    label: "Choose again",
    result: "return",
    returnTo: "doors",
    filler: true,
  });
  const manifest = (backRoute = back, extra = {}) => ({
    items: ids.map((id) => ({ id, type: "text" })),
    branches: [
      {
        id: "doors",
        after: "doors",
        prompt: "?",
        continuingRoute: "green",
        continueAt: "end",
        routes: [
          route("red", "red-ask", "red-back", { result: "continue" }),
          route("green", "green", "green"),
        ],
      },
      {
        id: "red-sure",
        after: "red-ask",
        prompt: "Open it?",
        routes: [route("go", "red-go", "red-go"), backRoute],
        ...extra,
      },
    ],
  });
  const BACK = {
    decision: "red-sure",
    route: "back",
    routeIdx: 1,
    label: "Choose again",
    returnTo: "doors",
    filler: true,
    after: 2,
    afterId: "red-ask",
    first: 4,
    last: 4,
  };
  const at = (id, extra = {}) => ({
    ...screen(id),
    index: ids.indexOf(id),
    ...extra,
  });
  // The Play all walk: red-sure's "go", then green, never red-back.
  const PLAY_ALL = ["intro", "doors", "red-ask", "red-go", "green", "end"];
  const walked = (options = {}, readings = [...PLAY_ALL, "end"]) => {
    const walk = startWalk({
      ids,
      steps: "all",
      goingBack: goingBackRoutes(manifest()),
      ...options,
    });
    readings.forEach((id, n) => {
      if (walk.stop === null) walk.see(at(id), n * 10);
    });
    return walk;
  };

  it("are every route going back to an enclosing decision, filler or not, with where to pick it", () => {
    expect(goingBackRoutes(manifest())).toEqual([BACK]);
    const { filler: _filler, ...content } = back;
    expect(goingBackRoutes(manifest(content))).toEqual([
      { ...BACK, filler: false },
    ]);
    expect(goingBackRoutes(manifest({ ...back, filler: "yes" }))).toEqual([
      { ...BACK, filler: false },
    ]);
  });

  it("leave out a returnTo the player ignores", () => {
    for (const change of [
      { result: "ending" },
      { returnTo: "red-sure" },
      { returnTo: "nowhere" },
      { then: "tail" },
    ])
      expect(goingBackRoutes(manifest({ ...back, ...change }))).toEqual([]);
    // Every route going back: none does.
    const all = manifest();
    all.branches[1].routes[0] = {
      ...back,
      id: "go",
      start: "red-go",
      end: "red-go",
    };
    expect(goingBackRoutes(all)).toEqual([]);
  });

  it("goingBackIndexes keeps the filler ones' items only, which a Play all walk never shows", () => {
    expect([...goingBackIndexes(manifest())]).toEqual([4]);
    const { filler: _filler, ...content } = back;
    expect(goingBackIndexes(manifest(content)).size).toBe(0);
  });

  it("are visited after a walk that passed them by: each whose decision the walk reached and whose items it did not all show", () => {
    expect(walked().toVisit()).toEqual([BACK]);
    // A walk that showed red-back (a content route Play all took) has none.
    expect(
      walked({}, [
        ...PLAY_ALL.slice(0, 4),
        "red-back",
        "green",
        "end",
        "end",
      ]).toVisit(),
    ).toEqual([]);
    // A walk that never reached red-sure's item has none to visit.
    expect(walked({ steps: 1 }).toVisit()).toEqual([]);
    expect(walked({ steps: 1 }).stop.reason).toBe("steps");
    // A walk stopped by its --steps past the decision visits it.
    expect(walked({ steps: 3 }).toVisit()).toEqual([BACK]);
  });

  it("are not visited after a walk that failed, stuck, or missed its --until", () => {
    const failed = walked();
    failed.fail("the page went away");
    expect(failed.toVisit()).toEqual([]);
    const stuck = startWalk({
      ids,
      steps: "all",
      goingBack: goingBackRoutes(manifest()),
    });
    ["intro", "doors", "red-ask"].forEach((id, n) => {
      stuck.see(at(id), n * 10);
    });
    for (let n = 0; stuck.stop === null; n += 1) {
      stuck.see(at("red-ask"), 100 + n * 1000);
    }
    expect(stuck.stop.reason).toBe("stuck");
    expect(stuck.toVisit()).toEqual([]);
    const missed = walked({ until: "end", steps: 4 });
    expect(missed.untilMissed).toBe(true);
    expect(missed.toVisit()).toEqual([]);
    expect(missed.summaryLines().some((l) => l.startsWith("go-back"))).toBe(
      false,
    );
  });

  it("count their items once visited: every item shown, the summary saying how many were visited, exit 0", () => {
    const walk = walked();
    expect(exitCode(walk, 0)).toBe(3);
    expect(walk.neverShown()).toEqual(["red-back"]);
    walk.recordVisit(BACK, { reached: true, shown: [4] });
    expect(walk.lines()).toEqual([
      "story ended at step 5",
      "visited 7 of 7 items",
      "go-back routes: 1 visited after the walk",
    ]);
    expect(walk.shown()).toEqual(ids);
    expect(exitCode(walk, 0)).toBe(0);
  });

  it("say so when none was left to visit", () => {
    const walk = walked({}, [
      ...PLAY_ALL.slice(0, 4),
      "red-back",
      "green",
      "end",
      "end",
    ]);
    expect(walk.summaryLines()).toEqual([
      "visited 7 of 7 items",
      "go-back routes: none left to visit after the walk",
    ]);
    // A game without routes going back says nothing of them.
    expect(
      walkThrough(["a", "b", "e", "e"].map((id) => screen(id))).lines(),
    ).toEqual([
      "story ended at step 2",
      "visited 3 of 5 items",
      "never shown: c, d",
    ]);
  });

  it("one that could not be shown is reported, its items never shown, exit 3; one that failed on an error exits 1", () => {
    const walk = walked();
    walk.recordVisit(BACK, {
      reached: false,
      why: 'the choice "Open it?" at red-ask has no row 2',
    });
    expect(walk.summaryLines()).toEqual([
      "visited 6 of 7 items",
      "go-back routes: 0 of 1 visited after the walk",
      'go-back route back of choice red-sure not shown: the choice "Open it?" at red-ask has no row 2',
      "never shown: red-back",
    ]);
    expect(exitCode(walk, 0)).toBe(3);
    expect(exitCode(walk, 1)).toBe(1);
    const broken = walked();
    broken.recordVisit(BACK, {
      reached: false,
      why: "Target closed",
      error: true,
    });
    expect(exitCode(broken, 0)).toBe(1);
    // From --start-at (no coverage judged), a visit that failed still exits 3.
    const late = walked({ fromOpening: false });
    late.recordVisit(BACK, { reached: false, why: "no choice opened" });
    expect(late.judged).toBe(false);
    expect(exitCode(late, 0)).toBe(3);
  });

  it("in an --until span: those inside the span are visited and counted", () => {
    const options = {
      until: "end",
      span: untilSpan(manifest(), "intro", "end"),
    };
    const walk = walked(options, PLAY_ALL);
    expect(walk.stop.reason).toBe("until");
    expect(walk.toVisit()).toEqual([BACK]);
    expect(walk.spanMissed()).toEqual(["red-back"]);
    expect(exitCode(walk, 0)).toBe(3);
    walk.recordVisit(BACK, { reached: true, shown: [4] });
    expect(walk.lines()).toContain(
      "span: 7 of 7 items shown from intro to end",
    );
    expect(exitCode(walk, 0)).toBe(0);
    // A span that ends before the route going back leaves it alone.
    const short = walked({
      until: "red-go",
      span: untilSpan(manifest(), "intro", "red-go"),
    });
    expect(short.stop.reason).toBe("until");
    expect(short.toVisit()).toEqual([]);
    // From a start inside green, the span leaves out red and its route
    // going back.
    const green = walked(
      {
        until: "end",
        fromOpening: false,
        span: untilSpan(manifest(), "green", "end"),
      },
      ["red-ask", "green", "end"],
    );
    expect(green.toVisit()).toEqual([]);
  });
});

describe("a visit of a route going back (startVisit)", () => {
  const ROUTE = {
    decision: "sure",
    route: "back",
    routeIdx: 1,
    label: "Choose again",
    returnTo: "doors",
    filler: true,
    after: 1,
    afterId: "b",
    first: 3,
    last: 3,
  };
  const choice = (rows = [1, 2]) => ({
    choice: {
      prompt: "Open it?",
      rows: rows.map((number) => ({ number, label: `row ${number}` })),
    },
  });
  /**
   * Feeds `readings` ([reading, ms] or a reading, 10 ms apart) until the
   * visit ends; resolves with its answers.
   */
  const feed = (visit, readings) =>
    readings.flatMap((entry, n) => {
      if (visit.result !== null) return [];
      const [now, ms] = Array.isArray(entry) ? entry : [entry, n * 10];
      return [visit.see(now, ms)];
    });

  it("presses Space at the decision's item until its choice opens, picks the route's row, and steps through the route until the screen leaves it", () => {
    const visit = startVisit(ROUTE);
    expect(
      feed(visit, [
        screen("b"),
        screen("b", choice()),
        screen("d"),
        screen("a", choice()),
      ]),
    ).toEqual([
      { press: "Space" },
      { pick: 1 },
      { press: "Space" },
      { done: true },
    ]);
    expect(visit.result).toEqual({ reached: true, why: null, shown: [3] });
    expect(() => visit.see(screen("a"), 100)).toThrow(/after it ended/);
  });

  it("steps through a route of several items, a video's segments among them", () => {
    const visit = startVisit({ ...ROUTE, first: 2, last: 3 });
    const segment = (index) => ({ segment: { index, count: 2 } });
    expect(
      feed(visit, [
        screen("b", choice()),
        screen("c", segment(0)),
        screen("c", segment(1)),
        screen("d"),
        screen("e"),
      ]).at(-1),
    ).toEqual({ done: true });
    expect(visit.result).toEqual({ reached: true, why: null, shown: [2, 3] });
  });

  it("presses Space from a timed decision item's stop, through timed items, to the choice", () => {
    // `c`, the pause the choice opens after, and `b` move on by themselves.
    const late = { ...ROUTE, after: 2, afterId: "c" };
    const timed = new Set([1, 2]);
    const visit = startVisit(late, { timed });
    expect(
      feed(visit, [
        screen("a"),
        screen("b"),
        screen("c", choice()),
        screen("d"),
        screen("e"),
      ]),
    ).toEqual([
      { press: "Space" },
      { press: "Space" },
      { pick: 1 },
      { press: "Space" },
      { done: true },
    ]);
    expect(visit.result).toEqual({ reached: true, why: null, shown: [3] });
    // Another choice, or an item the reader stops at, is not on the way.
    const other = startVisit(late, { timed });
    feed(other, [screen("a"), screen("b", choice())]);
    expect(other.result.why).toMatch(/^no choice opened at c: on screen: b /);
    const past = startVisit(late, { timed: new Set([2]) });
    feed(past, [screen("a"), screen("b")]);
    expect(past.result.why).toMatch(/^no choice opened at c: on screen: b /);
  });

  it("starts at the decision's item alone when that is not timed", () => {
    const visit = startVisit({ ...ROUTE, after: 2, afterId: "c" });
    feed(visit, [screen("b")]);
    expect(visit.result.why).toMatch(/^no choice opened at c: on screen: b /);
  });

  it("fails when no choice opens at the decision's item", () => {
    const visit = startVisit(ROUTE);
    feed(visit, [screen("b"), screen("c")]);
    expect(visit.result).toEqual({
      reached: false,
      why: 'no choice opened at b: on screen: c "The line of c."',
      shown: [],
    });
  });

  it("fails when the choice has no row for the route", () => {
    const visit = startVisit(ROUTE);
    feed(visit, [screen("b", choice([1]))]);
    expect(visit.result.why).toBe('the choice "Open it?" at b has no row 2');
  });

  it("fails when the pick shows something other than the route", () => {
    const visit = startVisit(ROUTE);
    feed(visit, [screen("b", choice()), screen("c")]);
    expect(visit.result.why).toBe(
      'picking row 2 ("Choose again") showed c "The line of c.", not the route',
    );
    const open = startVisit(ROUTE);
    feed(open, [screen("b", choice()), screen("b", choice())]);
    expect(open.result.why).toMatch(
      /^picking row 2 \("Choose again"\) showed b /,
    );
  });

  it("fails on a stuck player inside the route, keeping what it showed", () => {
    const visit = startVisit({ ...ROUTE, last: 4 });
    const readings = [screen("b", choice()), screen("d")];
    for (let n = 0; n <= STUCK_PRESSES; n += 1) {
      readings.push([screen("d"), 100 + n * 1000]);
    }
    feed(visit, readings);
    expect(visit.result.reached).toBe(false);
    expect(visit.result.why).toMatch(
      /^Space changed nothing 5 times in \d+\.\d s \(a stuck player\), on screen: d /,
    );
    expect(visit.result.shown).toEqual([3]);
  });

  it("gives up after twice its items and segments plus 20 presses", () => {
    // From b to e: 4 items, 1 segment: 30 presses.
    const visit = startVisit({ ...ROUTE, last: 4 }, { segments: 1 });
    const actions = feed(visit, [
      screen("b", choice()),
      ...Array.from({ length: 40 }, (_, n) => screen(n % 2 === 0 ? "d" : "e")),
    ]);
    const presses = actions.filter((action) => action.press !== undefined);
    expect(presses.length).toBe(30);
    expect(visit.result.why).toMatch(/^gave up after 30 presses, on screen: /);
  });
});

describe("the heartbeat", () => {
  it("names the step (of N for a number), the items seen and the screen", () => {
    const counted = walkThrough(
      ["a", "b", "b"].map((id) => screen(id)),
      { steps: 12000 },
    );
    expect(counted.heartbeat()).toBe(
      'step 2 of 12,000; 2 items seen; on screen: b "The line of b."',
    );
    const all = walkThrough(["a"].map((id) => screen(id)));
    expect(all.heartbeat()).toBe(
      'step 0; 1 item seen; on screen: a "The line of a."',
    );
  });
});

describe("readArgs", () => {
  it("reads --version anywhere on the line, ahead of anything wrong with the rest", () => {
    for (const argv of [
      ["--version"],
      ["game", "--version"],
      ["--version", "game", "--steps", "x"],
      ["--engine", "safari", "--version"],
    ]) {
      expect(readArgs(argv), JSON.stringify(argv)).toEqual({ version: true });
    }
    expect(USAGE).toContain("node check-game.mjs --version");
  });

  it("reads the folder and every option, --steps defaulting to 10", () => {
    expect(readArgs(["game"])).toEqual({
      folder: "game",
      engine: "auto",
      steps: 10,
      startAt: null,
      until: null,
      mediaCheck: true,
      trace: null,
      language: null,
      http: false,
    });
    expect(
      readArgs([
        "--engine",
        "webkit",
        "game",
        "--steps",
        "all",
        "--start-at",
        "x",
        "--until",
        "y",
        "--trace",
        "out/trace.jsonl",
        "--lang",
        "de",
        "--http",
      ]),
    ).toEqual({
      folder: "game",
      engine: "webkit",
      steps: "all",
      startAt: "x",
      until: "y",
      mediaCheck: true,
      trace: "out/trace.jsonl",
      language: "de",
      http: true,
    });
    expect(readArgs(["game", "--steps", "0"]).steps).toBe(0);
  });

  it("reads --url as the folder's address, http or https ending in a slash, and not with --http", () => {
    expect(
      readArgs(["game", "--url", "https://example.com/kinetic/"]).http,
    ).toEqual({ url: "https://example.com/kinetic/" });
    expect(readArgs(["game", "--url", "http://127.0.0.1:8000/"]).http).toEqual({
      url: "http://127.0.0.1:8000/",
    });
    for (const url of [
      "https://example.com/kinetic",
      "ftp://example.com/",
      "example.com/",
    ]) {
      expect(readArgs(["game", "--url", url]).error, url).toBe(
        `--url takes the folder's http or https address ending in "/", not ${url}`,
      );
    }
    expect(
      readArgs(["game", "--http", "--url", "https://example.com/"]).error,
    ).toBe("give --http or --url, not both");
  });

  it("reads --lang and its tag, which it leaves for the manifest to judge", () => {
    expect(readArgs(["game", "--lang", "de"])).toMatchObject({
      folder: "game",
      language: "de",
      steps: 10,
    });
    expect(readArgs(["--lang", "zh-Hans", "game"]).language).toBe("zh-Hans");
    expect(readArgs(["game", "--lang"])).toHaveProperty("error");
    expect(readArgs(["game", "--lang", "--steps", "3"])).toHaveProperty(
      "error",
    );
    expect(USAGE).toContain("[--lang TAG]");
  });

  it("makes --until walk with --steps all unless --steps is given", () => {
    expect(readArgs(["game", "--until", "y"]).steps).toBe("all");
    expect(readArgs(["game", "--until", "y", "--steps", "3"]).steps).toBe(3);
    expect(readArgs(["game", "--steps", "10", "--until", "y"]).steps).toBe(10);
    expect(readArgs(["game", "--start-at", "x"]).steps).toBe(10);
  });

  it("reads --no-media-check, which takes no value, anywhere on the line", () => {
    expect(readArgs(["--no-media-check", "game"]).mediaCheck).toBe(false);
    expect(
      readArgs(["game", "--no-media-check", "--steps", "all"]),
    ).toMatchObject({ folder: "game", steps: "all", mediaCheck: false });
    expect(USAGE).toContain("[--no-media-check]");
  });

  it("refuses a missing folder, a bad --engine, a bad --steps, an option without a value or an unknown option", () => {
    for (const argv of [
      [],
      ["game", "--engine", "safari"],
      ["game", "--engine", "WebKit"],
      ["game", "--steps", "x"],
      ["game", "--steps", "-1"],
      ["game", "--steps", "1.5"],
      ["game", "--steps"],
      ["game", "--until"],
      ["game", "--start-at", "--until", "y"],
      ["game", "--fast"],
      ["game", "--media-check"],
      ["game", "other"],
      ["game", "--trace"],
      ["game", "--trace", "--steps", "3"],
      ["game", "--trace", ""],
    ]) {
      expect(readArgs(argv), JSON.stringify(argv)).toHaveProperty("error");
    }
  });
});

describe("readArgs --trace", () => {
  it("takes the file to write the trace to, in the usage too", () => {
    expect(readArgs(["--trace", "t.jsonl", "game"]).trace).toBe("t.jsonl");
    expect(USAGE).toContain("[--trace FILE]");
  });

  it("refuses --trace without a file, naming it", () => {
    expect(readArgs(["game", "--trace"]).error).toBe("--trace needs a value");
    expect(readArgs(["game", "--trace", ""]).error).toBe(
      "--trace takes a file to write, not an empty name",
    );
  });
});

describe("traceSummaryLine", () => {
  it("says how many records were written to the file and how many dropped, grouped by thousands", () => {
    expect(
      traceSummaryLine({ written: 12345, dropped: 0, file: "/t/a.jsonl" }),
    ).toBe("trace: 12,345 records written to /t/a.jsonl, 0 dropped");
    expect(
      traceSummaryLine({ written: 1, dropped: 2001, file: "/t/a.jsonl" }),
    ).toBe("trace: 1 record written to /t/a.jsonl, 2,001 dropped");
  });
});

describe("traceSummaryLine for a partial trace", () => {
  it("says the file holds the records up to the last drain, and why the rest were not read", () => {
    expect(
      traceSummaryLine({
        written: 26700,
        dropped: 0,
        file: "/t/a.jsonl",
        partial: { after: "step 26701", why: "WebKit driver: eval timed out" },
      }),
    ).toBe(
      "trace: 26,700 records written to /t/a.jsonl, 0 dropped; partial: the records after step 26701 were not read (WebKit driver: eval timed out)",
    );
  });
});

describe("resumeCommand (the command a driver timeout prints)", () => {
  const args = (argv) => readArgs(argv);

  it("repeats the walk's options with --start-at the item and a --trace file of its own", () => {
    expect(
      resumeCommand(
        args([
          "game",
          "--steps",
          "all",
          "--lang",
          "en",
          "--trace",
          "out/trace.jsonl",
        ]),
        "s12-04",
        26735,
      ),
    ).toBe(
      "kinetic check game --steps all --start-at s12-04 --trace out/trace-from-s12-04.jsonl --lang en",
    );
  });

  it("gives the steps left, the engine, --until, --no-media-check and the HTTP options as given", () => {
    expect(
      resumeCommand(
        args([
          "game",
          "--engine",
          "webkit",
          "--steps",
          "500",
          "--start-at",
          "a",
          "--until",
          "z",
          "--no-media-check",
          "--http",
        ]),
        "m",
        120,
      ),
    ).toBe(
      "kinetic check game --engine webkit --steps 380 --start-at m --until z --no-media-check --http",
    );
    expect(resumeCommand(args(["game", "--steps", "5"]), "m", 9)).toBe(
      "kinetic check game --steps 1 --start-at m",
    );
    expect(
      resumeCommand(
        args(["game", "--url", "https://example.test/g/", "--trace", "t"]),
        "m",
        3,
      ),
    ).toBe(
      "kinetic check game --steps 7 --start-at m --trace t-from-m --url https://example.test/g/",
    );
  });

  it("quotes words the shell would split, and keeps an id's odd characters out of the trace file's name", () => {
    expect(
      resumeCommand(
        args(["my game", "--trace", "a.b/trace", "--steps", "all"]),
        "it's/1",
        4,
      ),
    ).toBe(
      "kinetic check 'my game' --steps all --start-at 'it'\\''s/1' --trace a.b/trace-from-it_s_1",
    );
  });
});

describe("headerLine", () => {
  it("names the engine, the folder and the folder's player version, unknown for an older player", () => {
    expect(headerLine("webkit", "/games/demo", "1.8.0-dev")).toBe(
      "webkit: /games/demo (Kinetic 1.8.0-dev)",
    );
    expect(headerLine("chrome", "/games/old", null)).toBe(
      "chrome: /games/old (Kinetic unknown)",
    );
  });

  it("ends with the game language shown for a --lang walk, and is as before without one", () => {
    expect(headerLine("webkit", "/games/demo", "1.10.0", "de")).toBe(
      "webkit: /games/demo (Kinetic 1.10.0), language de",
    );
    expect(headerLine("webkit", "/games/demo", "1.10.0", null)).toBe(
      "webkit: /games/demo (Kinetic 1.10.0)",
    );
  });

  it("ends with the page's address for an --http walk", () => {
    expect(
      headerLine(
        "chrome",
        "/games/demo",
        "1.12.0",
        null,
        "http://127.0.0.1:5000/index.html",
      ),
    ).toBe(
      "chrome: /games/demo (Kinetic 1.12.0), over HTTP at http://127.0.0.1:5000/index.html",
    );
  });
});

describe("--lang (docs/plan.md Phase 56, item 10)", () => {
  const manifest = {
    language: "en",
    languages: ["de", "ja"],
    items: [
      { id: "a", text: "First line." },
      { id: "b", text: "Second line." },
      { id: "pic" },
      { id: "c", text: "Third line." },
      { id: "d", text: "Fourth line." },
    ],
  };
  const de = {
    language: "de",
    items: {
      a: { text: "Erste Zeile.", from: baseHash("First line.") },
      // c: no translation; d: blank, which the player also falls back on.
      b: { text: "Zweite Zeile.", from: baseHash("An older second line.") },
      d: { text: "  ", from: baseHash("Fourth line.") },
    },
  };

  it("offers the base (default en) and each listed language", () => {
    expect(gameLanguages(manifest)).toEqual(["en", "de", "ja"]);
    expect(gameLanguages({ items: [] })).toEqual(["en"]);
    expect(gameLanguages({ language: "ja", languages: ["en"] })).toEqual([
      "ja",
      "en",
    ]);
  });

  it("refuses a tag the game does not offer, naming those it does", () => {
    expect(languageProblem(manifest, "de")).toBeNull();
    expect(languageProblem(manifest, "en")).toBeNull();
    expect(languageProblem(manifest, "xx")).toBe(
      'this game has no language "xx" (--lang); it offers en, de, ja',
    );
    expect(languageProblem(manifest, "DE")).not.toBeNull();
    expect(languageProblem({ items: [] }, "de")).toContain("it offers en");
  });

  it("hashes base text as the validator does (the first 8 hex of its SHA-256)", () => {
    // Reference values from kinetic_extract.language_file.base_hash.
    expect(baseHash("A thought: unspoken.")).toBe("973109b1");
    expect(baseHash("Grüße, 世界")).toBe("49837434");
  });

  it("counts the lines met that fell back to the base and those translated from an older base text, in manifest order", () => {
    expect(
      languageLines({
        manifest,
        tag: "de",
        file: de,
        shown: ["d", "pic", "c", "b", "a"],
      }),
    ).toEqual([
      "de fallback lines: 2 of 4 met (no translation, the base text shown): c, d",
      "de stale lines: 1 of 4 met (translated from an older base text): b",
    ]);
  });

  it("counts only the lines the walk met, and says none when nothing fell back or went stale", () => {
    expect(
      languageLines({ manifest, tag: "de", file: de, shown: ["a", "pic"] }),
    ).toEqual([
      "de fallback lines: none of 1 met (no translation, the base text shown)",
      "de stale lines: none of 1 met (translated from an older base text)",
    ]);
  });

  it("takes a translation without a recorded hash as not stale, and a missing file as every line falling back", () => {
    const unchecked = { language: "ja", items: { a: { text: "一行目。" } } };
    expect(
      languageLines({ manifest, tag: "ja", file: unchecked, shown: ["a"] })[1],
    ).toBe(
      "ja stale lines: none of 1 met (translated from an older base text)",
    );
    expect(
      languageLines({ manifest, tag: "ja", file: null, shown: ["a", "b"] })[0],
    ).toBe(
      "ja fallback lines: 2 of 2 met (no translation, the base text shown): a, b",
    );
  });

  it("names at most ten ids and counts the rest", () => {
    const many = {
      language: "en",
      languages: ["de"],
      items: Array.from({ length: 12 }, (_, n) => ({
        id: `i${n}`,
        text: `Line ${n}.`,
      })),
    };
    const [fallbacks] = languageLines({
      manifest: many,
      tag: "de",
      file: { language: "de", items: {} },
      shown: many.items.map((it) => it.id),
    });
    expect(fallbacks).toBe(
      "de fallback lines: 12 of 12 met (no translation, the base text shown): i0, i1, i2, i3, i4, i5, i6, i7, i8, i9 and 2 more",
    );
  });

  it("says the base language has nothing to check", () => {
    expect(
      languageLines({ manifest, tag: "en", file: null, shown: ["a"] }),
    ).toEqual(["language en: the game's own, no translation to check"]);
  });
});

describe("check-game.mjs --version", () => {
  const here = dirname(fileURLToPath(import.meta.url));
  const version = readFileSync(resolve(here, "../../../VERSION"), "utf8");

  it("prints `Kinetic <VERSION>` and exits 0, opening nothing", async () => {
    const scratch = resolve(here, "../../../.tmp");
    mkdirSync(scratch, { recursive: true });
    const cwd = mkdtempSync(join(scratch, "check-game-version-"));
    try {
      const run = await new Promise((done) => {
        execFile(
          process.execPath,
          [join(here, "check-game.mjs"), "--version"],
          { cwd },
          (error, stdout, stderr) => done({ error, stdout, stderr }),
        );
      });
      expect(run).toEqual({
        error: null,
        stdout: `Kinetic ${version.trim()}\n`,
        stderr: "",
      });
    } finally {
      rmSync(cwd, { recursive: true, force: true });
    }
  });
});

describe("check-game.mjs --trace FILE it cannot write", () => {
  const here = dirname(fileURLToPath(import.meta.url));

  it("exits 2 naming the file, before any browser starts", async () => {
    const scratch = resolve(here, "../../../.tmp");
    mkdirSync(scratch, { recursive: true });
    const cwd = mkdtempSync(join(scratch, "check-game-trace-"));
    try {
      const run = await new Promise((done) => {
        execFile(
          process.execPath,
          [join(here, "check-game.mjs"), "game", "--trace", cwd],
          { cwd },
          (error, stdout, stderr) =>
            done({ code: error?.code ?? 0, stdout, stderr }),
        );
      });
      expect(run.code).toBe(2);
      expect(run.stdout).toBe("");
      expect(run.stderr).toContain(`check-game: cannot write --trace ${cwd}`);
    } finally {
      rmSync(cwd, { recursive: true, force: true });
    }
  });
});

describe("check-game.mjs --lang", () => {
  const here = dirname(fileURLToPath(import.meta.url));

  it("exits 2 for a language the game does not offer, before any browser starts", async () => {
    const scratch = resolve(here, "../../../.tmp");
    mkdirSync(scratch, { recursive: true });
    const folder = mkdtempSync(join(scratch, "check-game-lang-"));
    try {
      writeFileSync(
        join(folder, "manifest.json"),
        JSON.stringify({ language: "en", languages: ["de"], items: [] }),
      );
      const run = await new Promise((done) => {
        execFile(
          process.execPath,
          [join(here, "check-game.mjs"), folder, "--lang", "fr"],
          (error, stdout, stderr) => done({ error, stdout, stderr }),
        );
      });
      expect(run.error?.code).toBe(2);
      expect(run.stdout).toBe("");
      expect(run.stderr).toBe(
        'check-game: this game has no language "fr" (--lang); it offers en, de\n',
      );
    } finally {
      rmSync(folder, { recursive: true, force: true });
    }
  });
});

describe("windowFor (the overflow check's window)", () => {
  it("is the manifest's size when it fits a 1920 x 1200 screen", () => {
    expect(windowFor({ width: 960, height: 540 })).toEqual({
      width: 960,
      height: 540,
    });
    expect(windowFor({ width: 1920, height: 1080 })).toEqual({
      width: 1920,
      height: 1080,
    });
  });
  it("is scaled down, its shape kept, to fit 1920 x 1200", () => {
    expect(windowFor({ width: 3840, height: 2160 })).toEqual({
      width: 1920,
      height: 1080,
    });
    expect(windowFor({ width: 1600, height: 2400 })).toEqual({
      width: 800,
      height: 1200,
    });
  });
  it("is scaled up to reach 480 x 270, within 1920 x 1200", () => {
    expect(windowFor({ width: 240, height: 135 })).toEqual({
      width: 480,
      height: 270,
    });
    expect(windowFor({ width: 10, height: 10 })).toEqual({
      width: 480,
      height: 480,
    });
    expect(windowFor({ width: 1000, height: 10 })).toEqual({
      width: 1920,
      height: 19,
    });
  });
  it("is 1280 x 720 without a usable size", () => {
    for (const manifest of [
      null,
      {},
      { width: 0, height: 540 },
      { width: "960", height: 540 },
      { width: 960.5, height: 540 },
    ]) {
      expect(windowFor(manifest)).toEqual({ width: 1280, height: 720 });
    }
  });
});

describe("overflowWarning and overflowSummaryLine", () => {
  const size = { width: 960, height: 540 };
  const none = { top: 0, bottom: 0, left: 0, right: 0, column: 0 };
  it("names the item, the window and each edge the line runs past", () => {
    expect(overflowWarning("long-line", size, { ...none, top: 42 })).toBe(
      "warning: long-line: its line overflows at 960 x 540: 42 px above the screen",
    );
    expect(
      overflowWarning("word", size, {
        ...none,
        right: 7,
        left: 3,
        bottom: 1,
        column: 120,
      }),
    ).toBe(
      "warning: word: its line overflows at 960 x 540: 1 px below the screen, 3 px past the screen's left edge, 7 px past the screen's right edge, 120 px wider than its column (a word too long to wrap)",
    );
  });
  it("measures a line in a text box against its box, named", () => {
    expect(
      overflowWarning("chat-9", size, {
        ...none,
        top: 30,
        bottom: 2,
        left: 4,
        right: 5,
        box: "phone",
      }),
    ).toBe(
      "warning: chat-9: its line overflows at 960 x 540: 30 px above its box 'phone', 2 px below its box 'phone', 4 px past the left edge of its box 'phone', 5 px past the right edge of its box 'phone'",
    );
  });
  it("sums up the lines that overflowed, up to ten ids", () => {
    expect(overflowSummaryLine(size, [])).toBe(
      "line overflow at 960 x 540: none",
    );
    expect(overflowSummaryLine(size, ["a"])).toBe(
      "line overflow at 960 x 540: 1 line: a",
    );
    const ids = Array.from({ length: 12 }, (_, n) => `l${n}`);
    expect(overflowSummaryLine(size, ids)).toBe(
      "line overflow at 960 x 540: 12 lines: l0, l1, l2, l3, l4, l5, l6, l7, l8, l9 and 2 more",
    );
  });
});

describe("mediaCheckLine", () => {
  it("says how many files are checked out of how many, grouped by thousands", () => {
    expect(mediaCheckLine({ checked: 1234, total: 60093 })).toBe(
      "media check: 1,234 of 60,093 files checked",
    );
    expect(mediaCheckLine({ checked: 0, total: 1 })).toBe(
      "media check: 0 of 1 file checked",
    );
  });
});

describe("shown", () => {
  it("lists the ids shown so far, each once, in manifest order", () => {
    const walk = startWalk({ ids: IDS, steps: 10 });
    expect(walk.shown()).toEqual([]);
    for (const id of ["a", "c", "b", "c"]) walk.see(screen(id), 0);
    expect(walk.shown()).toEqual(["a", "b", "c"]);
  });
});

describe("mediaSummaryLine", () => {
  it("says how many files loaded during the walk, how many were checked after it and how many of those the player never requested", () => {
    expect(
      mediaSummaryLine({ loaded: 802, checked: 60122, neverRequested: 8 }),
    ).toBe(
      "media: 60,924 files: 802 loaded during the walk, 60,122 checked after it (8 never requested)",
    );
    expect(mediaSummaryLine({ loaded: 1, checked: 0, neverRequested: 0 })).toBe(
      "media: 1 file: 1 loaded during the walk, 0 checked after it (0 never requested)",
    );
  });
});

// The demo's shape: a lead-in, a decision whose returning route 1 holds a
// nested decision (1a continues, 1b returns), an ending route 2, and an
// aftermath from after-start.
const SPAN_IDS = [
  "intro", // 0
  "decide", // 1
  "r1-start", // 2
  "r1-nest", // 3
  "nest-a", // 4
  "nest-b", // 5
  "r1-end", // 6
  "r2-start", // 7
  "r2-end", // 8
  "after-start", // 9
  "after-end", // 10
];
const SPAN_MANIFEST = {
  items: SPAN_IDS.map((id) => ({ id, type: "text", text: id })),
  branches: [
    {
      id: "nested",
      after: "r1-nest",
      routes: [
        { id: "a", start: "nest-a", end: "nest-a" },
        { id: "b", start: "nest-b", end: "nest-b", result: "return" },
      ],
      continuingRoute: "a",
      continueAt: "r1-end",
    },
    {
      id: "outer",
      after: "decide",
      routes: [
        { id: "r1", start: "r1-start", end: "r1-end", result: "return" },
        { id: "r2", start: "r2-start", end: "r2-end" },
      ],
      continuingRoute: "r1",
      continueAt: "after-start",
    },
  ],
};
const spanIds = (span) => span.indexes.map((n) => SPAN_IDS[n]);

describe("untilSpan", () => {
  it("is the plain span in manifest order from a main-line start", () => {
    const span = untilSpan(SPAN_MANIFEST, "intro", "after-start");
    expect(span).toMatchObject({ start: "intro", until: "after-start" });
    expect(spanIds(span)).toEqual(SPAN_IDS.slice(0, 10));
  });

  it("leaves out the other routes of the decision a start inside a continuing route lies in", () => {
    expect(
      spanIds(untilSpan(SPAN_MANIFEST, "r1-start", "after-start")),
    ).toEqual([
      "r1-start",
      "r1-nest",
      "nest-a",
      "nest-b",
      "r1-end",
      "after-start",
    ]);
  });

  it("leaves out the other routes of every enclosing decision, nested ones too", () => {
    expect(spanIds(untilSpan(SPAN_MANIFEST, "nest-a", "after-end"))).toEqual([
      "nest-a",
      "r1-end",
      "after-start",
      "after-end",
    ]);
  });

  it("from a start inside a returning route, leaves out its siblings alike", () => {
    expect(spanIds(untilSpan(SPAN_MANIFEST, "nest-b", "after-start"))).toEqual([
      "nest-b",
      "r1-end",
      "after-start",
    ]);
    expect(spanIds(untilSpan(SPAN_MANIFEST, "r2-start", "after-end"))).toEqual([
      "r2-start",
      "r2-end",
      "after-start",
      "after-end",
    ]);
  });

  it("holds the start alone when --until is the start", () => {
    expect(spanIds(untilSpan(SPAN_MANIFEST, "r1-end", "r1-end"))).toEqual([
      "r1-end",
    ]);
  });

  it("has no items when --until comes before the start in manifest order", () => {
    expect(untilSpan(SPAN_MANIFEST, "r2-start", "r1-start")).toEqual({
      start: "r2-start",
      until: "r1-start",
      before: true,
      indexes: [],
    });
  });
});

describe("a walk's --until span", () => {
  const walkTo = (start, until, shown) => {
    const walk = startWalk({
      ids: SPAN_IDS,
      steps: "all",
      until,
      fromOpening: false,
      span: untilSpan(SPAN_MANIFEST, start, until),
    });
    const at = (id) => ({ ...screen(id), index: SPAN_IDS.indexOf(id) });
    shown.forEach((id, n) => {
      walk.see(at(id), n * 1000);
    });
    return walk;
  };

  it("says every span item was shown, exit 0", () => {
    const walk = walkTo("r1-start", "after-start", [
      "r1-start",
      "r1-nest",
      "nest-b",
      "nest-a",
      "r1-end",
      "r2-start",
      "r2-end",
      "after-start",
    ]);
    expect(walk.lines()).toContain(
      "span: 6 of 6 items shown from r1-start to after-start",
    );
    expect(
      walk.lines().some((l) => l.startsWith("not shown in the span")),
    ).toBe(false);
    expect(exitCode(walk, 0)).toBe(0);
  });

  it("names the span items not shown, in manifest order, exit 3 (1 wins)", () => {
    const walk = walkTo("intro", "after-start", [
      "intro",
      "decide",
      "r2-start",
      "r2-end",
      "after-start",
    ]);
    expect(walk.lines()).toContain(
      "span: 5 of 10 items shown from intro to after-start",
    );
    expect(walk.lines()).toContain(
      "not shown in the span: r1-start, r1-nest, nest-a, nest-b, r1-end",
    );
    expect(exitCode(walk, 0)).toBe(3);
    expect(exitCode(walk, 2)).toBe(1);
  });

  it("names at most ten and counts the rest", () => {
    const ids = Array.from({ length: 15 }, (_, n) => `i${n}`);
    const manifest = { items: ids.map((id) => ({ id, type: "text" })) };
    const walk = startWalk({
      ids,
      steps: "all",
      until: "i14",
      fromOpening: false,
      span: untilSpan(manifest, "i0", "i14"),
    });
    walk.see({ ...screen("i0"), index: 0 }, 0);
    walk.see({ ...screen("i14"), index: 14 }, 1000);
    expect(walk.lines()).toContain(
      "not shown in the span: i1, i2, i3, i4, i5, i6, i7, i8, i9, i10 and 3 more",
    );
  });

  it("says a span is empty when --until comes before the start, without exit 3", () => {
    const walk = walkTo("r2-start", "r1-start", [
      "r2-start",
      "r2-end",
      "r1-start",
    ]);
    expect(walk.lines()).toContain(
      "span: none: r1-start comes before r2-start in manifest order",
    );
    expect(exitCode(walk, 0)).toBe(0);
  });

  it("reports no span when --until was not reached", () => {
    const walk = startWalk({
      ids: SPAN_IDS,
      steps: 1,
      until: "after-start",
      fromOpening: false,
      span: untilSpan(SPAN_MANIFEST, "intro", "after-start"),
    });
    walk.see({ ...screen("intro"), index: 0 }, 0);
    walk.see({ ...screen("decide"), index: 1 }, 1000);
    expect(walk.lines().some((l) => l.startsWith("span:"))).toBe(false);
    expect(exitCode(walk, 0)).toBe(1);
  });
});

describe("timed items (moveOn, docs/plan.md Phase 66 item 1)", () => {
  // b, c and d move on by themselves; a and e wait for the reader.
  const ITEMS = [
    { id: "a", type: "image", file: "a.jpg", text: "Wait here." },
    { id: "b", type: "image", file: "b.jpg", moveOn: 0.04 },
    { id: "c", type: "image", file: "c.jpg", moveOn: 0.04 },
    { id: "d", type: "image", file: "d.jpg", moveOn: 0.04 },
    { id: "e", type: "image", file: "e.jpg", text: "And here." },
  ];

  it("counts the items a step's reading passed as shown by that step", () => {
    const walk = walkThrough([
      screen("a", { passed: ["a"] }),
      screen("e", { passed: ["b", "c", "d", "e"] }),
      screen("e", { endCard: CARD, passed: [] }),
    ]);
    expect(walk.stop).toMatchObject({ reason: "end", step: 1 });
    expect(walk.visited).toBe(5);
    expect(walk.neverShown()).toEqual([]);
    expect(walk.shown()).toEqual(IDS);
  });

  it("reaches --until on an item that passed between two readings", () => {
    const walk = walkThrough(
      [screen("a"), screen("e", { passed: ["b", "c", "d", "e"] })],
      { until: "c" },
    );
    expect(walk.stop).toMatchObject({ reason: "until", step: 1 });
  });

  it("names the timed items a step passed in its line, not its own", () => {
    const now = screen("e", { passed: ["a", "b", "c", "d", "e", "c"] });
    expect(passedTimed(now, ITEMS)).toEqual(["b", "c", "d"]);
    expect(timedNote(passedTimed(now, ITEMS))).toBe(
      " (after 3 timed items: b, c, d)",
    );
    expect(timedNote([])).toBe("");
    // A line with text is no timed item, whatever its moveOn says.
    expect(
      passedTimed(screen("e", { passed: ["a"] }), [{ ...ITEMS[0], moveOn: 1 }]),
    ).toEqual([]);
  });

  it("a visit counts the route's timed items that passed", () => {
    const route = {
      decision: "d1",
      route: "r",
      routeIdx: 0,
      label: "Go",
      after: 0,
      afterId: "a",
      first: 1,
      last: 3,
      returnTo: "d0",
      filler: false,
    };
    const indexOf = new Map(IDS.map((id, n) => [id, n]));
    const visit = startVisit(route, { indexOf });
    const rows = [{ number: 1, label: "Go", seen: false, next: null }];
    expect(
      visit.see(screen("a", { choice: { prompt: "?", rows } }), 0),
    ).toEqual({ pick: 0 });
    expect(visit.see(screen("b"), 10)).toEqual({ press: "Space" });
    expect(visit.see(screen("e", { passed: ["c", "d", "e"] }), 20)).toEqual({
      done: true,
    });
    expect(visit.result).toMatchObject({ reached: true, shown: [1, 2, 3] });
  });
});

describe("whole routes (docs/plan.md Phase 69 item 2c)", () => {
  const again = (walk) =>
    walk.summaryLines().find((line) => line.includes("read again")) ?? null;

  it("counts the times it went back, the other jumps and the items read again", () => {
    const walk = walkThrough([
      screen("a"),
      screen("b"),
      screen("c", { passed: ["b", "c"] }),
      // The choice drawn over its item again is no reading of it.
      screen("a", { choice: { prompt: "?", rows: [] }, passed: ["a"] }),
      screen("d", { jumps: ["route"], passed: ["d"] }),
      screen("b", { jumps: ["part"], passed: ["b"] }),
      screen("e", { endCard: CARD, passed: ["e"] }),
      screen("e", { endCard: CARD, passed: ["e"] }),
    ]);
    expect(walk.stop?.reason).toBe("end");
    expect(again(walk)).toBe(
      "went back for a choice's next route 1 time, jumped to another part of the story 1 time, 1 item read again",
    );
  });

  it("does not count what a skip passed as read again", () => {
    const walk = walkThrough([
      screen("a"),
      screen("b"),
      screen("c"),
      screen("d", { passed: ["b", "c", "d"], skipped: ["b", "c"] }),
      screen("e"),
      screen("e"),
    ]);
    expect(again(walk)).toBe(null);
  });

  it("says nothing of it for a walk that only read on", () => {
    expect(again(walkThrough([...IDS, "e"].map((id) => screen(id))))).toBe(
      null,
    );
  });

  const branches = [
    {
      id: "bag",
      after: "a",
      routes: [
        { id: "map", start: "b", end: "b" },
        { id: "lamp", start: "c", end: "c" },
      ],
      shared: [{ id: "night", start: "d", end: "e", between: true }],
    },
    {
      id: "gate",
      after: "f",
      follows: "bag",
      routes: [
        { id: "by-map", start: "g", end: "g", when: ["map"] },
        { id: "by-lamp", start: "h", end: "h", when: ["lamp"] },
      ],
    },
    {
      id: "inn",
      after: "i",
      follows: "hat",
      routes: [{ id: "deep", start: "j", end: "k", when: [["x", "bag", "y"]] }],
    },
  ];
  const manifest = {
    items: [..."abcdefghijkl"].map((id) => ({ id, type: "text", text: id })),
    branches,
  };

  it("allows --steps all two presses more a route, and a between scene each time it is read", () => {
    expect(againAllowance(manifest)).toBe(2 * 5);
    // A third route reads the scene's two items once more.
    const [bag, ...rest] = branches;
    const third = { id: "rope", start: "l", end: "l" };
    const three = { ...bag, routes: [...bag.routes, third] };
    expect(againAllowance({ ...manifest, branches: [three, ...rest] })).toBe(
      2 * 6 + 2 * 2,
    );
    expect(againAllowance({})).toBe(0);
    expect(capFor(12, 0, 0, 14)).toBe(2 * 12 + 14 + 1000);
  });

  it("the cap's line says so", () => {
    const walk = startWalk({ ids: IDS, steps: "all", again: 14 });
    for (let n = 0; walk.stop === null; n += 1)
      walk.see(screen(IDS[n % 4]), n * 10);
    expect(walk.stop.reason).toBe("cap");
    expect(walk.stopLines()[0]).toContain(
      "--steps all presses at most twice the 5 items, plus 14 for going back, plus 1000",
    );
  });

  it("laterRoutes is the routes of an open choice not being read, and of its tests", () => {
    const record = (choices) => ({ ctx: { following: { choices } } });
    const ids = (state) =>
      [...laterRoutes(manifest, state)].map((n) => manifest.items[n].id);
    const open = { decision: "bag", route: "map", first: 1, since: 1 };
    expect(ids(record([open]))).toEqual(["c", "g", "h", "j", "k"]);
    expect(ids(record([{ ...open, done: true }]))).toEqual([]);
    expect(ids(null)).toEqual([]);
    expect(ids({ ctx: {} })).toEqual([]);
  });

  it("an --until span leaves out what whole routes read later", () => {
    const span = untilSpan({ items: IDS.map((id) => ({ id })) }, "a", "d");
    const walk = walkThrough([screen("a"), screen("b"), screen("d")], {
      until: "d",
      span,
    });
    expect(exitCode(walk, 0)).toBe(3);
    walk.leaveOut(new Set([2]));
    expect(exitCode(walk, 0)).toBe(0);
    expect(walk.summaryLines()).toContain(
      "span: 3 of 3 items shown from a to d",
    );
  });
});

describe("a page that dies (docs/plan.md Phase 69 item 2c)", () => {
  it("goes back to a mark, its counts those of a walk with no death", () => {
    const walk = startWalk({ ids: IDS, steps: "all" });
    walk.see(screen("a"), 0);
    const mark = walk.mark();
    walk.see(screen("b"), 10);
    walk.see(screen("c", { jumps: ["route"] }), 20);
    expect(walk.died()).toBe(true);
    walk.rewind(mark);
    expect(walk.step).toBe(0);
    walk.see(screen("b"), 30);
    walk.see(screen("c", { jumps: ["route"] }), 40);
    walk.see(screen("d"), 50);
    expect(walk.summaryLines()).toContain(
      "went back for a choice's next route 1 time",
    );
    // Past where it died: another death is told and gone on from too.
    expect(walk.died()).toBe(true);
  });

  it("a death with no step gained ends the walk, exit 1, with the item to resume at", () => {
    const walk = startWalk({ ids: IDS, steps: "all" });
    walk.see(screen("a"), 0);
    const mark = walk.mark();
    walk.see(screen("b"), 10);
    expect(walk.died()).toBe(true);
    walk.rewind(mark);
    // Dead again before it is back there: the furthest item is named.
    expect(walk.died()).toBe(false);
    expect(walk.stop).toMatchObject({ reason: "page", step: 1, id: "b" });
    expect(walk.stopLines()).toEqual([
      "the walk stopped: the page died again at item b (step 1) with no step gained; resume with --start-at b",
    ]);
    expect(exitCode(walk, 0)).toBe(1);
  });
});
