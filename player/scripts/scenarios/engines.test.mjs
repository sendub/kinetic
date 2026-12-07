// engines.mjs: which units of a scenario file run on an engine, with
// plain modules standing in for scenario files (no browser).
import { describe, expect, it } from "vitest";
import { ALL_ENGINES, planUnits, runsOn } from "./engines.mjs";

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
