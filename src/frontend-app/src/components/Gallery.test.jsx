import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "../api.js";
import Gallery, { buildLink } from "./Gallery.jsx";

vi.mock("../api.js", async importOriginal => ({ ...(await importOriginal()), predict: vi.fn(), getFile: vi.fn() }));
// WebGL is not available in jsdom.
vi.mock("./Viewer.jsx", () => ({ default: ({ message }) => <div data-testid="viewer">{typeof message === "string" ? message : null}</div> }));
vi.mock("../viewer/studio.js", () => ({ buildStudio: () => ({ total: 10, setStep() {}, tick() {} }) }));

const ENTRIES = [
  { key: "taipei", title: "Taipei 101", city: "Taipei", pieces: 4731, score: 80,
    photo: { author: "Someone", licence: "CC BY 4.0", url: "https://commons.wikimedia.org/wiki/File:T.jpg" } },
  { key: "patneff", title: "Pat Neff Hall", city: "Waco, TX", pieces: 4920, score: 85 },
];

describe("Gallery", () => {
  beforeEach(() => {
    window.history.replaceState(null, "", "/gallery");
    api.predict.mockResolvedValue({ files: { model: "/api/outputs/x/model.json" } });
    api.getFile.mockResolvedValue({});
  });

  it("shows a card per landmark with its city and pieces", () => {
    render(<Gallery entries={ENTRIES} />);
    expect(screen.getByRole("button", { name: /Taipei 101.*4,731 pieces/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Pat Neff Hall/ })).toBeInTheDocument();
  });

  it("opens a landmark: the free catalogue build in 3D, the photo slider with its credit, and a link to build it", async () => {
    render(<Gallery entries={ENTRIES} />);
    await userEvent.click(screen.getByRole("button", { name: /Taipei 101/ }));
    const dialog = screen.getByRole("dialog", { name: "Taipei 101" });
    expect(api.predict).toHaveBeenCalledWith({ engine: "studio", building: "taipei" });
    await waitFor(() => expect(api.getFile).toHaveBeenCalledWith("/api/outputs/x/model.json"));
    expect(screen.getByRole("slider", { name: /move the divider/ })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Someone" })).toHaveAttribute("href", ENTRIES[0].photo.url);
    expect(screen.getByRole("link", { name: "Build it step by step" })).toHaveAttribute("href", buildLink("taipei"));
    expect(window.location.search).toBe("?b=taipei");
    expect(dialog).toHaveTextContent("validator score 80/100");
  });

  it("closes with Escape and forgets the open card in the address", async () => {
    render(<Gallery entries={ENTRIES} />);
    await userEvent.click(screen.getByRole("button", { name: /Pat Neff Hall/ }));
    expect(screen.queryByRole("slider")).not.toBeInTheDocument();          // no photo: the LEGO render alone
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(window.location.search).toBe("");
  });

  it("opens the card named in the address", () => {
    window.history.replaceState(null, "", "/gallery?b=taipei");
    render(<Gallery entries={ENTRIES} />);
    expect(screen.getByRole("dialog", { name: "Taipei 101" })).toBeInTheDocument();
  });

  it("says so when the 3D model cannot load", async () => {
    api.predict.mockRejectedValue(new Error("API down"));
    render(<Gallery entries={ENTRIES} />);
    await userEvent.click(screen.getByRole("button", { name: /Taipei 101/ }));
    expect(await screen.findByText(/Could not load the 3D model: API down/)).toBeInTheDocument();
  });
});
