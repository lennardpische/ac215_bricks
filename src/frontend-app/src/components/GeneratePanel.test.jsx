import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import GeneratePanel from "./GeneratePanel.jsx";

const BOTH = [{ key: "claude", available: true }, { key: "qwen-rag", available: true }];
const NO_QWEN = [{ key: "claude", available: true }, { key: "qwen-rag", available: false, reason: "Not running on this deployment yet." }];

function renderPanel(props = {}) {
  const handlers = { onChange: vi.fn(), onGenerate: vi.fn(), onCancel: vi.fn() };
  const { unmount } = render(<GeneratePanel enabled reason={null} generators={BOTH} generator="claude" engines={["studio", "massing"]}
                        name="" engine="studio" generating={false} busy={false} {...handlers} {...props} />);
  return { ...handlers, unmount };
}

describe("GeneratePanel", () => {
  it("needs a name before it can generate", () => {
    renderPanel();
    expect(screen.getByRole("button", { name: "Generate" })).toBeDisabled();
  });

  it("offers Claude and Qwen + RAG, each with a one-line description", () => {
    renderPanel();
    const claude = screen.getByRole("radio", { name: /Claude/ });
    const qwen = screen.getByRole("radio", { name: /Qwen \+ RAG/ });
    expect(claude).toBeChecked();
    expect(qwen).not.toBeChecked();
    expect(claude.closest("label")).toHaveTextContent("Detailed Model Designs");
    expect(qwen.closest("label")).toHaveTextContent("fine-tuned (LoRA) model");
  });

  it("passes the choice of generator up", async () => {
    const { onChange } = renderPanel();
    await userEvent.click(screen.getByRole("radio", { name: /Qwen \+ RAG/ }));
    expect(onChange).toHaveBeenLastCalledWith({ generator: "qwen-rag" });
  });

  it("warns, when Qwen is chosen, that it suits one compact building and not complexes", () => {
    renderPanel({ generator: "qwen-rag" });
    expect(screen.getByRole("note")).toHaveTextContent(/one compact, standalone building/);
    expect(screen.getByRole("note")).toHaveTextContent(/use Claude for those/);
  });

  it("does not show the Qwen warning for Claude, or when Qwen is not running", () => {
    const { unmount } = renderPanel({ generator: "claude" });
    expect(screen.queryByText(/Keep it simple for Qwen/)).not.toBeInTheDocument();
    unmount();
    renderPanel({ generators: NO_QWEN, generator: "qwen-rag" });
    expect(screen.queryByText(/Keep it simple for Qwen/)).not.toBeInTheDocument();
  });

  it("shows Qwen as unavailable, with why, when its server is not running", () => {
    renderPanel({ generators: NO_QWEN });
    const qwen = screen.getByRole("radio", { name: /Qwen \+ RAG/ });
    expect(qwen).toBeDisabled();
    expect(qwen.closest("label")).toHaveTextContent("Not running on this deployment yet.");
  });

  it("lets Claude pick an engine; Qwen has only its own", () => {
    const { unmount } = renderPanel();
    expect([...screen.getByLabelText("Engine").options].map(o => o.textContent))
      .toEqual(["Brick Studio (detailed)", "Massing (Model 0)"]);
    unmount();
    renderPanel({ generator: "qwen-rag" });
    expect(screen.queryByLabelText("Engine")).not.toBeInTheDocument();
  });

  it("passes typing and the engine choice up", async () => {
    const { onChange } = renderPanel();
    await userEvent.type(screen.getByLabelText("Building name"), "L");
    expect(onChange).toHaveBeenLastCalledWith({ name: "L" });
    await userEvent.selectOptions(screen.getByLabelText("Engine"), "massing");
    expect(onChange).toHaveBeenLastCalledWith({ engine: "massing" });
  });

  it("generates on click or Enter", async () => {
    const { onGenerate } = renderPanel({ name: "Lowell House" });
    await userEvent.click(screen.getByRole("button", { name: "Generate" }));
    await userEvent.type(screen.getByLabelText("Building name"), "{Enter}");
    expect(onGenerate).toHaveBeenCalledTimes(2);
  });

  it("does not generate a name of only spaces, or with an unavailable generator", () => {
    const { unmount } = renderPanel({ name: "   " });
    expect(screen.getByRole("button", { name: "Generate" })).toBeDisabled();
    unmount();
    renderPanel({ name: "Lowell House", generators: NO_QWEN, generator: "qwen-rag" });
    expect(screen.getByRole("button", { name: "Generate" })).toBeDisabled();
  });

  it("shows the day's count for the chosen generator", () => {
    renderPanel({ quotas: { "qwen-rag": { max: 10, left: 7, globalMax: null, globalLeft: null, exhausted: null, resetAt: null } },
                  generator: "qwen-rag" });
    expect(screen.getByText(/builds left/)).toHaveTextContent("7 of 10 Qwen + RAG builds left today.");
  });

  it("stops Claude when its builds are used up, and offers Qwen + RAG instead", async () => {
    const usedUp = { max: 3, left: 0, globalMax: 100, globalLeft: 50, exhausted: "user", resetAt: null };
    const { onChange } = renderPanel({ name: "Lowell House", quotas: { claude: usedUp } });
    expect(screen.getByRole("button", { name: "Generate" })).toBeDisabled();
    expect(screen.queryByText(/builds left/)).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Engine")).not.toBeInTheDocument();   // nothing to choose for a used-up generator
    expect(screen.getByRole("note", { name: "Daily limit" })).toHaveTextContent("You've used today's 3 Claude builds.");
    await userEvent.click(screen.getByRole("button", { name: "Use Qwen + RAG" }));
    expect(onChange).toHaveBeenLastCalledWith({ generator: "qwen-rag" });
  });

  it("offers no switch when the other generator is not running", () => {
    const usedUp = { max: 3, left: 0, globalMax: 100, globalLeft: 50, exhausted: "user", resetAt: null };
    renderPanel({ quotas: { claude: usedUp }, generators: NO_QWEN });
    expect(screen.queryByRole("button", { name: /Use/ })).not.toBeInTheDocument();
  });

  it("offers Cancel while its generation runs", async () => {
    const { onCancel } = renderPanel({ name: "Lowell House", generating: true, busy: true });
    expect(screen.queryByRole("button", { name: "Generate" })).not.toBeInTheDocument();
    expect(screen.getByLabelText("Building name")).toBeDisabled();
    expect(screen.getByRole("radio", { name: /Qwen/ })).toBeDisabled();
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
    expect(note).toHaveTextContent("Why?set ENABLE_GENERATE=1; it calls a paid LLM");
    expect(screen.getByRole("button", { name: "Generate" })).toBeDisabled();
    expect(screen.getByLabelText("Building name")).toBeDisabled();
  });
});

