import { describe, expect, it } from "vitest";
import { PHOTO_MAX_CHARS, firstThatFits, fitSize } from "./photo.js";

describe("photo", () => {
  it("shrinks the long side to 1568 px and never enlarges", () => {
    expect(fitSize(4032, 3024)).toEqual({ width: 1568, height: 1176 });
    expect(fitSize(3000, 6000)).toEqual({ width: 784, height: 1568 });
    expect(fitSize(800, 600)).toEqual({ width: 800, height: 600 });
  });

  it("lowers the JPEG quality until the photo fits the request limit", () => {
    const tried = [];
    const encode = q => { tried.push(q); return "x".repeat(q > 0.6 ? PHOTO_MAX_CHARS + 1 : 10); };
    expect(firstThatFits(encode)).toHaveLength(10);
    expect(tried).toEqual([0.85, 0.7, 0.55]);
    expect(firstThatFits(() => "x".repeat(PHOTO_MAX_CHARS + 1))).toBeNull();
  });
});
