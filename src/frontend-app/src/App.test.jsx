// The page as a whole, with the API client and the 3D parts replaced: what the user sees while connecting,
// building, and when something goes wrong.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "./api.js";
import App from "./App.jsx";
import { health, models, result } from "./test/fixtures.js";

vi.mock("./api.js", async importOriginal => ({
  ...(await importOriginal()),
  getHealth: vi.fn(), getModels: vi.fn(), predict: vi.fn(), getFile: vi.fn(),
}));
// WebGL is not available in jsdom: the viewer shows its message only, the player and scene builder are stubs.
vi.mock("./components/Viewer.jsx", () => ({
  default: ({ message }) => <div data-testid="viewer">{message}</div>,
}));
vi.mock("./components/BuildPlayer.jsx", () => ({ default: () => <div data-testid="player" /> }));
vi.mock("./viewer/studio.js", () => ({ buildStudio: () => ({ total: 10, setStep() {}, tick() {} }) }));
vi.mock("./viewer/massing.js", () => ({ massingToStudio: json => json }));

const studioResult = () => result({ engine: "studio", key: "harvard-hall", name: "Harvard Hall", dropped_cells: null });

beforeEach(() => {
  api.getHealth.mockResolvedValue(health());
  api.getModels.mockResolvedValue(models());
  api.getFile.mockResolvedValue({ parts: [], steps: [] });
  window.history.replaceState(null, "", "/");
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
    expect(await screen.findByRole("alert")).toHaveTextContent('studio building "nowhere", which this API does not have');
    expect(api.predict).not.toHaveBeenCalled();
  });
});
