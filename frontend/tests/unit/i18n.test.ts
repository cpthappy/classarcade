import { afterEach, describe, expect, it, vi } from "vitest";

import {
  getClientLocale,
  intlLocale,
  LOCALE_STORAGE_KEY,
  localeFromAcceptLanguage,
  localeFromBrowserLanguages,
  resolveLocaleTag,
  resolveServerLocale,
  setActiveLocale,
} from "@/lib/i18n/locale";
import { translate } from "@/lib/i18n/translate";

describe("Spracherkennung", () => {
  it("erkennt unterstützte Sprach-Tags und ihre Regionen", () => {
    expect(resolveLocaleTag("de")).toBe("de");
    expect(resolveLocaleTag("de-CH")).toBe("de");
    expect(resolveLocaleTag("en-US")).toBe("en");
    expect(resolveLocaleTag("en-GB")).toBe("en");
    expect(resolveLocaleTag("fr")).toBeNull();
    expect(resolveLocaleTag("")).toBeNull();
  });

  it("wertet Accept-Language mit q-Gewichtung aus", () => {
    expect(localeFromAcceptLanguage("en-US,en;q=0.9")).toBe("en");
    expect(localeFromAcceptLanguage("de-DE,de;q=0.9,en;q=0.8")).toBe("de");
    expect(localeFromAcceptLanguage("fr-FR,fr;q=0.9,en;q=0.5")).toBe("en");
    expect(localeFromAcceptLanguage("en-GB;q=0.8, de;q=0.9")).toBe("de");
    expect(localeFromAcceptLanguage("en;q=0, de;q=0.5")).toBe("de");
    expect(localeFromAcceptLanguage("fr-FR,fr;q=0.9")).toBe("de");
    expect(localeFromAcceptLanguage(null)).toBe("de");
  });

  it("nimmt die erste unterstützte Browsersprache, sonst Deutsch", () => {
    expect(localeFromBrowserLanguages(["fr-FR", "en-US"])).toBe("en");
    expect(localeFromBrowserLanguages(["de-DE", "en-US"])).toBe("de");
    expect(localeFromBrowserLanguages(["fr-FR"])).toBe("de");
    expect(localeFromBrowserLanguages([])).toBe("de");
    expect(localeFromBrowserLanguages(undefined)).toBe("de");
  });

  it("bevorzugt serverseitig das Cookie vor Accept-Language", () => {
    expect(resolveServerLocale("en", "de-DE")).toBe("en");
    expect(resolveServerLocale("fr", "en-US")).toBe("en");
    expect(resolveServerLocale(undefined, "de-DE,de;q=0.9")).toBe("de");
    expect(resolveServerLocale(undefined, null)).toBe("de");
  });

  it("liefert die Intl-Locale für Deutsch und Englisch", () => {
    expect(intlLocale("de")).toBe("de-DE");
    expect(intlLocale("en")).toBe("en-GB");
  });

  it("bevorzugt im Client die gespeicherte Wahl vor der aktiven Sprache", () => {
    localStorage.setItem(LOCALE_STORAGE_KEY, "en");
    document.documentElement.lang = "de";
    setActiveLocale("de");
    expect(getClientLocale()).toBe("en");
    localStorage.clear();
    expect(getClientLocale()).toBe("de");
    setActiveLocale(null);
  });

  it("nutzt ohne Wahl und ohne aktive Sprache die Browsersprache", () => {
    const originalLanguage = Object.getOwnPropertyDescriptor(
      window.navigator,
      "language",
    );
    const originalLanguages = Object.getOwnPropertyDescriptor(
      window.navigator,
      "languages",
    );
    Object.defineProperty(window.navigator, "language", {
      value: "en-US",
      configurable: true,
    });
    Object.defineProperty(window.navigator, "languages", {
      value: ["en-US", "en"],
      configurable: true,
    });
    try {
      document.documentElement.lang = "";
      setActiveLocale(null);
      expect(getClientLocale()).toBe("en");
    } finally {
      Object.defineProperty(
        window.navigator,
        "language",
        originalLanguage ?? { value: "de-DE", configurable: true },
      );
      Object.defineProperty(
        window.navigator,
        "languages",
        originalLanguages ?? { value: ["de-DE", "de"], configurable: true },
      );
    }
  });
});

describe("translate", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("übersetzt Schlüssel und setzt Platzhalter ein", () => {
    expect(
      translate("de", "common.questions", { count: 1 }),
    ).toBe("1 Frage");
    expect(
      translate("de", "common.questions", { count: 5 }),
    ).toBe("5 Fragen");
    expect(
      translate("en", "common.questions", { count: 1 }),
    ).toBe("1 question");
    expect(
      translate("en", "common.questions", { count: 5 }),
    ).toBe("5 questions");
  });

  it("setzt benannte Platzhalter ein", () => {
    expect(
      translate("en", "header.languageSwitch", {
        current: "English",
        target: "German",
      }),
    ).toBe("Language: English. Switch to German.");
  });

  it("markiert fehlende Schlüssel im Entwicklungsmodus sichtbar", () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    const missing = translate("de", "does.not.exist" as never);

    expect(missing).toBe("[[does.not.exist]]");
    expect(warn).toHaveBeenCalled();
  });

  it("fällt bei fehlender englischer Übersetzung auf Deutsch zurück", async () => {
    vi.resetModules();
    vi.doMock("@/lib/i18n/messages/en", () => ({ en: {} }));
    const fallback = await import("@/lib/i18n/translate");
    expect(fallback.translate("en", "common.questions", { count: 1 })).toBe(
      "1 Frage",
    );
    vi.doUnmock("@/lib/i18n/messages/en");
    vi.resetModules();
  });
});
