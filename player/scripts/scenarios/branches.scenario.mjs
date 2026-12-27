// Decisions and routes (old driver steps 34-39 and 46, rewritten for the
// Phase 18 rules and the Phase 27 timeline): the outer decision firing on
// the forward press from branch-decide, the ending route and its re-offer,
// Route 3 read through (docs/plan.md Phase 63 item 12: a pure choice of two
// doors with an interlude between them, the red door's confirmation going
// back to the doors), the nested decision inside the continuing route, the continuing route's
// end running straight into the aftermath, reload inside branch content,
// `e` going to the furthest point read, the wheel walking the story along
// the last picks through each choice screen (the walk's route highlighted;
// a pick from one is real), the end card, and `u` reaching the next unseen
// content (an unplayed route, the nested 1b).
// The "Return to main route" row (numbered 0, with its "0 returns" hint) is
// drawn only once
// that decision's CONTINUING route has been completed at least once.
// Tab and `a` on a choice screen (docs/plan.md Phase 43) show their pill
// over it and move nothing; after the pick the mode set runs the route.
// `index.html#start=<id>` (docs/plan.md Phase 46, item 3) opens at that
// item, entering its routes as `u` does: a main-line item, 1a inside
// Route 1 and the decision's own item, each named by the stage's
// `data-item`, with Space going on from there; the hash goes once read, so
// a reload resumes the saved place; no resume notice on a URL start; an
// unknown id gives one console warning and the usual first screen.
// A reload or a close and reopen at an open choice (docs/plan.md Phase 60,
// item 1), on a small folder of its own: the choice is up again, with Play
// all routes off waiting for a pick (Space and Enter leave it, `1` picks
// route 1), with it on counting down again and picking. The same after a
// wheel notch back from route 1 onto the choice (item 9c), while a second
// notch, which closes the choice, reloads with it closed.
// The picture at a join (docs/plan.md Phase 60 item 9r), on a small folder
// of its own whose two routes end on different pictures and whose join is
// a line: read on each route, the join shows that route's picture, not the
// last one in the item array, and again after a reload.
// A picture that does not carry on (docs/plan.md Phase 61 item 2), on a
// small folder of its own whose three routes join in a line, one of them
// ending on a title card flagged `carries: false`: after that route the
// join shows the picture from before the decision, not the card; after
// the others their own last picture; again after a reload.
// A route going back (docs/plan.md Phase 63 item 8), on a small folder of
// its own: its end offers the enclosing doors again, on both engines.

import { cpSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { openGame } from "../testing/kinetic.mjs";
import { ALL_ENGINES, runsOn } from "./engines.mjs";
import {
  branch,
  CHOICE_OPEN,
  currentItemId,
  demoDir,
  engine,
  HELP_CLOSED,
  HELP_OPEN,
  INSTALL_BRANCH_LOG,
  INSTALL_PILL_LOG,
  item,
  manifest,
  PAGE_STATE,
  PAINT_SIG,
  pressA,
  pressDigit,
  pressE,
  pressEnter,
  pressEscape,
  pressSpace,
  pressTab,
  pressU,
  READ_CHOICE,
  readBranchLog,
  readPills,
  sleep,
  spaceTo,
  wheel,
} from "./harness.mjs";

export const title =
  "decisions, routes, return rows, e, wheel, the end card and u";

// Story logic, which the engine does not change: Chrome only, but the
// route-pill layout part keeps both (docs/plan.md Phase 62 item 6).
export const engines = ["chrome"];

const outer = branch("outer");
const nested = branch("nested");
const routeOf = (b, id) => b.routes.find((r) => r.id === id);
const route1 = routeOf(outer, "route1");
const route2 = routeOf(outer, "route2");
const nestA = routeOf(nested, "nest-a");
const nestB = routeOf(nested, "nest-b");

// The choice panel's hint line, the end card and the resume notice, as
// drawn.
const READ_HINTS = () => {
  const card = document.getElementById("end-card");
  const hint = card?.querySelector(".end-card-hint");
  const notice = document.getElementById("notice");
  return {
    choiceHint: document.querySelector(".choice-hint")?.textContent ?? null,
    endingShown: card !== null && !card.hidden,
    endingText: card?.querySelector(".end-card-title")?.textContent ?? null,
    endingKey: hint && !hint.hidden ? hint.textContent : null,
    noticeShown: notice !== null && !notice.hidden,
  };
};
const U_HINT = "Press u for the next one.";

const readChoice = (page) => page.evaluate(READ_CHOICE);
const readHints = (page) => page.evaluate(READ_HINTS);

/** Polls until the overlay is open (or shut); true when it got there. */
async function waitChoice(page, open, timeout = 3000) {
  const until = Date.now() + timeout;
  for (;;) {
    const c = await readChoice(page);
    if ((c.hidden === false) === open) return true;
    if (Date.now() > until) return false;
    await sleep(40);
  }
}

/** Polls until the screen shows item `id`; true when it did. */
async function waitOn(page, id, timeout = 3000) {
  const until = Date.now() + timeout;
  for (;;) {
    if ((await currentItemId(page)) === id) return true;
    if (Date.now() > until) return false;
    await sleep(40);
  }
}

/**
 * The overlay is exactly decision `b`: its prompt, its routes numbered
 * 1..n in manifest order with `seen` marks per `seenIds`, and the return
 * row (numbered 0, with the 0 hint) iff `withReturn`.
 */
function choiceIs(c, hints, b, seenIds, withReturn) {
  if (c.hidden !== false || c.prompt !== b.prompt) return false;
  const routes = c.rows.filter((r) => !r.isContinue);
  const ret = c.rows.filter((r) => r.isContinue);
  const routesOk =
    routes.length === b.routes.length &&
    b.routes.every(
      (r, i) =>
        routes[i].idx === String(i) &&
        routes[i].number === String(i + 1) &&
        routes[i].label === r.label &&
        routes[i].seen === (seenIds.includes(r.id) ? "seen" : null),
    );
  const returnOk = withReturn
    ? ret.length === 1 &&
      c.rows[c.rows.length - 1].isContinue &&
      ret[0].label === "Return to main route" &&
      ret[0].number === "0" &&
      hints.choiceHint === "1-9 or click picks a route; 0 returns"
    : ret.length === 0 && hints.choiceHint === "1-9 or click picks a route";
  return routesOk && returnOk;
}

/**
 * A screen as the walk tests name it: the item id, plus `+choice>N` on a
 * choice screen, N the highlighted row's number (the route the walk takes;
 * empty when none is).
 */
function screenLabel(s) {
  if (s.choice.hidden !== false) return s.id;
  const next = s.choice.rows.find((row) => row.next);
  return `${s.id}+choice>${next?.number ?? ""}`;
}

/** Snapshot of the overlay + hints for evidence and `choiceIs`. */
async function snap(page) {
  return {
    id: await currentItemId(page),
    choice: await readChoice(page),
    hints: await readHints(page),
  };
}

/**
 * Reads Route 3 (docs/plan.md Phase 63 item 12) through from the open
 * outer choice, every item of it: the doors' pure choice, the blue door
 * and the interlude between the doors, the red door's confirmation and
 * its "Choose again" back to the doors (drawn over route3-start, as first
 * offered: docs/plan.md Phase 63 item 12b), then "Go on" into the red room
 * and route3-end (no interlude after the second door), whose end offers
 * the outer choice again. `ok` is true when each screen came in turn;
 * `steps` names them (`+choice` where a choice was open, with its prompt).
 */
async function readRoute3(page, cdp) {
  const steps = [];
  let ok = true;
  const expect = async (id, open) => {
    const there =
      (await waitOn(page, id)) && (await waitChoice(page, open === true));
    const s = await snap(page);
    steps.push(open ? `${s.id}+choice: ${s.choice.prompt}` : s.id);
    ok = ok && there;
  };
  const doors = "Route 3: which door first?";
  const confirm = "Open the red door?";
  await pressDigit(cdp, "3");
  await expect("route3-start");
  await pressSpace(cdp);
  await expect("route3-start", true);
  ok = ok && steps.at(-1).endsWith(doors);
  await pressDigit(cdp, "2"); // the blue door
  await expect("door-blue");
  await pressSpace(cdp);
  await expect("door-interlude");
  await pressSpace(cdp);
  await expect("door-interlude", true);
  ok = ok && steps.at(-1).endsWith(doors);
  await pressDigit(cdp, "1"); // the red door
  await expect("door-red");
  await pressSpace(cdp);
  await expect("door-red", true);
  ok = ok && steps.at(-1).endsWith(confirm);
  await pressDigit(cdp, "2"); // Choose again
  await expect("red-back");
  await pressSpace(cdp);
  // The doors offered again as first offered, over their own item.
  await expect("route3-start", true);
  ok = ok && steps.at(-1).endsWith(doors);
  await pressDigit(cdp, "1"); // the red door again
  await expect("door-red");
  await pressSpace(cdp);
  await expect("door-red", true);
  await pressDigit(cdp, "1"); // Go on
  await expect("red-go");
  await pressSpace(cdp);
  await expect("red-end");
  await pressSpace(cdp);
  await expect("route3-end");
  await pressSpace(cdp);
  await expect("route3-end", true);
  ok = ok && steps.at(-1).endsWith(outer.prompt);
  return { ok, steps };
}

const logHas = (log, needle) => log.some((l) => l.includes(needle));

// Independent parts (each opens its own browser); the runner runs them
// side by side and prints their checks in this order.
export const parts = [
  walkSession,
  resumeSession,
  unseenSession,
  wheelSession,
  skipSession,
  rewindManualSession,
  choiceModesSession,
  urlStartMainSession,
  urlStartRouteSession,
  urlStartDecisionSession,
  urlStartUnknownSession,
  runsOn(ALL_ENGINES, pillCardSession),
  reloadChoiceManualSession,
  reloadChoicePlayAllSession,
  reloadWalkedChoiceManualSession,
  reloadWalkedChoicePlayAllSession,
  joinPictureSession,
  carriesPictureSession,
  runsOn(ALL_ENGINES, goBackSession),
  runsOn(ALL_ENGINES, goBackPlayAllSession),
  runsOn(ALL_ENGINES, endInsideSession),
  runsOn(ALL_ENGINES, askedAgainSession),
];

// ------------------------------------------------------------------
// Session "walk": first fire, Route 2 (ending) first, then Route 1 with
// 1b before 1a, the continuing end into the aftermath, then the scroll
// back from the end with everything seen.
// ------------------------------------------------------------------
async function walkSession({ check, open }) {
  const { page, cdp } = await open("walk", {
    closeHelp: true,
    manualChoices: true,
  });

  // 34. The forward press ONTO branch-decide shows it; the next forward
  // press fires the decision instead of moving.
  const reached = await spaceTo(page, cdp, outer.after);
  const arrival = await snap(page);
  await pressSpace(cdp);
  const fired = await waitChoice(page, true);
  const s34 = await snap(page);
  const sig = await page.evaluate(PAINT_SIG);
  await sleep(1500);
  const held = await snap(page);
  const sigHeld = await page.evaluate(PAINT_SIG);
  check(
    "34. the forward press from branch-decide opens #choice (prompt + 2 routes, no seen marks); the item does not advance",
    reached &&
      arrival.choice.hidden === true &&
      fired &&
      s34.id === outer.after &&
      choiceIs(s34.choice, s34.hints, outer, [], false) &&
      held.choice.hidden === false &&
      sig === sigHeld,
    { arrival, s34, sigSame: sig === sigHeld },
  );
  check(
    "34. a first fire draws no Return row and no 0 hint",
    s34.choice.rows?.every((r) => !r.isContinue) &&
      s34.hints.choiceHint === "1-9 or click picks a route",
    s34,
  );

  // 35. Route 2 (the ending route) plays; Route 1 is never painted; past
  // its end the decision re-opens with Route 2 marked seen and NO Return
  // row, since Route 1 (the continuing route) was never completed.
  await page.evaluate(INSTALL_BRANCH_LOG);
  await pressDigit(cdp, "2");
  const closed35 = await waitChoice(page, false);
  const start2 = await snap(page);
  const start2State = await page.evaluate(PAGE_STATE);
  await pressSpace(cdp);
  const onEnd2 = await waitOn(page, route2.end);
  const end2 = await snap(page);
  await pressSpace(cdp);
  const reopen35 = await waitChoice(page, true);
  const s35 = await snap(page);
  const log35 = await readBranchLog(page);
  const route1Items = [
    "route1-start",
    "route1-nest",
    "nest-continue",
    "nest-card",
    "nest-return",
    "route1-end",
  ];
  const route1Shown = route1Items.filter(
    (id) =>
      logHas(log35, item(id).text) ||
      (item(id).file && logHas(log35, item(id).file)),
  );
  check(
    "35. digit 2 plays Route 2 (route2-start, route2-end); no Route 1 item is ever shown",
    closed35 &&
      start2.id === route2.start &&
      start2State.imgSrc === item(route2.start).file &&
      onEnd2 &&
      route1Shown.length === 0,
    { start2, end2: end2.id, route1Shown, log35 },
  );
  check(
    "35. past route2-end the outer decision re-opens: Route 2 seen, Route 1 unmarked, NO Return row (Route 1 never completed)",
    reopen35 && choiceIs(s35.choice, s35.hints, outer, ["route2"], false),
    s35,
  );
  check(
    "end card on route2-end counts Route 1 + nested 1a/1b and the aftermath, offering u",
    end2.id === route2.end &&
      end2.hints.endingShown === true &&
      end2.hints.endingText === "7 routes and other content still unseen." &&
      end2.hints.endingKey === U_HINT &&
      start2.hints.endingShown === false,
    { start2: start2.hints, end2: end2.hints },
  );

  // Route 3, so that everything is seen by the aftermath.
  const read3 = await readRoute3(page, cdp);
  check(
    "Route 3 reads through: the doors' choice, the blue door, the interlude, the red door's confirmation, Choose again back to the doors, Go on, route3-end, then the outer choice again",
    read3.ok,
    read3,
  );

  // 36. Route 1: the nested decision fires on the forward press from
  // route1-nest. 1b (return) re-opens it with 1b seen and NO Return row;
  // 1a then completes and rejoins at route1-end with no overlay.
  await page.evaluate(INSTALL_BRANCH_LOG);
  await pressDigit(cdp, "1");
  const closed36 = await waitChoice(page, false);
  const start1 = await currentItemId(page);
  await pressSpace(cdp);
  const onNest = await waitOn(page, nested.after);
  const nestArrivalShut = (await readChoice(page)).hidden === true;
  await pressSpace(cdp);
  const nestFired = await waitChoice(page, true);
  const nest1 = await snap(page);
  await pressDigit(cdp, "2"); // 1b
  const onB =
    (await waitChoice(page, false)) && (await waitOn(page, nestB.start));
  await pressSpace(cdp);
  const nestReopen = await waitChoice(page, true);
  const nest2 = await snap(page);
  check(
    "36. digit 1 enters Route 1; the forward press from route1-nest fires the nested decision (2 routes, no Return row)",
    closed36 &&
      start1 === route1.start &&
      onNest &&
      nestArrivalShut &&
      nestFired &&
      nest1.id === nested.after &&
      choiceIs(nest1.choice, nest1.hints, nested, [], false),
    { start1, nest1 },
  );
  check(
    "36. 1b (return) plays and re-opens the nested decision with 1b seen and NO Return row (1a never completed)",
    onB &&
      nestReopen &&
      choiceIs(nest2.choice, nest2.hints, nested, ["nest-b"], false),
    nest2,
  );

  await pressDigit(cdp, "1"); // 1a
  const onA =
    (await waitChoice(page, false)) && (await waitOn(page, nestA.start));
  // Logged from 1a's own item on: its end card, then the rejoin must be
  // the very next screens.
  await page.evaluate(INSTALL_BRANCH_LOG);
  await pressSpace(cdp);
  const onEndA = await waitOn(page, nestA.end);
  await pressSpace(cdp);
  const rejoined = onEndA && (await waitOn(page, nested.continueAt));
  const rejoin = await snap(page);
  const logA = await readBranchLog(page);
  check(
    "36. 1a plays and its end rejoins Route 1 at route1-end with no overlay between",
    onA &&
      rejoined &&
      rejoin.choice.hidden === true &&
      logA.length === 3 &&
      logA[0].includes(item(nestA.start).text) &&
      logA[1].includes(item(nestA.end).text) &&
      logA[2].includes(item(nested.continueAt).text) &&
      !logHas(logA, "choice-open"),
    { rejoin, logA },
  );

  // The nested decision's continuing route is now complete: walking back
  // to its choice screen on route1-nest shows it with the Return row (the
  // rule as it stands now), and 0 answers it onto route1-end (Enter is
  // no key: pressed first, it changes nothing).
  const path = [];
  let arrivedNest = null;
  for (let i = 0; i < 6; i += 1) {
    await wheel(cdp, true, 1);
    await sleep(80);
    const s = await snap(page);
    path.push(`${s.id}${s.choice.hidden === false ? "+choice" : ""}`);
    if (s.id === nested.after) {
      arrivedNest = s;
      break;
    }
  }
  check(
    "36. after 1a completes, walking back to route1-nest's choice screen shows both marks AND the Return row (numbered 0) + 0 hint",
    arrivedNest !== null &&
      choiceIs(
        arrivedNest.choice,
        arrivedNest.hints,
        nested,
        ["nest-a", "nest-b"],
        true,
      ),
    { path, arrivedNest },
  );
  await pressEnter(cdp);
  await sleep(300);
  const afterEnter = await snap(page);
  check(
    "Enter does nothing on a choice screen with the Return row: still open, same item",
    afterEnter.id === nested.after &&
      afterEnter.choice.hidden === false &&
      choiceIs(
        afterEnter.choice,
        afterEnter.hints,
        nested,
        ["nest-a", "nest-b"],
        true,
      ),
    afterEnter,
  );
  await pressDigit(cdp, "0");
  const zeroBack =
    (await waitChoice(page, false)) && (await waitOn(page, nested.continueAt));
  check(
    "0 picks the Return row: the nested decision is answered onto route1-end",
    zeroBack,
    await snap(page),
  );

  // 37. route1-end is the continuing route's end: one press goes straight
  // into after-start, no overlay; the aftermath plays once.
  await page.evaluate(INSTALL_BRANCH_LOG);
  await pressSpace(cdp);
  const onAfter = await waitOn(page, outer.continueAt);
  await sleep(300);
  const after = await snap(page);
  const afterState = await page.evaluate(PAGE_STATE);
  const log37 = await readBranchLog(page);
  check(
    "37. off route1-end straight into after-start (continueAt): no overlay, painted once",
    onAfter &&
      after.choice.hidden === true &&
      afterState.imgSrc === item(outer.continueAt).file &&
      !logHas(log37, "choice-open") &&
      log37.filter((l) => l.includes(item(outer.continueAt).file)).length === 1,
    { after, log37 },
  );

  // Everything has been seen now: the card says so, with no u line.
  await pressSpace(cdp);
  const onEnd = await waitOn(page, "after-end");
  await sleep(200);
  const end = await snap(page);
  check(
    "end card on after-end says everything has been seen once every item has been",
    onEnd &&
      end.hints.endingShown === true &&
      end.hints.endingText === "You have seen everything." &&
      end.hints.endingKey === null,
    end,
  );

  // Scroll back from the end: the story order along the last picks
  // (Route 1, then 1a), every choice screen on that path a step with the
  // walk's route highlighted, the current marks and the Return row (each
  // continuing route is done). Route 2 and 1b, picked earlier, are off
  // the path.
  const back = [];
  const views = {};
  for (let i = 0; i < 16; i += 1) {
    await wheel(cdp, true, 1);
    await sleep(80);
    const s = await snap(page);
    const label = screenLabel(s);
    back.push(label);
    if (s.choice.hidden === false && views[label] === undefined)
      views[label] = s;
    if (label === outer.after) break;
  }
  const expectBack = [
    outer.continueAt,
    nested.continueAt,
    nestA.end,
    nestA.start,
    `${nested.after}+choice>1`,
    nested.after,
    route1.start,
    `${outer.after}+choice>1`,
    outer.after,
  ];
  const viewIs = (label, b, seenIds) =>
    views[label] !== undefined &&
    choiceIs(views[label].choice, views[label].hints, b, seenIds, true);
  check(
    "scrolling back from after-end walks the story along the last picks, choice screens highlighting the route with both marks and the Return row",
    back.join() === expectBack.join() &&
      viewIs(`${nested.after}+choice>1`, nested, ["nest-a", "nest-b"]) &&
      viewIs(`${outer.after}+choice>1`, outer, ["route1", "route2", "route3"]),
    { back, views },
  );
}

// ------------------------------------------------------------------
// Session "resume": Route 2, Route 3, then Route 1 via 1a only — 1b is the one
// unseen span. Ending hint at after-end, the wheel stepping over the
// unplayed span, e resuming, reload inside branch content, and `e`.
// ------------------------------------------------------------------
async function resumeSession({ check, open }) {
  const { page, cdp } = await open("resume", {
    closeHelp: true,
    manualChoices: true,
  });
  await spaceTo(page, cdp, outer.after);
  await pressSpace(cdp);
  await waitChoice(page, true);
  await pressDigit(cdp, "2");
  await waitOn(page, route2.start);
  await pressSpace(cdp);
  await waitOn(page, route2.end);
  await pressSpace(cdp);
  await waitChoice(page, true);
  await readRoute3(page, cdp);
  await pressDigit(cdp, "1");
  await waitOn(page, route1.start);
  await pressSpace(cdp);
  await waitOn(page, nested.after);
  await pressSpace(cdp);
  await waitChoice(page, true);
  await pressDigit(cdp, "1"); // 1a
  await waitOn(page, nestA.start);
  await pressSpace(cdp);
  await waitOn(page, nestA.end);
  await pressSpace(cdp);
  await waitOn(page, nested.continueAt);
  await pressSpace(cdp);
  await waitOn(page, outer.continueAt);
  await pressSpace(cdp);
  const atEnd = await waitOn(page, "after-end");
  await sleep(200);
  const end = await snap(page);
  check(
    "end card on after-end counts the one unseen route (1b) and offers u",
    atEnd &&
      end.hints.endingShown === true &&
      end.hints.endingText === "1 route still unseen." &&
      end.hints.endingKey === U_HINT,
    end,
  );

  // The timeline check (docs/plan.md Phase 27): after Route 2 then
  // Route 1, the scroll back from the aftermath walks the story along the
  // LAST pick — Route 1's items with its nested choice screen (1a
  // highlighted), then the first choice screen with Route 1 highlighted,
  // then the decision picture — never Route 2 (picked before) or the
  // unplayed 1b, and it never halts on a choice screen.
  const back = [];
  const views = {};
  for (let i = 0; i < 14; i += 1) {
    await wheel(cdp, true, 1);
    await sleep(80);
    const s = await snap(page);
    const label = screenLabel(s);
    back.push(label);
    if (s.choice.hidden === false && views[label] === undefined)
      views[label] = s;
    if (label === outer.after) break;
  }
  const expectBack = [
    outer.continueAt,
    nested.continueAt,
    nestA.end,
    nestA.start,
    `${nested.after}+choice>1`,
    nested.after,
    route1.start,
    `${outer.after}+choice>1`,
    outer.after,
  ];
  const viewOf = (label) => views[label] ?? { choice: {}, hints: {} };
  const nestView = viewOf(`${nested.after}+choice>1`);
  const firstView = viewOf(`${outer.after}+choice>1`);
  check(
    "after Route 2 then Route 1, scrolling back from the aftermath follows the last pick: Route 1's items, the nested and first choice screens (route highlighted), then the decision picture",
    back.join() === expectBack.join() &&
      !back.some((e) => e.startsWith(nestB.start) || e.startsWith("route2")),
    { back, expectBack },
  );
  check(
    "the walked choice screens carry the current marks and Return rows (nested: 1a seen; outer: both seen)",
    choiceIs(nestView.choice, nestView.hints, nested, ["nest-a"], true) &&
      choiceIs(
        firstView.choice,
        firstView.hints,
        outer,
        ["route1", "route2", "route3"],
        true,
      ),
    { nestView, firstView },
  );

  // Forward again from the decision picture: the same screens in order,
  // the choice screens highlighting the route about to be taken.
  const fwd = [];
  for (let i = 0; i < expectBack.length; i += 1) {
    await wheel(cdp, false, 1);
    await sleep(80);
    fwd.push(screenLabel(await snap(page)));
  }
  check(
    "the wheel forward walks the same screens back to the furthest point (after-end) and stops there",
    fwd.join() === [...expectBack.slice(0, -1).reverse(), "after-end"].join(),
    { fwd },
  );

  // Walk back again, then `e` returns to the furthest point read.
  await wheel(cdp, true, 3);
  await sleep(80);
  await pressE(cdp);
  const resumed =
    (await waitOn(page, "after-end")) && (await waitChoice(page, false));
  check(
    "e from a walked-back point returns to the furthest point read (after-end)",
    resumed,
    await snap(page),
  );

  // 38. Reload resumes on after-end; no decision fires on load.
  await sleep(400);
  const sig = await page.evaluate(PAINT_SIG);
  await page.reload();
  await sleep(700);
  const r = await page.evaluate(PAGE_STATE);
  const rSnap = await snap(page);
  const sigResumed = await page.evaluate(PAINT_SIG);
  await sleep(1500);
  const sigHeld = await page.evaluate(PAINT_SIG);
  const rHeld = await readChoice(page);
  check(
    "38. reload resumes inside branch content on the last-read item (after-end); no decision re-fires on load",
    rSnap.id === "after-end" &&
      sigResumed === sig &&
      sigHeld === sig &&
      rSnap.choice.hidden === true &&
      rHeld.hidden === true &&
      r.helpOpen === false &&
      r.stageHidden === false,
    { rSnap, sig, sigResumed, sigHeld },
  );
  check(
    "end card is restored with the reload; no resume notice (the only unseen route was declined)",
    rSnap.hints.endingShown === true &&
      rSnap.hints.endingText === "1 route still unseen." &&
      rSnap.hints.noticeShown === false,
    rSnap.hints,
  );

  // The last picks came back with the reload: the wheel still walks
  // back along them, and `e` returns to the furthest point.
  await wheel(cdp, true, 2);
  await sleep(120);
  const rolled = await currentItemId(page);
  await pressE(cdp);
  const reEnd = await waitOn(page, "after-end");
  check(
    "after the reload the wheel walks back along the saved last picks (route1-end) and e returns to after-end",
    rolled === nested.continueAt && reEnd,
    { rolled, reEnd },
  );

  // 39. `e` at the furthest point stays put: it never jumps to the
  // never-taken 1b, and the hint keeps saying content is unseen.
  const endSig = await page.evaluate(PAINT_SIG);
  await pressE(cdp);
  await sleep(400);
  const endSigHeld = await page.evaluate(PAINT_SIG);
  const stayed = await snap(page);
  check(
    "39. e at the furthest point stays put (no jump to the unseen 1b), the end card still showing",
    stayed.id === "after-end" &&
      endSig === endSigHeld &&
      stayed.hints.endingShown === true &&
      stayed.hints.endingText === "1 route still unseen.",
    { stayed, endSig, endSigHeld },
  );

  // Reach 1b the reader's way: walk back to the nested choice screen and
  // pick it (a real pick), return, and read to the end.
  let nestScreen = false;
  for (let i = 0; i < 8 && !nestScreen; i += 1) {
    await wheel(cdp, true, 1);
    await sleep(80);
    const s = await snap(page);
    nestScreen = s.id === nested.after && s.choice.hidden === false;
  }
  await pressDigit(cdp, "2"); // 1b
  const onB =
    (await waitChoice(page, false)) && (await waitOn(page, nestB.start));
  await pressSpace(cdp);
  const bReoffer = await waitChoice(page, true);
  await pressDigit(cdp, "0"); // the Return row: 1a completed long ago
  const backOnRoute1 =
    (await waitChoice(page, false)) && (await waitOn(page, nested.continueAt));
  await pressSpace(cdp);
  await waitOn(page, outer.continueAt);
  await pressSpace(cdp);
  const onEnding = await waitOn(page, "after-end");
  await sleep(200);
  const ending = await snap(page);
  check(
    "39. a pick of 1b from the walked nested screen plays it; Return and Space read on to after-end",
    nestScreen && onB && bReoffer && backOnRoute1 && onEnding,
    { nestScreen, onB, bReoffer, backOnRoute1, ending },
  );
  check(
    "end card on after-end says everything has been seen",
    onEnding && ending.hints.endingText === "You have seen everything.",
    ending.hints,
  );
}

// ------------------------------------------------------------------
// Session "unseen": `u` (docs/plan.md Phase 18). From Route 2's ending it
// enters the unplayed Route 1 as if picked (a forward press continues
// inside it, firing the nested decision); from the aftermath it enters
// the nested 1b with both frames open; once all is seen the card says
// so and `u` does nothing.
// ------------------------------------------------------------------
async function unseenSession({ check, open }) {
  const { page, cdp } = await open("unseen", {
    closeHelp: true,
    manualChoices: true,
  });
  await spaceTo(page, cdp, outer.after);
  await pressSpace(cdp);
  await waitChoice(page, true);
  // Route 3 first, so that Route 1 is the one unplayed route at Route 2's
  // end.
  await readRoute3(page, cdp);
  await pressDigit(cdp, "2");
  await waitOn(page, route2.start);
  await pressSpace(cdp);
  await waitOn(page, route2.end);
  await pressU(cdp);
  const inRoute1 = await waitOn(page, route1.start);
  const r1 = await snap(page);
  await pressSpace(cdp);
  await waitOn(page, nested.after);
  await pressSpace(cdp);
  const nestFired = await waitChoice(page, true);
  const nest = await snap(page);
  check(
    "u on route2-end lands on route1-start as if picked: Space reads on and fires the nested decision",
    inRoute1 &&
      r1.choice.hidden === true &&
      r1.hints.endingShown === false &&
      nestFired &&
      choiceIs(nest.choice, nest.hints, nested, [], false),
    { r1, nest },
  );

  await pressDigit(cdp, "1"); // 1a
  await waitOn(page, nestA.start);
  await pressSpace(cdp);
  await waitOn(page, nestA.end);
  await pressSpace(cdp);
  await waitOn(page, nested.continueAt);
  await pressSpace(cdp);
  await waitOn(page, outer.continueAt);
  await pressSpace(cdp);
  const atEnd = await waitOn(page, "after-end");
  await sleep(200);
  const end = await snap(page);
  await pressU(cdp);
  const inB = await waitOn(page, nestB.start);
  await pressSpace(cdp);
  const reoffer = await waitChoice(page, true);
  const re = await snap(page);
  check(
    "u on after-end lands on the nested 1b inside Route 1; its end re-offers the nested decision (1a, 1b seen, Return row)",
    atEnd &&
      end.hints.endingText === "1 route still unseen." &&
      inB &&
      reoffer &&
      choiceIs(re.choice, re.hints, nested, ["nest-a", "nest-b"], true),
    { end, re },
  );

  await pressDigit(cdp, "0");
  await waitOn(page, nested.continueAt);
  await pressSpace(cdp);
  await waitOn(page, outer.continueAt);
  await pressSpace(cdp);
  const final = (await waitOn(page, "after-end")) && (await snap(page));
  await sleep(200);
  const sig = await page.evaluate(PAINT_SIG);
  await pressU(cdp);
  await sleep(400);
  const stayed = await snap(page);
  check(
    "with everything seen the end card says so (no u line) and u does nothing",
    final !== false &&
      final.hints.endingText === "You have seen everything." &&
      final.hints.endingKey === null &&
      stayed.id === "after-end" &&
      (await page.evaluate(PAINT_SIG)) === sig,
    { final, stayed },
  );
}

// ------------------------------------------------------------------
// Session "wheel": a notch leaves a fired choice for the screen before
// it; with no route read past it a notch forward stays there (the walk
// shows only seen screens) and Space fires it again; a pick enters the
// route (old 46); a notch leaves the route-end re-offer for the route's
// last item, the walk passes through the choice screen with the route
// highlighted both ways, the ending stops it, and Space re-offers.
// ------------------------------------------------------------------
async function wheelSession({ check, open }) {
  const { page, cdp } = await open("wheel", {
    closeHelp: true,
    manualChoices: true,
  });
  await spaceTo(page, cdp, outer.after);
  await pressSpace(cdp);
  const fired = await waitChoice(page, true);
  await wheel(cdp, true, 1);
  await sleep(80);
  const off = await snap(page);
  check(
    "a wheel notch leaves a fired choice for the screen before it (bare branch-decide)",
    fired && off.choice.hidden === true && off.id === outer.after,
    off,
  );

  await wheel(cdp, false, 1);
  await sleep(80);
  const stay = await snap(page);
  check(
    "46. with no route read, a wheel notch forward stays on bare branch-decide",
    stay.id === outer.after && stay.choice.hidden === true,
    stay,
  );
  await pressSpace(cdp);
  const arrival = (await waitChoice(page, true)) && (await snap(page));
  check(
    "46. Space fires the choice again (2 routes, unmarked, no Return row, nothing highlighted)",
    arrival !== false &&
      arrival.id === outer.after &&
      choiceIs(arrival.choice, arrival.hints, outer, [], false) &&
      screenLabel(arrival) === `${outer.after}+choice>`,
    arrival,
  );
  await pressDigit(cdp, "2");
  const entered =
    (await waitChoice(page, false)) && (await waitOn(page, route2.start));
  check(
    "46. a pick enters the route (route2-start)",
    entered,
    await snap(page),
  );

  await pressSpace(cdp);
  await waitOn(page, route2.end);
  await pressSpace(cdp);
  const reoffer = await waitChoice(page, true);
  const reSnap = await snap(page);
  await wheel(cdp, true, 1);
  await sleep(80);
  const reOff = await snap(page);
  check(
    "a wheel notch leaves the route-end re-offer for the route's last item (route2-end)",
    reoffer &&
      choiceIs(reSnap.choice, reSnap.hints, outer, ["route2"], false) &&
      reOff.choice.hidden === true &&
      reOff.id === route2.end,
    { reSnap, reOff },
  );
  // Through the choice screen and back: never halting, Route 2 lit both
  // ways; forward, the ending's last item stops the walk.
  const through = [];
  for (const back of [true, true, true, false, false, false, false]) {
    await wheel(cdp, back, 1);
    await sleep(80);
    through.push(screenLabel(await snap(page)));
  }
  check(
    "the wheel passes through the choice screen both ways with Route 2 highlighted; route2-end, an ending, stops it",
    through.join() ===
      [
        route2.start,
        `${outer.after}+choice>2`,
        outer.after,
        `${outer.after}+choice>2`,
        route2.start,
        route2.end,
        route2.end,
      ].join(),
    { through },
  );
  await pressSpace(cdp);
  const reoffered = await waitChoice(page, true);
  const reAgain = await snap(page);
  check(
    "Space from route2-end re-offers, exactly as before",
    reoffered &&
      reAgain.id === route2.end &&
      choiceIs(reAgain.choice, reAgain.hints, outer, ["route2"], false),
    reAgain,
  );
}

// ------------------------------------------------------------------
// Session "skip": old step 46's tab-skip half under the Phase 18 skip
// rule — a burst through seen content stops ON the last seen item (here
// the unanswered decision's own item) without revealing a route; the
// next press fires the decision, and the pick resumes MANUAL reading.
// ------------------------------------------------------------------
async function skipSession({ check, open }) {
  const { page, cdp } = await open("skip", {
    closeHelp: true,
    manualChoices: true,
  });
  await spaceTo(page, cdp, "branch-decide");
  await wheel(cdp, true, 3); // back into seen content before the lead-in
  await sleep(80);
  const from = await currentItemId(page);
  await pressTab(cdp);
  await sleep(1500); // the burst runs and stops
  const stopped = await currentItemId(page);
  const choiceDuringSkip = await page.evaluate(CHOICE_OPEN);
  await pressSpace(cdp);
  let fired = false;
  try {
    await page.waitForFunction(CHOICE_OPEN, { timeout: 2000 });
    fired = true;
  } catch {}
  await pressDigit(cdp, "2");
  await sleep(150);
  const picked = await currentItemId(page);
  await sleep(1200); // manual: nothing moves on its own after the pick
  const still = await currentItemId(page);
  check(
    "a tab-skip burst stops ON the unanswered decision's item (no route revealed); Space fires it; the pick resumes manual",
    stopped === "branch-decide" &&
      !choiceDuringSkip &&
      fired &&
      picked === "route2-start" &&
      still === "route2-start",
    { from, stopped, choiceDuringSkip, fired, picked, still },
  );
}

// ---- Rolling back restores the routes (docs/plan.md Phase 22), manual ----
// One route read (Route 2), then the wheel back to before the decision:
// reading on fires the choice again with Route 2 still marked seen, and
// the unseen Route 1 can be picked.
async function rewindManualSession({ check, open }) {
  const { page, cdp } = await open("rewind-manual", {
    closeHelp: true,
    manualChoices: true,
  });
  await spaceTo(page, cdp, "branch-decide");
  await pressSpace(cdp); // fires the outer decision
  await page.waitForFunction(CHOICE_OPEN, { timeout: 2000 });
  await pressDigit(cdp, "2"); // Route 2
  await spaceTo(page, cdp, "route2-end");
  await pressSpace(cdp); // off its end: the re-offer
  await page.waitForFunction(CHOICE_OPEN, { timeout: 2000 });
  let back = null;
  for (let notch = 0; notch < 10; notch += 1) {
    await wheel(cdp, true, 1);
    back = await currentItemId(page);
    if (back === "branch-lead") break;
  }
  await spaceTo(page, cdp, "branch-decide");
  await pressSpace(cdp); // the decision fires again
  let fired = true;
  try {
    await page.waitForFunction(CHOICE_OPEN, { timeout: 2000 });
  } catch {
    fired = false;
  }
  const choice = await page.evaluate(READ_CHOICE);
  const marks = (choice.rows ?? [])
    .filter((row) => !row.isContinue)
    .map((row) => row.seen !== null);
  await pressDigit(cdp, "1"); // the unseen route
  await sleep(200);
  const picked = await currentItemId(page);
  check(
    "manual rewind before the decision: it fires again, Route 2 still marked seen, Routes 1 and 3 unseen, Route 1 pickable",
    back === "branch-lead" &&
      fired &&
      marks.length === 3 &&
      marks[0] === false &&
      marks[1] === true &&
      marks[2] === false &&
      picked === "route1-start",
    { back, fired, marks, picked },
  );
}

// ---- Tab and `a` on a choice screen (docs/plan.md Phase 43), manual ----
// Each key shows its pill over the open choice and moves nothing; the pick
// is the answer. Skip set on a choice runs after the pick through a route
// already read, and turns off with its pill when the route is unseen;
// auto-forward set there runs the route after the pick.
async function choiceModesSession({ check, open }) {
  const { page, cdp } = await open("choice-modes", {
    closeHelp: true,
    manualChoices: true,
  });
  const PILL_OVER_CHOICE = (text) =>
    document.getElementById("flash")?.textContent === text &&
    document.getElementById("choice")?.hidden === false;
  const pillOverChoice = async (text) => {
    try {
      await page.waitForFunction(PILL_OVER_CHOICE, { timeout: 2000 }, text);
      return true;
    } catch {
      return false;
    }
  };
  const modePills = async () =>
    (await readPills(page)).filter(
      (t) => t.startsWith("Skip ") || t.startsWith("Auto-forward "),
    );

  // First fire, nothing read past it: Tab arms skip, route 2 is unseen.
  await spaceTo(page, cdp, "branch-decide");
  await pressSpace(cdp);
  const fired = await waitChoice(page, true);
  await page.evaluate(INSTALL_PILL_LOG);
  await pressTab(cdp);
  const onShown = await pillOverChoice("Skip on");
  await sleep(600);
  const stayed =
    (await page.evaluate(CHOICE_OPEN)) &&
    (await currentItemId(page)) === "branch-decide";
  await pressDigit(cdp, "2");
  const picked = await waitOn(page, "route2-start");
  await sleep(800); // manual and no burst: the route waits
  const waited = (await currentItemId(page)) === "route2-start";
  const unseenPills = await modePills();
  check(
    'Tab on a choice shows "Skip on" over it and moves nothing; picking an unseen route shows "Skip off" and the route waits',
    fired &&
      onShown &&
      stayed &&
      picked &&
      waited &&
      unseenPills.join("|") === "Skip on|Skip off",
    { fired, onShown, stayed, picked, waited, pills: unseenPills },
  );

  // The re-offer after route 2: Tab, then route 2 again, read this time.
  await pressSpace(cdp); // route2-end
  await waitOn(page, "route2-end");
  await pressSpace(cdp); // off the ending: the decision re-offers
  const reoffered = await waitChoice(page, true);
  await page.evaluate(INSTALL_PILL_LOG);
  await page.evaluate(INSTALL_BRANCH_LOG);
  await pressTab(cdp);
  const armedShown = await pillOverChoice("Skip on");
  await sleep(500);
  const stillOpen = await page.evaluate(CHOICE_OPEN);
  await pressDigit(cdp, "2");
  const ran = await waitOn(page, "route2-end", 1500); // no key pressed
  await sleep(300);
  const log = await readBranchLog(page);
  const startShown = logHas(log, item("route2-start").file);
  const seenPills = await modePills();
  check(
    'Tab on a re-offer, then the route already read: skip runs it to its last seen item, "Skip on" then "Skip off"',
    reoffered &&
      armedShown &&
      stillOpen &&
      ran &&
      startShown &&
      seenPills.join("|") === "Skip on|Skip off",
    { reoffered, armedShown, stillOpen, ran, startShown, pills: seenPills },
  );

  // `a` on the next re-offer: its pill, nothing moves, then the route
  // auto-forwards after the pick.
  await pressSpace(cdp); // off route2-end again
  const again = await waitChoice(page, true);
  await page.evaluate(INSTALL_PILL_LOG);
  await pressA(cdp);
  const autoShown = await pillOverChoice("Auto-forward on");
  await sleep(1800); // past any item's minimum hold: the choice waits
  const autoStayed =
    (await page.evaluate(CHOICE_OPEN)) &&
    (await currentItemId(page)) === "route2-end";
  await pressDigit(cdp, "2");
  const autoPicked = await waitOn(page, "route2-start");
  const hold = Math.max(1500, [...item("route2-start").text].length * 60);
  const autoRan = await waitOn(page, "route2-end", hold + 2500);
  const autoPills = await modePills();
  check(
    'a on a choice shows "Auto-forward on" over it and moves nothing; after the pick the route auto-forwards',
    again &&
      autoShown &&
      autoStayed &&
      autoPicked &&
      autoRan &&
      autoPills.join("|") === "Auto-forward on",
    { again, autoShown, autoStayed, autoPicked, autoRan, pills: autoPills },
  );
}

// ------------------------------------------------------------------
// Sessions "urlstart-*" (docs/plan.md Phase 46, item 3):
// `index.html#start=<id>` opens the game at that item for the load,
// entering its routes as `u` does, in place of the saved place. The hash
// goes once read, so a reload resumes the saved place; an unknown id opens
// as usual with one console warning; a URL start shows no resume notice.
// ------------------------------------------------------------------

// What a start leaves on the page: the stage's `data-item` (the item the
// player shows), the URL's hash, path and query, and the resume notice's
// text while it shows.
const READ_START = () => {
  const notice = document.getElementById("notice");
  return {
    item: document.getElementById("stage")?.getAttribute("data-item") ?? null,
    hash: location.hash,
    path: location.pathname,
    search: location.search,
    notice: notice !== null && !notice.hidden ? notice.textContent : null,
  };
};
const readStart = (page) => page.evaluate(READ_START);

// The player's saved state for the demo (src/storage/idb.ts): the state
// record's place (`ctx`, keyed by ids) and every id in the story's seen
// records, sorted; null place before any write.
const READ_SAVED = async () => {
  const content = `story:${window.KINETIC_MANIFEST.storyId}`;
  const db = await new Promise((resolve, reject) => {
    const open = indexedDB.open("kinetic", 1);
    open.onsuccess = () => resolve(open.result);
    open.onerror = () => reject(open.error);
  });
  try {
    const store = db.transaction("state", "readonly").objectStore("state");
    const read = (req) =>
      new Promise((resolve, reject) => {
        req.onsuccess = () => resolve(req.result);
        req.onerror = () => reject(req.error);
      });
    const record = await read(store.get(content));
    const seen = await read(
      store.getAll(IDBKeyRange.bound(["seen", content], ["seen", content, []])),
    );
    return { ctx: record?.ctx ?? null, seen: seen.flat().sort() };
  } finally {
    db.close();
  }
};

/** Polls until the saved place is on item `id`; the last reading. */
async function waitSaved(page, id, timeout = 3000) {
  const until = Date.now() + timeout;
  for (;;) {
    const saved = await page.evaluate(READ_SAVED);
    if (saved.ctx?.lastShown === id || Date.now() > until) return saved;
    await sleep(40);
  }
}

/** Polls until the stage names item `id` (a load included); true when it did. */
async function waitStage(page, id, timeout = 5000) {
  const until = Date.now() + timeout;
  for (;;) {
    const named = await readStart(page)
      .then((s) => s.item)
      .catch(() => null);
    if (named === id) return true;
    if (Date.now() > until) return false;
    await sleep(40);
  }
}

async function urlStartMainSession({ check, open }) {
  const start = item("chain-still");
  const { page, cdp } = await open("urlstart-main", {
    hash: `#start=${start.id}`,
  });
  const opened = await readStart(page);
  const help = await page.evaluate(HELP_OPEN);
  check(
    "#start=chain-still in a fresh profile opens at chain-still (data-item) under the first-load Esc screen; the hash is gone, the path kept",
    opened.item === start.id &&
      help &&
      opened.hash === "" &&
      opened.path.endsWith("/index.html"),
    { opened, help },
  );
  const saved = await waitSaved(page, start.id);
  check(
    "the start is saved at once, before any key: the place is chain-still, the only item seen (not the first item, never shown)",
    saved.ctx?.lastShown === start.id &&
      saved.ctx.stack.length === 0 &&
      saved.seen.join() === start.id,
    saved,
  );
  await pressEscape(cdp);
  await page.waitForFunction(HELP_CLOSED, { timeout: 5000 });
  const shown = await currentItemId(page);
  await pressSpace(cdp);
  const read2 = await waitOn(page, "chain-still-2");
  await pressSpace(cdp);
  const read3 = await waitOn(page, "chain-still-3");
  const moved = await readStart(page);
  check(
    "the screen is chain-still's, and Space reads on from it: chain-still-2, then chain-still-3",
    shown === start.id && read2 && read3 && moved.item === "chain-still-3",
    { shown, read2, read3, moved },
  );
  await page.reload();
  const resumed = await waitStage(page, "chain-still-3");
  const back = await readStart(page);
  const screen = await currentItemId(page);
  check(
    "a reload resumes the saved place (chain-still-3), not the start; the hash stays empty; a resume past unread content shows the earlier-unseen notice",
    resumed &&
      screen === "chain-still-3" &&
      back.hash === "" &&
      back.notice === "Earlier content you haven't seen - press u.",
    { back, screen },
  );
}

async function urlStartRouteSession({ check, open }) {
  const { page, cdp, url } = await open("urlstart-route", { closeHelp: true });
  // The Esc screen closed on the first item, so the next load is a resume
  // with everything after that first item unread: one the notice would
  // otherwise point at `u` from. A new query makes the load a real one.
  const base = url.split(/[?#]/)[0];
  await page.goto(`${base}?from=test#start=${nestA.start}`);
  const opened = await waitStage(page, nestA.start);
  const s = await readStart(page);
  const screen = await currentItemId(page);
  check(
    "#start=nest-continue (1a, inside Route 1) opens there (data-item, screen) with no resume notice though everything before it is unread; the hash is gone, path and query kept",
    opened &&
      screen === nestA.start &&
      s.notice === null &&
      s.hash === "" &&
      s.search === "?from=test" &&
      s.path.endsWith("/index.html"),
    { s, screen },
  );
  const saved = await waitSaved(page, nestA.start);
  const asSet = (sets) =>
    (sets ?? [])
      .map((set) => `${set.decision}:${[...set.routes].sort()}`)
      .sort()
      .join();
  check(
    "the start is saved with its routes entered as u enters them: frames Route 1 then 1a, both played and the last picks; seen: the first item and nest-continue",
    saved.ctx?.lastShown === nestA.start &&
      JSON.stringify(saved.ctx.stack) ===
        JSON.stringify([
          { decision: outer.id, route: route1.id },
          { decision: nested.id, route: nestA.id },
        ]) &&
      asSet(saved.ctx.playedRoutes) ===
        `${nested.id}:${nestA.id},${outer.id}:${route1.id}` &&
      asSet(
        saved.ctx.lastPicks?.map((f) => ({
          decision: f.decision,
          routes: [f.route],
        })),
      ) === `${nested.id}:${nestA.id},${outer.id}:${route1.id}` &&
      saved.seen.join() === [manifest.items[0].id, nestA.start].sort().join(),
    saved,
  );
  await pressSpace(cdp);
  const onCard = await waitOn(page, nestA.end);
  await pressSpace(cdp);
  const carried = onCard && (await waitOn(page, nested.continueAt));
  const moved = await readStart(page);
  check(
    "Space carries on inside Route 1: 1a's end joins route1-end",
    carried && moved.item === nested.continueAt,
    moved,
  );
  await page.reload();
  const resumed = await waitStage(page, nested.continueAt);
  const back = await readStart(page);
  await pressSpace(cdp);
  const joined = await waitOn(page, outer.continueAt);
  check(
    "a reload resumes route1-end (the saved place, not the start; the hash still empty) inside Route 1: Space joins the aftermath",
    resumed && back.hash === "" && joined,
    { back, joined, now: await currentItemId(page) },
  );
}

async function urlStartDecisionSession({ check, open }) {
  const { page, cdp } = await open("urlstart-decide", {
    hash: `#start=${outer.after}`,
    closeHelp: true,
    manualChoices: true,
  });
  const opened = await readStart(page);
  const screen = await currentItemId(page);
  await pressSpace(cdp);
  const fired = await waitChoice(page, true);
  const s = await snap(page);
  const under = await readStart(page);
  check(
    "#start=branch-decide opens on the decision's item; Space opens its choice over it (prompt, both routes unseen, no Return row)",
    opened.item === outer.after &&
      screen === outer.after &&
      opened.hash === "" &&
      fired &&
      choiceIs(s.choice, s.hints, outer, [], false) &&
      under.item === outer.after,
    { opened, screen, s, under },
  );
}

async function urlStartUnknownSession({ check, open }) {
  const missing = "no-such-item";
  const { page, errors, consoleLines } = await open("urlstart-unknown", {
    hash: `#start=${missing}`,
  });
  const warnings = () =>
    consoleLines.filter((m) => m.type === "warn" || m.type === "warning");
  // WebKit forwards console lines asynchronously: wait for the first, then
  // long enough for a second to show.
  const until = Date.now() + 3000;
  while (warnings().length === 0 && Date.now() < until) await sleep(20);
  await sleep(300);
  const s = await readStart(page);
  const help = await page.evaluate(HELP_OPEN);
  const warned = warnings();
  check(
    "#start=no-such-item: exactly one console warning, naming the id; the usual first screen (the Esc screen over the first item); the hash is gone",
    warned.length === 1 &&
      warned[0].text.startsWith("[kinetic] ") &&
      warned[0].text.includes(`"${missing}"`) &&
      s.item === manifest.items[0].id &&
      help &&
      s.hash === "",
    { warned, s, help },
  );
  // That warning is this check's to judge; the runner's console check
  // still fails on anything else.
  const kept = errors.findIndex((line) => line.includes(`"${missing}"`));
  if (warned.length === 1 && kept >= 0) errors.splice(kept, 1);
}

// ---- The route pill and the end card (docs/plan.md Phase 56 item 5b) ----
// On an ending the #flash pill (the route pill a pick shows, or any other)
// sits clear of the end card's box: under it while the card shows, at its
// usual 8% of the window otherwise. Read at 1280x800, 700x600 and 600x900
// as each ending arrives, then by resizing while a pill shows. The `rtl`
// file runs the same steps in an Arabic UI.

const PILL_CARD_SIZES = [
  [1280, 800],
  [700, 600],
  [600, 900],
];

// In the page: the pill's and the end card's boxes ({ l, r, t, b }, null
// when absent or hidden), the window's height and the document's dir.
const PILL_AND_CARD = () => {
  const box = (id) => {
    const el = document.getElementById(id);
    if (el === null || el.hidden) return null;
    const r = el.getBoundingClientRect();
    return { l: r.left, r: r.right, t: r.top, b: r.bottom };
  };
  return {
    pill: box("flash"),
    pillText: document.getElementById("flash")?.textContent ?? null,
    card: box("end-card"),
    h: innerHeight,
    dir: document.documentElement.dir,
  };
};

const BOTH_SHOWN = () =>
  document.getElementById("flash") !== null &&
  document.getElementById("end-card")?.hidden === false;

/** Whether two boxes share any area. */
function intersects(a, b) {
  return !(a.r <= b.l || b.r <= a.l || a.b <= b.t || b.b <= a.t);
}

/** Two animation frames: a resize's layout and its re-placement done. */
const FRAMES = () =>
  new Promise((done) =>
    requestAnimationFrame(() => requestAnimationFrame(() => done(true))),
  );

/**
 * The pill clear of the end card, in the UI that `languages` gives (the
 * browser's default when absent); `label` names it in each check.
 */
export async function pillClearOfEndCard({ check, open }, label, languages) {
  const L = (text) => `${label}: ${text}`;
  const { page, cdp } = await open(`pillcard-${label}`, {
    closeHelp: true,
    manualChoices: true,
    hash: "#start=branch-lead",
    ...(languages === undefined ? {} : { languages }),
  });
  const waitFor = async (predicate, ms = 3000) =>
    page
      .waitForFunction(predicate, { timeout: ms })
      .then(() => true)
      .catch(() => false);
  const dir = ["ar", "fa", "he", "ur"].includes(languages?.[0]) ? "rtl" : "ltr";
  const pageDir = await page.evaluate(() => document.documentElement.dir);
  check(L(`the page is ${dir}`), pageDir === dir, pageDir);
  const reached = await spaceTo(page, cdp, outer.after);
  await pressSpace(cdp);
  check(L("the decision opens"), reached && (await waitChoice(page, true)));
  for (const [width, height] of PILL_CARD_SIZES) {
    const size = `${width}x${height}`;
    await page.setViewport({ width, height, deviceScaleFactor: 1 });
    await sleep(150);
    await pressDigit(cdp, "2"); // route 2, an ending
    const entered = await waitOn(page, route2.start);
    await waitFor(() => document.getElementById("flash") !== null, 2000);
    const before = await page.evaluate(PILL_AND_CARD);
    check(
      L(`${size}: away from an ending the route pill keeps its place, 8% down`),
      entered &&
        before.pill !== null &&
        before.card === null &&
        Math.abs(before.pill.t - before.h * 0.08) <= 1,
      before,
    );
    await pressSpace(cdp);
    const both = await waitFor(BOTH_SHOWN, 2000);
    await page.evaluate(FRAMES);
    const at = await page.evaluate(PILL_AND_CARD);
    check(
      L(`${size}: the route pill and the end card do not overlap`),
      both &&
        at.pill !== null &&
        at.card !== null &&
        !intersects(at.pill, at.card) &&
        at.pill.b <= at.h,
      at,
    );
    // Route 2 comes back to its decision.
    await pressSpace(cdp);
    await waitChoice(page, true);
  }
  // A pill showing over an ending while the window changes size: shown at
  // 700x600, where the card is shortest, then each size with a taller card,
  // so a pill left where it first stood would meet it.
  const [wide, small, tall] = PILL_CARD_SIZES;
  await page.setViewport({ width: small[0], height: small[1] });
  await pressDigit(cdp, "2");
  await waitOn(page, route2.start);
  await pressSpace(cdp);
  await waitFor(() => document.getElementById("end-card")?.hidden === false);
  await sleep(300);
  // A later task's mode pill replaces the route pills still up or queued.
  await pressA(cdp);
  await waitFor(BOTH_SHOWN, 2000);
  const resized = [];
  for (const [width, height] of [wide, tall]) {
    await page.setViewport({ width, height, deviceScaleFactor: 1 });
    await page.evaluate(FRAMES);
    resized.push({
      size: `${width}x${height}`,
      ...(await page.evaluate(PILL_AND_CARD)),
    });
  }
  await pressA(cdp);
  check(
    L(
      "resized while a pill shows over an ending: it moves to stay just under the end card",
    ),
    resized.every(
      (r) =>
        r.pill !== null &&
        r.card !== null &&
        !intersects(r.pill, r.card) &&
        Math.abs(r.pill.t - Math.max(r.h * 0.08, r.card.b + 8)) <= 1.5,
    ),
    resized,
  );
}

async function pillCardSession(scenario) {
  await pillClearOfEndCard(scenario, "en");
}

// ------------------------------------------------------------------
// Sessions "reload-choice": a reload, and a close and reopen with the
// saved state record, at an open choice (docs/plan.md Phase 60, item 1).
// The story is its own nine items, so the countdown is short and the
// demo's routes stay as every other session counts on them.
// ------------------------------------------------------------------
const RELOAD_PROMPT = "Which way does Ash go?";
const RELOAD_ROUTES = { a: "Up the hill", b: "Down to the river" };

/** A fresh copy of the demo folder at `dir` with the nine-item story. */
function buildReloadFolder(dir) {
  const at = (id, file) => ({ id, type: "image", file, text: `Line ${id}.` });
  const manifest = {
    schemaVersion: 1,
    storyId: "kinetic-reloadchoice",
    title: "Kinetic reload at a choice",
    width: 960,
    height: 540,
    items: [
      at("t1", "intro-title.jpg"),
      at("t2", "branch-lead.jpg"),
      at("t3", "branch-decide.jpg"),
      at("a1", "route1-start.jpg"),
      at("a2", "route1-start.jpg"),
      at("b1", "route2-start.jpg"),
      at("t4", "after-start.jpg"),
      at("t5", "after-start.jpg"),
      at("t6", "after-start.jpg"),
    ],
    branches: [
      {
        id: "pick",
        after: "t3",
        prompt: RELOAD_PROMPT,
        routes: [
          { id: "a", label: RELOAD_ROUTES.a, start: "a1", end: "a2" },
          { id: "b", label: RELOAD_ROUTES.b, start: "b1", end: "b1" },
        ],
        continuingRoute: "b",
        continueAt: "t4",
      },
    ],
  };
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  cpSync(demoDir, dir, { recursive: true });
  const json = JSON.stringify(manifest, null, 2);
  writeFileSync(join(dir, "manifest.json"), json);
  writeFileSync(
    join(dir, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
}

/** The decision's choice is what current() shows over t3. */
const onReloadChoice = (now) =>
  now.id === "t3" &&
  now.choice !== null &&
  now.choice.prompt === RELOAD_PROMPT &&
  now.choice.rows.map((row) => row.label).join("|") ===
    `${RELOAD_ROUTES.a}|${RELOAD_ROUTES.b}`;

/** Polls current() until `matches` (true) or `timeout` ms pass (false). */
async function gameShows(game, matches, timeout) {
  try {
    await game.waitForItem(matches, { timeout });
    return true;
  } catch {
    return false;
  }
}

/** Opens `folder` with the testing library on this run's engine. */
const openReloadGame = (folder, options) =>
  openGame(folder, { engine, log: null, ...options });

/**
 * With Play all routes off: Space and Enter leave the open choice up, then
 * `1` picks route 1 (a1). Returns the evidence.
 */
async function manualChoiceHolds(game) {
  const shown = await gameShows(game, onReloadChoice, 2000);
  await game.press("Space");
  await sleep(400);
  await game.press("Enter");
  await sleep(400);
  const held = await game.current();
  const record = await game.savedState();
  await game.press("1");
  const picked = await gameShows(
    game,
    (now) => now.id === "a1" && now.choice === null,
    3000,
  );
  return {
    ok: shown && onReloadChoice(held) && picked,
    record,
    evidence: { shown, held: { id: held.id, choice: held.choice }, picked },
  };
}

async function reloadChoiceManualSession({ check }) {
  const folder = join(dirname(demoDir), "demo-reloadchoice-manual");
  buildReloadFolder(folder);
  const errors = [];
  let record = null;
  const game = await openReloadGame(folder, { playAll: false });
  try {
    const before = await game.spaceUntil((now) => now.choice !== null);
    await game.reload();
    const after = await manualChoiceHolds(game);
    record = after.record;
    check(
      "a reload at an open choice, Play all routes off: the choice is up again over t3; Space and Enter leave it up, 1 picks route 1",
      onReloadChoice(before) && after.ok,
      { before: before.choice, ...after.evidence },
    );
    errors.push(...game.errors());
  } finally {
    await game.close();
  }
  const reopened = await openReloadGame(folder, { savedState: record });
  try {
    const after = await manualChoiceHolds(reopened);
    check(
      "a close and reopen at an open choice (the saved state record), Play all routes off: the choice is up again; Space and Enter leave it up, 1 picks route 1",
      record?.ctx?.choice !== undefined && after.ok,
      { savedChoice: record?.ctx?.choice ?? null, ...after.evidence },
    );
    errors.push(...reopened.errors());
  } finally {
    await reopened.close();
  }
  check(
    "reload-choice (Play all routes off): no console errors",
    errors.length === 0,
    errors,
  );
}

// The Play all sessions' test time scale (docs/plan.md Phase 62 item 7):
// the countdown at a quarter of its length, still long enough to read the
// choice and its saved state while it counts.
const RELOAD_SCALE = 0.25;

/**
 * With Play all routes on: the open choice is up and its countdown picks
 * route a (the shortest unplayed one, the continuing b going last) with no
 * key pressed, no sooner than AUTO_PICK_MIN_MS (at the test time scale,
 * RELOAD_SCALE). Returns the evidence.
 */
async function countdownPicks(game) {
  const start = Date.now();
  const shown = await gameShows(game, onReloadChoice, 2000);
  const now = await game.current();
  const marked = now.choice?.rows.find((row) => row.next)?.label ?? null;
  const record = await game.savedState();
  const picked = await gameShows(
    game,
    (s) => s.id === "a1" && s.choice === null,
    20000,
  );
  const ms = Date.now() - start;
  return {
    ok:
      shown &&
      marked === RELOAD_ROUTES.a &&
      picked &&
      ms >= 2000 * RELOAD_SCALE,
    record,
    evidence: { shown, marked, picked, ms },
  };
}

async function reloadChoicePlayAllSession({ check }) {
  const folder = join(dirname(demoDir), "demo-reloadchoice-playall");
  buildReloadFolder(folder);
  const errors = [];
  let record = null;
  const game = await openReloadGame(folder, {
    playAll: true,
    timeScale: RELOAD_SCALE,
  });
  try {
    const before = await game.spaceUntil((now) => now.choice !== null);
    await game.reload();
    const after = await countdownPicks(game);
    record = after.record;
    check(
      "a reload at an open choice, Play all routes on: the choice is up again over t3 and its countdown picks route 1",
      onReloadChoice(before) && after.ok,
      { before: before.choice, ...after.evidence },
    );
    errors.push(...game.errors());
  } finally {
    await game.close();
  }
  const reopened = await openReloadGame(folder, {
    savedState: record,
    timeScale: RELOAD_SCALE,
  });
  try {
    const after = await countdownPicks(reopened);
    check(
      "a close and reopen at an open choice (the saved state record), Play all routes on: the choice is up again and its countdown picks route 1",
      record?.ctx?.choice !== undefined && after.ok,
      { savedChoice: record?.ctx?.choice ?? null, ...after.evidence },
    );
    errors.push(...reopened.errors());
  } finally {
    await reopened.close();
  }
  check(
    "reload-choice (Play all routes on): no console errors",
    errors.length === 0,
    errors,
  );
}

// ------------------------------------------------------------------
// Sessions "reload-walked-choice": the same story, the choice opened not
// by reading onto it but by one wheel notch back from route 1's first
// item (docs/plan.md Phase 60, item 9c). The reload shows it as a reload
// at a choice reached by reading does.
// ------------------------------------------------------------------

/** Wheel notches back until current() `matches` (one notch at a time). */
async function wheelBackOnto(game, cdp, matches) {
  for (let notch = 0; notch < 4; notch += 1) {
    await wheel(cdp, true, 1);
    if (await gameShows(game, matches, 1000)) return true;
  }
  return false;
}

const onA1 = (now) => now.id === "a1" && now.choice === null;

async function reloadWalkedChoiceManualSession({ check }) {
  const folder = join(dirname(demoDir), "demo-reloadwalked-manual");
  buildReloadFolder(folder);
  const game = await openReloadGame(folder, { playAll: false });
  try {
    const cdp = await game.page.createCDPSession();
    await game.spaceUntil((now) => now.choice !== null);
    await game.press("1");
    const inRoute = await gameShows(game, onA1, 3000);
    const walked = await wheelBackOnto(game, cdp, onReloadChoice);
    await game.reload();
    const after = await manualChoiceHolds(game);
    check(
      "a reload after a wheel notch back onto a choice, Play all routes off: the choice is up again over t3; Space and Enter leave it up, 1 picks route 1",
      inRoute && walked && after.ok,
      {
        inRoute,
        walked,
        savedChoice: after.record?.ctx?.choice ?? null,
        ...after.evidence,
      },
    );
    // A second notch past the choice closes it: a reload keeps it closed.
    const cdpAgain = await game.page.createCDPSession();
    const onChoice = await wheelBackOnto(game, cdpAgain, onReloadChoice);
    const closed = await wheelBackOnto(
      game,
      cdpAgain,
      (now) => now.id === "t3" && now.choice === null,
    );
    await game.reload();
    await sleep(1500);
    const reloaded = await game.current();
    check(
      "a choice closed by a second notch back stays closed after a reload (t3, no choice)",
      onChoice && closed && reloaded.id === "t3" && reloaded.choice === null,
      { onChoice, closed, id: reloaded.id, choice: reloaded.choice },
    );
    check(
      "reload-walked-choice (Play all routes off): no console errors",
      game.errors().length === 0,
      game.errors(),
    );
  } finally {
    await game.close();
  }
}

async function reloadWalkedChoicePlayAllSession({ check }) {
  const folder = join(dirname(demoDir), "demo-reloadwalked-playall");
  buildReloadFolder(folder);
  const game = await openReloadGame(folder, {
    playAll: true,
    timeScale: RELOAD_SCALE,
  });
  try {
    const cdp = await game.page.createCDPSession();
    await game.spaceUntil((now) => now.choice !== null);
    const inRoute = await gameShows(game, onA1, 20000); // the countdown
    const walked = await wheelBackOnto(game, cdp, onReloadChoice);
    await game.reload();
    const after = await countdownPicks(game);
    check(
      "a reload after a wheel notch back onto a choice, Play all routes on: the choice is up again over t3 and its countdown picks route 1",
      inRoute && walked && after.ok,
      {
        inRoute,
        walked,
        savedChoice: after.record?.ctx?.choice ?? null,
        ...after.evidence,
      },
    );
    check(
      "reload-walked-choice (Play all routes on): no console errors",
      game.errors().length === 0,
      game.errors(),
    );
  } finally {
    await game.close();
  }
}

// ------------------------------------------------------------------
// Session "join-picture": the line at a join shows the picture the
// reader's route left on screen (docs/plan.md Phase 60 item 9r), read
// through each route and after a reload. Route b is the continuing route
// and last in the item array, so array order would show its picture
// after route a too.
// ------------------------------------------------------------------
const JOIN_ROUTES = { a: "Through the orchard", b: "Along the canal" };

/** A fresh copy of the demo folder at `dir` with the join story. */
function buildJoinFolder(dir) {
  const image = (id, file) => ({
    id,
    type: "image",
    file,
    text: `Line ${id}.`,
  });
  const line = (id) => ({ id, type: "text", text: `Line ${id}.` });
  const manifest = {
    schemaVersion: 1,
    storyId: "kinetic-joinpicture",
    title: "Kinetic picture at a join",
    width: 960,
    height: 540,
    items: [
      image("t1", "intro-title.jpg"),
      image("t2", "branch-decide.jpg"),
      image("a1", "route1-start.jpg"),
      line("a2"),
      image("b1", "route2-start.jpg"),
      line("b2"),
      line("j1"),
      line("j2"),
      image("t3", "after-start.jpg"),
    ],
    branches: [
      {
        id: "pick",
        after: "t2",
        prompt: "Which way to the station?",
        routes: [
          {
            id: "a",
            label: JOIN_ROUTES.a,
            start: "a1",
            end: "a2",
            result: "continue",
          },
          { id: "b", label: JOIN_ROUTES.b, start: "b1", end: "b2" },
        ],
        continuingRoute: "b",
        continueAt: "j1",
      },
    ],
  };
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  cpSync(demoDir, dir, { recursive: true });
  const json = JSON.stringify(manifest, null, 2);
  writeFileSync(join(dir, "manifest.json"), json);
  writeFileSync(
    join(dir, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
}

/** Whether `now` is item `id` showing the picture `file`. */
const showsPicture = (now, id, file) =>
  now.id === id && typeof now.file === "string" && now.file.endsWith(file);

/**
 * Reads route `key` (`digit` picks it) to the join and on to its second
 * line, reloading at each; returns what was on screen.
 */
async function readJoinRoute(folder, digit) {
  const game = await openReloadGame(folder, { playAll: false });
  try {
    await game.spaceUntil((now) => now.choice !== null);
    await game.press(digit);
    const atJoin = await game.spaceUntil("j1");
    await game.reload();
    const reloaded = await game.waitForItem("j1", { timeout: 5000 });
    const next = await game.spaceUntil("j2");
    await game.reload();
    const reloadedNext = await game.waitForItem("j2", { timeout: 5000 });
    return {
      seen: [atJoin, reloaded, next, reloadedNext].map((now) => ({
        id: now.id,
        file: now.file,
      })),
      errors: game.errors(),
    };
  } finally {
    await game.close();
  }
}

async function joinPictureSession({ check }) {
  const folder = join(dirname(demoDir), "demo-joinpicture");
  buildJoinFolder(folder);
  const viaA = await readJoinRoute(folder, "1");
  const viaB = await readJoinRoute(folder, "2");
  const all = (run, file) =>
    run.seen.length === 4 &&
    run.seen.every((now, k) => showsPicture(now, k < 2 ? "j1" : "j2", file));
  check(
    "join picture: after route a (not last in the array) the join's lines show route a's picture, read and after a reload",
    all(viaA, "route1-start.jpg"),
    viaA.seen,
  );
  check(
    "join picture: after route b the join's lines show route b's picture, read and after a reload",
    all(viaB, "route2-start.jpg"),
    viaB.seen,
  );
  check(
    "join picture: no console errors",
    viaA.errors.length === 0 && viaB.errors.length === 0,
    [...viaA.errors, ...viaB.errors],
  );
}

// ------------------------------------------------------------------
// Session "carries-picture": a route ending on a title card that does
// not carry on (`carries: false`, docs/plan.md Phase 61 item 2) joins in
// a line, which shows the picture before the card on the reader's path:
// here the decision's own, as route a's only other item is a line. Routes
// b and c end on pictures that carry on, which their join shows.
// ------------------------------------------------------------------

/** A fresh copy of the demo folder at `dir` with the title card story. */
function buildCarriesFolder(dir) {
  const image = (id, file, more = {}) => ({
    id,
    type: "image",
    file,
    text: `Line ${id}.`,
    ...more,
  });
  const line = (id) => ({ id, type: "text", text: `Line ${id}.` });
  const manifest = {
    schemaVersion: 1,
    storyId: "kinetic-carriespicture",
    title: "Kinetic title card",
    width: 960,
    height: 540,
    items: [
      image("t1", "intro-title.jpg"),
      image("t2", "branch-decide.jpg"),
      line("a1"),
      { id: "a2", type: "image", file: "floor-title.jpg", carries: false },
      image("b1", "route1-start.jpg"),
      line("b2"),
      image("c1", "route2-start.jpg"),
      line("j1"),
      line("j2"),
      image("t3", "after-start.jpg"),
    ],
    branches: [
      {
        id: "pick",
        after: "t2",
        prompt: "Which road home?",
        routes: [
          {
            id: "a",
            label: "By the old bridge",
            start: "a1",
            end: "a2",
            result: "continue",
          },
          {
            id: "b",
            label: "Past the mill",
            start: "b1",
            end: "b2",
            result: "continue",
          },
          { id: "c", label: "Over the hill", start: "c1", end: "c1" },
        ],
        continuingRoute: "c",
        continueAt: "j1",
      },
    ],
  };
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  cpSync(demoDir, dir, { recursive: true });
  const json = JSON.stringify(manifest, null, 2);
  writeFileSync(join(dir, "manifest.json"), json);
  writeFileSync(
    join(dir, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
}

/**
 * Reads route `digit` to its last item, then the join and its second
 * line, reloading at the join; returns what was on screen.
 */
async function readCarriesRoute(folder, digit, last) {
  const game = await openReloadGame(folder, { playAll: false });
  try {
    await game.spaceUntil((now) => now.choice !== null);
    await game.press(digit);
    const routeEnd = await game.spaceUntil(last);
    const atJoin = await game.spaceUntil("j1");
    await game.reload();
    const reloaded = await game.waitForItem("j1", { timeout: 5000 });
    const next = await game.spaceUntil("j2");
    return {
      routeEnd: { id: routeEnd.id, file: routeEnd.file },
      seen: [atJoin, reloaded, next].map((now) => ({
        id: now.id,
        file: now.file,
      })),
      errors: game.errors(),
    };
  } finally {
    await game.close();
  }
}

async function carriesPictureSession({ check }) {
  const folder = join(dirname(demoDir), "demo-carriespicture");
  buildCarriesFolder(folder);
  const viaA = await readCarriesRoute(folder, "1", "a2");
  const viaB = await readCarriesRoute(folder, "2", "b2");
  const viaC = await readCarriesRoute(folder, "3", "c1");
  const joins = (run, file) =>
    run.seen.length === 3 &&
    run.seen.every((now, k) => showsPicture(now, k < 2 ? "j1" : "j2", file));
  check(
    "carries: the title card that does not carry on shows on its own item",
    showsPicture(viaA.routeEnd, "a2", "floor-title.jpg"),
    viaA.routeEnd,
  );
  check(
    "carries: after the route ending on the card the join's lines show the picture from before the decision, read and after a reload",
    joins(viaA, "branch-decide.jpg"),
    viaA.seen,
  );
  check(
    "carries: after route b the join's lines show route b's picture",
    joins(viaB, "route1-start.jpg"),
    viaB.seen,
  );
  check(
    "carries: after the continuing route c the join's lines show route c's picture",
    joins(viaC, "route2-start.jpg"),
    viaC.seen,
  );
  check(
    "carries: no console errors",
    [viaA, viaB, viaC].every((run) => run.errors.length === 0),
    [...viaA.errors, ...viaB.errors, ...viaC.errors],
  );
}

// ------------------------------------------------------------------
// Session "go-back": a route going back to an enclosing decision
// (`returnTo`, docs/plan.md Phase 63 item 8), on a small folder of its
// own. Each door opens with a confirmation whose "Choose again" route
// names the doors: read with Play all routes off, Red, then "Choose
// again", whose end offers the doors again as first offered, over the
// doors' own item (item 12b); a wheel notch back returns into Choose
// again's line and one forward comes back; Blue from there opens Blue's
// confirmation. Rendering and input: both engines.
// ------------------------------------------------------------------
const DOORS_PROMPT = "Which door?";
const SURE_PROMPT = "Open it?";
const DOORS = ["Red door", "Blue door", "Green door"];

/**
 * A fresh copy of the demo folder at `dir` with the doors story; the
 * doors named in `fillers` mark their "Choose again" `filler`. The
 * checkgame scenario's go-back parts use it too.
 */
export function buildDoorsFolder(dir, fillers = []) {
  const at = (id, file) => ({ id, type: "image", file, text: `Line ${id}.` });
  const sure = (door, go) => ({
    id: `${door}-sure`,
    after: `${door}-ask`,
    prompt: SURE_PROMPT,
    routes: [
      { id: "go", label: "Go on", start: go, end: go },
      {
        id: "back",
        label: "Choose again",
        start: `${door}-back`,
        end: `${door}-back`,
        result: "return",
        returnTo: "doors",
        ...(fillers.includes(door) ? { filler: true } : {}),
      },
    ],
  });
  const manifest = {
    schemaVersion: 1,
    storyId: "kinetic-goback",
    title: "Kinetic routes that go back",
    width: 960,
    height: 540,
    items: [
      at("intro", "intro-title.jpg"),
      at("doors", "branch-decide.jpg"),
      at("red-ask", "route1-start.jpg"),
      at("red-go", "route1-start.jpg"),
      at("red-back", "route1-start.jpg"),
      at("blue-ask", "route2-start.jpg"),
      at("blue-go", "route2-start.jpg"),
      at("blue-back", "route2-start.jpg"),
      at("green", "after-start.jpg"),
      at("after", "after-start.jpg"),
    ],
    branches: [
      {
        id: "doors",
        after: "doors",
        prompt: DOORS_PROMPT,
        routes: [
          {
            id: "red",
            label: DOORS[0],
            start: "red-ask",
            end: "red-back",
            result: "continue",
          },
          {
            id: "blue",
            label: DOORS[1],
            start: "blue-ask",
            end: "blue-back",
            result: "continue",
          },
          { id: "green", label: DOORS[2], start: "green", end: "green" },
        ],
        continuingRoute: "green",
        continueAt: "after",
      },
      sure("red", "red-go"),
      sure("blue", "blue-go"),
    ],
  };
  demoCopy(dir, manifest);
}

/** A fresh copy of the demo folder at `dir`, telling `manifest`. */
function demoCopy(dir, manifest) {
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  cpSync(demoDir, dir, { recursive: true });
  const json = JSON.stringify(manifest, null, 2);
  writeFileSync(join(dir, "manifest.json"), json);
  writeFileSync(
    join(dir, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
}

/** current() shows the choice `prompt` over the item `id`. */
const choiceOver = (id, prompt) => (now) =>
  now.id === id && now.choice !== null && now.choice.prompt === prompt;

async function goBackSession({ check }) {
  const folder = join(dirname(demoDir), "demo-goback");
  buildDoorsFolder(folder);
  const game = await openReloadGame(folder, { playAll: false });
  try {
    const first = await game.spaceUntil((now) => now.choice !== null);
    await game.press("1");
    const asked = await gameShows(
      game,
      (now) => now.id === "red-ask" && now.choice === null,
      3000,
    );
    await game.press("Space");
    const sure = await gameShows(
      game,
      choiceOver("red-ask", SURE_PROMPT),
      3000,
    );
    await game.press("2");
    const back = await gameShows(
      game,
      (now) => now.id === "red-back" && now.choice === null,
      3000,
    );
    await game.press("Space");
    const again = await gameShows(
      game,
      choiceOver("doors", DOORS_PROMPT),
      3000,
    );
    const offered = await game.current();
    check(
      "go-back: Red, then Choose again at its confirmation: the route's end offers the doors again as first offered, over the doors' own item and picture, every door a row",
      choiceOver("doors", DOORS_PROMPT)(first) &&
        asked &&
        sure &&
        back &&
        again &&
        offered.file === first.file &&
        offered.text === first.text &&
        offered.choice.rows.map((row) => row.label).join("|") ===
          DOORS.join("|"),
      {
        first: { id: first.id, file: first.file, text: first.text },
        asked,
        sure,
        back,
        again,
        offered: {
          id: offered.id,
          file: offered.file,
          text: offered.text,
          choice: offered.choice,
        },
      },
    );
    // A wheel notch back returns into Choose again's line, inside the red
    // door; one forward comes back to the doors over their own item.
    const cdp = await game.page.createCDPSession();
    const intoRoute = await wheelBackOnto(
      game,
      cdp,
      (now) => now.id === "red-back" && now.choice === null,
    );
    await wheel(cdp, false, 1);
    const forwardAgain = await gameShows(
      game,
      choiceOver("doors", DOORS_PROMPT),
      3000,
    );
    check(
      "go-back: a wheel notch back from the doors offered again returns into Choose again's line; one forward shows the doors over their own item again",
      intoRoute && forwardAgain,
      { intoRoute, forwardAgain, now: await game.current() },
    );
    await game.press("2");
    const blue = await gameShows(
      game,
      (now) => now.id === "blue-ask" && now.choice === null,
      3000,
    );
    await game.press("Space");
    const blueSure = await gameShows(
      game,
      choiceOver("blue-ask", SURE_PROMPT),
      3000,
    );
    check(
      "go-back: Blue picked from the doors offered again opens Blue's confirmation",
      blue && blueSure,
      { blue, blueSure },
    );
    check(
      "go-back: no console errors",
      game.errors().length === 0,
      game.errors(),
    );
  } finally {
    await game.close();
  }
}

// ------------------------------------------------------------------
// Session "go-back-play-all": the doors story under Play all routes
// (docs/plan.md Phase 64 item 3), Red's "Choose again" content and
// Blue's marked filler. Space reads it to the end: Red's confirmation
// takes Choose again first, which offers the doors again with Red
// unplayed this pass, so the countdown takes Red again, whose
// confirmation now goes on; Blue's filler Choose again is never taken;
// the walk ends, every door read. Rendering and input: both engines.
// ------------------------------------------------------------------
async function goBackPlayAllSession({ check }) {
  const folder = join(dirname(demoDir), "demo-goback-playall");
  buildDoorsFolder(folder, ["blue"]);
  const game = await openReloadGame(folder, { playAll: true, trace: true });
  try {
    const end = await game.spaceUntil((now) => now.endCard !== null, {
      limit: 60,
    });
    const { records, dropped } = await game.trace();
    // Item arrivals, in order.
    const items = records
      .filter((record) => record.kind === "item")
      .map((record) => record.itemId);
    const choices = records
      .filter((record) => record.kind === "choice")
      .map((record) => record.decisionId);
    const count = (id) => items.filter((item) => item === id).length;
    const order = (ids) => {
      let at = -1;
      for (const id of ids) {
        at = items.indexOf(id, at + 1);
        if (at < 0) return false;
      }
      return true;
    };
    check(
      "go-back-play-all: Play all takes Red's Choose again first, then Red again to Go on; Blue's filler Choose again is never taken; the walk ends at the story's end",
      end.id === "after" &&
        dropped === 0 &&
        count("red-back") === 1 &&
        count("red-ask") === 2 &&
        count("blue-back") === 0 &&
        count("blue-go") === 1 &&
        order([
          "red-ask",
          "red-back",
          "red-ask",
          "red-go",
          "blue-ask",
          "blue-go",
          "green",
          "after",
        ]) &&
        choices.filter((id) => id === "red-sure").length === 2,
      { end: { id: end.id, endCard: end.endCard }, items, choices },
    );
    check(
      "go-back-play-all: no console errors",
      game.errors().length === 0,
      game.errors(),
    );
  } finally {
    await game.close();
  }
}

// ------------------------------------------------------------------
// Session "end-inside": the end card shows only where the story ends
// (docs/plan.md Phase 69 item 8c). Tea is marked an ending and its last
// item is also the end of Plain, a route of the question inside it that
// goes on to the washing up, which Coffee reads too (`then`). Read with
// Play all routes off, Tea then Plain: no card at Plain, the next press
// reads the washing up, and the card is there; Tea then Sweet, which ends
// the story, has it at once. With Play all routes on every item is read
// once, Plain skips through the washing up, which Coffee has read, and the
// card shows once, there. The card is a screen drawn
// over the picture: both engines.
// ------------------------------------------------------------------
function buildTeaFolder(dir) {
  const at = (id, file) => ({ id, type: "image", file, text: `Line ${id}.` });
  const route = (id, end, more = {}) => ({
    id,
    label: id,
    start: id,
    end,
    ...more,
  });
  demoCopy(dir, {
    schemaVersion: 1,
    storyId: "kinetic-endinside",
    title: "Kinetic an ending inside a route",
    width: 960,
    height: 540,
    items: [
      at("drink", "branch-decide.jpg"),
      at("tea", "route1-start.jpg"),
      at("sweet", "route1-start.jpg"),
      at("plain", "route1-start.jpg"),
      at("coffee", "route2-start.jpg"),
      at("wash", "after-start.jpg"),
    ],
    branches: [
      {
        id: "sugar",
        after: "tea",
        prompt: "Sugar?",
        routes: [
          route("sweet", "sweet"),
          route("plain", "plain", { then: "washing" }),
        ],
      },
      {
        id: "cup",
        after: "drink",
        prompt: "A drink?",
        routes: [
          route("tea", "plain"),
          route("coffee", "coffee", { then: "washing" }),
        ],
        shared: [
          { id: "washing", start: "wash", end: "wash", result: "ending" },
        ],
      },
    ],
  });
}

async function endInsideSession({ check }) {
  const folder = join(dirname(demoDir), "demo-endinside");
  buildTeaFolder(folder);
  // The item read after the two picks, and the next where a press goes on.
  const read = async (second, id) => {
    const game = await openReloadGame(folder, { playAll: false });
    try {
      await game.spaceUntil((now) => now.choice !== null);
      await game.press("1");
      await game.spaceUntil(
        (now) => now.choice !== null && now.choice.prompt === "Sugar?",
      );
      await game.press(second);
      const there = await gameShows(
        game,
        (now) => now.id === id && now.choice === null,
        3000,
      );
      // The card would show with the item: let it.
      await sleep(500);
      const now = await game.current();
      await game.press("Space");
      await sleep(500);
      return {
        there,
        now,
        next: await game.current(),
        errors: game.errors(),
      };
    } finally {
      await game.close();
    }
  };
  const plain = await read("2", "plain");
  const sweet = await read("1", "sweet");
  const brief = ({ there, now, next }) => ({
    there,
    now: { id: now.id, endCard: now.endCard },
    next: { id: next.id, endCard: next.endCard },
  });
  check(
    "end-inside: Tea then Plain, which goes on to the washing up: no end card at Plain, the next press reads the washing up, where it shows",
    plain.there &&
      plain.now.endCard === null &&
      plain.next.id === "wash" &&
      plain.next.endCard !== null,
    brief(plain),
  );
  check(
    "end-inside: Tea then Sweet, which ends the story, shows the end card there",
    sweet.there && sweet.now.endCard !== null && sweet.next.id === "sweet",
    brief(sweet),
  );
  const game = await openReloadGame(folder, { playAll: true, trace: true });
  try {
    const end = await game.spaceUntil((now) => now.endCard !== null, {
      limit: 40,
    });
    const { records } = await game.trace();
    const items = records.filter((record) => record.kind === "item");
    const passed = (skipping) =>
      items
        .filter((record) => record.skipping === skipping)
        .map((record) => record.itemId)
        .join(" ");
    const ends = records.filter((record) => record.kind === "end");
    check(
      "end-inside: with Play all routes on every item is read once, Plain skips through the washing up Coffee read, and the end card shows once, there",
      passed(false) === "drink coffee wash tea sweet plain" &&
        passed(true) === "wash" &&
        end.id === "wash" &&
        ends.length === 1,
      { end: { id: end.id, endCard: end.endCard }, items, ends },
    );
    const errors = [...plain.errors, ...sweet.errors, ...game.errors()];
    check("end-inside: no console errors", errors.length === 0, errors);
  } finally {
    await game.close();
  }
}

// ------------------------------------------------------------------
// Session "asked-again": a choice in a scene two routes go on into is asked
// by the second one too, though each of its routes has been read by the
// first (docs/plan.md Phase 69 item 8d). Walk and Ride both reach the
// square, where Bread and Fish are endings. With Play all routes off: Walk,
// Bread, Fish, then Ride, and at the square the choice opens, after a reload
// there too. With it on the story ends at the square: every item is read,
// the one end card shows there and Space changes nothing after it, where the
// player read Bread again. The card and the choice are screens over the
// picture: both engines.
// ------------------------------------------------------------------
function buildMarketFolder(dir) {
  const at = (id, file) => ({ id, type: "image", file, text: `Line ${id}.` });
  const route = (id, more = {}) => ({
    id,
    label: id,
    start: id,
    end: id,
    ...more,
  });
  demoCopy(dir, {
    schemaVersion: 1,
    storyId: "kinetic-askedagain",
    title: "Kinetic a choice asked again",
    width: 960,
    height: 540,
    items: [
      at("door", "branch-decide.jpg"),
      at("walk", "route1-start.jpg"),
      at("ride", "route2-start.jpg"),
      at("square", "after-start.jpg"),
      at("bread", "route1-start.jpg"),
      at("fish", "route2-start.jpg"),
    ],
    branches: [
      {
        id: "out",
        after: "door",
        prompt: "How do you go?",
        routes: [
          route("walk", { then: "market" }),
          route("ride", { then: "market" }),
        ],
        sharedHolding: [{ id: "market", start: "square", end: "fish" }],
      },
      {
        id: "buy",
        after: "square",
        prompt: "What do you buy?",
        routes: [route("bread"), route("fish")],
      },
    ],
  });
}

async function askedAgainSession({ check }) {
  const folder = join(dirname(demoDir), "demo-askedagain");
  buildMarketFolder(folder);
  const errors = [];
  const game = await openReloadGame(folder, { playAll: false });
  try {
    // Walk, Bread, Fish and Ride, each from its choice's screen.
    for (const number of [1, 1, 2, 2]) {
      await game.spaceUntil((now) => now.choice !== null);
      await game.pickRoute(number);
    }
    const ride = await game.current();
    const square = await game.spaceUntil("square");
    const reloaded = await game.reload();
    await game.press("Space");
    const asked = await gameShows(
      game,
      (now) => now.choice?.prompt === "What do you buy?",
      3000,
    );
    const now = await game.current();
    check(
      "asked-again: with Play all routes off the choice at the square is asked for the second way in too, after a reload",
      ride.id === "ride" &&
        square.choice === null &&
        reloaded.id === "square" &&
        asked,
      { ride: ride.id, reloaded: reloaded.id, id: now.id, choice: now.choice },
    );
    errors.push(...game.errors());
  } finally {
    await game.close();
  }
  const all = await openReloadGame(folder, { playAll: true, trace: true });
  try {
    const end = await all.spaceUntil((now) => now.endCard !== null, {
      limit: 40,
    });
    await all.press("Space", { times: 2 });
    await sleep(500);
    const after = await all.current();
    const { records } = await all.trace();
    const read = records
      .filter((record) => record.kind === "item")
      .map((record) => record.itemId)
      .join(" ");
    check(
      "asked-again: with Play all routes on every item is read, and the story ends at the square with the one end card, Space changing nothing",
      read === "door walk square bread fish ride square" &&
        end.id === "square" &&
        after.id === "square" &&
        after.endCard !== null &&
        records.filter((record) => record.kind === "end").length === 1,
      { read, end: end.id, after: { id: after.id, endCard: after.endCard } },
    );
    errors.push(...all.errors());
    check("asked-again: no console errors", errors.length === 0, errors);
  } finally {
    await all.close();
  }
}
