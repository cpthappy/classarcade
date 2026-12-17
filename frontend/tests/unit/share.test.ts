import { describe, expect, it, vi } from "vitest";

import { isGameId, readResultToken, saveResultToken } from "@/lib/share";

describe("share", () => {
  it("speichert und liest den Auswertungstoken je Spiel", () => {
    saveResultToken("game-1", "token-a");
    saveResultToken("game-2", "token-b");

    expect(readResultToken("game-1")).toBe("token-a");
    expect(readResultToken("game-2")).toBe("token-b");
    expect(readResultToken("game-3")).toBeNull();
  });

  it("überschreibt einen vorhandenen Token", () => {
    saveResultToken("game-1", "alt");
    saveResultToken("game-1", "neu");

    expect(readResultToken("game-1")).toBe("neu");
  });

  it("gibt bei gesperrtem Speicher null zurück", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("gesperrt");
    });

    expect(readResultToken("game-1")).toBeNull();
  });

  it("wirft beim Speichern ohne Speicher nicht", () => {
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("gesperrt");
    });

    expect(() => saveResultToken("game-1", "token")).not.toThrow();
  });

  it("prüft Spiel IDs", () => {
    expect(isGameId("123e4567-e89b-12d3-a456-426614174000")).toBe(true);
    expect(isGameId("123E4567-E89B-12D3-A456-426614174000")).toBe(true);
    expect(isGameId("kein-uuid")).toBe(false);
    expect(isGameId("123e4567-e89b-12d3-a456-42661417400")).toBe(false);
  });
});
