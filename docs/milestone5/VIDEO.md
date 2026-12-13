# Video (6 minutes, MP4, 720p or better)

Everyone presents one part (about 70 s each), with a short opening and close. Each part ends with one challenge
and how we solved it, so "challenges and solutions" is covered without a separate section.
Record each part on its own (screen + voice), then cut together. Long waits (generation, autoscaling) are recorded
in advance and sped up, with an on-screen "×8" label.

| Time | Who | Part | On screen | Say (key points) | Challenge -> solution |
|---|---|---|---|---|---|
| 0:00-0:35 | Nate | The problem, the answer | A chatbot's "LEGO" picture with floating bricks, then the home page and the QR code | Chatbots draw LEGO that can't be built. BrickedUp: name any building, get a kit that stands up: 3D model, manual, parts list, score. Live at the URL on screen | |
| 0:35-1:45 | Gianfranco | How a building gets designed | System diagram (`docs/system-diagram.svg`), the designer agent's log, the compiler's validation report | The AI writes a short spec, never bricks; the compiler builds and checks it (collisions, floating parts) and sends problems back. Looks up the real building (OpenStreetMap outline, Wikipedia) and LEGO-manual techniques (RAG). Generation is a background job on Redis: any replica answers, cancel works; daily limits per visitor | One job lived in one process -> jobs on Redis, so the API can run on 4 replicas |
| 1:45-2:55 | Elvin | Live demo | The public site on a laptop and a phone: pick a landmark, Generate with Claude, then Qwen + RAG, progress and Cancel, the result in the viewer and build player, the manual as PDF, the over-the-limit notice | Two generators: Claude (detailed, paid) and our fine-tuned Qwen + RAG (cheap). Generations left today under the choice; when one runs out, switch to the other. Tested with Playwright in a real browser | A public URL with a paid model -> limits shown before you hit them, a clear 429 message with a switch |
| 2:55-4:10 | Lenny | Kubernetes, CD, scaling | Pulumi code, the GKE workloads, a GitHub Actions Deploy run (preview diff in the summary), the autoscaling chart (pods 1 -> 4 -> 1), the monitoring dashboard | The whole cloud is code (Pulumi): GKE Autopilot, api with an autoscaler (1-4), frontend, Redis, Qwen, one HTTPS address. Merge to main -> CI -> images -> preview -> deploy -> smoke test, no keys (Workload Identity). Scaling: frontend 2 -> 4 -> 2 by hand; under load the API autoscaler adds pods, then removes them. Alerts and a dashboard | No GPUs free in us-central1 -> Qwen takes whichever GPU is free (L4, T4, spot), and runs on CPU when none is |
| 4:10-5:10 | Josh | Testing | The CI run (all checks green), the coverage table, the Live API workflow | Every push: lint, unit tests inside the images we ship, frontend tests, full build, the app started and driven by a browser, integration tests against real ChromaDB. 70% coverage gate on every service (most are 88-96%). A live test checks the deployed API over HTTP | Tests that pass on a laptop but not in production -> each service is tested in its own Docker image |
| 5:10-5:50 | Nate | Retraining that can't make things worse | The pipeline graph, `THRESHOLDS.md`, a gate result | New data or new training code starts the pipeline: collect, prepare, train, evaluate. A model deploys only if validity >= 0.8, footprint IoU >= 0.7, and it is no worse than the model in production | Validity alone rewarded plain boxes -> footprint IoU against the real outline |
| 5:50-6:00 | Everyone | Close | QR code and URL, five names | Scan it, name a building, build it | |

## Record in advance (while Qwen is running)

- One Qwen + RAG generation and one Claude generation of the same building, full screen, uncut (sped up in the edit).
- The autoscaling run: `kubectl get hpa,pods -n brickedup -w` in a terminal, and the dashboard's "Running pods
  per workload" chart afterwards.
- A Deploy run's summary page with the preview diff.
- The CI run page with every check green, and the coverage table on its Summary.
