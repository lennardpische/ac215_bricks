// The page as a whole, with the API client and the 3D parts replaced: what the user sees while connecting,
// building, and when something goes wrong.
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "./api.js";
import App from "./App.jsx";
import { health, models, result } from "./test/fixtures.js";

vi.mock("./api.js", async importOriginal => ({
  ...(await importOriginal()),
  getHealth: vi.fn(), getModels: vi.fn(), predict: vi.fn(), getFile: vi.fn(), generate: vi.fn(), getLimits: vi.fn(),
}));
// jsdom cannot decode images: the photo arrives already shrunk.
vi.mock("./photo.js", () => ({ shrinkPhoto: vi.fn().mockResolvedValue("data:image/jpeg;base64,AAAA") }));
// WebGL is not available in jsdom: the viewer shows its message only, the player and scene builder are stubs.
vi.mock("./components/Viewer.jsx", () => ({
  default: ({ message }) => <div data-testid="viewer">{message}</div>,
}));
vi.mock("./components/BuildPlayer.jsx", () => ({ default: () => <div data-testid="player" /> }));
vi.mock("./components/Manual.jsx", () => ({
  default: ({ title, fileKey }) => <div data-testid="manual">{title} manual ({fileKey})</div>,
}));
vi.mock("./viewer/studio.js", () => ({ buildStudio: () => ({ total: 10, setStep() {}, tick() {} }) }));
vi.mock("./viewer/massing.js", () => ({ massingToStudio: json => json }));

const studioResult = () => result({ engine: "studio", key: "harvard-hall", name: "Harvard Hall", dropped_cells: null });

beforeEach(() => {
  api.getHealth.mockResolvedValue(health());
  api.getModels.mockResolvedValue(models());
  api.getFile.mockResolvedValue({ parts: [], steps: [] });
  api.getLimits.mockResolvedValue(null);
  window.history.replaceState(null, "", "/");
  localStorage.clear();   // "Your builds" starts empty in every test
});
afterEach(() => vi.clearAllMocks());

async function chooseAndBuild(building = "harvard-hall") {
  await userEvent.selectOptions(await screen.findByLabelText("Landmark"), building);
  await userEvent.click(screen.getByRole("button", { name: "Build" }));
}

