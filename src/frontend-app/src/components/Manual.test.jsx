import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import Manual from "./Manual.jsx";

const manual = {
  name: "Harvard Hall", pieces: 9453, score: 89, cover: "data:image/png;base64,AAAA",
  pages: [
    { n: 1, name: "Base", image: "data:image/png;base64,BBBB", parts: [{ type: "3001", colour: "red", count: 4 }] },
    { n: 2, name: "Walls", image: "data:image/png;base64,CCCC", parts: [{ type: "3004", colour: "white", count: 2 }] },
  ],
  inventory: [{ type: "3001", colour: "red", count: 4 }, { type: "3004", colour: "white", count: 2 }],
};

describe("Manual", () => {
  it("has a cover, one page per section with its render and parts, and the inventory", () => {
    render(<Manual manual={manual} />);
    expect(screen.getByRole("heading", { name: "Harvard Hall", level: 1 })).toBeInTheDocument();
    expect(screen.getByText(/9,453 pieces · 2 sections · validator score 89\/100/)).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Harvard Hall, finished" })).toHaveAttribute("src", manual.cover);

    expect(screen.getByRole("heading", { name: "Walls" })).toBeInTheDocument();
    expect(screen.getByText("Section 2 of 2: add the bricks shown in full colour")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Harvard Hall after section 2, Walls" })).toHaveAttribute("src", manual.pages[1].image);
    expect(within(screen.getByRole("list", { name: "Parts for section 1" })).getByText("4×")).toBeInTheDocument();
    expect(within(screen.getByRole("list", { name: "Parts inventory" })).getAllByRole("listitem")).toHaveLength(2);
  });
});
