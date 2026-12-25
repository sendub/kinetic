// Invented stories whose later scenes depend on a choice, and what the
// branch map draws for them: shared by the tests of the routes' lines
// (routelines.test.ts) and of their folds (routefolds.test.ts).

import type { Branch, Item, Route } from "../machine/types";
import { resolveChapters } from "./chapters";
import {
  CHAPTER,
  cutBands,
  layOutStrip,
  type MapDecision,
  type MapModel,
  type MapReader,
  nodeBox,
  pillBox,
} from "./mapmodel";
import { BUNDLE, type Bundle } from "./routelines";

export const ONE_BAND = 1e7;

/** A route over `span` ("a0..a2", or one item), going on by default. */
export const route = (
  id: string,
  span: string,
  when?: Route["when"],
  more: Partial<Route> = {},
): Route => {
  const [start, end = start] = span.split("..");
  return {
    id,
    label: id,
    start,
    end,
    result: "continue",
    ...(when === undefined ? {} : { when }),
    ...more,
  };
};

/** A decision whose last route is its continuing one. */
export function decision(
  id: string,
  after: string,
  continueAt: string,
  routes: Route[],
  more: Partial<Branch> = {},
): Branch {
  return {
    id,
    after,
    prompt: `${id}?`,
    routes: routes.map(({ result, ...rest }, at) =>
      at === routes.length - 1 ? rest : { ...rest, result },
    ),
    continuingRoute: routes[routes.length - 1].id,
    continueAt,
    ...more,
  };
}

export interface Told {
  items: Item[];
  branches: Branch[];
  chapters?: { id: string; label: string; start: string }[];
}

export const story = (ids: string, branches: Branch[], more = {}): Told => ({
  items: ids.split(" ").map((id): Item => ({ id, type: "text", text: id })),
  branches,
  ...more,
});

export function mapOf(
  told: Told,
  width = ONE_BAND,
  marked: number[] = [],
): MapModel {
  const chapters = resolveChapters({
    items: told.items,
    chapters: told.chapters ?? [],
  });
  return cutBands(
    layOutStrip(told.items, told.branches, marked, chapters),
    width,
  );
}

/** Each line as `choice:route`, which is how the tests name them. */
export const names = (told: Told, model: MapModel, bundle?: Bundle | null) =>
  (bundle?.ids ?? []).map((id) => {
    const line = model.lines?.lines[id];
    const source = told.branches.find(
      (one) => model.decisionById.get(one.id) === line?.choice,
    );
    return `${source?.id}:${source?.routes[line?.route ?? -1].id}`;
  });

export const nodeOf = (model: MapModel, id: string): MapDecision => {
  const node = model.decisionAt[model.decisionById.get(id) ?? -1];
  if (node === undefined) throw new Error(`no ${id}`);
  return node;
};

/** The lines through item `id`. */
export const through = (told: Told, model: MapModel, id: string) =>
  names(
    told,
    model,
    model.lines?.at(told.items.findIndex((item) => item.id === id)),
  );

export const routeKey = (model: MapModel, id: string, at: number) =>
  nodeOf(model, id).routes[at];

export const reader = (
  told: Told,
  seen: string,
  more: Partial<MapReader> = {},
): MapReader => ({
  playedRoutes: [],
  visited: told.items.flatMap(({ id }, at) =>
    seen.split(" ").includes(id) ? [at] : [],
  ),
  cursor: 0,
  ...more,
});

/** `count` choices of `width` routes, all made before the first is tested. */
export const manyChoices = (count: number, width: number): Told =>
  inPlay(Array.from({ length: count }, () => width));

/**
 * A choice `c0` on of each of these many routes, all made before the first
 * is tested, then a test (`t0` on) of each of `tested`, in that order; every
 * route a scene of its own, and a join `c0-j` or `t0-j` after each.
 */
export function inPlay(
  widths: readonly number[],
  tested: readonly number[] = widths.map((_, n) => n),
): Told {
  const ids: string[] = ["s0"];
  const branches: Branch[] = [];
  for (const kind of ["c", "t"])
    for (let n = 0; n < (kind === "c" ? widths : tested).length; n += 1) {
      const of = kind === "c" ? n : tested[n];
      const places = Array.from({ length: widths[of] }, (_, at) => at);
      const after = ids[ids.length - 1];
      const own = places.map((at) => `${kind}${n}-${at}`);
      ids.push(...own, `${kind}${n}-j`);
      branches.push(
        decision(
          `${kind}${n}`,
          after,
          `${kind}${n}-j`,
          own.map((id, at) =>
            route(`r${at}`, id, kind === "t" ? [`r${at}`] : undefined),
          ),
          kind === "t" ? { follows: `c${of}` } : {},
        ),
      );
    }
  return story([...ids, "z0"].join(" "), branches);
}

/**
 * One line's straight pieces and corners, as drawn, by its id; `STRAND`'s
 * those of the strands of folded lines.
 */
export interface Drawn {
  readonly line: number;
  /** The ends of each stroke, a strand's it is in too: `[x0, y0, x1, y1]`. */
  readonly strokes: number[][];
  /** Its level stretches, `[x0, x1, y]`, and its upright ones, `[x, y0, y1]`. */
  readonly level: number[][];
  readonly upright: number[][];
}

