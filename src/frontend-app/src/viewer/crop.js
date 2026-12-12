// Crop a render to what is drawn on it: the 3D view is wide and the model sits in the middle, so a manual page would
// otherwise carry wide empty margins. The canvas is transparent where nothing is drawn.
export async function cropToContent(dataUrl, pad = 12) {
  const img = new Image();
  img.src = dataUrl;
  await img.decode();
  const canvas = document.createElement("canvas");
  canvas.width = img.width;
  canvas.height = img.height;
  const ctx = canvas.getContext("2d");
  ctx.drawImage(img, 0, 0);
  const box = contentBox(ctx.getImageData(0, 0, img.width, img.height));
  if (!box) return dataUrl;
  const x = Math.max(0, box.x0 - pad), y = Math.max(0, box.y0 - pad);
  const w = Math.min(img.width, box.x1 + pad + 1) - x, h = Math.min(img.height, box.y1 + pad + 1) - y;
  const out = document.createElement("canvas");
  out.width = w;
  out.height = h;
  out.getContext("2d").drawImage(canvas, x, y, w, h, 0, 0, w, h);
  return out.toDataURL("image/png");
}

// The smallest box holding every pixel that is not fully transparent: {x0, y0, x1, y1}, or null for an empty image.
export function contentBox({ data, width, height }) {
  let x0 = width, y0 = height, x1 = -1, y1 = -1;
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      if (data[(y * width + x) * 4 + 3] === 0) continue;
      if (x < x0) x0 = x;
      if (x > x1) x1 = x;
      if (y < y0) y0 = y;
      if (y > y1) y1 = y;
    }
  }
  return x1 < 0 ? null : { x0, y0, x1, y1 };
}
