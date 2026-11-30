// Screenshots and demo-GIF frames of the running app, for docs/milestone4/screenshots/.
// Bring the stack up first (make up), then from src/frontend-app:
//
//   node scripts/capture-docs.mjs ../../docs/milestone4/screenshots
//   uv run --with pillow python scripts/frames-to-gif.py ../../docs/milestone4/screenshots/frames ../../docs/milestone4/screenshots/m4-demo.gif
//
// Everything shown is the real app on the real API, except the "API unreachable" shot, where the browser's
// requests to the API are refused (what an unreachable API looks like to the page).
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "@playwright/test";

const out = process.argv[2] ?? "screenshots";
const frames = join(out, "frames");
mkdirSync(frames, { recursive: true });
const APP = process.env.E2E_BASE_URL ?? "http://localhost:3000";
const API = process.env.E2E_API_URL ?? "http://localhost:8000";
const VIEW = { width: 1400, height: 900 };
const STUDIO = "harvard-hall";

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: VIEW });
const shot = name => page.screenshot({ path: join(out, name) }).then(() => console.log("wrote", name));
const online = () => page.getByText("API online").waitFor();
const steps = async () => Number(await page.locator(".viewer").getAttribute("data-steps"));
const ready = () => page.locator('.viewer:not([data-steps=""])').waitFor({ timeout: 120_000 });
const settle = ms => page.waitForTimeout(ms);
const catalogue = () => page.getByRole("form", { name: "Build from the catalogue" });

// 1. The start page: the catalogue picker and the Generate panel.
await page.goto(APP);
await online();
await shot("m4-01-start.png");

// 2. A build in progress: a massing compile at a budget nobody has asked for yet, so it is not cached.
await catalogue().getByLabel("Engine").selectOption("massing");
await catalogue().getByLabel("Landmark").selectOption("washington");
await catalogue().getByLabel("Piece budget").fill(String(4000 + Math.floor(Math.random() * 900) * 10));
await catalogue().getByRole("button", { name: "Build" }).click();
await page.getByRole("status").waitFor();
await shot("m4-02-building.png");
await ready();

// 3. A Brick Studio landmark, finished, with the validator's verdict.
await page.goto(`${APP}/?engine=studio&building=${STUDIO}`);
await ready();
await settle(1500);
await shot("m4-03-studio-finished.png");

// 4. The same landmark part-way through its build.
const total = await steps();
await page.goto(`${APP}/?engine=studio&building=${STUDIO}&step=${Math.round(total * 0.45)}`);
await ready();
await settle(1500);
await shot("m4-04-build-player.png");

// 5. A link to a building this API does not have.
await page.goto(`${APP}/?engine=studio&building=atlantis`);
await page.getByRole("alert").waitFor();
await shot("m4-05-unknown-building.png");

// 6. The API unreachable.
await page.route(`${API}/**`, route => route.abort("connectionrefused"));
await page.goto(APP);
await page.getByRole("heading", { name: "Can't reach the API" }).waitFor();
await shot("m4-06-api-unreachable.png");
await page.unroute(`${API}/**`);

// 7. Demo frames: pick, build, then play the build from the start at 64 steps a second.
let n = 0;
const frame = () => page.screenshot({ path: join(frames, `${String(n++).padStart(4, "0")}.png`) });
const hold = async (count, ms = 120) => { for (let i = 0; i < count; i++) { await frame(); await settle(ms); } };
await page.goto(APP);
await online();
await hold(6);
await catalogue().getByLabel("Landmark").selectOption(STUDIO);
await hold(5);
await catalogue().getByRole("button", { name: "Build" }).click();
await hold(4);
await ready();
await settle(800);
await hold(10);
await page.getByRole("button", { name: "Start" }).click();
await page.getByLabel("Speed").selectOption("64");
await hold(3);
await page.getByRole("button", { name: "Play" }).click();
const playing = page.getByRole("button", { name: "Pause" });
while (await playing.count()) await frame();          // as fast as screenshots come, until the build finishes
await hold(12);
console.log(`wrote ${n} frames to ${frames}`);

await browser.close();
