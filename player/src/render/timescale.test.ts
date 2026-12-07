import { describe, expect, it } from "vitest";
import { testTimeScale } from "./timescale";

// The test-only time scale (docs/plan.md Phase 62 item 7): 1, the real
// lengths, unless a test launcher set a number above 0 and at most 1.

describe("testTimeScale", () => {
  it("is 1 when no test launcher set the flag", () => {
    expect(testTimeScale(undefined)).toBe(1);
  });

  it("is the scale a test launcher set", () => {
    expect(testTimeScale(0.1)).toBe(0.1);
    expect(testTimeScale(0.25)).toBe(0.25);
    expect(testTimeScale(1)).toBe(1);
  });

  it("is 1 for anything else in the flag", () => {
    for (const flag of [
      0,
      -0.5,
      1.5,
      Number.NaN,
      Number.POSITIVE_INFINITY,
      "0.25",
      null,
      true,
      { scale: 0.25 },
      [0.25],
    ]) {
      expect(testTimeScale(flag)).toBe(1);
    }
  });
});
