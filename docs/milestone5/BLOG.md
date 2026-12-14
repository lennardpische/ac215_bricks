# Blog post (general audience)

Everything above the first horizontal rule is a note to us, not part of the published article.
Every image below is in the repo and renders. `cover.svg` is a placeholder title card, so swap in Lenny's
`cover.jpg` (1200 x 675) when it lands.

---

# BrickedUp: Name Any Building, Get a LEGO Kit That Actually Stands Up

*Gianfranco Randazzo, Josh Zhang, Lenny Pische, Elvin Lo, Nate Zhang*

*11 min read · Dec 14, 2026*

This article was produced as part of the final project for Harvard's AC215 Fall 2026 course.

**Project GitHub Repo:** https://github.com/lennardpische/ac215_bricks

**Live app:** https://8-232-61-217.sslip.io

**Video:** *(link once uploaded)*

**Team:** Gianfranco Randazzo, Josh Zhang, Lenny Pische, Elvin Lo, Nate Zhang

![BrickedUp - name any building, get a LEGO kit that actually stands up](cover.svg)

---

## Introduction

Almost every LEGO fan has some building they wish they could build a replica of, whether it be a hometown landmark, a dorm, or their own house. However, the unfortunate reality is that LEGO will never make it, and designing a set yourself requires weeks of placing bricks one at a time in CAD software.

When life gave us a hard problem, we did what any typical college student would do and asked AI whether it could solve it. Through initial experimentation, we found that the honest first answer was no, because a chatbot gives you something that looks plausible in a picture, with bricks floating in mid-air and walls held up by nothing at all.

Designing a brick model, it turns out, is an engineering problem wearing the disguise of a creative problem. Every piece has to exist in the LEGO catalogue, every piece has to rest on something beneath it, no two pieces can occupy the same space, and the entire structure has to connect back down to the baseplate. On top of all of that, the finished model is still expected to look like the building it claims to be. Language models, as it happens, are remarkably good at that last requirement and remarkably careless about every other one.

Knowing this, what a hobbyist actually lacks is not imagination but LEGO infrastructure, namely the **time** to place several thousand bricks by hand, the **knowledge** of which techniques official sets use, any **way to verify** that a design works before committing to it, and a **cheap option**, given that every call to a large commercial model costs real money.

**BrickedUp** addresses all four by refusing, on principle, to let the AI touch the bricks at all. It turns the name of a building into a model you can actually build, with a 3D view you can turn, a step-by-step manual you can save as a PDF, a parts list you can order from, and a score telling you how sound the build is.

## How BrickedUp Works

The creative work and the engineering work are kept entirely apart. The AI writes a description of the building in a small language we designed ourselves, covering how the structure steps inward as it rises and where the towers and roof belong. A deterministic program we call the **compiler** then turns that description into real LEGO parts layer by layer, and checks the result against every one of the constraints above.

A typical session proceeds as follows.

**1. Name a building.** The landing page offers three ways in, a landmark from our catalogue, any building by name or address, or the gallery of finished landmarks.

![The BrickedUp landing page](screenshots/m5-01-home.png)

**2. Choose how it gets designed.** The catalogue panel serves landmarks in seconds, while the panel beneath it takes any building name at all and asks which designer you would like, either Claude or our own fine-tuned Qwen with RAG, along with how many generations you have left for the day.

![The catalogue and generator panels, with the daily allowance](screenshots/m5-02-build-panel.png)

**3. Get a model, and a verdict on it.** The finished model appears in a viewer you can spin, with the validator alongside it reporting pieces, collisions, floating parts, disconnected parts and weak joints. The CCTV Headquarters from our catalogue comes to 10,172 pieces and scores 84 out of 100, which the validator summarises simply as "buildable".

![CCTV Headquarters, 10,172 pieces, scored 84 out of 100 and buildable](screenshots/m5-03-cctv-finished.png)

**4. Step through the manual, then download it.** Underneath sits the build player, which steps through the model the way a real LEGO instruction booklet would. Memorial Hall, another catalogue landmark, arrives as 7,437 pieces across 42 sections and 1,685 steps, and you can download the `.ldr` file for real LEGO software, the parts list as a CSV, or a render of whatever view you are looking at.

![Memorial Hall, 7,437 pieces across 42 sections and 1,685 steps](screenshots/m5-04-memorial-hall.png)

Fifteen finished landmarks are collected in the gallery, where you can spin each one and wipe between the real photograph and the brick model. It is the quickest way to see what the system is capable of without waiting for a build.

![The gallery of built landmarks](screenshots/m5-05-gallery.png)

Two smaller things are worth knowing.