export function drawnLines(model: MapModel): Map<number, Drawn> {
  const all = new Map<number, Drawn>();
  const of = (line: number) => {
    const known = all.get(line) ?? {
      line,
      strokes: [],
      level: [],
      upright: [],
    };
    all.set(line, known);
    return known;
  };
  const straight = (bundle: Bundle | undefined, y: number, xs: number[]) => {
    for (const { line, dy, holds } of bundle?.drawn ?? []) {
      for (const id of holds)
        of(id).strokes.push([xs[0], y + dy, xs[1], y + dy]);
      of(line).level.push([xs[0], xs[1], y + dy]);
    }
  };
  for (const run of model.runs)
    for (const p of run.pieces) straight(run.bundle, p.y, [p.x0, p.x1]);
  // What a pill and a heading cover is no gap in a line.
  for (const pill of [...model.routes, ...model.spans])
    straight(pill.bundle, pill.y, [pill.x, pill.x + pillBox(pill).w]);
  for (const c of model.chapters)
    straight(c.bundle, c.y, [c.x, c.x + CHAPTER.w]);
  for (const link of model.links)
    for (const { line, holds, d } of link.legs ?? []) {
      const at = d.match(/-?[\d.]+(?:e-?\d+)?|[A-Z]/g) ?? [];
      let x = 0;
      let y = 0;
      const start: number[] = [];
      for (let i = 0; i < at.length; ) {
        const op = at[i];
        const num = (k: number) => Number(at[i + k]);
        if (op === "M") {
          [x, y] = [num(1), num(2)];
          start.push(x, y);
          i += 3;
        } else if (op === "H") {
          if (num(1) !== x) of(line).level.push([x, num(1), y]);
          x = num(1);
          i += 2;
        } else if (op === "V") {
          of(line).upright.push([x, y, num(1)]);
          y = num(1);
          i += 2;
        } else {
          const size = op === "Q" ? 5 : 7;
          [x, y] = [num(size - 2), num(size - 1)];
          i += size;
        }
      }
      for (const id of holds) of(id).strokes.push([start[0], start[1], x, y]);
    }
  return all;
}

/**
 * What a line may change its place under: a choice's node, a shared scene's
 * box, and a bar across the lines, `[x0, y0, x1, y1]`.
 */
export const covers = (model: MapModel): number[][] => [
  ...model.decisions
    .filter(({ test }) => test === undefined)
    .map((node) => {
      const { w, h } = nodeBox(node);
      return [node.x, node.y - h / 2, node.x + w, node.y + h / 2];
    }),
  ...model.spans.map((span) => {
    const { w, h } = pillBox(span);
    return [span.x, span.y - h / 2, span.x + w, span.y + h / 2];
  }),
  ...model.joins
    .filter(({ half }) => half !== undefined)
    .map(({ x, y, half = 0 }) => [x - 2, y - half, x + 2, y + half]),
];

/** How many separate pieces a line is drawn in, but for what covers it. */
export function pieces({ strokes }: Drawn, over: number[][]): number {
  const parent = strokes.map((_, k) => k);
  const root = (k: number): number => {
    let at = k;
    while (parent[at] !== at) at = parent[at];
    return at;
  };
  const near = (a: number, b: number) => Math.abs(a - b) < 0.02;
  // The strokes with an end at each height, as a whole number.
  const at = new Map<number, Set<number>>();
  strokes.forEach(([, ay, , by], k) => {
    for (const y of [ay, by]) {
      const list = at.get(Math.round(y)) ?? new Set();
      at.set(Math.round(y), list.add(k));
    }
  });
  // An end on another stroke's end, or on its way along a level one.
  strokes.forEach(([ax, ay, bx, by], k) => {
    for (const [x, y] of [
      [ax, ay],
      [bx, by],
    ])
      for (const height of new Set([
        Math.round(y - 0.02),
        Math.round(y + 0.02),
      ]))
        for (const j of at.get(height) ?? []) {
          const [cx, cy, dx, dy] = strokes[j];
          if (
            (near(x, cx) && near(y, cy)) ||
            (near(x, dx) && near(y, dy)) ||
            (near(cy, dy) &&
              near(y, cy) &&
              x >= Math.min(cx, dx) - 0.02 &&
              x <= Math.max(cx, dx) + 0.02)
          )
            parent[root(k)] = root(j);
        }
  });
  for (const [x0, y0, x1, y1] of over) {
    const under = strokes.flatMap(([ax, ay, bx, by], k) => {
      const inside = (x: number, y: number) =>
        x >= x0 - 0.02 && x <= x1 + 0.02 && y >= y0 && y <= y1;
      return inside(ax, ay) || inside(bx, by) ? [k] : [];
    });
    for (const k of under) parent[root(k)] = root(under[0]);
  }
  return new Set(strokes.map((_, k) => root(k))).size;
}

/** Whether two spans overlap by more than a hair. */
export const overlap = (a0: number, a1: number, b0: number, b1: number) =>
  Math.min(Math.max(a0, a1), Math.max(b0, b1)) -
    Math.max(Math.min(a0, a1), Math.min(b0, b1)) >
  0.5;

/** Two lines drawn along each other, closer than their width. */
export function clashes(drawn: Map<number, Drawn>): string[] {
  const found: string[] = [];
  const along = (way: "level" | "upright") => {
    // Each as [across, from, to, line], by where it lies across.
    const all = [...drawn.values()].flatMap((one) =>
      way === "level"
        ? one.level.map(([x0, x1, y]) => [y, x0, x1, one.line])
        : one.upright.map(([x, y0, y1]) => [x, y0, y1, one.line]),
    );
    all.sort((a, b) => a[0] - b[0]);
    all.forEach(([at, from, to, line], k) => {
      for (let j = k + 1; j < all.length; j += 1) {
        const [other, u0, u1, second] = all[j];
        if (other - at >= BUNDLE.stroke) break;
        if (line !== second && overlap(from, to, u0, u1))
          found.push(`${line} and ${second} ${way} at ${at} from ${from}`);
      }
    });
  };
  along("level");
  along("upright");
  return found;
}
