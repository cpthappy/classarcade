// Quelle aus dem Erstellen Formular: Website oder YouTube als Spielgrundlage.
// Erlaubte Hosts für YouTube entsprechen backend/app/services/sources.py.

export type SourceKind = "url" | "youtube";

export type SourceLink = {
  type: SourceKind;
  url: string;
};

export type SourceParseResult =
  | { ok: true; value: SourceLink | null }
  | { ok: false; message: string };

const YOUTUBE_HOSTS = new Set([
  "youtube.com",
  "www.youtube.com",
  "m.youtube.com",
  "youtu.be",
]);

export const MAX_UPLOAD_BYTES = 5 * 1024 * 1024;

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
    return {
      ok: false,
      message: "Bitte einen vollständigen Link angeben, z. B. https://example.org/seite.",
    };
  }

  if (url.protocol !== "http:" && url.protocol !== "https:") {
    return { ok: false, message: "Bitte einen Link mit http oder https angeben." };
  }

  if (!url.hostname) {
    return { ok: false, message: "Der Link enthält keinen Host." };
  }

  const host = url.hostname.toLowerCase();
  const type: SourceKind = YOUTUBE_HOSTS.has(host) ? "youtube" : "url";

  return { ok: true, value: { type, url: url.toString() } };
}
