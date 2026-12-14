// Milestone 5: a visitor's photo for Claude's designer. The browser does real work here before anything is sent
// (photo.js shrinks the picture to 1568 px and a data URL of at most 700,000 characters), so these tests pick a real file in a real browser and
// look at what goes out. The job itself is faked with page.route, as in generate.spec.js: no LLM key is needed.
// The last tests post to the real API, to check that it holds the browser to the same rules.
import { expect, test } from "@playwright/test";
import { API_URL, generateOn, json, openApp } from "./helpers.js";

const JOBS = `${API_URL}/api/v1/jobs`;
const MAX_SIDE = 1568;        // photo.js PHOTO_MAX_SIDE
const MAX_CHARS = 700_000;    // photo.js PHOTO_MAX_CHARS

const panelOf = page => page.getByRole("form", { name: "Generate a building" });

// Record what the page posts to /jobs and leave the job running (the test is about the request, not the build).
async function captureJobs(page) {
  const sent = [];
  await page.route(JOBS, route => {
    sent.push(route.request().postDataJSON());
    return json(route, 202, { id: "j-e2e", status: "queued" });
  });
  await page.route(`${JOBS}/j-e2e`, route => json(route, 200, { id: "j-e2e", status: "running", stage: "generating" }));
  return sent;
}

// A picture drawn in the page and encoded as a PNG file. Like a phone photo it can be bigger than Claude reads.
// Stripes and a gradient, so the JPEG is not a few bytes of flat colour.
async function picture(page, width, height) {
  const base64 = await page.evaluate(([w, h]) => {
    const c = Object.assign(document.createElement("canvas"), { width: w, height: h });
    const ctx = c.getContext("2d");
    const g = ctx.createLinearGradient(0, 0, w, h);
    g.addColorStop(0, "#1e3a8a"); g.addColorStop(0.5, "#f5c518"); g.addColorStop(1, "#b91c1c");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, w, h);
    ctx.fillStyle = "#101114";
    for (let x = 0; x < w; x += 97) ctx.fillRect(x, 0, 31, h);
    return c.toDataURL("image/png").split(",")[1];
  }, [width, height]);
  return { name: "my-building.png", mimeType: "image/png", buffer: Buffer.from(base64, "base64") };
}

// Width and height of the image in a data URL, as the browser decodes it.
const sizeOf = (page, url) => page.evaluate(src => new Promise((resolve, reject) => {
  const img = new Image();
  img.onload = () => resolve([img.naturalWidth, img.naturalHeight]);
  img.onerror = () => reject(new Error("the photo that was sent does not decode"));
  img.src = src;
}), url);

test("a chosen photo is shrunk in the browser and sent to Claude's designer as engine studio", async ({ page, request }) => {
  await generateOn(page);
  const sent = await captureJobs(page);
  await openApp(page);
  const panel = panelOf(page);
  await expect(panel.getByLabel("Your photo")).toBeVisible();
  // Start from the other engine, so that "studio" below is the photo's doing and not the default.
  await panel.getByLabel("Engine").selectOption("massing");

  await panel.getByLabel("Your photo").setInputFiles(await picture(page, 3136, 2000));
  await expect(panel.getByAltText("Your photo of the building")).toBeVisible();
  await expect(panel.getByText("Claude builds from your photo, in Brick Studio. It is deleted after the build.")).toBeVisible();
  // A photo means the designer, which is Brick Studio: the engine is no longer a choice.
  await expect(panel.getByLabel("Engine")).toHaveCount(0);

  await panel.getByLabel("Building name").fill("My House");
  await panel.getByRole("button", { name: "Generate" }).click();
  await expect.poll(() => sent.length).toBe(1);
  const body = sent[0];
  expect(Object.keys(body).sort()).toEqual(["engine", "mode", "name", "photo"]);
  expect(body).toMatchObject({ name: "My House", engine: "studio", mode: "generate" });
  expect(body.photo).toMatch(/^data:image\/jpeg;base64,[A-Za-z0-9+/]+=*$/);
  expect(body.photo.length).toBeLessThanOrEqual(MAX_CHARS);
  // 3136 x 2000 is exactly twice the limit on its long side: same shape, half the size.
  expect(await sizeOf(page, body.photo)).toEqual([MAX_SIDE, 1000]);

  // What the browser made is what the real API takes: the same body gets past its checks on the photo. With
  // generate off (CI) that means 501, not 422. Not sent where generate is on: it would start a paid build.
  const models = await (await request.get(`${API_URL}/api/v1/models`)).json();
  if (!models.modes.generate) {
    const r = await request.post(JOBS, { data: body });
    expect(r.status(), JSON.stringify(await r.json())).toBe(501);
  }
});

test("a photo already small enough is not enlarged", async ({ page }) => {
  await generateOn(page);
  const sent = await captureJobs(page);
  await openApp(page);
  const panel = panelOf(page);
  await panel.getByLabel("Your photo").setInputFiles(await picture(page, 400, 800));
  await expect(panel.getByAltText("Your photo of the building")).toBeVisible();     // the shrink is asynchronous
  await panel.getByLabel("Building name").fill("My House");
  await panel.getByRole("button", { name: "Generate" }).click();
  await expect.poll(() => sent.length).toBe(1);
  expect(await sizeOf(page, sent[0].photo)).toEqual([400, 800]);
});

