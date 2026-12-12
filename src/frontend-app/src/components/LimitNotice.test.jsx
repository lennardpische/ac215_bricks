import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import LimitNotice from "./LimitNotice.jsx";

const quota = over => ({ max: 3, left: 0, globalMax: 100, globalLeft: 50, exhausted: "user",
                         resetAt: "2026-12-11T00:00:00Z", ...over });

describe("LimitNotice", () => {
  it("says this visitor's builds are used up, and when they reset", () => {
    render(<LimitNotice quota={quota()} label="Claude" other={null} />);
    expect(screen.getByRole("note", { name: "Daily limit" }))
      .toHaveTextContent(/^You've used today's 3 Claude builds\. They reset at \d/);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("words the shared limit separately", () => {
    render(<LimitNotice quota={quota({ left: 2, globalLeft: 0, exhausted: "global", resetAt: null })} label="Claude" />);
    expect(screen.getByRole("note")).toHaveTextContent(
      "Today's Claude builds are used up for everyone (100 in all). They reset tomorrow.");
  });

  it("offers the other generator when it still has builds", async () => {
    const onSwitch = vi.fn();
    render(<LimitNotice quota={quota()} label="Claude" other={{ key: "qwen-rag", label: "Qwen + RAG" }} onSwitch={onSwitch} />);
    expect(screen.getByRole("note")).toHaveTextContent("Qwen + RAG is still available.");
    await userEvent.click(screen.getByRole("button", { name: "Use Qwen + RAG" }));
    expect(onSwitch).toHaveBeenCalledOnce();
  });

  it("shows nothing while builds are left", () => {
    const { container } = render(<LimitNotice quota={quota({ left: 1, exhausted: null })} label="Claude" />);
    expect(container).toBeEmptyDOMElement();
  });
});
