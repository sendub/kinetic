// The branch map's route colours (index.html, `--k-route-0` on; docs/plan.md
// Phase 69 item 3): seen against the map's ground, told from each other and
// from the colours that mean something else there, by readers with the
// common kinds of colour blindness too, in both looks the map has.

import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { BUNDLE } from "./routelines";

const html = readFileSync(new URL("../../index.html", import.meta.url), "utf8");
const at = html.indexOf("@media (prefers-contrast: more)");
const LOOKS = { normal: html.slice(0, at), more: html.slice(at) };

type Rgb = readonly [number, number, number];

/** A `#rrggbb` as linear light. */
function linear(hex: string): Rgb {
  const channel = (k: number) => {
    const c = Number.parseInt(hex.slice(1 + 2 * k, 3 + 2 * k), 16) / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  };
  return [channel(0), channel(1), channel(2)];
}

function named(name: string, css: string): string {
  const found = new RegExp(`${name}: (#[0-9a-f]{6});`).exec(css)?.[1];
  if (found === undefined) throw new Error(`no ${name}`);
  return found;
}

const luminance = ([r, g, b]: Rgb) => 0.2126 * r + 0.7152 * g + 0.0722 * b;

/** WCAG's contrast ratio. */
function contrast(a: string, b: string): number {
  const [low, high] = [a, b]
    .map((hex) => luminance(linear(hex)))
    .sort((x, y) => x - y);
  return (high + 0.05) / (low + 0.05);
}

/** What each kind of eye makes of a colour (Machado et al. 2009, full). */
const EYES: Record<string, readonly Rgb[]> = {
  normal: [
    [1, 0, 0],
    [0, 1, 0],
    [0, 0, 1],
  ],
  protanopia: [
    [0.152286, 1.052583, -0.204868],
    [0.114503, 0.786281, 0.099216],
    [-0.003882, -0.048116, 1.051998],
  ],
  deuteranopia: [
    [0.367322, 0.860646, -0.227968],
    [0.280085, 0.672501, 0.047413],
    [-0.01182, 0.04294, 0.968881],
  ],
  tritanopia: [
    [1.255528, -0.076749, -0.178779],
    [-0.078411, 0.930809, 0.147602],
    [0.004733, 0.691367, 0.3039],
  ],
};

/** A colour in OKLab, as `eye` sees it. */
function seen(hex: string, eye: readonly Rgb[]): Rgb {
  const light = linear(hex);
  const [r, g, b] = eye.map((row) =>
    Math.min(
      1,
      Math.max(
        0,
        row.reduce((sum, m, k) => sum + m * light[k], 0),
      ),
    ),
  );
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [
    0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
    0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
  ];
}

/** How far apart two colours are to the eye that tells them apart least. */
function apart(a: string, b: string): number {
  return Math.min(
    ...Object.values(EYES).map((eye) => {
      const [p, q] = [seen(a, eye), seen(b, eye)];
      return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]);
    }),
  );
}

// OKLab distances: 0.02 is about the least a trained eye sees.
const LOOK_LIMITS = {
  normal: { contrast: 3, between: 0.07, others: 0.055 },
  more: { contrast: 3.7, between: 0.06, others: 0.045 },
};

for (const look of ["normal", "more"] as const)
  describe(`the route colours, ${look === "more" ? "with more contrast" : "as they are"}`, () => {
    const css = LOOKS[look];
    const limits = LOOK_LIMITS[look];
    const colours = Array.from({ length: BUNDLE.colours }, (_, k) =>
      named(`--k-route-${k}`, css),
    );

    it("stand out on the ground, where it is lightest", () => {
      const ground = named("--k-ground-0", html);
      for (const colour of [...colours, named("--k-strand", css)])
        expect(contrast(colour, ground), colour).toBeGreaterThanOrEqual(
          limits.contrast,
        );
    });

    it("are told from each other, whatever the eye", () => {
      colours.forEach((a, k) => {
        for (const b of colours.slice(0, k))
          expect(apart(a, b), `${a} ${b}`).toBeGreaterThanOrEqual(
            limits.between,
          );
      });
    });

    it("are told from the gold, the ways back, the ordinary lines and folded ones", () => {
      const others = [
        named("--k-gold", html),
        named("--k-line-return", css),
        named("--k-line-conn", css),
        named("--k-line-unseen", css),
        named("--k-line-partly", LOOKS.normal),
        named("--k-strand", css),
      ];
      for (const a of colours)
        for (const b of others)
          expect(apart(a, b), `${a} ${b}`).toBeGreaterThanOrEqual(
            limits.others,
          );
    });
  });
