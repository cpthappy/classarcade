// Muss mit backend/app/i18n.py übereinstimmen (SUPPORTED_LOCALES, DEFAULT_LOCALE).
export const SUPPORTED_LOCALES = ["de", "en"] as const;
export type Locale = (typeof SUPPORTED_LOCALES)[number];
export const DEFAULT_LOCALE: Locale = "de";

export const LOCALE_STORAGE_KEY = "classarcade.locale";
export const LOCALE_COOKIE_NAME = "classarcade.locale";
export const LOCALE_COOKIE_MAX_AGE = 60 * 60 * 24 * 365;

export function isLocale(value: unknown): value is Locale {
  return value === "de" || value === "en";
}

export function resolveLocaleTag(value: string | null | undefined): Locale | null {
  if (!value) {
    return null;
  }
  const base = value.trim().toLowerCase().split(/[-_]/)[0];
  return isLocale(base) ? base : null;
}

export function localeFromAcceptLanguage(
  header: string | null | undefined,
): Locale {
  if (!header) {
    return DEFAULT_LOCALE;
  }

  const entries = header
    .split(",")
    .map((part, index) => {
      const [rawTag, ...params] = part.trim().split(";");
      const tag = rawTag?.trim() ?? "";
      let quality = 1;
      for (const param of params) {
        const [key, value] = param.trim().split("=");
        if (key?.toLowerCase() === "q") {
          const parsed = Number.parseFloat(value ?? "");
          if (Number.isFinite(parsed)) {
            quality = parsed;
          }
        }
      }
      return { tag, quality, index };
    })
    .filter((entry) => entry.tag.length > 0 && entry.quality > 0)
    .sort((a, b) => b.quality - a.quality || a.index - b.index);

  for (const entry of entries) {
    const locale = resolveLocaleTag(entry.tag);
    if (locale) {
      return locale;
    }
  }

  return DEFAULT_LOCALE;
}

export function localeFromBrowserLanguages(
  languages: readonly string[] | undefined | null,
): Locale {
  if (!languages) {
    return DEFAULT_LOCALE;
  }
  for (const language of languages) {
    const locale = resolveLocaleTag(language);
    if (locale) {
      return locale;
    }
  }
  return DEFAULT_LOCALE;
}

export function resolveServerLocale(
  cookieValue: string | null | undefined,
  acceptLanguage: string | null | undefined,
): Locale {
  return resolveLocaleTag(cookieValue) ?? localeFromAcceptLanguage(acceptLanguage);
}

export function intlLocale(locale: Locale): string {
  return locale === "en" ? "en-GB" : "de-DE";
}

// Der Provider setzt die aktive Sprache synchron, damit auch frühe Effekte
// und der zentrale Fetch-Helfer sie ohne Kontextzugriff kennen.
let activeLocale: Locale | null = null;

export function setActiveLocale(locale: Locale | null): void {
  activeLocale = locale;
}

export function getClientLocale(): Locale {
  // Die gespeicherte Wahl hat Vorrang, auch bevor der Provider sie beim Start
  // übernommen hat (z. B. Cookie gelöscht, localStorage noch da).
  if (typeof localStorage !== "undefined") {
    try {
      const stored = resolveLocaleTag(localStorage.getItem(LOCALE_STORAGE_KEY));
      if (stored) {
        return stored;
      }
    } catch {
      // Kein Zugriff auf den Speicher: weiter mit der aktiven Sprache.
    }
  }
  if (activeLocale) {
    return activeLocale;
  }
  if (typeof document !== "undefined") {
    const fromDocument = resolveLocaleTag(document.documentElement.lang);
    if (fromDocument) {
      return fromDocument;
    }
  }
  if (typeof navigator !== "undefined") {
    const languages =
      navigator.languages && navigator.languages.length > 0
        ? navigator.languages
        : [navigator.language];
    return localeFromBrowserLanguages(languages);
  }
  return DEFAULT_LOCALE;
}

export function applyDocumentLocale(locale: Locale): void {
  if (typeof document !== "undefined") {
    document.documentElement.lang = locale;
  }
  activeLocale = locale;
}

export function persistLocale(locale: Locale): void {
  applyDocumentLocale(locale);
  try {
    localStorage.setItem(LOCALE_STORAGE_KEY, locale);
  } catch {
    // Speicher nicht verfügbar: die Wahl gilt für diese Sitzung.
  }
  if (typeof document !== "undefined") {
    document.cookie = `${LOCALE_COOKIE_NAME}=${locale}; path=/; max-age=${LOCALE_COOKIE_MAX_AGE}; SameSite=Lax`;
  }
}
