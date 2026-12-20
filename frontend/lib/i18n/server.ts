import { cookies, headers } from "next/headers";

import {
  localeFromAcceptLanguage,
  LOCALE_COOKIE_NAME,
  resolveLocaleTag,
  type Locale,
} from "./locale";

// Nur in Server-Komponenten und generateMetadata aufrufen.
export async function getServerLocale(): Promise<Locale> {
  const cookieStore = await cookies();
  const cookieLocale = resolveLocaleTag(
    cookieStore.get(LOCALE_COOKIE_NAME)?.value,
  );
  if (cookieLocale) {
    return cookieLocale;
  }

  const headerStore = await headers();
  return localeFromAcceptLanguage(headerStore.get("accept-language"));
}
