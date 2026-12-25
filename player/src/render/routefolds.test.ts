// Too many routes side by side (docs/plan.md Phase 69 item 3b): which
// choices fold into the strand and where their lines are out
// (render/routelines.ts), how the branch map draws, lights and words a fold,
// and how a stretch of rows with no place to wrap gets some
// (render/mapmodel.ts). Invented stories.

import { describe, expect, it } from "vitest";
import { smallStory } from "../machine/followstory.testkit";
import { describeStrand, describeTarget, litMarkup } from "./branchmap";
import {
  cutBands,
  fullSizeScale,
  fullSizeWidth,
  layOutStrip,
  lineAt,
  litPath,
  type MapModel,
  type MapRun,
  markMap,
  strandAt,
  tickPaths,
} from "./mapmodel";
import { BUNDLE, STRAND } from "./routelines";
import {
  clashes,
  covers,
  decision,
  drawnLines,
  inPlay,
  mapOf,
  names,
  nodeOf,
  pieces,
  reader,
  route,
  routeKey,
  type Told,
} from "./routelines.testkit";

const { most } = BUNDLE;

/** As many choices of two routes as fit, their lines `over` the limit. */
const pairs = (over: number) =>
  inPlay(Array.from({ length: (most + over) / 2 }, () => 2));

const bundleAt = (told: Told, model: MapModel, id: string) =>
  model.lines?.at(told.items.findIndex((item) => item.id === id)) ?? null;

/** The choices folded at an item, and those whose lines are out there. */
function at(told: Told, model: MapModel, id: string) {
  const bundle = bundleAt(told, model, id);
  const all = names(told, model, bundle).map((name) => name.split(":")[0]);
  const folded = new Set(
    (bundle?.ids ?? []).flatMap((line, k) =>
      bundle?.folded.has(line) ? [all[k]] : [],
    ),
  );
  return {
    out: [...new Set(all)].filter((name) => !folded.has(name)),
    folded: [...folded],
  };
}

const runOf = (told: Told, model: MapModel, id: string): MapRun => {
  const index = told.items.findIndex((item) => item.id === id);
  const run = model.runs.find(
    ({ start, end }) => start <= index && index <= end,
  );
  if (run === undefined) throw new Error(`no ${id}`);
  return run;
};

