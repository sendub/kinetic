import { describe, expect, it } from "vitest";

import type { LanguageFile } from "../machine/types";
import { BASE_PICTURES, pictureResolver } from "./pictures";

describe("pictureResolver (Phase 61 item 6)", () => {
  const de: LanguageFile = {
    language: "de",
    files: {
      "sign.jpg": "lang/de/media/sign.jpg",
      "media/ab/ab12.jxl": "lang/de/media/cd/cd34.jxl",
    },
  };

  it("draws a replaced picture's replacement, every other as the manifest names it", () => {
    const picture = pictureResolver(de);
    expect(picture("sign.jpg")).toBe("lang/de/media/sign.jpg");
    expect(picture("media/ab/ab12.jxl")).toBe("lang/de/media/cd/cd34.jxl");
    expect(picture("other.jpg")).toBe("other.jpg");
  });

  it("the base, a file without a table and a malformed table draw the manifest's", () => {
    expect(pictureResolver(null)).toBe(BASE_PICTURES);
    expect(pictureResolver({ language: "de" })("sign.jpg")).toBe("sign.jpg");
    const odd = {
      language: "de",
      files: "sign.jpg",
    } as unknown as LanguageFile;
    expect(pictureResolver(odd)("sign.jpg")).toBe("sign.jpg");
  });

  it("uses only a usable path under the file's own lang/<tag>/, never a prototype key", () => {
    const picture = pictureResolver({
      language: "de",
      files: {
        "a.jpg": "lang/ja/media/a.jpg",
        "b.jpg": "lang/de/../../b.jpg",
        "c.jpg": "https://example.com/c.jpg",
        "d.jpg": 7 as unknown as string,
        "e.jpg": "lang/de/e.jpg",
      },
    });
    expect(picture("a.jpg")).toBe("a.jpg");
    expect(picture("b.jpg")).toBe("b.jpg");
    expect(picture("c.jpg")).toBe("c.jpg");
    expect(picture("d.jpg")).toBe("d.jpg");
    expect(picture("e.jpg")).toBe("lang/de/e.jpg");
    expect(picture("constructor")).toBe("constructor");
    expect(picture("toString")).toBe("toString");
  });
});
