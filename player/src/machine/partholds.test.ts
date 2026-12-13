// The auto-forward holds of a line shown in parts against the cases the
// machine shares with `kinetic report` (docs/part-holds.json;
// converter/kinetic_extract/report.py `part_hold_list`), so the reading
// time report counts is the time the player takes (docs/plan.md Phase 66
// item 8; docs/content-format.md "Timing").
import { readFileSync } from "node:fs";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createMachine } from "./machine";
import type { Item, MachineSettings } from "./types";
import { DEFAULT_SETTINGS } from "./types";

interface HoldsCase {
  name: string;
  text: string;
  holds: number[];
}

const shared = JSON.parse(
  readFileSync(
    new URL("../../../docs/part-holds.json", import.meta.url),
    "utf8",
  ),
) as {
  settings: { minHoldMs: number; msPerChar: number; readingSpeed: number };
  cases: HoldsCase[];
};

const SETTINGS: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: false };

function line(id: string, text: string): Item {
  return { id, type: "text", text } as Item;
}

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
});

describe("part holds on the shared cases (docs/part-holds.json)", () => {
  it("holds at the player's default settings", () => {
    expect(shared.settings).toEqual({
      minHoldMs: DEFAULT_SETTINGS.minHoldMs,
      msPerChar: DEFAULT_SETTINGS.msPerChar,
      readingSpeed: DEFAULT_SETTINGS.readingSpeed,
    });
    expect(shared.cases.length).toBeGreaterThanOrEqual(8);
  });

  for (const c of shared.cases) {
    it(c.name, () => {
      // Reading on in auto-forward: an opening line, the case's line,
      // then a line after it, so the case's line holds its text alone.
      const m = createMachine({
        items: [line("s", "S."), line("l", c.text), line("e", "E.")],
        settings: SETTINGS,
        autoAdvance: true,
      });
      const place = () =>
        `${m.getState().cursor}:${m.getState().part?.index ?? 0}`;
      vi.advanceTimersByTime(SETTINGS.minHoldMs);
      expect(place()).toBe("1:0");
      c.holds.forEach((hold, k) => {
        vi.advanceTimersByTime(hold - 1);
        expect(place(), `part ${k + 1} before its hold`).toBe(`1:${k}`);
        vi.advanceTimersByTime(1);
        expect(place(), `part ${k + 1} after its hold`).toBe(
          k === c.holds.length - 1 ? "2:0" : `1:${k + 1}`,
        );
      });
      m.destroy();
    });
  }
});