describe("App", () => {
  it("connects, then asks the user to pick a building", async () => {
    render(<App />);
    expect(screen.getByRole("status")).toHaveTextContent("Connecting to the API…");
    expect(await screen.findByText("API online")).toBeInTheDocument();
    expect(screen.getByTestId("viewer")).toHaveTextContent("Pick a building and press Build");
  });

  it("shows why the API can't be reached, and retries", async () => {
    api.getHealth.mockRejectedValueOnce(new api.ApiError("Cannot reach the API at http://localhost:8000 (Failed to fetch)", 0));
    render(<App />);
    expect(await screen.findByText(/Cannot reach the API at http:\/\/localhost:8000/)).toBeInTheDocument();
    expect(screen.getByText("API unreachable")).toBeInTheDocument();
    expect(screen.queryByLabelText("Landmark")).not.toBeInTheDocument();
    expect(screen.queryByTestId("viewer")).not.toBeInTheDocument();   // no empty 3D panel under the message

    await userEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByLabelText("Landmark")).toBeInTheDocument();
    expect(screen.queryByText(/Cannot reach the API/)).not.toBeInTheDocument();
  });

  it("says what to do while the API is down, and that it is retrying", async () => {
    api.getHealth.mockRejectedValueOnce(new api.ApiError("Cannot reach the API", 0));
    render(<App />);
    expect(await screen.findByRole("heading", { name: "Can't reach the API" })).toBeInTheDocument();
    expect(screen.getByText("make up")).toBeInTheDocument();
    let answer;
    api.getHealth.mockReturnValueOnce(new Promise(resolve => { answer = resolve; }));
    await userEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(screen.getByRole("button", { name: "Retrying…" })).toBeDisabled();
    answer(health());
    expect(await screen.findByLabelText("Landmark")).toBeInTheDocument();
  });

  it("explains an API with nothing to build instead of an empty form", async () => {
    const m = models();
    m.engines.studio = { available: false, reason: "the installed compiler has no --engine studio", programs: [] };
    m.engines.massing.programs = [];
    api.getModels.mockResolvedValue(m);
    render(<App />);
    expect(await screen.findByRole("heading", { name: "Nothing to build" })).toBeInTheDocument();
    expect(screen.getByText("studio: the installed compiler has no --engine studio")).toBeInTheDocument();
    expect(screen.getByText("massing: no buildings in its catalogue")).toBeInTheDocument();
    expect(screen.queryByLabelText("Landmark")).not.toBeInTheDocument();
  });

  it("builds the chosen building and shows its summary and player", async () => {
    api.predict.mockResolvedValue(studioResult());
    render(<App />);
    await chooseAndBuild();
    expect(await screen.findByRole("heading", { name: "Harvard Hall" })).toBeInTheDocument();
    expect(screen.getByText("Valid: buildable")).toBeInTheDocument();
    expect(screen.getByTestId("player")).toBeInTheDocument();
    expect(api.predict).toHaveBeenCalledWith({ engine: "studio", building: "harvard-hall" });
    expect(api.getFile).toHaveBeenCalledWith(studioResult().files.model);
  });

  it("switches between the 3D model and its building manual, and a new build opens on the model", async () => {
    api.predict.mockResolvedValue(studioResult());
    render(<App />);
    expect(screen.queryByRole("button", { name: "Building manual" })).not.toBeInTheDocument();
    await chooseAndBuild();
    await screen.findByRole("heading", { name: "Harvard Hall" });
    const tab = screen.getByRole("button", { name: "Building manual" });
    expect(tab).toHaveAttribute("aria-pressed", "false");
    await userEvent.click(tab);
    expect(await screen.findByTestId("manual")).toHaveTextContent("Harvard Hall manual (harvard-hall)");
    expect(tab).toHaveAttribute("aria-pressed", "true");
    expect(screen.queryByTestId("player")).not.toBeInTheDocument();   // its arrow keys belong to the manual now
    expect(screen.getByTestId("viewer").parentElement).not.toBeVisible();

    await userEvent.click(screen.getByRole("button", { name: "3D model" }));
    expect(screen.queryByTestId("manual")).not.toBeInTheDocument();
    expect(screen.getByTestId("player")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Building manual" }));
    await screen.findByTestId("manual");
    await chooseAndBuild("cctv");
    await screen.findByRole("heading", { name: "Harvard Hall" });
    expect(screen.queryByTestId("manual")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "3D model" })).toHaveAttribute("aria-pressed", "true");
  });

  it("sends the piece budget for massing builds only", async () => {
    api.predict.mockResolvedValue(result());
    render(<App />);
    const catalogue = within(await screen.findByRole("form", { name: "Build from the catalogue" }));
    await userEvent.selectOptions(catalogue.getByLabelText("Engine"), "massing");
    await chooseAndBuild("giza");
    await screen.findByRole("heading", { name: "Pyramids of Giza" });
    expect(api.predict).toHaveBeenCalledWith({ engine: "massing", building: "giza", target: 1500 });
  });

  it("shows a failed build's message, request id and compiler log", async () => {
    api.predict.mockRejectedValue(new api.ApiError("compile failed", 500, "Error: wall at z=12 floats", "req-9"));
    render(<App />);
    await chooseAndBuild();
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("compile failed");
    expect(alert).toHaveTextContent("Request id req-9");
    expect(alert).toHaveTextContent("Error: wall at z=12 floats");
    expect(screen.queryByText("Valid: buildable")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Dismiss" }));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("shows the API's answer for a building it does not know", async () => {
    api.predict.mockRejectedValue(new api.ApiError("unknown building 'harvard-hall' for engine studio", 404));
    render(<App />);
    await chooseAndBuild();
    expect(await screen.findByRole("alert")).toHaveTextContent("unknown building 'harvard-hall' for engine studio");
  });

  it("shows the progress message while a build is running", async () => {
    let finish;
    api.predict.mockReturnValue(new Promise(resolve => { finish = resolve; }));
    render(<App />);
    await chooseAndBuild();
    expect(screen.getByRole("status")).toHaveTextContent(/Compiling/);
    expect(screen.getByRole("button", { name: "Building…" })).toBeDisabled();
    finish(studioResult());
    await waitFor(() => expect(screen.getByRole("button", { name: "Build" })).toBeEnabled());
  });

  it("opens a linked build, and says so when the link names an unknown building", async () => {
    window.history.replaceState(null, "", "/?engine=studio&building=nowhere");
    render(<App />);
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Can't open this link");
    expect(alert).toHaveTextContent('studio building "nowhere", which this API does not have');
    expect(api.predict).not.toHaveBeenCalled();
  });

});

