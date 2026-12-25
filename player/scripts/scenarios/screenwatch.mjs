// The screen as it is painted, frame by frame, while a scenario runs
// (docs/plan.md Phase 69 item 4). A screenshot cannot show what the reader
// sees for a moment: it has the page paint afresh and waits for each picture
// to decode. Here Chrome's screencast sends each frame its compositor made,
// and the WebKit driver reads its own window from the window server
// (apps/macos/driver, `watch`; a playing video is not in it, as videofit
// says). Both are made small, so a test compares broad colours.

import { inflateSync } from "node:zlib";
import { onWebKit } from "./harness.mjs";

/** The RGB(A) pixels of an 8-bit, not interlaced PNG, as RGBA rows. */
export function pngPixels(png) {
  const width = png.readUInt32BE(16);
  const height = png.readUInt32BE(20);
  const channels = { 2: 3, 6: 4 }[png[25]];
  if (png[24] !== 8 || channels === undefined || png[28] !== 0) {
    throw new Error("pngPixels: not an 8-bit RGB or RGBA picture");
  }
  const parts = [];
  for (let at = 8; at < png.length; ) {
    const length = png.readUInt32BE(at);
    if (png.toString("latin1", at + 4, at + 8) === "IDAT") {
      parts.push(png.subarray(at + 8, at + 8 + length));
    }
    at += length + 12;
  }
  const raw = inflateSync(Buffer.concat(parts));
  const stride = width * channels;
  const rows = Buffer.alloc(stride * height);
  const pixels = Buffer.alloc(width * height * 4, 255);
  for (let y = 0; y < height; y += 1) {
    const filter = raw[y * (stride + 1)];
    for (let x = 0; x < stride; x += 1) {
      const left = x < channels ? 0 : rows[y * stride + x - channels];
      const up = y === 0 ? 0 : rows[(y - 1) * stride + x];
      const corner =
        y === 0 || x < channels ? 0 : rows[(y - 1) * stride + x - channels];
      let from = 0;
      if (filter === 1) from = left;
      else if (filter === 2) from = up;
      else if (filter === 3) from = (left + up) >> 1;
      else if (filter === 4) {
        const p = left + up - corner;
        const [a, b, c] = [left, up, corner].map((n) => Math.abs(p - n));
        from = a <= b && a <= c ? left : b <= c ? up : corner;
      }
      rows[y * stride + x] = raw[y * (stride + 1) + 1 + x] + from;
    }
    for (let x = 0; x < width; x += 1) {
      rows.copy(
        pixels,
        (y * width + x) * 4,
        y * stride + x * channels,
        y * stride + x * channels + 3,
      );
    }
  }
  return { width, height, pixels };
}

/**
 * Watches the screen until the function it answers is called, which gives
 * each frame painted meanwhile as `{ at, width, height, pixels }`: epoch ms
 * and RGBA rows, at most `width` x `height`. In Chrome give the page
 * CHROME_SCREEN as its viewport first: the screencast sends the whole screen,
 * black round a smaller page.
 */
export async function watchScreen(page, cdp, width = 64, height = 40) {
  if (onWebKit) {
    await page.watch(width, height);
    return async () =>
      (await page.watched()).frames.map(({ at, pixels }) => ({
        at,
        width,
        height,
        pixels: Buffer.from(pixels, "base64"),
      }));
  }
  const frames = [];
  const onFrame = ({ data, metadata, sessionId }) => {
    // Chrome sends none while two are not acknowledged, so on a busy Mac it
    // drops frames; answered for far ahead, it never waits.
    for (let i = frames.length === 0 ? 1000 : 1; i > 0; i -= 1) {
      cdp.send("Page.screencastFrameAck", { sessionId }).catch(() => {});
    }
    frames.push({ at: metadata.timestamp * 1000, data });
  };
  cdp.on("Page.screencastFrame", onFrame);
  await cdp.send("Page.startScreencast", {
    format: "png",
    maxWidth: width,
    maxHeight: height,
    everyNthFrame: 1,
  });
  return async () => {
    await cdp.send("Page.stopScreencast");
    cdp.off("Page.screencastFrame", onFrame);
    // Each is encoded on its own, so one can come after the next.
    return frames
      .sort((a, b) => a.at - b.at)
      .map(({ at, data }) => ({
        at,
        ...pngPixels(Buffer.from(data, "base64")),
      }));
  };
}
