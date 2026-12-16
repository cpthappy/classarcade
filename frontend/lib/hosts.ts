// Zwei Hostnamen, eine App: playclassarcade.com zeigt die Lehrkraftansicht,
// joinclassarcade.com nur /play/{id}. Teilen Links und QR Codes zeigen immer
// auf die Join Domain.

export const PLAY_HOST = "playclassarcade.com";
export const JOIN_HOST = "joinclassarcade.com";

export const PLAY_URL = `https://${PLAY_HOST}`;
export const DEFAULT_JOIN_URL = `https://${JOIN_HOST}`;

function configuredJoinUrl(): string | null {
  const value = process.env.NEXT_PUBLIC_JOIN_URL?.trim();
  if (!value) {
    return null;
  }
  return value.replace(/\/+$/, "");
}

function hostnameOf(url: string): string | null {
  try {
    return new URL(url).hostname.toLowerCase();
  } catch {
    return null;
  }
}

function configuredJoinHost(): string | null {
  const url = configuredJoinUrl();
  return url ? hostnameOf(url) : null;
}

export function isJoinHost(hostname: string): boolean {
  const host = hostname.toLowerCase();
  return host === JOIN_HOST || host === configuredJoinHost();
}

export function isPlayHost(hostname: string): boolean {
  return hostname.toLowerCase() === PLAY_HOST;
}

// Basis fuer Teilen Links und QR Codes. Auf den echten Domains immer die
// Join Domain, lokal (localhost, 127.0.0.1) die aktuelle Adresse, damit der
// Ablauf ohne DNS testbar bleibt.
export function joinBaseUrl(currentOrigin: string): string {
  const configured = configuredJoinUrl();
  if (configured) {
    return configured;
  }

  const currentHost = hostnameOf(currentOrigin);
  if (currentHost && isPlayHost(currentHost)) {
    return DEFAULT_JOIN_URL;
  }

  return currentOrigin.replace(/\/+$/, "");
}

// Basis fuer den geheimen Auswertungslink. Er bleibt auf der Lehrkraft Domain.
export function teacherBaseUrl(currentOrigin: string): string {
  const currentHost = hostnameOf(currentOrigin);
  if (currentHost && isJoinHost(currentHost)) {
    return PLAY_URL;
  }

  return currentOrigin.replace(/\/+$/, "");
}
