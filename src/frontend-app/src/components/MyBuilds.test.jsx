import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import MyBuilds from "./MyBuilds.jsx";

const NOW = 10_000_000;
const builds = [
  { run_id: "r1", key: "lowell-house", name: "Lowell House 1:277", engine: "brickspec", score: 92, pieces: 1498, savedAt: NOW - 5 * 60000, files: { model: "/m1" } },
  { run_id: "r2", key: "widener", name: "Widener Library", engine: "studio", score: 88, pieces: 4210, savedAt: NOW - 3 * 3600000, files: { model: "/m2" } },
];

describe("MyBuilds", () => {
  it("shows nothing until there is a build", () => {
    const { container } = render(<MyBuilds builds={[]} onOpen={() => {}} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("lists each build with who designed it, its score, pieces and age, and opens one on click", async () => {
    const onOpen = vi.fn();
    render(<MyBuilds builds={builds} onOpen={onOpen} now={NOW} />);
    const first = screen.getByRole("button", { name: /Lowell House/ });
    expect(first).toHaveTextContent("Qwen + RAG · 92/100 · 1,498 pieces · 5 min ago");
    expect(first).not.toHaveTextContent("1:277");
    expect(screen.getByRole("button", { name: /Widener Library/ })).toHaveTextContent("Claude · 88/100 · 4,210 pieces · 3 h ago");
    await userEvent.click(first);
    expect(onOpen).toHaveBeenCalledWith(builds[0]);
  });

  it("can't open one while something else is building", () => {
    render(<MyBuilds builds={builds} onOpen={() => {}} busy now={NOW} />);
    for (const b of screen.getAllByRole("button")) expect(b).toBeDisabled();
  });
});