describe("GeneratePanel photo", () => {
  const file = new File(["jpeg bytes"], "mather.jpg", { type: "image/jpeg" });

  it("offers a photo for Claude, shrinks it and passes it up", async () => {
    const shrink = vi.fn().mockResolvedValue("data:image/jpeg;base64,AAAA");
    const { onChange } = renderPanel({ shrink });
    await userEvent.upload(screen.getByLabelText(/Your photo/), file);
    expect(shrink).toHaveBeenCalledWith(file);
    expect(onChange).toHaveBeenLastCalledWith({ photo: { url: "data:image/jpeg;base64,AAAA", name: "mather.jpg" } });
  });

  it("shows the chosen photo, hides the engine choice (a photo means Brick Studio) and can remove it", async () => {
    const { onChange } = renderPanel({ photo: { url: "data:image/jpeg;base64,AAAA", name: "mather.jpg" } });
    expect(screen.getByRole("img", { name: /Your photo/ })).toBeInTheDocument();
    expect(screen.queryByLabelText("Engine")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Remove" }));
    expect(onChange).toHaveBeenLastCalledWith({ photo: null });
  });

  it("says why a photo could not be used", async () => {
    const shrink = vi.fn().mockRejectedValue(new Error("That file is not an image."));
    const { onChange } = renderPanel({ shrink });
    await userEvent.upload(screen.getByLabelText(/Your photo/), file);
    expect(await screen.findByRole("alert")).toHaveTextContent("not an image");
    expect(onChange).not.toHaveBeenCalled();
  });

  it("offers no photo for Qwen, which reads text only", () => {
    renderPanel({ generator: "qwen-rag" });
    expect(screen.queryByLabelText(/Your photo/)).not.toBeInTheDocument();
  });
});
