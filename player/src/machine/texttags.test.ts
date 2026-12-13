// The player's text tag parser (texttags.ts) against the cases it shares
// with converter/kinetic_extract/text_tags.py (docs/text-tags.json), plus
// the helpers the drawing, the summaries and the hold rule read.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import {
  heldLength,
  parseTextTags,
  shownLength,
  shownText,
  textParts,
} from "./texttags.ts";

interface SharedCase {
  name: string;
  text: string;
  runs: { text: string; style: string }[];
  length: number;
  problems: { kind: string; tag: string; other?: string }[];
  parts?: { shown: string; wait: string | number; held: number }[];
}

const shared = JSON.parse(
  readFileSync(
    new URL("../../../docs/text-tags.json", import.meta.url),
    "utf8",
  ),
) as { cases: SharedCase[] };

describe("parseTextTags on the shared cases (docs/text-tags.json)", () => {
  it("has the cases", () => {
    expect(shared.cases.length).toBeGreaterThanOrEqual(40);
  });

  for (const c of shared.cases) {
    it(c.name, () => {
      const parsed = parseTextTags(c.text);
      expect(parsed.runs).toEqual(c.runs);
      expect(parsed.problems).toEqual(c.problems);
      expect(shownLength(c.text)).toBe(c.length);
      expect(shownText(c.text)).toBe(c.runs.map((r) => r.text).join(""));
      const parts = textParts(c.text);
      expect(
        parts.map((part, k) => ({
          shown: shownText(c.text.slice(0, part.end)),
          wait: part.wait,
          held: heldLength(parts, k),
        })),
      ).toEqual(
        c.parts ?? [{ shown: shownText(c.text), wait: "key", held: c.length }],
      );
      expect(parts.map((part) => part.length)).toEqual(
        parts.map((part) => shownLength(c.text.slice(0, part.end))),
      );
    });
  }

  it("cover every way a part ends", () => {
    const waits = new Set(
      shared.cases.flatMap((c) =>
        (c.parts ?? []).map((part) =>
          typeof part.wait === "number" ? "seconds" : part.wait,
        ),
      ),
    );
    expect([...waits].sort()).toEqual(["hold", "key", "seconds"]);
  });
});

describe("textParts", () => {
  it("gives a text with no brace one part, waiting for a key", () => {
    expect(textParts("a } b")).toEqual([{ end: 5, length: 5, wait: "key" }]);
    expect(textParts("😀")).toEqual([{ end: 2, length: 1, wait: "key" }]);
  });

  it("ends each part at its tag's brace, so the text before it draws alone", () => {
    const text = "{b}One{w=1}{/b} two";
    const [first, last] = textParts(text);
    expect(first).toEqual({ end: 6, length: 3, wait: 1 });
    expect(parseTextTags(text.slice(0, first.end)).runs).toEqual([
      { text: "One", style: "b" },
    ]);
    expect(last).toEqual({ end: text.length, length: 7, wait: "key" });
  });
});

describe("shownText", () => {
  it("returns a text with no brace as it is", () => {
    const text = "a } b <i>c</i>";
    expect(shownText(text)).toBe(text);
  });

  it("never reads markup: angle brackets stay text", () => {
    expect(shownText("{b}<script>x</script>{/b}")).toBe("<script>x</script>");
  });

  it("keeps right-to-left text in its order", () => {
    expect(shownText("שלום {i}עולם{/i}")).toBe("שלום עולם");
  });
});