describe("which choices fold", () => {
  it("none at the limit or under it", () => {
    for (const over of [-2, 0]) {
      const told = pairs(over);
      const model = mapOf(told);
      expect(model.lines?.widest).toBe(most + over);
      for (const { id } of told.items)
        expect(bundleAt(told, model, id)?.folded.size ?? 0).toBe(0);
    }
  });

  it("one line over it, whole choices, those told apart furthest on", () => {
    // Three choices, and one with what is left: a line too many together.
    const told = inPlay([3, 3, most - 5]);
    const model = mapOf(told);
    const last = "c2-j";
    expect(bundleAt(told, model, last)?.ids).toHaveLength(most + 1);
    // Its strand counts too, so one choice of three makes no room for two
    // lines more: `c2`, tested last, folds.
    expect(at(told, model, last)).toEqual({
      out: ["c0", "c1"],
      folded: ["c2"],
    });
    expect(bundleAt(told, model, last)?.drawn).toHaveLength(7);
    // Tested first, it stays and the one tested last folds.
    const other = inPlay([3, 3, most - 5], [2, 0, 1]);
    expect(at(other, mapOf(other), last)).toEqual({
      out: ["c0", "c2"],
      folded: ["c1"],
    });
  });

  it("the nearest are out and the rest fold, never more drawn than the limit", () => {
    const told = pairs(6);
    const model = mapOf(told);
    const count = (most + 6) / 2;
    const made = `c${count - 1}-j`;
    const { out, folded } = at(told, model, made);
    expect(out).toEqual(["c0", "c1", "c2"]);
    expect(folded).toHaveLength(count - 3);
    expect(model.lines?.widest).toBeLessThanOrEqual(most);
    // Past its last test a choice is gone, and the next one comes out.
    expect(at(told, model, "t0-j").out).toEqual(["c1", "c2", "c3"]);
    // At the limit again, none is folded.
    expect(at(told, model, "t2-j").folded).toEqual([]);
  });

  it("a line folded comes out before its part, through it and from it, and is not folded in between two near ones", () => {
    // `c4` is tested first, and twice more with one other test between.
    const told = inPlay([2, 2, 2, 2, 2, 2], [5, 0, 5, 1, 2, 3, 4, 5]);
    const model = mapOf(told);
    for (const id of ["c5-0", "c5-1", "c5-j", "t0-0", "t0-1", "t0-j"])
      expect(at(told, model, id).out, id).toContain("c5");
    for (const id of ["t1-0", "t1-j", "t2-0", "t2-1"])
      expect(at(told, model, id).out, id).toContain("c5");
    // Its last test is far on: folded, then out for it.
    expect(at(told, model, "t2-j").folded).toContain("c5");
    expect(at(told, model, "t7-0").out).toContain("c5");
  });

  it("starts a choice with its lines out, however far its first test", () => {
    const told = pairs(6);
    const model = mapOf(told);
    const last = (most + 6) / 2 - 1;
    expect(at(told, model, `c${last}-0`).out).toContain(`c${last}`);
    expect(at(told, model, `c${last}-1`).out).toContain(`c${last}`);
    expect(at(told, model, `c${last}-j`).folded).toContain(`c${last}`);
  });

  it("folds a choice of more routes than the limit whole, and puts it all out where it is told apart", () => {
    const told = inPlay([most + 3, 2]);
    const model = mapOf(told);
    expect(model.lines?.widest).toBeLessThanOrEqual(most);
    expect(at(told, model, "c0-j")).toEqual({ out: [], folded: ["c0"] });
    expect(at(told, model, "c1-j")).toEqual({ out: ["c1"], folded: ["c0"] });
    for (let route = 0; route < most + 3; route += 1)
      expect(at(told, model, `t0-${route}`).out).toContain("c0");
  });

  it("looks for the next part only where the reader can go", () => {
    // `side` is a choice nothing tests; `c0` is tested in its first route,
    // so on its second that test is not ahead.
    const told = inPlay([2, 2, 2, 2, 2], [1, 2, 3, 4, 0]);
    const ids = ["w0", "w1", "w2", "w3", "w4", "v0", "w5"];
    const at0 = told.items.findIndex(({ id }) => id === "c4-j");
    told.items.splice(
      at0 + 1,
      0,
      ...ids.map((id) => ({ id, type: "text", text: id }) as const),
    );
    told.branches.splice(
      5,
      0,
      decision("side", "c4-j", "w5", [
        route("in", "w0..w4"),
        route("by", "v0"),
      ]),
      decision(
        "again",
        "w0",
        "w4",
        [route("a", "w1", ["r0"]), route("b", "w2", ["r1"])],
        { follows: "c0" },
      ),
    );
    told.branches[7] = { ...told.branches[7], after: "w5" };
    const model = mapOf(told);
    expect(at(told, model, "w0").out).toContain("c0");
    expect(at(told, model, "v0").folded).toContain("c0");
  });
});

/** Told apart by the look: the drawn lanes at a stretch's start. */
const lanes = (run: MapRun) => run.bundle?.drawn.map(({ line }) => line) ?? [];

