import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { models } from "../test/fixtures.js";
import Picker from "./Picker.jsx";

function renderPicker(props = {}) {
  const onChange = vi.fn();
  const onBuild = vi.fn();
  render(<Picker models={models()} engine="studio" building="" target={1500} busy={false}
                 onChange={onChange} onBuild={onBuild} {...props} />);
  return { onChange, onBuild };
}

const optionTexts = select => [...select.options].map(o => o.textContent);

describe("Picker", () => {
  it("lists the available engines with studio first", () => {
    renderPicker();
    expect(optionTexts(screen.getByLabelText("Engine"))).toEqual(["Brick Studio (detailed)", "Massing (Model 0)"]);
  });

  it("hides an engine this deployment does not have", () => {
    const m = models();
    m.engines.studio = { available: false, reason: "no --engine studio", programs: [] };
    render(<Picker models={m} engine="massing" building="" target={1500} onChange={() => {}} onBuild={() => {}} />);
    expect(optionTexts(screen.getByLabelText("Engine"))).toEqual(["Massing (Model 0)"]);
  });

  it("lists the chosen engine's buildings, with the city when known", () => {
    renderPicker();
    expect(optionTexts(screen.getByLabelText("Landmark"))).toEqual(
      ["Choose a building…", "Harvard Hall (Cambridge)", "CCTV Headquarters"]);
  });

  it("says so when the chosen engine has no buildings", () => {
    const m = models();
    m.engines.studio.programs = [];
    render(<Picker models={m} engine="studio" building="" target={1500} onChange={() => {}} onBuild={() => {}} />);
    expect(screen.getByText("This API has no Brick Studio (detailed) buildings.")).toBeInTheDocument();
  });

  it("switching engine clears the building", async () => {
    const { onChange } = renderPicker({ building: "harvard-hall" });
    await userEvent.selectOptions(screen.getByLabelText("Engine"), "massing");
    expect(onChange).toHaveBeenCalledWith({ engine: "massing", building: "" });
  });

  it("asks for a piece budget only for massing", () => {
    renderPicker();
    expect(screen.queryByLabelText("Piece budget")).not.toBeInTheDocument();
    screen.getByRole("button", { name: "Build" });   // still rendered
  });

  it("passes a new piece budget up as a number", async () => {
    const { onChange } = renderPicker({ engine: "massing", building: "giza" });
    const budget = screen.getByLabelText("Piece budget");
    expect(budget).toHaveAttribute("min", "60");
    expect(budget).toHaveAttribute("max", "20000");
    await userEvent.type(budget, "0");
    expect(onChange).toHaveBeenLastCalledWith({ target: 15000 });
  });

  it("can't build until a building is chosen", () => {
    renderPicker();
    expect(screen.getByRole("button", { name: "Build" })).toBeDisabled();
  });

  it("builds on click", async () => {
    const { onBuild } = renderPicker({ building: "harvard-hall" });
    await userEvent.click(screen.getByRole("button", { name: "Build" }));
    expect(onBuild).toHaveBeenCalledOnce();
  });

  it("shows that a build is running and blocks another", () => {
    renderPicker({ building: "harvard-hall", busy: true });
    expect(screen.getByRole("button", { name: "Building…" })).toBeDisabled();
  });
});
