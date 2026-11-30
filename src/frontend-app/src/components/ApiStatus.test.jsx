import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { health } from "../test/fixtures.js";
import ApiStatus from "./ApiStatus.jsx";

describe("ApiStatus", () => {
  it("says it is connecting before the health check answers", () => {
    render(<ApiStatus health={null} error={null} />);
    expect(screen.getByText("Connecting…")).toBeInTheDocument();
  });

  it("shows online, and the Cloud Run revision when there is one", () => {
    render(<ApiStatus health={health({ revision: "brickedup-api-00004" })} error={null} />);
    expect(screen.getByText("API online · brickedup-api-00004")).toHaveClass("ok");
  });

  it("shows a degraded API as a warning", () => {
    render(<ApiStatus health={health({ status: "degraded", node: null })} error={null} />);
    expect(screen.getByText("API degraded")).toHaveClass("warn");
  });

  it("shows an unreachable API, with the reason on hover", () => {
    render(<ApiStatus health={null} error="Failed to fetch" />);
    const badge = screen.getByText("API unreachable");
    expect(badge).toHaveClass("bad");
    expect(badge).toHaveAttribute("title", "Failed to fetch");
  });
});
