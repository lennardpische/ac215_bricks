// The building manual's pages and navigation, with the 3D stage replaced (no WebGL in jsdom): the stage records
// what it was asked to frame and the scene which part states each page set.
import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import Manual from "./Manual.jsx";

const calls = vi.hoisted(() => ({ apply: [], frame: [], disposed: 0 }));
vi.mock("../viewer/scene.js", () => ({
  BrickStage: class {
    show() {}
    frame(box) { calls.frame.push(box); }
    snapshot() { return "data:image/png;base64,shot"; }
    dispose() { calls.disposed += 1; }
  },
}));
vi.mock("../viewer/crop.js", () => ({ cropToContent: async url => url }));
vi.mock("../viewer/studio.js", () => ({
  buildManualScene: () => ({ object: {}, box: "whole model", tick() {}, apply: state => calls.apply.push([...state]) }),
}));

const part = (t, c, x0, y) => ({ t, c, x0, z0: 0, y, r: 0, rw: 1, rd: 2, x: x0 + 0.5, z: 1 });

// Base (2 steps), a window sub-build made twice and attached, and a roof.
const model = {
  title: "Tiny Hall",
  description: "A test building.",
  baseplates: [],
  parts: [
    part("brick 1x2", "red", 0, 0), part("brick 1x2", "red", 1, 0), part("plate 1x2", "white", 0, 3),
    part("brick 1x2", "tan", 3, 0), part("brick 1x2", "tan", 5, 0), part("plate 1x2", "black", 0, 4),
  ],
  steps: [
    { parts: [0, 1], group: 1, label: "Walls" },
    { parts: [2], group: 1, label: "Walls" },
    { parts: [3], group: 2, sub: true, label: "Tower" },
    { parts: [3, 4], group: 2, attach: true, count: 2, label: "Tower" },
    { parts: [5], group: 3, label: "Roof" },
  ],
  groups: [{ name: "Main build", size: 0 }, { name: "Walls", size: 3, count: 1 }, { name: "Tower", size: 2, count: 2 },
           { name: "Roof", size: 1, count: 1 }],
};
// pages: 1 cover, 2 Walls chapter, 3 step 1, 4 step 2, 5 Tower chapter, 6 sub step 1, 7 attach (step 3), 8 Roof chapter,
// 9 step 4, 10 parts list

const counter = () => screen.getByText(/^Page/).textContent;
const pageEl = () => document.querySelector(".manual-page");

beforeEach(() => { calls.apply = []; calls.frame = []; calls.disposed = 0; });

