// Vorab erstellte Spiele dieses Browsers. Kein Konto, kein Server: die Liste
// liegt im localStorage, neueste zuerst. Der Schlüssel und die Form sind mit
// dem Vorlagen-Bereich abgestimmt.

import { intlLocale, type Locale } from "./i18n/locale";

export const MY_GAMES_KEY = "classarcade.my-games.v1";

const EXPIRY_MS = 7 * 24 * 60 * 60 * 1000;

export type MyGame = {
  gameId: string;
  resultToken: string | null;
  title: string;
  topic: string;
  gradeLevel: string;
  createdAt: string;
};

function isMyGame(value: unknown): value is MyGame {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const entry = value as Record<string, unknown>;
  return (
    typeof entry.gameId === "string" &&
    entry.gameId.length > 0 &&
    (entry.resultToken === null || typeof entry.resultToken === "string") &&
    typeof entry.title === "string" &&
    typeof entry.topic === "string" &&
    typeof entry.gradeLevel === "string" &&
    typeof entry.createdAt === "string"
  );
}

// Nur im Browser aufrufen.
export function readMyGames(): MyGame[] {
  try {
    const raw = localStorage.getItem(MY_GAMES_KEY);
    if (!raw) {
      return [];
    }
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) {
      return [];
    }
    return parsed.filter(isMyGame);
  } catch {
    return [];
  }
}

function writeMyGames(entries: MyGame[]): void {
  try {
    localStorage.setItem(MY_GAMES_KEY, JSON.stringify(entries));
  } catch {
    // Steht kein Speicher zur Verfügung, bleibt die Liste leer.
  }
}

// Nur im Browser aufrufen. Dedupliziert nach gameId: ein vorhandener Eintrag
// wird an Ort und Stelle aktualisiert, ein neuer kommt nach vorn.
export function addMyGame(entry: MyGame): void {
  const entries = readMyGames();
  const index = entries.findIndex((existing) => existing.gameId === entry.gameId);

  if (index >= 0) {
    entries[index] = entry;
  } else {
    entries.unshift(entry);
  }

  writeMyGames(entries);
}

// Nur im Browser aufrufen.
export function removeMyGame(gameId: string): void {
  const entries = readMyGames().filter((entry) => entry.gameId !== gameId);
  writeMyGames(entries);
}

export function isExpired(createdAt: string, now: number = Date.now()): boolean {
  const created = Date.parse(createdAt);
  if (Number.isNaN(created)) {
    return false;
  }
  return now - created > EXPIRY_MS;
}

export function formatGameDate(createdAt: string, locale: Locale = "de"): string {
  const date = new Date(createdAt);
  if (Number.isNaN(date.getTime())) {
    return "";
  }
  return new Intl.DateTimeFormat(intlLocale(locale), {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    timeZone: "Europe/Berlin",
  }).format(date);
}
