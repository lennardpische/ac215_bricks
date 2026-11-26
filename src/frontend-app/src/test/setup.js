// Shared setup for every test file. The jest-dom matchers (toBeInTheDocument, toBeDisabled, ...) only make sense
// in the jsdom files, but importing them in node files is harmless.
import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// Unmount whatever a component test rendered, so tests don't see each other's DOM.
afterEach(() => cleanup());
