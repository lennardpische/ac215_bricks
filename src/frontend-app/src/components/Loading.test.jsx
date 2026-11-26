import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Loading from "./Loading.jsx";

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

describe("Loading", () => {
  it("announces what is happening, politely, for screen readers", () => {
    render(<Loading text="Compiling…" />);
    expect(screen.getByRole("status")).toHaveTextContent("Compiling…");
    expect(screen.getByRole("status")).toHaveAttribute("aria-live", "polite");
  });

  it("counts the seconds from mount when given no start time", () => {
    render(<Loading text="Connecting to the API…" />);
    expect(screen.queryByText(/ s$/)).not.toBeInTheDocument();
    act(() => vi.advanceTimersByTime(3000));
    expect(screen.getByText("3 s")).toBeInTheDocument();
  });

  it("counts from the given start, so a new phase of the same build keeps the total", () => {
    const { rerender } = render(<Loading text="Compiling…" since={Date.now() - 12000} />);
    act(() => vi.advanceTimersByTime(1000));
    expect(screen.getByText("13 s")).toBeInTheDocument();
    rerender(<Loading text="Downloading the model…" since={Date.now() - 13000} />);
    expect(screen.getByRole("status")).toHaveTextContent("Downloading the model…");
  });
});
