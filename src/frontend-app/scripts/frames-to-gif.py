"""Turn the PNG frames from capture-docs.mjs into the demo GIF (Pillow; no ffmpeg needed).

    uv run --with pillow python scripts/frames-to-gif.py FRAMES_DIR OUT.gif [--width 960] [--every 1] [--ms 110]

Frames are scaled to --width, every --every-th frame is kept (playback frames come faster than they need to),
and each is shown for --ms milliseconds. One palette is built from a sample of frames so colours don't flicker.
"""
import argparse
from pathlib import Path

from PIL import Image

p = argparse.ArgumentParser()
p.add_argument("frames", type=Path)
p.add_argument("out", type=Path)
p.add_argument("--width", type=int, default=960)
p.add_argument("--every", type=int, default=1)
p.add_argument("--ms", type=int, default=110)
a = p.parse_args()

paths = sorted(a.frames.glob("*.png"))[:: a.every]
if not paths:
    raise SystemExit(f"no frames in {a.frames}")
images = []
for path in paths:
    im = Image.open(path).convert("RGB")
    images.append(im.resize((a.width, round(im.height * a.width / im.width)), Image.LANCZOS))

# One shared palette, from a strip of frames spread over the whole clip.
sample = images[:: max(1, len(images) // 12)]
strip = Image.new("RGB", (a.width, sum(im.height for im in sample)))
y = 0
for im in sample:
    strip.paste(im, (0, y))
    y += im.height
palette = strip.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
frames = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in images]

durations = [a.ms] * len(frames)
durations[-1] = 2500                       # hold the finished model before looping
frames[0].save(a.out, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True)
print(f"{a.out}: {len(frames)} frames, {a.out.stat().st_size / 1e6:.1f} MB")
