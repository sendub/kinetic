// Mask and tile transitions (docs/plan.md Phase 65 item 11b): the share
// of the new picture by a mask's shade, the player's tiles, the canvas
// operations that make the share without reading pixels back, and the
// steps of a pixellation.

import { describe, expect, it } from "vitest";
import {
  backingScale,
  type MaskOp,
  maskAlpha,
  maskOffset,
  maskOps,
  patternValue,
  pixellateAt,
} from "./masks";

describe("maskAlpha: Ren'Py's ImageDissolve shader", () => {
  // renpy.imagedissolve: a = clamp((shade + offset) * 256 / ramp), the
  // offset going from -1 to ramp / 256 over the transition.
  const shader = (shade: number, complete: number, ramp: number): number => {
    const offset = -1 + (ramp / 256 + 1) * complete;
    return Math.min(1, Math.max(0, (shade + offset) * (256 / ramp)));
  };

  it("matches the shader for every ramp, shade and moment", () => {
    for (const ramp of [1, 8, 32, 100, 256]) {
      for (let shade = 0; shade <= 1; shade += 1 / 17) {
        for (let c = 0; c <= 1; c += 1 / 13) {
          expect(maskAlpha(shade, c, ramp, false)).toBeCloseTo(
            shader(shade, c, ramp),
            10,
          );
        }
      }
    }
  });

  it("shows only the old picture at the start and only the new at the end", () => {
    for (const shade of [0, 0.5, 1]) {
      expect(maskAlpha(shade, 0, 8, false)).toBe(0);
      expect(maskAlpha(shade, 1, 8, false)).toBe(1);
      expect(maskAlpha(shade, 0, 256, true)).toBe(0);
      expect(maskAlpha(shade, 1, 256, true)).toBe(1);
    }
  });

  it("brings white in first, black first with reverse", () => {
    expect(maskAlpha(1, 0.3, 8, false)).toBe(1);
    expect(maskAlpha(0, 0.3, 8, false)).toBe(0);
    expect(maskAlpha(1, 0.3, 8, true)).toBe(0);
    expect(maskAlpha(0, 0.3, 8, true)).toBe(1);
  });

  it("a pixel takes ramp shades' worth of the time: with ramp 256 halfway every shade is its own share", () => {
    expect(maskOffset(0.5, 256)).toBe(0);
    for (const shade of [0, 0.25, 0.5, 0.75, 1]) {
      expect(maskAlpha(shade, 0.5, 256, false)).toBeCloseTo(shade, 10);
    }
    // Ramp 8: an edge 8 shades (1/32) wide, sharp.
    const edge = -maskOffset(0.5, 8);
    expect(maskAlpha(edge - 2 / 256, 0.5, 8, false)).toBe(0);
    expect(maskAlpha(edge + 8 / 256, 0.5, 8, false)).toBe(1);
  });
});

describe("patternValue: the player's tiles", () => {
  it("squares shade from black at a tile's top-left to white at its bottom-right, every tile alike", () => {
    expect(patternValue("squares", 0, 0, 50)).toBe(0);
    expect(patternValue("squares", 49, 49, 50)).toBe(1);
    expect(patternValue("squares", 49, 0, 50)).toBeCloseTo(0.5, 10);
    expect(patternValue("squares", 25, 24, 50)).toBeCloseTo(0.5, 10);
    expect(patternValue("squares", 60, 410, 50)).toBe(
      patternValue("squares", 10, 10, 50),
    );
  });

  it("blinds shade each strip from white at its left edge to black at its right, the same down it", () => {
    expect(patternValue("blinds", 0, 0, 50)).toBeCloseTo(0.99, 10);
    expect(patternValue("blinds", 49, 0, 50)).toBeCloseTo(0.01, 10);
    expect(patternValue("blinds", 10, 0, 50)).toBe(
      patternValue("blinds", 10, 33, 50),
    );
    expect(patternValue("blinds", 60, 0, 50)).toBe(
      patternValue("blinds", 10, 0, 50),
    );
  });

  it("stays within a shade of Ren'Py's own tiles (squarestile.png, blindstile.png, 50 pixels)", () => {
    // Samples of Ren'Py's pictures (8-bit grey): squares along the top
    // row and the diagonal, blinds along a row.
    const squaresTop: [number, number][] = [
      [0, 0],
      [10, 25],
      [20, 51],
      [30, 77],
      [40, 103],
      [49, 126],
    ];
    for (const [x, v] of squaresTop) {
      expect(
        Math.abs(patternValue("squares", x, 0, 50) * 255 - v),
      ).toBeLessThanOrEqual(2);
    }
    const blinds: [number, number][] = [
      [0, 254],
      [10, 202],
      [20, 151],
      [30, 100],
      [40, 49],
      [49, 3],
    ];
    for (const [x, v] of blinds) {
      expect(
        Math.abs(patternValue("blinds", x, 7, 50) * 255 - v),
      ).toBeLessThanOrEqual(2);
    }
  });
});

