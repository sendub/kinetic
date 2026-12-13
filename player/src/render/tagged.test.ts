// Game text drawn as DOM nodes from its text tags (tagged.ts), never as
// HTML: emphasis as nested <i>/<b>/<u>/<s>, everything else as text.
import { describe, expect, it } from "vitest";
import { FakeDocument, type FakeElement } from "./fakedom.testkit";
import { drawTagged, partShown } from "./tagged";

const draw = (text: string): FakeElement => {
  const el = new FakeDocument().createElement("p");
  drawTagged(el as unknown as HTMLElement, text);
  return el;
};

/** The tree as tags and text: `["a ", ["i", "b"], " c"]`. */
type Shape = string | [string, ...Shape[]];
const shape = (el: FakeElement): Shape[] =>
  el.childNodes.map((node) =>
    typeof node === "string" ? node : [node.tag, ...shape(node)],
  );

describe("drawTagged", () => {
  it("draws plain text as one text node", () => {
    expect(shape(draw("Hello there."))).toEqual(["Hello there."]);
  });

  it("draws emphasis as elements, nested in the order i, b, u, s", () => {
    expect(shape(draw("a {i}b{/i} c"))).toEqual(["a ", ["i", "b"], " c"]);
    expect(shape(draw("{s}{u}{b}{i}x{/i}{/b}{/u}{/s}"))).toEqual([
      ["i", ["b", ["u", ["s", "x"]]]],
    ]);
  });

  it("leaves no brace of a tag it reads, and keeps the shown text whole", () => {
    const el = draw("{size=+2}Big{/size} {cps=10}slow{/cps}{w} {{ok}");
    expect(el.textContent).toBe("Big slow {ok}");
  });

  it("draws {p} as a newline the element's pre-line breaks at", () => {
    expect(shape(draw("{i}One.{p}Two.{/i}"))).toEqual([["i", "One.\nTwo."]]);
  });

  it("draws markup in the text as text, never as elements", () => {
    const el = draw("{b}<em>x</em>{/b} <br>");
    expect(shape(el)).toEqual([["b", "<em>x</em>"], " <br>"]);
  });

  it("replaces what was drawn before", () => {
    const el = draw("{i}first{/i}");
    drawTagged(el as unknown as HTMLElement, "second");
    expect(shape(el)).toEqual(["second"]);
  });

  it("draws nothing for a text of tags alone", () => {
    expect(shape(draw("{w}{nw}"))).toEqual([]);
  });

  it("keeps right-to-left text in its order, emphasis included", () => {
    expect(shape(draw("مرحبا {i}بالعالم{/i}!"))).toEqual([
      "مرحبا ",
      ["i", "بالعالم"],
      "!",
    ]);
  });
});

// A line shown in parts (docs/plan.md Phase 66 item 6): the part on screen,
// then the rest of the line kept from view, so the line is laid out whole.
describe("drawTagged with a part shown", () => {
  const drawPart = (text: string, shown: number): FakeElement => {
    const el = new FakeDocument().createElement("p");
    drawTagged(el as unknown as HTMLElement, text, shown);
    return el;
  };
  const seen = (el: FakeElement): string =>
    el.childNodes
      .map((node) =>
        typeof node === "string"
          ? node
          : node.getAttribute("data-unshown") === null
            ? node.textContent
            : "",
      )
      .join("");

  it("draws the rest after the part, hidden, in one data-unshown span", () => {
    const el = drawPart("One,{w} two.", 4);
    expect(seen(el)).toBe("One,");
    expect(el.textContent).toBe("One, two.");
    const rest = el.children[el.children.length - 1];
    expect(rest.tag).toBe("span");
    expect(rest.getAttribute("data-unshown")).toBe("");
    expect(rest.getAttribute("aria-hidden")).toBe("true");
    expect(rest.style.visibility).toBe("hidden");
  });

  it("cuts a run of emphasis where the part ends, each side keeping its style", () => {
    const el = drawPart("{i}ab{w}cd{/i}e", 2);
    expect(shape(el)).toEqual([
      ["i", "ab"],
      ["span", ["i", "cd"], "e"],
    ]);
  });

  it("puts the line break of a {p} with the rest, and counts code points", () => {
    expect(shape(drawPart("A.{p}B.", 2))).toEqual(["A.", ["span", "\nB."]]);
    expect(shape(drawPart("😀{w}é", 1))).toEqual(["😀", ["span", "é"]]);
  });

  it("draws no span when the part is the whole line", () => {
    expect(shape(drawPart("All of it.", 10))).toEqual(["All of it."]);
  });
});

describe("partShown", () => {
  it("gives the code points of the part on screen, none for the last or no part", () => {
    expect(partShown("One,{w} two,{w=1} three.", 0)).toBe(4);
    expect(partShown("One,{w} two,{w=1} three.", 1)).toBe(9);
    expect(partShown("One,{w} two,{w=1} three.", 2)).toBeUndefined();
    expect(partShown("One,{w} two.", undefined)).toBeUndefined();
    expect(partShown("No parts.", 0)).toBeUndefined();
  });
});