describe("how a fold is drawn", () => {
  const told = pairs(6);
  const model = mapOf(told);

  it("one strand under the lines that are out", () => {
    const run = runOf(told, model, "c6-j");
    expect(lanes(run)).toEqual([0, 1, 2, 3, 4, 5, STRAND]);
    const [strand] = run.bundle?.drawn.slice(-1) ?? [];
    expect(strand.holds).toHaveLength(8);
    expect(strand.dy).toBe(run.bundle?.half);
    for (const id of strand.holds)
      expect(run.bundle?.off.get(id)).toBe(strand.dy);
  });

  it("lines come out of the strand and go into it in their colours, with no bar", () => {
    // At `t0`'s join `c0` ends and `c3` comes out: a bar, for the end.
    const join = nodeOf(model, "t0");
    const into = model.links.filter(
      ({ kind, x1, legs }) =>
        kind === "join" && legs !== undefined && x1 === joinX(model, "t0"),
    );
    expect(join.test).toBe(true);
    expect(into.length).toBeGreaterThan(0);
    for (const { legs = [] } of into)
      expect(legs.some(({ line }) => line === STRAND)).toBe(true);
    // Folding alone puts no bar across the lines: `c5` folds past `t2`.
    const near = inPlay([2, 2, 2, 2, 2, 2], [5, 0, 5, 1, 2, 3, 4, 5]);
    const other = mapOf(near);
    expect(at(near, other, "t2-0").out).toContain("c5");
    expect(at(near, other, "t2-j").folded).toContain("c5");
    const test = nodeOf(other, "t2").index;
    expect(other.joinOwners).not.toContain(test);
    const legs = other.links
      .filter(
        ({ of }) =>
          of?.kind === "route" && other.routes[of.key].decision === test,
      )
      .filter(({ kind }) => kind === "join")
      .flatMap(({ legs = [] }) => legs);
    const lines = other.lines?.linesOf(nodeOf(other, "c5").index) ?? [];
    expect(legs.map(({ line }) => line)).toEqual(
      expect.arrayContaining([...lines, STRAND]),
    );
  });

  it("draws every line whole through its folds, and no two along each other", () => {
    const stories: [string, Told][] = [
      ["pairs", told],
      ["twice", inPlay([2, 2, 2, 2, 2, 2], [5, 0, 5, 1, 2, 3, 4, 5])],
      ["eighteen", eighteen()],
    ];
    for (const [name, one] of stories) {
      const map = one === told ? model : mapOf(one);
      const drawn = drawnLines(map);
      const level = clashes(drawn).filter((clash) => clash.includes("level"));
      expect(level, name).toEqual([]);
      const over = covers(map);
      const all = map.lines?.lines ?? [];
      // Every twentieth of many, as each takes a while.
      for (const line of all.filter(
        ({ id }) => all.length < 40 || id % 20 === 0,
      )) {
        const own = drawn.get(line.id);
        if (own === undefined) throw new Error(`${name}: ${line.id} not drawn`);
        expect(pieces(own, over), `${name}: ${line.id}`).toBe(1);
      }
    }
  }, 20_000);

  it("lines side by side differ in colour, and all of them where twice as many are in play", () => {
    const coloursAt = (id: string) =>
      (bundleAt(told, model, id)?.drawn ?? [])
        .filter(({ line }) => line !== STRAND)
        .map(({ line }) => model.lines?.lines[line].colour);
    for (const { id } of told.items)
      coloursAt(id).forEach((colour, k, all) => {
        if (k > 0) expect(colour, id).not.toBe(all[k - 1]);
      });
    const colours = coloursAt(`c${(most + 6) / 2 - 1}-j`);
    expect(colours).toHaveLength(6);
    expect(new Set(colours).size).toBe(6);
  });

  it("cuts the strand with the lines at the end of a band", () => {
    const cut = mapOf(told, 1200);
    const ticks = cut.ticks.filter(({ bundle }) => bundle?.folded.size);
    expect(ticks.length).toBeGreaterThan(0);
    for (const tick of ticks)
      expect(tickPaths(tick).legs?.some(({ line }) => line === STRAND)).toBe(
        true,
      );
  });
});

/** The x of a decision's join: where its joining lines end. */
function joinX(model: MapModel, id: string): number {
  const { index } = nodeOf(model, id);
  const own = model.links.filter(
    ({ kind, of }) =>
      kind === "join" &&
      of?.kind === "route" &&
      model.routes[of.key].decision === index,
  );
  return Math.max(...own.map(({ x1 }) => x1));
}

