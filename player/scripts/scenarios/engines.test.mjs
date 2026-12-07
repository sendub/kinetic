// engines.mjs: which units of a scenario file run on an engine, with
// plain modules standing in for scenario files (no browser), and the
// runner's refusal of a file whose parts the engine changes at load, on
// stand-ins and on every real scenario file (loaded, not run).
import { readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import {
  ALL_ENGINES,
  partShape,
  planUnits,
  readShapes,
  refuseEngineShapes,
  runsOn,
} from "./engines.mjs";

const part = (name) => ({ [name]: async () => {} })[name];

describe("planUnits", () => {
  it("runs a file that names no engines on both, one unit per part", () => {
    const mod = { parts: [part("walk"), part("reload")] };
    for (const engine of ALL_ENGINES) {
      expect(planUnits("story", mod, engine)).toEqual({
        units: [
          { part: 0, key: "story/walk" },
          { part: 1, key: "story/reload" },
        ],
        skipped: 0,
      });
    }
  });

  it("gives a default function one unit keyed by the file", () => {
    const mod = { default: async () => {} };
    expect(planUnits("story", mod, "webkit")).toEqual({
      units: [{ part: undefined, key: "story" }],
      skipped: 0,
    });
  });

  it("skips and counts a file's units on an engine its engines leave out", () => {
    const mod = { engines: ["chrome"], parts: [part("a"), part("b")] };
    expect(planUnits("story", mod, "chrome").units).toHaveLength(2);
    expect(planUnits("story", mod, "webkit")).toEqual({
      units: [],
      skipped: 2,
    });
    const single = { engines: ["webkit"], default: async () => {} };
    expect(planUnits("host", single, "chrome")).toEqual({
      units: [],
      skipped: 1,
    });
  });

  it("lets a part's engines override its file's, either way", () => {
    const mod = {
      engines: ["chrome"],
      parts: [part("a"), runsOn(ALL_ENGINES, part("pill")), part("c")],
    };
    expect(planUnits("story", mod, "webkit")).toEqual({
      units: [{ part: 1, key: "story/pill" }],
      skipped: 2,
    });
    const narrowed = { parts: [part("a"), runsOn(["chrome"], part("b"))] };
    expect(planUnits("story", narrowed, "webkit")).toEqual({
      units: [{ part: 0, key: "story/a" }],
      skipped: 1,
    });
    expect(planUnits("story", narrowed, "chrome").skipped).toBe(0);
  });

  it("keeps a part's name and index for its key, an anonymous part's index", () => {
    const marked = runsOn(["webkit"], part("named"));
    expect(marked.name).toBe("named");
    const mod = { parts: [part("a"), async () => {}] };
    expect(planUnits("story", mod, "chrome").units[1].key).toBe("story/1");
  });

  it("refuses engines that are not a non-empty list of known engines", () => {
    for (const engines of [[], ["firefox"], "chrome", ["chrome", "webkti"]]) {
      expect(() => planUnits("story", { engines }, "chrome")).toThrow(
        /story: engines must be/,
      );
    }
    const bad = { parts: [runsOn(["safari"], part("p"))] };
    expect(() => planUnits("story", bad, "chrome")).toThrow(
      /story\/p: engines must be/,
    );
  });
});

describe("refuseEngineShapes", () => {
  // A file as loaded on each engine: `build(onWebKit)` gives its module.
  const loaded = (build) =>
    Object.fromEntries(
      ALL_ENGINES.map((e) => [
        e,
        { "loops.scenario.mjs": partShape(build(e === "webkit")) },
      ]),
    );
  const keyRule = () => part("loopKeyRule");

  it("refuses parts spread in only on one engine, naming the file and where the lists part", () => {
    const shapes = loaded((onWebKit) => ({
      parts: [
        part("landings"),
        part("loop"),
        ...(onWebKit ? [keyRule()] : []),
        part("oneShots"),
      ],
    }));
    expect(() => refuseEngineShapes(shapes)).toThrow(
      /^loops\.scenario\.mjs: its parts differ between engines \(3 parts on chrome, 4 on webkit; part 2 is oneShots on chrome, loopKeyRule on webkit\).*runsOn\(engines, part\)/,
    );
  });

  it("refuses a same-length list whose part the engine picks", () => {
    const shapes = loaded((onWebKit) => ({
      parts: [part("a"), onWebKit ? part("b") : part("c")],
    }));
    expect(() => refuseEngineShapes(shapes)).toThrow(
      /part 1 is c on chrome, b on webkit/,
    );
  });

  it("refuses file engines, or a default function, that the engine changes", () => {
    expect(() =>
      refuseEngineShapes(
        loaded((onWebKit) => ({
          engines: onWebKit ? ["webkit"] : ["chrome"],
          default: async () => {},
        })),
      ),
    ).toThrow(/file engines \["chrome"\] on chrome, \["webkit"\] on webkit/);
    expect(() =>
      refuseEngineShapes(
        loaded((onWebKit) =>
          onWebKit ? { parts: [part("a")] } : { default: async () => {} },
        ),
      ),
    ).toThrow(/a default function on chrome, parts on webkit/);
  });

  it("names every file that differs, one line each", () => {
    const shapes = {
      chrome: {
        "a.scenario.mjs": partShape({ parts: [] }),
        "b.scenario.mjs": partShape({ parts: [] }),
      },
      webkit: {
        "a.scenario.mjs": partShape({ parts: [part("x")] }),
        "b.scenario.mjs": partShape({ parts: [part("y")] }),
      },
    };
    expect(() => refuseEngineShapes(shapes)).toThrow(
      /^a\.scenario\.mjs: .*\nb\.scenario\.mjs: /,
    );
  });

  it("accepts an engine-only part declared with runsOn on every engine, which planUnits runs on its engine and counts skipped on the other", () => {
    const build = () => ({
      parts: [part("loop"), runsOn(["webkit"], keyRule()), part("oneShots")],
    });
    expect(() => refuseEngineShapes(loaded(build))).not.toThrow();
    expect(planUnits("loops", build(), "webkit").units).toEqual([
      { part: 0, key: "loops/loop" },
      { part: 1, key: "loops/loopKeyRule" },
      { part: 2, key: "loops/oneShots" },
    ]);
    expect(planUnits("loops", build(), "chrome")).toEqual({
      units: [
        { part: 0, key: "loops/loop" },
        { part: 2, key: "loops/oneShots" },
      ],
      skipped: 1,
    });
  });

  it("finds every real scenario file the same on both engines", async () => {
    const here = dirname(fileURLToPath(import.meta.url));
    const files = readdirSync(here).filter((f) => f.endsWith(".scenario.mjs"));
    const shapes = await readShapes(join(here, "run.mjs"), files);
    expect(Object.keys(shapes.webkit).sort()).toEqual([...files].sort());
    expect(() => refuseEngineShapes(shapes)).not.toThrow();
    // The key-rule parts that once came only on WebKit (item 8b).
    for (const [file, count] of [
      ["audio.scenario.mjs", 3],
      ["videosound.scenario.mjs", 3],
    ]) {
      const webkitOnly = shapes.chrome[file].parts.filter(
        (p) => JSON.stringify(p.engines) === '["webkit"]',
      );
      expect(webkitOnly).toHaveLength(count);
    }
  });
});
