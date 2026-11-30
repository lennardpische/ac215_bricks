import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import GeneratePanel from "./GeneratePanel.jsx";

function renderPanel(props = {}) {
  const handlers = { onChange: vi.fn(), onGenerate: vi.fn(), onCancel: vi.fn() };
  render(<GeneratePanel enabled reason={null} engines={["studio", "massing"]} name="" engine="studio"
                        generating={false} busy={false} {...handlers} {...props} />);
  return handlers;
}

describe("GeneratePanel", () => {
  it("needs a name before it can generate", () => {
    renderPanel();
    expect(screen.getByRole("button", { name: "Generate" })).toBeDisabled();
  });

  it("passes typing and the engine choice up", async () => {
    const { onChange } = renderPanel();
    await userEvent.type(screen.getByLabelText("Building name"), "L");
    expect(onChange).toHaveBeenLastCalledWith({ name: "L" });
    await userEvent.selectOptions(screen.getByLabelText("Engine"), "massing");
    expect(onChange).toHaveBeenLastCalledWith({ engine: "massing" });
  });

  it("offers only the engines it is given, with readable names", () => {
    renderPanel({ engines: ["studio", "brickspec"] });
    expect([...screen.getByLabelText("Engine").options].map(o => o.textContent))
      .toEqual(["Brick Studio (detailed)", "Fine-tuned student (BrickSpec)"]);
  });

  it("generates on click or Enter", async () => {
    const { onGenerate } = renderPanel({ name: "Lowell House" });
    await userEvent.click(screen.getByRole("button", { name: "Generate" }));
    await userEvent.type(screen.getByLabelText("Building name"), "{Enter}");
    expect(onGenerate).toHaveBeenCalledTimes(2);
  });

  it("does not generate a name of only spaces", () => {
    renderPanel({ name: "   " });
    expect(screen.getByRole("button", { name: "Generate" })).toBeDisabled();
  });

  it("offers Cancel while its generation runs", async () => {
    const { onCancel } = renderPanel({ name: "Lowell House", generating: true, busy: true });
    expect(screen.queryByRole("button", { name: "Generate" })).not.toBeInTheDocument();
    expect(screen.getByLabelText("Building name")).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onCancel).toHaveBeenCalledOnce();
  });

  it("waits while a catalogue build runs", () => {
    renderPanel({ name: "Lowell House", busy: true });
    expect(screen.getByRole("button", { name: "Generate" })).toBeDisabled();
  });

  it("explains why when generate is off on this API", () => {
    renderPanel({ enabled: false, reason: "set ENABLE_GENERATE=1; it calls a paid LLM", name: "Lowell House" });
    const note = screen.getByRole("note");
    expect(note).toHaveTextContent("Generating is off on this API. The catalogue above still works.");
    expect(note).toHaveTextContent("Why?set ENABLE_GENERATE=1; it calls a paid LLM");   // the reason, folded under "Why?"
    expect(screen.getByRole("button", { name: "Generate" })).toBeDisabled();
    expect(screen.getByLabelText("Building name")).toBeDisabled();
  });
});
