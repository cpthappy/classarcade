import { afterEach, describe, expect, it, vi } from "vitest";

import {
  intlLocale,
  localeFromAcceptLanguage,
  localeFromBrowserLanguages,
  localeFromCookieHeader,
  resolveLocaleTag,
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

  it("liest die gespiegelte Sprache aus dem Cookie-Header", () => {
    expect(localeFromCookieHeader("classarcade.locale=en; other=1")).toBe("en");
    expect(localeFromCookieHeader("other=1")).toBeNull();
    expect(localeFromCookieHeader("classarcade.locale=fr")).toBeNull();
    expect(localeFromCookieHeader(null)).toBeNull();
  });

  it("liefert die Intl-Locale für Deutsch und Englisch", () => {
    expect(intlLocale("de")).toBe("de-DE");
    expect(intlLocale("en")).toBe("en-GB");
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
