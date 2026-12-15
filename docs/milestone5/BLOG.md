# Blog post (general audience)

Everything above the first horizontal rule is a note to us, not part of the published article.
This is the short version, about 800 words. The long one (about 2,900 words, with the RAG, monitoring and pipeline
detail) is this file at commit 544d678.
Every image below is in the repo and renders. The cover is `cover.jpg` (1200 x 675).

---

# BrickedUp: Name Any Building, Get a LEGO Kit That Actually Stands Up

*Gianfranco Randazzo, Josh Zhang, Lenny Pische, Elvin Lo, Nate Zhang*

*4 min read · Dec 14, 2026*

This article was produced as part of the final project for Harvard's AC215 Fall 2026 course.

**Project GitHub Repo:** https://github.com/lennardpische/ac215_bricks

**Live app:** https://8-232-61-217.sslip.io

**Video:** *(link once uploaded)*

**Team:** Gianfranco Randazzo, Josh Zhang, Lenny Pische, Elvin Lo, Nate Zhang

![An aerial photo of Harvard Yard fading into a pencil sketch of Memorial Church, beside a LEGO model of the Yard](cover.jpg)

---

## Table of Contents

1. Introduction
2. The Problem We Wanted to Solve
3. How BrickedUp Works
4. Data Pipeline
5. RAG & Generation
6. API & Frontend
7. Deployment & Scaling
8. What We Learned
9. Our Impact

---

## Introduction

Almost every LEGO fan has some building they wish they could build a replica of, whether it be a hometown landmark, a dorm, or their own house. However, the unfortunate reality is that LEGO will never make it, and designing a set yourself takes weeks of placing bricks one at a time.

When life gave us a hard problem, we did what any typical college student would do and asked AI whether it could solve it. The honest first answer was no, because a chatbot gives you bricks floating in mid-air and walls held up by nothing at all.

## The Problem We Wanted to Solve

Designing a brick model, it turns out, is an engineering problem wearing the disguise of a creative problem. Every piece has to exist, rest on something beneath it and connect back down to the baseplate, and the model still has to look like the building. Language models, as it happens, are remarkably good at that last requirement and remarkably careless about every other one.

**BrickedUp** gets around this by refusing, on principle, to let the AI touch the bricks at all.

## How BrickedUp Works

The AI writes a description of the building in a small language we designed ourselves, and a deterministic program we call the **compiler** turns that description into real LEGO parts and checks the result for collisions, floating parts and weak joints. The compiler is therefore both the thing that builds the model and the thing that grades it. We can see the process below:

**1. Name a building.** Pick a landmark from our catalogue, or type the name of any building and choose who designs it, either Claude or our own fine-tuned model.

![The catalogue and generator panels, with the daily allowance](screenshots/m5-02-build-panel.png)

**2. Get a model, and a verdict on it.** The model appears in a viewer you can spin, with the validator's score beside it.

![CCTV Headquarters from our catalogue, 10,172 pieces, scored 84 out of 100 and buildable](screenshots/m5-03-cctv-finished.png)

**3. Step through the manual.** A build player walks through the model the way a real instruction booklet would, and the manual saves as a PDF.

![Memorial Hall, another catalogue landmark, 7,437 pieces across 42 sections and 1,685 steps](screenshots/m5-04-memorial-hall.png)

## Data Pipeline

Because we had invented the output format ourselves, no dataset existed anywhere, which meant that we had to manufacture one. We scraped real buildings from OpenStreetMap and Wikipedia, had Claude write the designs for about three hundred of them, and generated further examples to cover what our model kept missing. Every training row was then compiled and discarded unless it built cleanly, so that the student never learns from an answer that does not work.

## RAG & Generation

**Claude** is our expensive and highly capable designer. It writes a full program, looks at renders of its own model, and corrects it until it resembles the building. Before it writes anything, we search the captioned pages of a real LEGO instruction booklet for the steps that best match the building and place them in its prompt, which is retrieval-augmented generation.

**Our own model** is the inexpensive alternative, a 1.5 billion-parameter Qwen that we fine-tuned ourselves. Rather than asking a small model for a complete program, we shrank the target down to roughly twenty values describing the shape of the building, and gave it a footprint and height looked up from OpenStreetMap, or estimated where OpenStreetMap has none, so that the model never has to invent them. That lookup is what the app means by Qwen + RAG. We also tried handing Qwen the same manual pages Claude gets. On eight buildings it built no more often, and it made the tall towers worse, since the model was never trained on prompts like that and its twenty values have no place for brick-by-brick steps. So it stays off. On a smaller version of the same model, fine-tuning took the share of designs that could actually be built from zero to more than nine in ten.

## API & Frontend

The backend is built with **FastAPI**, and the frontend with **React** and **three.js**. A finished model can run to 10,000 parts, so bricks that share a shape and a colour are drawn together, and a frame renders in about 11 milliseconds.

![The architecture, end to end](../system-diagram.svg)

## Deployment & Scaling

The app runs on **Google Kubernetes Engine**, defined as code with **Pulumi**. Under a load test, the API scaled itself from one pod to eight in under three minutes and gave the pods back once the load stopped. Every change to the code runs hundreds of tests inside each service's own container image, and a robot browser clicks through the app.

## What We Learned

**Our own measurements fooled us.** A report once insisted that none of our model's designs could be built, when in fact the test was handing its answers to the wrong half of the compiler. The checkers, we learned, need checking too.

**Deterministic Validator and Compiler was so valuable.** A strict, deterministic compiler and checker standing next to a creative and careless model is what turns a plausible picture into something real. It grounds our builds in a source of truth.

## Our Impact

BrickedUp takes something that previously required weeks of manual CAD work and reduces it to minutes. More interestingly, it shows a pattern that generalises well beyond LEGO. Anywhere there is a hard constraint that a model cannot be trusted to respect, let the model supply the taste, and let something boring and exact have the final word.

## Acknowledgments

Thanks to Pavlos Protopapas, the best person in the world for all his wonderful guidance and teaching throughout the class!! You had us cheesin' every step of the way!!

Last but not least as well, a particular thanks to Alyssa Mia Taliotis, our amazing teaching fellow, for guidance at every milestone and for feedback that was consistently more useful than it was comfortable. A good deal of what ended up solid in this project began as something she pushed back on!! Thanks for being the goat!!!

Scan the QR code at our booth, or open **https://8-232-61-217.sslip.io**, name a building, and build it.

![Scan to try BrickedUp](qr.png)
