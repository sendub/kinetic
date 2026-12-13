// Game text drawn with its text tags read (docs/content-format.md, "Text
// tags"; docs/plan.md Phase 57 item 2). The runs of machine/texttags.ts
// become DOM nodes: a run with no emphasis is a text node, an emphasised
// one is that text inside `<i>`, `<b>`, `<u>` and `<s>`, nested in that
// order. Text only ever reaches the page as text (`append` of a string
// makes a text node), never as HTML, so a `<` in a line shows as `<`.
// A `{p}` is a "\n" in the text, which the element's `white-space:
// pre-line` (index.html) breaks the line at; the element's textContent is
// then exactly `shownText` of the text, which is what tools compare with.
//
// A line shown in parts (docs/plan.md Phase 66 item 6) draws the part on
// screen and the rest of the line after it, in a `data-unshown` span kept
// from view (`visibility: hidden`), so the line is laid out whole from its
// first part, as Ren'Py lays it out: the text shown never moves as the
// rest comes in, and the box is the line's size throughout. A tool reading
// the line on screen leaves that span out.

import { parseTextTags, type TextRun, textParts } from "../machine/texttags.ts";

/**
 * Pure: the code points of `text` seen while part `part` of it is on screen
 * (`MachineState.part`), for `drawTagged`'s `shown`; undefined for the
 * whole line: no part given, or the last.
 */
export function partShown(
  text: string,
  part: number | undefined,
): number | undefined {
  if (part === undefined) return undefined;
  const parts = textParts(text);
  return part < parts.length - 1 ? parts[part].length : undefined;
}

/**
 * Draws `text` into `element`, its tags read, in place of what was there;
 * with `shown`, only its first `shown` code points are seen, the rest
 * drawn hidden after them.
 */
export function drawTagged(
  element: HTMLElement,
  text: string,
  shown?: number,
): void {
  const doc = element.ownerDocument;
  const draw = (run: TextRun): Node | string => {
    if (run.style === "") return run.text;
    let inner: Node | string = run.text;
    for (const letter of [...run.style].reverse()) {
      const wrap = doc.createElement(letter);
      wrap.append(inner);
      inner = wrap;
    }
    return inner;
  };
  const runs = parseTextTags(text).runs;
  if (shown === undefined) {
    element.replaceChildren(...runs.map(draw));
    return;
  }
  const seen: TextRun[] = [];
  const rest: TextRun[] = [];
  let left = shown;
  for (const run of runs) {
    const chars = Array.from(run.text);
    const take = Math.max(0, Math.min(left, chars.length));
    left -= take;
    if (take > 0)
      seen.push({ text: chars.slice(0, take).join(""), style: run.style });
    if (take < chars.length) {
      rest.push({ text: chars.slice(take).join(""), style: run.style });
    }
  }
  const nodes = seen.map(draw);
  if (rest.length > 0) {
    const hidden = doc.createElement("span");
    hidden.setAttribute("data-unshown", "");
    hidden.setAttribute("aria-hidden", "true");
    hidden.style.visibility = "hidden";
    hidden.append(...rest.map(draw));
    nodes.push(hidden);
  }
  element.replaceChildren(...nodes);
}