test("Remove takes the photo back out of the request", async ({ page }) => {
  await generateOn(page);
  const sent = await captureJobs(page);
  await openApp(page);
  const panel = panelOf(page);
  await panel.getByLabel("Your photo").setInputFiles(await picture(page, 800, 600));
  await expect(panel.getByAltText("Your photo of the building")).toBeVisible();

  await panel.getByRole("button", { name: "Remove" }).click();
  await expect(panel.getByAltText("Your photo of the building")).toHaveCount(0);
  await expect(panel.getByLabel("Your photo")).toBeVisible();      // the file field is back
  await expect(panel.getByLabel("Engine")).toBeVisible();          // and so is the engine choice

  await panel.getByLabel("Building name").fill("My House");
  await panel.getByRole("button", { name: "Generate" }).click();
  await expect.poll(() => sent.length).toBe(1);
  expect(sent[0]).toEqual({ name: "My House", engine: "studio", mode: "generate" });
});

test("a file that is not an image is refused with a message, and nothing is attached", async ({ page }) => {
  await generateOn(page);
  const sent = await captureJobs(page);
  await openApp(page);
  const panel = panelOf(page);
  await panel.getByLabel("Your photo").setInputFiles({ name: "notes.txt", mimeType: "text/plain", buffer: Buffer.from("not a picture") });
  await expect(panel.getByRole("alert")).toHaveText("That file is not an image.");
  await expect(panel.getByAltText("Your photo of the building")).toHaveCount(0);

  // A good photo after that clears the message.
  await panel.getByLabel("Your photo").setInputFiles(await picture(page, 800, 600));
  await expect(panel.getByAltText("Your photo of the building")).toBeVisible();
  await expect(panel.getByRole("alert")).toHaveCount(0);
  await panel.getByRole("button", { name: "Remove" }).click();

  // A file that says it is an image but is not one: the browser cannot decode it.
  await panel.getByLabel("Your photo").setInputFiles({ name: "broken.png", mimeType: "image/png", buffer: Buffer.from("not a picture") });
  await expect(panel.getByRole("alert")).toHaveText("This browser cannot read that image. Try a JPEG or PNG.");
  await expect(panel.getByAltText("Your photo of the building")).toHaveCount(0);

  // And the refused file really is not attached: the request that follows has no photo in it.
  await panel.getByLabel("Building name").fill("My House");
  await panel.getByRole("button", { name: "Generate" }).click();
  await expect.poll(() => sent.length).toBe(1);
  expect(sent[0]).toEqual({ name: "My House", engine: "studio", mode: "generate" });
});

test("Qwen + RAG reads text only: the photo field goes, and a photo already chosen is not sent", async ({ page }) => {
  await generateOn(page, { brickspec: true });
  const sent = await captureJobs(page);
  await openApp(page);
  const panel = panelOf(page);
  await panel.getByLabel("Your photo").setInputFiles(await picture(page, 800, 600));
  await expect(panel.getByAltText("Your photo of the building")).toBeVisible();

  await panel.getByRole("radio", { name: /Qwen \+ RAG/ }).check();
  await expect(panel.getByText("Your photo")).toHaveCount(0);
  await expect(panel.getByAltText("Your photo of the building")).toHaveCount(0);

  await panel.getByLabel("Building name").fill("Washington Monument");
  await panel.getByRole("button", { name: "Generate" }).click();
  await expect.poll(() => sent.length).toBe(1);
  expect(sent[0]).toEqual({ name: "Washington Monument", engine: "brickspec", mode: "generate" });
});

// ---------------------------------------------------------------- the real API's side of the same rules

const JPEG = "data:image/jpeg;base64," + Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0]), Buffer.alloc(64)]).toString("base64");

test("the real API refuses a photo for anything but Claude's designer", async ({ request }) => {
  for (const engine of ["massing", "brickspec"]) {
    const r = await request.post(JOBS, { data: { name: "My House", engine, mode: "generate", photo: JPEG } });
    expect(r.status(), engine).toBe(422);
    expect(JSON.stringify(await r.json())).toContain("`photo` is for mode=generate with engine=studio");
  }
});

test("the real API checks that a photo is the image it says it is", async ({ request }) => {
  const png = Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), Buffer.alloc(64)]).toString("base64");
  const cases = [
    [`data:image/jpeg;base64,${png}`, "its bytes are not that kind of image"],
    ["data:image/jpeg;base64,@@not-base64@@", "not valid base64"],
    ["https://example.org/photo.jpg", "must be a data URL"],
    [`data:image/svg+xml;base64,${png}`, "must be a data URL of a JPEG, PNG, GIF or WebP image"],
  ];
  for (const [photo, message] of cases) {
    const r = await request.post(JOBS, { data: { name: "My House", engine: "studio", mode: "generate", photo } });
    expect(r.status(), message).toBe(422);
    expect(JSON.stringify(await r.json())).toContain(message);
  }
});
