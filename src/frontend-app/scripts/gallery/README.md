# Gallery pictures (`/gallery`)

Made once, ahead of time, so the gallery costs nothing to serve. Run from a scratch folder (WORK):

1. `1-fetch-and-render.sh`: each studio catalogue building from the API (a cached build, no AI), then two renders with
   `src/compiler/js/render_png.js` (card and front view).
2. `2-photos.py WORK/photos`: the Wikipedia lead photo of each, only when it is a freely licensed file on Wikimedia
   Commons, with its author and licence in `credits.json`.
3. `3-photo-search.py WORK/photos key=query[#n] ...`: replaces a photo that is a logo or the wrong building with the
   n-th free Commons search result (used for burj, citic, petronas, taipei, patneff).
4. `4-assets.py WORK public/gallery src/gallery.json`: the web images (WebP) and the gallery's data file.

Python scripts: `uv run --with httpx` (2, 3) or `uv run --with pillow` (4).
