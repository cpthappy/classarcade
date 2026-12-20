import { cookies, headers } from "next/headers";

import {
  LOCALE_COOKIE_NAME,
  resolveServerLocale,
  type Locale,
} from "./locale";

// Nur in Server-Komponenten und generateMetadata aufrufen.
export async function getServerLocale(): Promise<Locale> {
  const cookieStore = await cookies();
  const headerStore = await headers();
  return resolveServerLocale(
    cookieStore.get(LOCALE_COOKIE_NAME)?.value,
    headerStore.get("accept-language"),
  );
}