describe("Manual", () => {
  it("opens on the cover with the model's numbers", () => {
    render(<Manual model={model} title="Tiny Hall" fileKey="tiny" />);
    expect(counter()).toBe("Page 1 of 10");
    expect(screen.getByRole("heading", { name: "Tiny Hall" })).toBeInTheDocument();
    expect(screen.getByText("A test building.")).toBeInTheDocument();
    expect(screen.getByText("pieces").previousSibling).toHaveTextContent("6");
    expect(screen.getByRole("button", { name: "Previous page" })).toBeDisabled();
    expect(calls.apply.at(-1)).toEqual([2, 2, 2, 2, 2, 2]);      // the whole model, nothing dimmed
  });

  it("turns pages with the buttons and shows each step's parts, with the new ones highlighted", async () => {
    render(<Manual model={model} title="Tiny Hall" />);
    const next = screen.getByRole("button", { name: "Next page" });
    await userEvent.click(next);
    expect(pageEl()).toHaveAttribute("data-kind", "chapter");
    expect(screen.getByText("Chapter 1")).toBeInTheDocument();
    await userEvent.click(next);
    await userEvent.click(next);
    expect(counter()).toBe("Page 4 of 10");
    expect(pageEl()).toHaveAttribute("data-kind", "step");
    const callout = screen.getByRole("list", { name: "Parts for this step" });
    expect(within(callout).getAllByRole("listitem")).toHaveLength(1);
    expect(callout).toHaveTextContent("1×");
    expect(callout).toHaveTextContent("Plate 1 x 2 · White");
    expect(calls.apply.at(-1)).toEqual([1, 1, 2, 0, 0, 0]);      // step 2: earlier dimmed, new highlighted, rest hidden
    await userEvent.click(screen.getByRole("button", { name: "Previous page" }));
    expect(counter()).toBe("Page 3 of 10");
  });

  it("turns pages with the keyboard, and Home / End jump to the ends", () => {
    render(<Manual model={model} title="Tiny Hall" />);
    fireEvent.keyDown(window, { key: "ArrowRight" });
    fireEvent.keyDown(window, { key: "PageDown" });
    expect(counter()).toBe("Page 3 of 10");
    fireEvent.keyDown(window, { key: "ArrowLeft" });
    expect(counter()).toBe("Page 2 of 10");
    fireEvent.keyDown(window, { key: "End" });
    expect(counter()).toBe("Page 10 of 10");
    expect(screen.getByRole("button", { name: "Next page" })).toBeDisabled();
    fireEvent.keyDown(window, { key: "ArrowRight" });            // stays on the last page
    expect(counter()).toBe("Page 10 of 10");
    fireEvent.keyDown(window, { key: "Home" });
    expect(counter()).toBe("Page 1 of 10");
  });

  it("jumps to a chapter, and shows sub-build and attach pages", async () => {
    render(<Manual model={model} title="Tiny Hall" />);
    const goto = screen.getByRole("combobox", { name: "Go to section" });
    expect(within(goto).getAllByRole("option").map(o => o.textContent))
      .toEqual(["Cover", "Walls", "Tower (sub-build)", "Roof", "Parts list"]);
    await userEvent.selectOptions(goto, "Tower (sub-build)");
    expect(counter()).toBe("Page 5 of 10");
    expect(screen.getByText(/built on its own, then attached/)).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(pageEl()).toHaveAttribute("data-kind", "sub");
    expect(screen.getByText("Sub-build")).toHaveTextContent("Tower · make ×2");
    expect(calls.frame.at(-1)).not.toBe("whole model");          // framed on the sub-build
    fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(pageEl()).toHaveAttribute("data-kind", "attach");
    expect(screen.getByText(/Attach the tower sub-builds you made/)).toBeInTheDocument();
    expect(calls.frame.at(-1)).toBe("whole model");              // back to the whole model
    expect(goto).toHaveDisplayValue("Tower (sub-build)");
  });

  it("ends with the parts list, and offers it as a Rebrickable CSV", async () => {
    render(<Manual model={model} title="Tiny Hall" fileKey="tiny" />);
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Go to section" }), "Parts list");
    expect(pageEl()).toHaveAttribute("data-kind", "bom");
    const items = within(screen.getByRole("list", { name: "Parts list" })).getAllByRole("listitem");
    expect(items.map(li => li.textContent)).toEqual([
      "2×Brick 1 x 23004 · Red", "2×Brick 1 x 23004 · Tan", "1×Plate 1 x 23023 · White", "1×Plate 1 x 23023 · Black",
    ]);
    const link = screen.getByRole("link", { name: "Rebrickable CSV" });
    expect(link).toHaveAttribute("download", "tiny-rebrickable.csv");
    const csv = decodeURIComponent(link.getAttribute("href").split(",").slice(1).join(","));
    expect(csv.split("\n")[0]).toBe("Part,Color,Quantity");
    expect(csv).toContain("3004,4,2");
  });

  it("prints the parts list", async () => {
    const print = vi.spyOn(window, "print").mockImplementation(() => {});
    render(<Manual model={model} title="Tiny Hall" />);
    await userEvent.click(screen.getByRole("button", { name: "Print parts list" }));
    expect(print).toHaveBeenCalled();
    expect(document.querySelector(".manual-print")).toHaveTextContent("6 pieces in 4 lots");
    print.mockRestore();
  });

  it("frees the 3D stage when it closes", () => {
    const { unmount } = render(<Manual model={model} title="Tiny Hall" />);
    unmount();
    expect(calls.disposed).toBe(1);
  });

  it("saves the whole manual as a PDF: every page rendered, then the print dialog, then back to the page it was on", async () => {
    const print = vi.spyOn(window, "print").mockImplementation(() => {});
    render(<Manual model={model} title="Tiny Hall" fileKey="tiny" />);
    await userEvent.click(screen.getByRole("button", { name: "Next page" }));
    await userEvent.click(screen.getByRole("button", { name: "Save as PDF" }));
    await vi.waitFor(() => expect(print).toHaveBeenCalledOnce());
    const sheets = document.querySelectorAll(".manual-pdf .pdf-page");
    expect(sheets).toHaveLength(10);
    expect(document.querySelectorAll(".manual-pdf img")).toHaveLength(9);     // every page but the parts list
    expect(sheets[9]).toHaveTextContent("Parts list");
    expect(counter()).toBe("Page 2 of 10");
    window.dispatchEvent(new Event("afterprint"));
    await vi.waitFor(() => expect(document.querySelector(".manual-pdf")).toBeNull());
    print.mockRestore();
  });
});
