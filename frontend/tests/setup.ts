import "@testing-library/jest-dom/vitest";

import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

import {
  LOCALE_COOKIE_NAME,
  setActiveLocale,
} from "@/lib/i18n/locale";

// Bestehende Tests erwarten deutsche Standardtexte. jsdom liefert sonst en-US.
if (typeof window !== "undefined") {
  Object.defineProperty(window.navigator, "language", {
    value: "de-DE",
    configurable: true,
  });
  Object.defineProperty(window.navigator, "languages", {
    value: ["de-DE", "de"],
    configurable: true,
  });
}

afterEach(() => {
  cleanup();
  setActiveLocale(null);
  if (typeof document !== "undefined") {
    document.documentElement.lang = "";
    document.cookie = `${LOCALE_COOKIE_NAME}=; max-age=0; path=/`;
  }
  // Proxy Tests laufen in der Node Umgebung, dort gibt es kein localStorage.
  if (typeof localStorage !== "undefined") {
    localStorage.clear();
  }
});