describe("pointing at a folded route", () => {
  const told = pairs(6);
  const model = mapOf(told);
  const marks = markMap(
    model,
    reader(told, told.items.map(({ id }) => id).join(" ")),
  );
  const last = (most + 6) / 2 - 1;
  const pill = {
    kind: "route",
    key: routeKey(model, `c${last}`, 0),
  } as const;

  it("lights its whole path, through its folds, in its own colour", () => {
    const lit = litPath(model, pill);
    const [line] = lit?.lines ?? [];
    expect(lit?.lines?.size).toBe(1);
    const folded = model.runs.flatMap((run, k) =>
      run.bundle?.folded.has(line) ? [k] : [],
    );
    expect(folded.length).toBeGreaterThan(5);
    for (const k of folded) expect(lit?.runs.has(k)).toBe(true);
    const markup = litMarkup(model, marks, null, "groups", pill)?.tree ?? "";
    const colour = model.lines?.lines[line].colour;
    expect(new Set(markup.match(/map-line-\d/g))).toEqual(
      new Set([`map-line-${colour}`]),
    );
    expect(markup).not.toContain("map-strand");
    // Along the strand's own place.
    const run = model.runs[folded[0]];
    const y = run.y + (run.bundle?.half ?? 0);
    expect(markup).toContain(`M${run.x0} ${y}H`);
  });

  it("says where it differs as any route's tip does", () => {
    const said = describeTarget(model, marks, pill);
    expect(said.differs?.parts).toHaveLength(1);
    const part = {
      kind: "route",
      key: routeKey(model, `t${last}`, 0),
    } as const;
    expect([...(litPath(model, part)?.lines ?? [])]).toEqual([
      ...(litPath(model, pill)?.lines ?? []),
    ]);
  });

  it("on the strand names the choices in it and lights them all", () => {
    const run = runOf(told, model, `c${last}-j`);
    const y = run.y + (run.bundle?.half ?? 0);
    const x = run.x0 + 10;
    const choices = strandAt(model, x, y, 1);
    const inIt = Array.from({ length: last - 2 }, (_, k) => k + 3);
    expect(choices).toEqual(inIt.map((n) => nodeOf(model, `c${n}`).index));
    const said = describeStrand(model, marks, choices ?? []);
    expect(said.title).toContain(String(inIt.length));
    expect(said.choices.map(({ text }) => text)).toEqual(
      inIt.map((n) => `c${n}?`),
    );
    expect(said.more).toBe(0);
    const routes = lineAt(model, x, y, 1) ?? [];
    expect(routes).toEqual(
      inIt.flatMap((n) => [0, 1].map((at) => routeKey(model, `c${n}`, at))),
    );
    // Lit together they stay one strand, its turns into it too.
    const all = { kind: "line", routes } as const;
    const tree = litMarkup(model, marks, null, "groups", all)?.tree ?? "";
    const strand = /class="map-strand" d="([^"]*)"/.exec(tree)?.[1] ?? "";
    expect(strand).toContain(`M${run.x0} ${y}H`);
    const [folding] = model.links.flatMap(({ legs = [] }) =>
      legs.filter(({ among }) => among !== undefined && among.length > 1),
    );
    expect(strand).toContain(folding.d);
    // Pointing at the strand where one line goes along it names them all.
    const [, fx, fy, tx] = /M(\S+) (\S+)H(\S+)/.exec(folding.d) ?? [];
    const along = strandAt(model, (Number(fx) + Number(tx)) / 2, Number(fy), 1);
    expect(along?.length).toBe((folding.among?.length ?? 0) / 2);
    // Off the strand, on a line beside it, none.
    const [, dy] = [...(run.bundle?.off ?? [])][0];
    expect(strandAt(model, x, run.y + dy, 1)).toBeNull();
  });

  it("hides the questions not reached until Spoilers", () => {
    const early = markMap(model, reader(told, "s0"));
    const choices = [nodeOf(model, `c${last}`).index];
    const said = describeStrand(model, early, choices);
    expect(said.choices[0].text).not.toContain("?");
  });
});

