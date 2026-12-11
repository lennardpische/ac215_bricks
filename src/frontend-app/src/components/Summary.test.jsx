import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { result } from "../test/fixtures.js";
import Summary from "./Summary.jsx";

// The value shown next to a label in the validator's list.
const row = label => screen.getByText(label, { selector: "dt" }).nextElementSibling.textContent;

describe("Summary", () => {
  it("shows the score and that the model is buildable", () => {
    render(<Summary result={result()} />);
    expect(screen.getByText("95")).toBeInTheDocument();
    expect(screen.getByText("Valid: buildable")).toHaveClass("ok");
  });

  it("shows an invalid model with its errors and warnings", () => {
    const r = result({ valid: false });
    r.validation = { ...r.validation, valid: false, score: 40, floating: 12,
                     errors: ["12 floating parts"], warnings: ["3 weak joints"] };
    render(<Summary result={r} />);
    expect(screen.getByText("Invalid")).toHaveClass("bad");
    expect(row("Floating parts")).toBe("12");
    expect(screen.getByText("12 floating parts")).toHaveClass("bad");
    expect(screen.getByText("3 weak joints")).toBeInTheDocument();
  });

  it("lists pieces, scale and the checks", () => {
    render(<Summary result={result()} />);
    expect(row("Pieces")).toBe((1487).toLocaleString());
    expect(row("Scale")).toBe("1:650");
    expect(row("Collisions")).toBe("0");
    expect(row("Weak joints")).toBe("3");
  });

  it("shows dropped cells for massing only", () => {
    const { unmount } = render(<Summary result={result({ dropped_cells: 7 })} />);
    expect(row("Dropped cells")).toBe("7");
    unmount();
    render(<Summary result={result({ engine: "studio", dropped_cells: null })} />);
    expect(screen.queryByText("Dropped cells")).not.toBeInTheDocument();
  });

  it("links the model's files through the API", () => {
    render(<Summary result={result()} />);
    const downloads = within(screen.getByText("LDraw model (.ldr)").parentElement);
    expect(downloads.getByText("LDraw model (.ldr)").getAttribute("href")).toMatch(/\/outputs\/v1-massing-giza-t1500-v0\/model\.ldr$/);
    expect(downloads.getByText("Parts list (.csv)").getAttribute("href")).toMatch(/parts\.csv$/);
  });

  it("offers a render only when the 3D view can give one", async () => {
    const { unmount } = render(<Summary result={result()} />);
    expect(screen.queryByText(/Render of this view/)).not.toBeInTheDocument();
    unmount();
    const onRender = vi.fn();
    render(<Summary result={result()} onRender={onRender} />);
    await userEvent.click(screen.getByText("Render of this view (.png)"));
    expect(onRender).toHaveBeenCalledOnce();
  });

  it("says whether the result was compiled or came from the cache", () => {
    const { unmount } = render(<Summary result={result()} />);
    expect(screen.getByText(/Compiled in 2\.3 s · run v1-massing-giza-t1500-v0/)).toBeInTheDocument();
    unmount();
    render(<Summary result={result({ cached: true })} />);
    expect(screen.getByText(/Cached result/)).toBeInTheDocument();
  });

  it("offers the instruction manual when the 3D model is there", async () => {
    const onManual = vi.fn();
    const { rerender } = render(<Summary result={result()} />);
    expect(screen.queryByRole("button", { name: "Instructions (PDF)" })).toBeNull();
    rerender(<Summary result={result()} onManual={onManual} />);
    await userEvent.click(screen.getByRole("button", { name: "Instructions (PDF)" }));
    expect(onManual).toHaveBeenCalledOnce();
  });
});
