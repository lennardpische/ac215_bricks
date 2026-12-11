import { describe, expect, it } from "vitest";
import { contentBox } from "./crop.js";

// A width x height RGBA image, transparent except for the given opaque pixels.
function image(width, height, opaque) {
  const data = new Uint8ClampedArray(width * height * 4);
  for (const [x, y] of opaque) data[(y * width + x) * 4 + 3] = 255;
  return { data, width, height };
}

describe("contentBox", () => {
  it("bounds every drawn pixel", () => {
    expect(contentBox(image(10, 8, [[3, 2], [6, 5], [4, 4]]))).toEqual({ x0: 3, y0: 2, x1: 6, y1: 5 });
  });

  it("is null for an empty render", () => {
    expect(contentBox(image(4, 4, []))).toBeNull();
  });
});