/**
 * Eighteen choices in play at once, tested in scenes with scenes of their
 * own: each test's first part holds choices and tests one after another, so
 * that long rows run side by side with nothing to line their turns up.
 */
function eighteen(): Told {
  const count = 18;
  const made = inPlay(
    Array.from({ length: count }, (_, n) => 2 + (n % 2)),
    [],
  );
  const ids = made.items.map(({ id }) => id);
  const { branches } = made;
  const last = () => ids[ids.length - 1];
  let n = 0;
  const own = (lines: number) => {
    const from = ids.length;
    for (let k = 0; k < lines; k += 1) ids.push(`x${n++}`);
    return [ids[from], last()];
  };
  /** A decision with a scene for each route; `inner` tells what is in one. */
  const scene = (
    of: number | null,
    inner: (at: number) => void,
    lines: number,
  ) => {
    const id = `n${branches.length}`;
    const after = last();
    const at = branches.length;
    const routes = of === null ? 2 : 2 + (of % 2);
    branches.push(decision(id, after, "", [route("none", after)]));
    const spans = Array.from({ length: routes }, (_, k) => {
      const [from] = own(lines);
      inner(k);
      return `${from}..${own(1)[1]}`;
    });
    const [on] = own(1);
    branches[at] = decision(
      id,
      after,
      on,
      spans.map((span, k) =>
        route(`r${k}`, span, of === null ? undefined : [`r${k}`]),
      ),
      of === null ? {} : { follows: `c${of}` },
    );
  };
  const nothing = () => {};
  for (let of = 0; of < count; of += 1)
    scene(
      of,
      (at) => {
        // Rows of another length each, so nothing lines up by itself.
        for (let k = 0; k < 6 - at; k += 1)
          scene(
            k % 3 === at ? (of + k + 1) % count : null,
            k % 2 === 0
              ? (inside) => {
                  if (inside === 0) scene(null, nothing, 1);
                }
              : nothing,
            1 + k,
          );
      },
      2,
    );
  own(2);
  return {
    items: ids.map((id) => ({ id, type: "text", text: id })),
    branches,
  };
}

describe("a place to wrap", () => {
  const told = eighteen();
  const scales = (one: Told, marked: number[] = []) =>
    [1280, 1800].map((vw) => {
      const strip = layOutStrip(one.items, one.branches, marked);
      return fullSizeScale(cutBands(strip, fullSizeWidth(vw)), vw);
    });

  it("eighteen choices in play at once keep Full size at its scale", () => {
    const model = mapOf(told);
    expect(model.lines?.lines).toHaveLength(45);
    expect(model.lines?.widest).toBeLessThanOrEqual(most);
    expect(scales(told)).toEqual([1, 1]);
  });

  it("with bookmarks along its rows too", () => {
    const marked = told.items.flatMap((_, k) => (k % 23 === 5 ? [k] : []));
    expect(scales(told, marked)).toEqual([1, 1]);
  });

  it("keeps every line inside its bands at any width", () => {
    for (const width of [900, 1232, 1752]) {
      const model = mapOf(told, width);
      const { x0, y0, x1, y1 } = model.bounds;
      const outside = [...drawnLines(model).values()]
        .flatMap(({ strokes }) => strokes)
        .filter(
          ([ax, ay, bx, by]) =>
            Math.min(ax, bx) < x0 - 0.01 ||
            Math.max(ax, bx) > x1 + 0.01 ||
            Math.min(ay, by) < y0 - 0.01 ||
            Math.max(ay, by) > y1 + 0.01,
        );
      expect(outside, `at ${width}`).toEqual([]);
    }
  });

  it("leaves a map alone whose stretches all fit", () => {
    for (let seed = 1; seed <= 60; seed += 1) {
      const { items, branches } = smallStory(seed, seed % 2 === 0);
      const strip = layOutStrip(items, branches);
      expect(strip.gates ?? 0, `seed ${seed}`).toBe(0);
    }
  });
});