describe("App: generating a building", () => {
  const generated = () => result({ engine: "studio", mode: "generate", key: "lowell-house", name: "Lowell House",
                                   run_id: "v1-studio-g-lowell-house-1", program_source: "module.exports = {}" });
  const generateOn = () => api.getModels.mockResolvedValue(models({ modes: { catalogue: true, program: true, generate: true } }));
  const panel = async () => within(await screen.findByRole("form", { name: "Generate a building" }));

  it("is off, with the API's reason, when this deployment has no generator", async () => {
    render(<App />);
    expect((await panel()).getByRole("note")).toHaveTextContent("mode=generate is turned off");
    expect(screen.getByRole("button", { name: "Generate" })).toBeDisabled();
  });

  it("generates a named building, shows each stage, then opens it like a catalogue build", async () => {
    generateOn();
    let report, finish;
    api.generate.mockImplementation((body, { onUpdate }) => {
      report = onUpdate;
      return new Promise(resolve => { finish = resolve; });
    });
    render(<App />);
    const p = await panel();
    await userEvent.type(p.getByLabelText("Building name"), "  Lowell House ");
    await userEvent.click(p.getByRole("button", { name: "Generate" }));

    expect(api.generate).toHaveBeenCalledWith({ name: "Lowell House", engine: "studio" }, expect.anything());
    expect(screen.getByRole("status")).toHaveTextContent("Waiting for a free slot");
    report({ status: "running", stage: "generating", message: "Critique round 2 of 3" });
    expect(await screen.findByRole("status")).toHaveTextContent("Designing Lowell House: the agent is writing a brick program… Critique round 2 of 3");
    report({ status: "running", stage: "compiling" });
    expect(await screen.findByRole("status")).toHaveTextContent("Compiling the program for Lowell House");
    // The catalogue build waits while a generation runs.
    expect(screen.getByRole("button", { name: "Building…" })).toBeDisabled();

    finish(generated());
    expect(await screen.findByRole("heading", { name: "Lowell House" })).toBeInTheDocument();
    expect(screen.getByText("AI agent")).toBeInTheDocument();
    expect(screen.getByText("The agent's program (.js)")).toHaveAttribute("download", "lowell-house.js");
    expect(screen.getByTestId("player")).toBeInTheDocument();
    expect(api.getFile).toHaveBeenCalledWith(generated().files.model);
  });

  it("keeps a generated building in Your builds, and opens it again after a refresh without generating", async () => {
    generateOn();
    api.generate.mockResolvedValue(generated());
    const { unmount } = render(<App />);
    const p = await panel();
    await userEvent.type(p.getByLabelText("Building name"), "Lowell House");
    await userEvent.click(p.getByRole("button", { name: "Generate" }));
    const yours = within(await screen.findByRole("region", { name: "Your builds" }));
    expect(yours.getByRole("button", { name: /Lowell House/ })).toBeInTheDocument();
    unmount();

    // A refresh: a new page, nothing on the stage, the list read back from the browser.
    vi.clearAllMocks();
    api.getHealth.mockResolvedValue(health());
    generateOn();
    api.getFile.mockResolvedValue({ parts: [], steps: [] });
    api.getLimits.mockResolvedValue(null);
    render(<App />);
    const again = within(await screen.findByRole("region", { name: "Your builds" }));
    await userEvent.click(again.getByRole("button", { name: /Lowell House/ }));
    expect(await screen.findByRole("heading", { name: "Lowell House" })).toBeInTheDocument();
    expect(api.getFile).toHaveBeenCalledWith(generated().files.model);
    expect(api.generate).not.toHaveBeenCalled();
    expect(api.predict).not.toHaveBeenCalled();
  });

  it("says so when a saved build's files are gone from the API", async () => {
    localStorage.setItem("brickedup.builds", JSON.stringify([{ ...generated(), savedAt: Date.now() }]));
    api.getFile.mockRejectedValue(new api.ApiError("no such file", 404));
    render(<App />);
    const yours = within(await screen.findByRole("region", { name: "Your builds" }));
    await userEvent.click(yours.getByRole("button", { name: /Lowell House/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Can't open this build (the API keeps builds for 7 days)");
  });

  it("sends the visitor's photo to Claude in Brick Studio, even when massing was picked", async () => {
    generateOn();
    api.generate.mockReturnValue(new Promise(() => {}));
    render(<App />);
    const p = await panel();
    await userEvent.selectOptions(p.getByLabelText("Engine"), "massing");
    await userEvent.type(p.getByLabelText("Building name"), "Mather House");
    await userEvent.upload(p.getByLabelText(/Your photo/), new File(["x"], "mather.jpg", { type: "image/jpeg" }));
    await userEvent.click(p.getByRole("button", { name: "Generate" }));
    expect(api.generate).toHaveBeenCalledWith(
      { name: "Mather House", engine: "studio", photo: "data:image/jpeg;base64,AAAA" }, expect.anything());
  });

  it("cancels: the job is aborted and no error is shown", async () => {
    generateOn();
    let signal;
    api.generate.mockImplementation((body, options) => {
      signal = options.signal;
      return new Promise((_, reject) => signal.addEventListener("abort", () =>
        reject(Object.assign(new Error("Generation cancelled"), { name: "AbortError" }))));
    });
    render(<App />);
    const p = await panel();
    await userEvent.type(p.getByLabelText("Building name"), "Lowell House");
    await userEvent.click(p.getByRole("button", { name: "Generate" }));
    await userEvent.click(p.getByRole("button", { name: "Cancel" }));
    expect(signal.aborted).toBe(true);
    expect(await p.findByRole("button", { name: "Generate" })).toBeEnabled();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("shows a failed generation's message and log", async () => {
    generateOn();
    api.generate.mockRejectedValue(new api.ApiError("generator exited with 1", 502, "anthropic: overloaded"));
    render(<App />);
    const p = await panel();
    await userEvent.type(p.getByLabelText("Building name"), "Lowell House");
    await userEvent.click(p.getByRole("button", { name: "Generate" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Generation failed");
    expect(alert).toHaveTextContent("generator exited with 1");
    expect(alert).toHaveTextContent("anthropic: overloaded");
  });

  const limitsWith = (claudeUsed, qwenUsed = 0) => ({
    day: "2026-12-10", reset_at: "2026-12-11T00:00:00Z", retry_after_s: 3600,
    generators: {
      claude: { label: "Claude", limit: 3, used: claudeUsed, remaining: 3 - claudeUsed, global: { limit: 100, used: 10, remaining: 90 } },
      qwen: { label: "Qwen", limit: 10, used: qwenUsed, remaining: 10 - qwenUsed, global: { limit: 1000, used: 0, remaining: 1000 } },
    },
  });

  it("says how many builds are left today, and counts down after each generation", async () => {
    generateOn();
    api.getLimits.mockResolvedValueOnce(limitsWith(1)).mockResolvedValueOnce(limitsWith(2));
    api.generate.mockResolvedValue(generated());
    render(<App />);
    const p = await panel();
    expect(await p.findByText(/builds left/)).toHaveTextContent("2 of 3 Claude builds left today.");
    await userEvent.type(p.getByLabelText("Building name"), "Lowell House");
    await userEvent.click(p.getByRole("button", { name: "Generate" }));
    await waitFor(() => expect(p.getByText(/builds left/)).toHaveTextContent("1 of 3 Claude builds left today."));
    expect(api.getLimits).toHaveBeenCalledTimes(2);
  });

  it("does not ask for limits when generating is off, and shows no count when the API has none", async () => {
    render(<App />);
    await panel();
    expect(api.getLimits).not.toHaveBeenCalled();
    cleanup();
    generateOn();
    render(<App />);
    await panel();
    await waitFor(() => expect(api.getLimits).toHaveBeenCalled());
    expect(screen.queryByText(/builds left/)).not.toBeInTheDocument();
  });

  const tooMany = (message, extra) => Object.assign(new api.ApiError(message, 429), extra);

  it("when Claude's builds run out mid-day, says so in the panel and switches to Qwen + RAG", async () => {
    generateOn();
    api.getHealth.mockResolvedValue(health({ engines: { massing: true, studio: true, brickspec: true } }));
    api.getLimits.mockResolvedValueOnce(limitsWith(2)).mockResolvedValue(limitsWith(3));
    api.generate.mockRejectedValueOnce(tooMany("Daily limit reached for claude", {
      limit: { generator: "claude", scope: "user", max: 3, used: 3, remaining: 0, resetAt: "2026-12-11T00:00:00Z" },
      retryAfter: 3600,
    }));
    render(<App />);
    const p = await panel();
    await p.findByText(/builds left/);
    await waitFor(() => expect(p.getByRole("radio", { name: /Qwen \+ RAG/ })).toBeEnabled());
    await userEvent.type(p.getByLabelText("Building name"), "Lowell House");
    await userEvent.click(p.getByRole("button", { name: "Generate" }));

    const notice = await p.findByRole("note", { name: "Daily limit" });
    expect(notice).toHaveTextContent("You've used today's 3 Claude builds.");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();   // the panel says it; no second error box
    expect(p.getByRole("button", { name: "Generate" })).toBeDisabled();

    api.generate.mockResolvedValue(generated());
    await userEvent.click(p.getByRole("button", { name: "Use Qwen + RAG" }));
    expect(p.getByRole("radio", { name: /Qwen \+ RAG/ })).toBeChecked();
    expect(p.getByText(/builds left/)).toHaveTextContent("10 of 10 Qwen + RAG builds left today.");
    await userEvent.click(p.getByRole("button", { name: "Generate" }));
    expect(api.generate).toHaveBeenLastCalledWith({ name: "Lowell House", engine: "brickspec" }, expect.anything());
  });

  it("says the API is busy, and for how long, when the job queue is full", async () => {
    generateOn();
    api.generate.mockRejectedValueOnce(tooMany("The job queue is full.", { retryAfter: 30 }));
    render(<App />);
    const p = await panel();
    await userEvent.type(p.getByLabelText("Building name"), "Lowell House");
    await userEvent.click(p.getByRole("button", { name: "Generate" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Too busy right now");
    expect(alert).toHaveTextContent("The job queue is full. Try again in about 30 seconds.");
    expect(p.queryByRole("note", { name: "Daily limit" })).not.toBeInTheDocument();
  });

  it("offers Qwen + RAG only when the API has its engine, and sends it as brickspec", async () => {
    generateOn();
    api.generate.mockResolvedValue(generated());
    const { unmount } = render(<App />);
    expect((await panel()).getByRole("radio", { name: /Qwen \+ RAG/ })).toBeDisabled();
    unmount();

    api.getHealth.mockResolvedValue(health({ engines: { massing: true, studio: true, brickspec: true } }));
    render(<App />);
    const p = await panel();
    await waitFor(() => expect(p.getByRole("radio", { name: /Qwen \+ RAG/ })).toBeEnabled());
    expect([...p.getByLabelText("Engine").options].map(o => o.value)).toEqual(["studio", "massing"]);
    await userEvent.click(p.getByRole("radio", { name: /Qwen \+ RAG/ }));
    expect(p.queryByLabelText("Engine")).not.toBeInTheDocument();
    await userEvent.type(p.getByLabelText("Building name"), "Lowell House");
    await userEvent.click(p.getByRole("button", { name: "Generate" }));
    expect(api.generate).toHaveBeenCalledWith({ name: "Lowell House", engine: "brickspec" }, expect.anything());
  });
});

