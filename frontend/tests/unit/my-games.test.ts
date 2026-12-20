import { describe, expect, it, vi } from "vitest";

import {
  addMyGame,
  formatGameDate,
  isExpired,
  MY_GAMES_KEY,
  readMyGames,
  removeMyGame,
  type MyGame,
} from "@/lib/my-games";

function game(overrides: Partial<MyGame> = {}): MyGame {
  return {
    gameId: "game-1",
    resultToken: "token-a",
    title: "Photosynthese Quiz",
    topic: "Photosynthese",
    gradeLevel: "Klasse 7",
    createdAt: "2026-12-16T10:00:00Z",
    ...overrides,
  };
}

describe("my-games", () => {
  it("gibt ohne Speicher eine leere Liste zurück", () => {
    expect(readMyGames()).toEqual([]);
  });

  it("fügt Spiele neueste zuerst hinzu", () => {
    addMyGame(game({ gameId: "game-1", title: "Erstes" }));
    addMyGame(game({ gameId: "game-2", title: "Zweites" }));

    expect(readMyGames().map((entry) => entry.gameId)).toEqual(["game-2", "game-1"]);
  });

  it("dedupliziert nach gameId und aktualisiert den Eintrag", () => {
    addMyGame(game({ gameId: "game-1", title: "Alt" }));
    addMyGame(game({ gameId: "game-2", title: "Zweites" }));
    addMyGame(game({ gameId: "game-1", title: "Neu", resultToken: null }));

    const entries = readMyGames();
    expect(entries).toHaveLength(2);
    expect(entries.map((entry) => entry.gameId)).toEqual(["game-2", "game-1"]);
    expect(entries[1]).toMatchObject({ title: "Neu", resultToken: null });
  });

  it("entfernt ein Spiel", () => {
    addMyGame(game({ gameId: "game-1" }));
    addMyGame(game({ gameId: "game-2" }));

    removeMyGame("game-1");

    expect(readMyGames().map((entry) => entry.gameId)).toEqual(["game-2"]);
  });

  it("behandelt kaputtes JSON im Speicher als leere Liste", () => {
    localStorage.setItem(MY_GAMES_KEY, "{kein json");

    expect(readMyGames()).toEqual([]);
  });

  it("ignoriert Werte, die kein Array sind, und filtert kaputte Einträge", () => {
    localStorage.setItem(MY_GAMES_KEY, JSON.stringify({ gameId: "game-1" }));
    expect(readMyGames()).toEqual([]);

    localStorage.setItem(
      MY_GAMES_KEY,
      JSON.stringify([game(), { gameId: 42 }, null, "text"]),
    );
    expect(readMyGames()).toHaveLength(1);
  });

  it("wirft bei gesperrtem Speicher nicht", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("gesperrt");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("gesperrt");
    });

    expect(readMyGames()).toEqual([]);
    expect(() => addMyGame(game())).not.toThrow();
    expect(() => removeMyGame("game-1")).not.toThrow();
  });

  it("erkennt Spiele, die älter als sieben Tage sind", () => {
    const now = Date.parse("2026-12-20T10:00:00Z");
    expect(isExpired("2026-12-16T10:00:00Z", now)).toBe(false);
    expect(isExpired("2026-12-10T10:00:00Z", now)).toBe(true);
    expect(isExpired("kein datum", now)).toBe(false);
  });

  it("formatiert das Datum deutsch und englisch", () => {
    expect(formatGameDate("2026-12-16T10:00:00Z")).toBe("16.12.2026");
    expect(formatGameDate("2026-12-16T10:00:00Z", "en")).toBe("16/12/2026");
    expect(formatGameDate("kein datum")).toBe("");
  });
});