- **You can attach your own photo.** When Claude is the designer, the Any building panel takes a picture of the building and hands it to the designer as its main reference. The browser shrinks it to 1568 pixels on the long side and under 700 KB before anything is sent, and the API deletes it the moment the run ends, so your photo is never stored alongside the job.
- **Your builds come back.** Every generation this browser has finished is listed in the sidebar, up to the last 20, and reopening one costs nothing, because the API keeps a gzipped copy of the files for seven days. A 2 MB model compresses to roughly 100 KB, which is what makes keeping them cheap.

## The Compiler, Our Source of Truth

Somewhat counterintuitively, the compiler is the component we trust the most, and that is because it is the least intelligent part of the project. No model, no network calls, and no randomness that is not seeded from the description itself, which means that giving it the same description twice produces exactly the same bricks every time.

It performs three jobs in sequence.

- **Tiling the shape with real parts.** Where the description says that a volume belongs here and a dome belongs there, the compiler selects actual catalogue pieces, a 2x4 brick or a 1x6 plate, to fill the space.
- **Validating the result.** It checks for collisions, unsupported parts, anything disconnected from the ground, and weak joints, meaning a part held by a single stud that is carrying a stack above it.
- **Planning the manual.** It decides which bricks belong in which step, and groups those steps into named sections.

When a design fails any of these checks, the AI receives the actual error report and revises its work, much the way a person would after a failed test. The compiler is therefore both the thing that builds the model and the thing that grades it.

## Two Designers, One Harness

**Claude** is our expensive and highly capable designer. It writes a full program, examines rendered images of its own model, and then edits that program the way someone at a workbench would, correcting what is wrong and recompiling until the model genuinely resembles the building. Before any of that begins it looks the building up, gathering an outline from OpenStreetMap, a description from Wikipedia, and construction techniques retrieved from real LEGO instruction manuals.

**Our own model with RAG** is the inexpensive alternative. We fine-tuned the open-source 1.5 billion-parameter Qwen model on thousands of example designs that had all passed the compiler's checks. Rather than asking it to write a complete program, which is something a model of that size cannot do reliably, we shrank the target down to roughly twenty values describing the shape of the building, and let ordinary code expand those numbers into a program afterwards.

That single design choice is what made a small model viable at all. When we measured this on a smaller version of the same model, zero percent of its designs could actually be built before fine-tuning, and afterwards more than nine in ten could. Because the model's results vary, we run four generations of a landmark at once and keep the best compiled build.

## RAG, or Writing With the Manuals Open

Claude does not design from memory alone. We keep the captioned pages of a real LEGO instruction booklet, 31 pages of the Fallingwater set, where each page showing a technique becomes a short description of what that technique does and which parts it uses, and the designer searches them before it writes anything. It is a small corpus, a demonstration rather than a library, and it is strongest on what that one set is built from, which is cantilevers and flat plates. That is retrieval-augmented generation.

The search is hybrid, a keyword search and a vector search run side by side with their rankings fused. The two halves fail in different places, which is why we run both. Vector search matches meaning, so "overhang" finds a page about cantilevers with no words in common. Keyword search matches tokens, so a 1x6 plate finds exactly that, where an embedding puts the 1x4, the 1x6 and the 1x8 almost on top of each other. We fuse by rank rather than by score, because a cosine distance of 0.57 and a BM25 score of 8.7 do not live on the same scale.

Qwen's grounding is simpler and works differently. It never sees the manual pages, but the footprint polygon and the height come straight from OpenStreetMap into its prompt wherever OpenStreetMap has them, so the thing a small model is worst at inventing is handed to it rather than guessed at. That is what the app means by Qwen + RAG.

## Data Pipeline

Because we had invented the output format ourselves, no dataset of "building name to LEGO design" existed anywhere, which meant that we had to manufacture one. We did so in four steps.

- **Collecting the questions for free.** We scraped real buildings from OpenStreetMap and Wikipedia, which gave us names, descriptions, heights and surveyed footprint polygons at no cost. We also collected Rebrickable's catalogue and official sets from the LDraw Official Model Repository, as reference material that the training data does not yet draw on.
- **Paying the teacher for the answers.** Claude wrote the designs for about three hundred of those buildings, a process known as distillation, which captures the judgment of a large model as training data for a small one.
- **Augmenting to fill the gaps.** When one round's model collapsed into making every building a stepped tower, we found that only 30 of 1,880 rows used the rarer features at all, and generated new ones deliberately spread across them.
- **Letting the compiler act as the filter.** Every training row was compiled and then discarded unless it built cleanly, so that the student never learns from an answer that does not work.

We repeated this five times over, with each round addressing a failure that we had diagnosed in the round before it. The collecting, training, evaluating and gating now also exist as a pipeline on Vertex AI, although the model we serve today was trained by a separate job on the dataset described above, and the pipeline has yet to produce a model that passes its own gate.

