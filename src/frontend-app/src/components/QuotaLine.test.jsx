import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import QuotaLine from "./QuotaLine.jsx";

const quota = over => ({ max: 3, left: 2, globalMax: 100, globalLeft: 60, exhausted: null, resetAt: null, ...over });

describe("QuotaLine", () => {
  it("says how many builds are left today", () => {
    render(<QuotaLine quota={quota()} label="Claude" />);
    expect(screen.getByText(/builds left/)).toHaveTextContent("2 of 3 Claude builds left today.");
  });

  it("says when fewer are left for everyone", () => {
    render(<QuotaLine quota={quota({ globalLeft: 1 })} label="Claude" />);
    expect(screen.getByText(/builds left/)).toHaveTextContent("2 of 3 Claude builds left today, and only 1 left for everyone.");
  });

  it("shows nothing without limits", () => {
    const { container } = render(<QuotaLine quota={null} label="Claude" />);
    expect(container).toBeEmptyDOMElement();
  });
});
