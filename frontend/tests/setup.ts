import "@testing-library/jest-dom/vitest";

import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

afterEach(() => {
  cleanup();
  // Proxy Tests laufen in der Node Umgebung, dort gibt es kein localStorage.
  if (typeof localStorage !== "undefined") {
    localStorage.clear();
  }
});