/**
 * The 8-bit grey canvas maskOps runs on: each operation as the canvas's
 * compositing does it (`difference` with white, `lighter` with a grey
 * rounded to a shade, `lighter` of itself at an alpha), clamped and
 * rounded to a shade.
 */
function canvasRun(shade: number, ops: readonly MaskOp[]): number {
  let v = Math.round(shade * 255);
  for (const op of ops) {
    if (op.op === "invert") v = 255 - v;
    else if (op.op === "add") v = Math.min(255, v + Math.round(op.grey * 255));
    else v = Math.min(255, Math.round(v + v * (op.by - 1)));
  }
  return v / 255;
}

describe("maskOps: the share made on a canvas with no pixel read back", () => {
  it("gives the shader's share, within the shade the canvas rounds the offset to", () => {
    for (const ramp of [8, 64, 256, 100]) {
      for (const reverse of [false, true]) {
        for (let c = 0; c <= 1.0001; c += 0.05) {
          const ops = maskOps(c, ramp, reverse);
          // The canvas adds the offset as a whole shade: compare with the
          // shader at that shade's offset.
          const add = ops.find((op) => op.op === "add");
          const exact = maskOffset(c, ramp);
          const rounded =
            add === undefined
              ? exact
              : (Math.sign(exact) * Math.round(add.grey * 255)) / 255;
          for (let s = 0; s <= 255; s += 5) {
            const shade = s / 255;
            const m = reverse ? 1 - shade : shade;
            const want = Math.min(1, Math.max(0, ((m + rounded) * 256) / ramp));
            // Each doubling may double a rounding error of half a shade.
            expect(Math.abs(canvasRun(shade, ops) - want)).toBeLessThanOrEqual(
              3 / 255,
            );
          }
        }
      }
    }
  });

  it("subtracts a negative offset by inverting, adding and inverting back; adds a positive one", () => {
    expect(maskOps(0, 256, false)).toEqual([
      { op: "invert" },
      { op: "add", grey: 1 },
      { op: "invert" },
    ]);
    expect(maskOps(1, 256, false)).toEqual([{ op: "add", grey: 1 }]);
    expect(maskOps(0.5, 256, true)).toEqual([{ op: "invert" }]);
  });

  it("multiplies by 256 / ramp in doublings, the last a fraction", () => {
    const scales = (ramp: number) =>
      maskOps(0.5, ramp, false)
        .filter((op) => op.op === "scale")
        .map((op) => (op as { by: number }).by);
    expect(scales(256)).toEqual([]);
    expect(scales(8)).toEqual([2, 2, 2, 2, 2]);
    const odd = scales(100);
    expect(odd.slice(0, 1)).toEqual([2]);
    expect(odd.reduce((a, b) => a * b, 1)).toBeCloseTo(2.56, 10);
    expect(odd.every((by) => by > 1 && by <= 2)).toBe(true);
  });
});

describe("pixellateAt: Ren'Py's Pixellate", () => {
  it("coarsens the old picture in steps of twice the block, then sharpens the new one back", () => {
    // 1 s in 4 steps: 125 ms a step.
    const seen = [0, 130, 260, 380, 510, 630, 760, 880, 999].map((t) =>
      pixellateAt(t, 1000, 4),
    );
    expect(seen).toEqual([
      { picture: "old", block: 2 },
      { picture: "old", block: 4 },
      { picture: "old", block: 8 },
      { picture: "old", block: 16 },
      { picture: "new", block: 16 },
      { picture: "new", block: 8 },
      { picture: "new", block: 4 },
      { picture: "new", block: 2 },
      { picture: "new", block: 2 },
    ]);
  });

  it("is over at its end: the new picture whole", () => {
    expect(pixellateAt(1000, 1000, 4)).toBeNull();
    expect(pixellateAt(5000, 1000, 4)).toBeNull();
  });

  it("five steps reach blocks of 32, as Ren'Py's docs say", () => {
    expect(pixellateAt(499, 1000, 5)).toEqual({ picture: "old", block: 32 });
    expect(pixellateAt(500, 1000, 5)).toEqual({ picture: "new", block: 32 });
  });
});

describe("backingScale", () => {
  it("follows the screen's density up to 2", () => {
    expect(backingScale(1280, 720, 1)).toBe(1);
    expect(backingScale(1280, 720, 2)).toBe(2);
    expect(backingScale(1280, 720, 3)).toBe(2);
    expect(backingScale(1280, 720, Number.NaN)).toBe(1);
  });

  it("holds the canvases to 2560 x 1440 pixels", () => {
    const s = backingScale(2560, 1440, 2);
    expect(s).toBeCloseTo(1, 10);
    const big = backingScale(3840, 2160, 1);
    expect(3840 * big * 2160 * big).toBeLessThanOrEqual(2560 * 1440 + 1);
  });
});
