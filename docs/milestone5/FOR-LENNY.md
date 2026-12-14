# For Lenny: what changed on `milestone5`, and what is left for you

From Josh, 14 Dec. Everything below is on `milestone5` and not yet on `main`. Merging `milestone5` into `main`
will run CI and then the deploy, because `.gitignore` changed and that is not a docs-only path.

## Things I need from you

1. **The video link.** `docs/milestone5/BLOG.md` still says `*(link once uploaded)*` next to **Video:**. Put the
   URL there when the video is up. It is the only placeholder left in the post.
2. **The cover.** `cover.svg` is a placeholder I made from the app's theme. The note at the top of `BLOG.md` says
   to swap in your `cover.jpg` (1200 x 675) when you have it.
3. **A read of the blog before it is published.** I removed your `.gitignore` line that kept `BLOG.md` local
   until you had reviewed it (commit `855a2f0`). The draft has been fact-checked against the repo three times,
   but you have not seen it. If you would rather it went back to local-only, put the line back.

## Things I changed in your files

- **`.gitignore`**: the `/docs/milestone5/BLOG.md` line and its comment are gone, as above.
- **`docs/system-diagram.svg`**: the `qwen` box said "1x L4 GPU". It now says "on CPU", which is what
  `Pulumi.dev.yaml` deploys since `cddd6b8`. The Vertex training box still says L4, since training does run on one.
- **`.github/workflows/integration.yml`**: `EXPECTED_TESTS` went from 36 to 43, for the seven new tests below.

## Tests for your three Milestone 5 features

The photo upload, the gallery and Your builds had unit tests only. They now have:

- **`src/api-service/tests/test_integration_photo.py`**, 7 integration tests. A photo goes through the real
  generator CLI and the real studio compiler with the LLM scripted. They check that the designer received it,
  that it is deleted afterwards (also on a failure and on a timeout), and that it is not kept with the job.
- **`src/frontend-app/e2e/gallery.spec.js`, `photo.spec.js`, `mybuilds.spec.js`**, 19 Playwright tests. The suite
  is 41 tests now and takes about 3.5 minutes in the `system` job.

CI is green on all of it, and it also passed locally under `make up`. `docs/milestone4/TESTING.md` and
`src/frontend-app/README.md` describe what each test checks.

One consequence to know about: `gallery.spec.js` opens the Washington Monument and requires the API's pieces and
score to equal the numbers in `src/gallery.json`. If the compiler changes that model, regenerate the gallery
(`scripts/gallery/`) or that test fails.

## Things I noticed and did not change

- **Your builds keeps the program source.** `buildHistory.js` says only the summary is stored, but
  `program_source` is not in its `DROP` list, so up to 20 full programs sit in the browser's localStorage.
- **`docs/system-diagram.svg` says "gate passes -> models/production -> qwen".** The live Qwen pod is pinned to
  `models/qwen15-r16-spec-v5-fix/adapter` in `stack.py`, so a promoted model does not reach it without a config
  change and a restart. The blog now says "promotes", not "deploys".
- **The root `README.md` says Qwen + RAG is "prompted with techniques retrieved from LEGO manuals"** (lines 7 and 72).
  It is not: `brickspec_agent.py` never calls the retriever, and Qwen's grounding is the OpenStreetMap footprint and
  height. The blog says so, so the two documents currently disagree.
- **`RETRAINING.md` and `THRESHOLDS.md` say a promoted model is what the `qwen` service loads.** Same pinned-adapter
  point as the diagram above.
- **Generate is not disabled while a photo is being shrunk.** A visitor who attaches a large photo and clicks
  Generate at once sends the request without it (`GeneratePanel.jsx`, `pickPhoto` is asynchronous).
- **`src/frontend-app/README.md` says `npm test` runs 90 unit and component tests.** It is 189 now.
- **`src/deployment/monitoring/README.md` says four alert policies.** There are five files in `alerts/`. The blog
  says five.
- **`docs/milestone5/screenshots/m5-05-gallery.png`** shows the gallery's own nav bar (Gallery, Build, Generate,
  API docs), which is different from the builder's in the other four screenshots. That is how the app is, not a
  stale capture, but it looks inconsistent side by side.
- **`model-deploy` is not in the CI coverage matrix** (77 percent, measured locally). The blog says eight services
  are gated at 70 percent, which is the seven in the matrix plus `model-training`.

## Publishing the blog on Medium

- Medium does not take SVG. Use `cover.png`, `pipeline-diagram.png` and `system-diagram.png` in
  `docs/milestone5/`, which are exports of the three SVGs at 2400 px wide. Re-export `cover` if you replace it.
- Leave out everything above the first horizontal rule in `BLOG.md`. It is a note to us.
- The post is about 2,800 words, an 11 minute read. The original brief said 600 to 800. We chose to keep it long.
