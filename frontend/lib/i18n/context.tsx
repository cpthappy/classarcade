"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import {
  applyDocumentLocale,
  DEFAULT_LOCALE,
  isLocale,
  LOCALE_STORAGE_KEY,
  persistLocale,
  setActiveLocale,
  type Locale,
} from "./locale";
import {
  translate,
  type MessageKey,
  type TranslationParams,
} from "./translate";

type I18nContextValue = {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  setPlayOverride: (locale: Locale | null) => void;
  t: (key: MessageKey, params?: TranslationParams) => string;
};

const defaultT = (key: MessageKey, params?: TranslationParams) =>
  translate(DEFAULT_LOCALE, key, params);

const I18nContext = createContext<I18nContextValue>({
  locale: DEFAULT_LOCALE,
  setLocale: () => {},
  setPlayOverride: () => {},
  t: defaultT,
});

type I18nProviderProps = {
  initialLocale?: Locale;
  children: ReactNode;
};

export function I18nProvider({
  initialLocale = DEFAULT_LOCALE,
  children,
}: I18nProviderProps) {
  const [stored, setStored] = useState<Locale | null>(null);
  const [playOverride, setPlayOverrideState] = useState<Locale | null>(null);
  const locale = stored ?? playOverride ?? initialLocale;

  // Synchron setzen, damit auch frühe Effekte und der Fetch-Helfer die Sprache
  // bereits kennen.
  setActiveLocale(locale);

  useEffect(() => {
    let storedValue: Locale | null = null;
    try {
      const raw = localStorage.getItem(LOCALE_STORAGE_KEY);
      if (isLocale(raw)) {
        storedValue = raw;
      }
    } catch {
      // Kein Speicherzugriff: Startwert bleibt.
    }

    if (storedValue) {
      setStored(storedValue);
      persistLocale(storedValue);
    }
    // Nur beim Start: spätere Änderungen kommen über setLocale.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    applyDocumentLocale(locale);
    if (typeof document !== "undefined") {
      const meta = document.querySelector('meta[name="description"]');
      if (meta) {
        meta.setAttribute("content", translate(locale, "meta.description"));
      }
    }
  }, [locale]);

  useEffect(() => {
    return () => setActiveLocale(null);
  }, []);

  const setLocale = useCallback((next: Locale) => {
    persistLocale(next);
    setStored(next);
    setPlayOverrideState(null);
  }, []);

  const setPlayOverride = useCallback((next: Locale | null) => {
    setPlayOverrideState(next);
  }, []);

  const t = useCallback(
    (key: MessageKey, params?: TranslationParams) =>
      translate(locale, key, params),
    [locale],
  );

  const value = useMemo(
    () => ({ locale, setLocale, setPlayOverride, t }),
    [locale, setLocale, setPlayOverride, t],
  );

  return (
    <I18nContext.Provider value={value}>{children}</I18nContext.Provider>
  );
}

export function useI18n(): I18nContextValue {
  return useContext(I18nContext);
}

export function useDocumentTitle(title: string): void {
  useEffect(() => {
    document.title = title;
  }, [title]);
}
