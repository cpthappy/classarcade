// Quelle aus dem Erstellen Formular: Website oder YouTube als Spielgrundlage.
// Erlaubte Hosts für YouTube entsprechen backend/app/services/sources.py.

import type { MessageKey } from "./i18n/translate";

export type SourceKind = "url" | "youtube";

export type SourceLink = {
  type: SourceKind;
  url: string;
};

export type SourceParseResult =
  | { ok: true; value: SourceLink | null }
  | { ok: false; messageKey: MessageKey };

const YOUTUBE_HOSTS = new Set([
  "youtube.com",
  "www.youtube.com",
  "m.youtube.com",
  "youtu.be",
]);

export const MAX_UPLOAD_BYTES = 5 * 1024 * 1024;

// Echte Hostnamen haben einen Punkt, IPv4 und IPv6 Adressen sind ebenfalls gültig.
// "abc" oder "localhost" sind unvollständig und werden gar nicht erst gesendet.
function isValidHost(host: string): boolean {
  if (host.startsWith("[") && host.endsWith("]")) {
    return true; // IPv6
  }
  const ipv4 = /^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/.exec(host);
  if (ipv4) {
    return ipv4.slice(1).every((part) => Number(part) <= 255);
  }
  return host.includes(".") && !host.startsWith(".") && !host.endsWith(".");
}

export function parseSourceLink(raw: string): SourceParseResult {
  const clean = raw.trim();
  if (!clean) {
    return { ok: true, value: null };
  }

  const candidate = clean.includes("://") ? clean : `https://${clean}`;

  let url: URL;
  try {
    url = new URL(candidate);
  } catch {
    return { ok: false, messageKey: "source.invalidUrl" };
  }

  if (url.protocol !== "http:" && url.protocol !== "https:") {
    return { ok: false, messageKey: "source.protocol" };
  }

  if (!url.hostname) {
    return { ok: false, messageKey: "source.noHost" };
  }

  const host = url.hostname.toLowerCase();
  if (!isValidHost(host)) {
    return { ok: false, messageKey: "source.invalidUrl" };
  }
  const type: SourceKind = YOUTUBE_HOSTS.has(host) ? "youtube" : "url";

  return { ok: true, value: { type, url: url.toString() } };
}