![The training pipeline, collect, preprocess, train, infer, evaluate, deploy gate](pipeline-diagram.svg)

## Building It and Running It

The backend is a **FastAPI** application serving a documented API that covers background jobs, per-user limits, structured logging and metrics. The frontend is **React and Vite**, and leans on **three.js** for everything in 3D.

Rendering, as it happens, turned out to be a genuine problem in its own right. A finished model can run to 10,000 parts, and drawing each one of them separately would bring the browser to a crawl. Instead, bricks that share both a shape and a colour are grouped into a single instruction to the GPU, which means that 10,000 bricks become roughly 100 draw calls and a frame renders in 11 milliseconds.

![The architecture, end to end](../system-diagram.svg)

The whole system runs on **Google Kubernetes Engine**, defined as code with **Pulumi**, which means that the entire stack can be rebuilt with a single command once it has been set up. We are also proud of the machinery around it.

- **Background jobs on Redis**, so that any replica can answer for any job, which frees the API to scale beyond a single copy of itself.
- **Scaling that we measured rather than assumed.** Scaling the frontend by hand carried it from two pods to four in about twenty seconds, and under a load test of 16 workers the API's own autoscaler went from one pod to eight in about two minutes, which brought the median request from about 48 seconds down to 21, close to the 20 seconds one compile takes on an idle pod, and it gave the pods back once the load stopped. It was not painless at the start: 7 of the 202 requests failed, all of them sent in the first minute while a single pod was carrying the whole load.
- **Fair-use limits**, because a public website wired up to a paid model needs them. Each visitor gets a handful of free generations per day, with a shared ceiling above that to protect the budget.
- **Model serving**, with our fine-tuned model running inside the cluster on CPU. A GPU is one setting away, but our region had none free when we needed one.
- **CI/CD through GitHub Actions**, where every push runs linting, hundreds of unit tests inside the very same containers we deploy, integration tests across components, and a robot browser clicking through the app. Eight of our services have to hold at least 70 percent line coverage or the build fails.
- **Monitoring on three layers.** Six log-based metrics, two dashboards and five alert policies between them watch whether the service is up and fast, whether the models are still any good, judged by the validator's score on every fresh prediction, and whether the inputs themselves are drifting. The checker that grades designs during training is therefore also the thing that tells us, in production, when quality has slipped.
- **Retraining that is allowed to say no.** The pipeline collects, prepares, trains and evaluates, and then promotes the resulting model only if it clears a fixed quality bar *and* is no worse than whichever model is already in production.

## What We Learned & Struggles

- **The hardest problems were rarely the AI ones.** Our cloud region ran out of GPUs on the particular day that we needed them, our request to use Claude through Google Cloud was denied only days before a deadline, and Wikimedia Commons began returning 403s to our cluster, leaving the designer with no reference photographs at all, until we put a contact URL in our User-Agent.
- **Our own measurements fooled us, too.** For a stretch of time, the report on our trained model insisted that none of its designs could be built at all. The model, as it turned out, was completely fine, because the *test* was handing its answers to the wrong half of the compiler. A single function call fixed it, and on the next run the score moved from none of eight samples to all eight while the training loss stayed where it had been to three decimal places. That was the giveaway, because a model that had really changed would not have trained to the same loss.
- **The boring component turned out to be the valuable one.** A strict, dumb, deterministic checker standing next to a creative and careless model is what turns a plausible picture into something real, and it is also what allowed us to grade every design objectively rather than asking another model for its opinion.
- **The checkers, we learned, need checking too.**

## Our Impact

BrickedUp takes something that previously required weeks of manual CAD work and reduces it to a few minutes of waiting. More interestingly, though, it demonstrates a pattern that generalises well beyond LEGO, which is to pair a generative model with a deterministic verifier, and then let that verifier serve as both the referee and the training signal. Anywhere there is a hard constraint that a model cannot be trusted to respect, whether that is code which must compile, a structure which must stand, or a schedule which must not overlap, the same division of labour applies. Let the model supply the taste, and let something boring and exact have the final word.

## Acknowledgments

Thanks to Pavlos Protopapas, the best person in the world for all his wonderful guidance and teaching throughout the class!! You had us cheesin' every step of the way!!

Last but not least as well, a particular thanks to Alyssa Mia Taliotis, our amazing teaching fellow, for guidance at every milestone and for feedback that was consistently more useful than it was comfortable. A good deal of what ended up solid in this project began as something she pushed back on!! Thanks for being the goat!!!

Scan the QR code at our booth, or open **https://8-232-61-217.sslip.io**, name a building, and build it.

![Scan to try BrickedUp](qr.png)
