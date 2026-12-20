import { getClientLocale } from "./i18n/locale";

export function acceptLanguageHeader(): string {
  return getClientLocale();
}

export function localeHeaders(extra?: HeadersInit): Headers {
  const headers = new Headers(extra);
  headers.set("Accept-Language", acceptLanguageHeader());
  return headers;
}

// Zentraler Browser-Fetch: schickt die gewählte Sprache bei jedem API-Aufruf
// mit, ohne Header der Aufrufer zu verlieren.
export function apiFetch(
  input: RequestInfo | URL,
  init?: RequestInit,
): Promise<Response> {
  return fetch(input, {
    ...init,
    headers: localeHeaders(init?.headers),
  });
}
