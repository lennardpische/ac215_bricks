import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import Home from "./Home.jsx";

describe("Home", () => {
  it("links to the catalogue, Generate, the API docs and the API status", () => {
    render(<Home />);
    expect(screen.getByRole("heading", { name: "BrickedUp" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Build a landmark" })).toHaveAttribute("href", "/build");
    expect(screen.getByRole("link", { name: "Generate any building" })).toHaveAttribute("href", "/build#generate");
    expect(screen.getByRole("link", { name: "API docs" })).toHaveAttribute("href", "http://localhost:8000/docs");
    expect(screen.getByRole("link", { name: "Status" })).toHaveAttribute("href", "http://localhost:8000/api/v1/health");
  });

  it("builds a wall of nine bricks", () => {
    const { container } = render(<Home />);
    expect(container.querySelectorAll(".wall .b")).toHaveLength(9);
  });
});
