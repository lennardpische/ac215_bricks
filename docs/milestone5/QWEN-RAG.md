# Qwen, Claude and the RAG: what the code does, and what needs fixing

For Lenny, from Josh, 14 Dec. You said you would fix the Qwen / RAG / Claude part. This is what I found, where it
is wrong, and the two ways to put it right.

## The short version

- **Claude gets the LEGO-manual RAG. Qwen does not, and never has.** That is true now and it was true at Milestone 4.
- The app calls the Qwen option **"Qwen + RAG"**, and the root README says Qwen is "prompted with techniques
  retrieved from real LEGO manuals". No code does that.
- `notes/M5_PLAN.md` planned it ("the training data has to include it (spec-v6)"). spec-v6 was never built, and the
  label shipped anyway.

So either the words change to match the code, or the code changes to match the words. Both are below.

## What each designer is actually sent

**Claude** (both engines). Before the first model call, the generator searches the manual index and puts the top
four chunks in the prompt:

- `src/generator/generator/designer.py:204-205` and `:142-143` (studio, heading "LEGO building techniques retrieved
  from official manuals")
- `src/generator/generator/agent.py:114-115` (massing)
- The index is in the API image (`src/api-service/Dockerfile`, the RAG block; your commit `4960f0b`), so this works
  on GKE.

**Qwen** (engine `brickspec`). The whole prompt is built by `student_prompt`,
`src/generator/generator/brickspec_agent.py:126-140`:

```
Building: Empire State Building, New York (type: tower)
Height: 443 m
Footprint (local metres, x east, z south, simplified): [[0,0],[129,0],[129,57],[0,57]]
Description: A 102-storey Art Deco skyscraper in Midtown Manhattan with setbacks above a five-storey base, ...
Write the BrickSpec JSON.
```

Nothing else goes in. The repair rounds add only the previous attempt and the compiler's defects, and the teacher
fallback adds no retrieval either. The model server (`src/model-deploy`) only samples. None of the 4,280 spec-v5
training prompts contains manual text.

The only retrieval on the Qwen path is the building lookup: footprint and height from OpenStreetMap, and a Wikipedia
summary that becomes the `Description:` line. Claude gets that too.

## Check it yourself in a minute

```bash
grep -n "retrieve" src/generator/generator/brickspec_agent.py src/generator/generator/student.py   # no output
git log --all --oneline -S'retrieve.techniques('        # 4ad053c, 4960f0b, 9b2628a: agent.py and designer.py only
grep -n "use_techniques" src/generator/generator/cli.py # lines 188 and 218, both inside main(), not main_brickspec()
```

A run of each designer with scripted models shows the same thing in the traces: Claude's `<key>.trace.jsonl` has a
`retrieve` event with four chunk ids, Qwen's has none. The Milestone 4 code (`origin/milestone4`) behaves
identically.

## Why it looked like it was on

`4960f0b` (1 Dec, "RAG in generation") did turn RAG on, for the generator that existed in the app then, which was
Claude's. It did not touch `brickspec_agent.py`. At Milestone 4 the Qwen option was not in the app; the label
"Qwen + RAG" arrived on 10 Dec (`5fb8b16`).

## Fix A: make the words match the code (small)

Say what Qwen's retrieval is: the building's outline, height and description, looked up from OpenStreetMap and
Wikipedia. Then either keep the label and explain it, or rename it.

Statements that are wrong as written:

| Where | What it says |
|---|---|
| `README.md:7` | Qwen + RAG is "prompted with techniques retrieved from real LEGO manuals" |
| `README.md:72` | "Qwen 1.5B with our LoRA adapter, prompted with techniques retrieved from LEGO manuals" |
| `docs/MILESTONES.md:59` | the generator retrieves techniques "for every generated building" (Claude's only) |

If you rename the label, it lives in `src/api-service/api_service/limits.py:45` (`LABELS`), which the frontend
shows, plus `GeneratePanel.jsx:22` and `MyBuilds.jsx:3`. The string is asserted in tests, so these change with it:
`api-service/tests/test_limits.py`, `test_v1.py`; `frontend-app/src/**/*.test.*` (`GeneratePanel`, `LimitNotice`,
`MyBuilds`, `App`, `limits`, `api.limits`); and `frontend-app/e2e/limits.spec.js`, `photo.spec.js`,
`mybuilds.spec.js`. The request value `generator: "qwen-rag"` is part of the API (`schemas.py`, `docs/API.md`); I
would leave that alone. It also appears in `docs/system-diagram.svg:194`, `docs/milestone5/VIDEO.md:8`,
`src/model-deploy/README.md:4` and `src/deployment/gke/README.md:12`.

`docs/milestone5/BLOG.md` already says it the right way round and needs no change for Fix A.

## Fix B: actually give Qwen the manual techniques (larger, and I would not do it before the deadline)

Mechanically it is a few lines: call `retrieve.techniques(...)` in `brickspec_agent.generate` and add the text to
`student_prompt`. The generator runs inside the API image, where the index already is, so retrieval would work.

What makes it more than a few lines:

- **The model was never trained on that prompt.** The adapter (`qwen15-r16-spec-v5-fix`) learned the five-line
  prompt above. `M5_PLAN.md` says the same: without retraining "the model sees a prompt shape it was never trained
  on". It needs a spec-v6 dataset with techniques in the prompts, a retrain, and a held-out evaluation against
  spec-v5 before it ships.
- **The prompt must still end with `Write the BrickSpec JSON.`** `src/model-training/trainer/data.py` picks the
  BrickSpec system prompt by that suffix, so the techniques have to go above it.
- **It may not be able to help.** BrickSpec is about twenty values: tiers, a roof, towers, colours. The manual
  chunks are brick-level steps ("eight trans-clear 1x2 tiles..."). There is no field in BrickSpec where that
  knowledge can land. The corpus is also one booklet, Fallingwater, 19 chunks, so every building would be sent
  Fallingwater steps.
- **Qwen is off on the cluster** since `a94e59b`, so there is nothing live to test it on without turning it back on.

If the goal is an honest submission, Fix A does it. Fix B is a research question with a real chance of making the
model worse.

## Smaller things in the same area

- `docs/system-diagram.svg` draws the only RAG store (chromadb) under LOCAL, and the only "RAG" label in the cloud
  is on the arrow to Qwen. Read against the code it is backwards: Claude's retrieval is what is deployed, from the
  index baked into the API image. Its footer also says "Images are built once and run in both places", but
  `deploy.yml` rebuilds the api and frontend images after CI has tested its own builds.

- `src/model-deploy/README.md:108-117` ("Known gap") says a name-only Qwen request fails with 502 because no
  outline is found. `a8f5929` added a bounding-box and default-height fallback after that was written, so the
  section may be stale. I did not test it.
- Retrieval on Claude's path fails silently: if the index or `data_processor` is missing, the trace records
  `"skipped"` and Claude designs without techniques. `tests/test_rag.py` covers the image; nobody has looked at a
  trace from the live cluster.
