// A photo the visitor attaches for Claude's designer. The API takes at most MAX_BODY_BYTES (1 MB) per request, and
// Claude scales images down to about 1568 px on the long side anyway, so the photo is shrunk here first: 1568 px,
// JPEG, lowering the quality until the data URL fits.
export const PHOTO_MAX_SIDE = 1568;
export const PHOTO_MAX_CHARS = 700_000;
const QUALITIES = [0.85, 0.7, 0.55, 0.4];

// The size to draw at: the long side at most `max`, never enlarged.
export function fitSize(width, height, max = PHOTO_MAX_SIDE) {
  const scale = Math.min(1, max / Math.max(width, height));
  return { width: Math.round(width * scale), height: Math.round(height * scale) };
}

// The first encoding that fits, trying lower qualities in turn; null when none does.
export function firstThatFits(encode, maxChars = PHOTO_MAX_CHARS) {
  for (const q of QUALITIES) {
    const url = encode(q);
    if (url.length <= maxChars) return url;
  }
  return null;
}

// File -> data:image/jpeg;base64,... ready for the API's `photo` field.
export async function shrinkPhoto(file) {
  if (!file.type.startsWith("image/")) throw new Error("That file is not an image.");
  let bitmap;
  try {
    bitmap = await createImageBitmap(file);      // applies the camera's rotation (EXIF)
  } catch {
    throw new Error("This browser cannot read that image. Try a JPEG or PNG.");
  }
  const { width, height } = fitSize(bitmap.width, bitmap.height);
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  canvas.getContext("2d").drawImage(bitmap, 0, 0, width, height);
  bitmap.close?.();
  const url = firstThatFits(q => canvas.toDataURL("image/jpeg", q));
  if (!url) throw new Error("That photo is too detailed to send, even shrunk. Try another one.");
  return url;
}
