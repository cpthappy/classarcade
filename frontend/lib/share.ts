// Der Auswertungslink ist geheim und nur einmal abrufbar. Er kommt aus der
// Antwort von POST /games und wird deshalb lokal je Spiel abgelegt.

const PREFIX = "classarcade.result-token:";

function tokenKey(gameId: string): string {
  return `${PREFIX}${gameId}`;
}

// Nur im Browser aufrufen.
export function saveResultToken(gameId: string, token: string): void {
  try {
    localStorage.setItem(tokenKey(gameId), token);
  } catch {
    // Steht kein Speicher zur Verfügung, bleibt nur die Anzeige direkt nach dem
    // Anlegen. Die Seite erklärt dann, dass der Link fehlt.
  }
}

// Nur im Browser aufrufen.
export function readResultToken(gameId: string): string | null {
  try {
    return localStorage.getItem(tokenKey(gameId));
  } catch {
    return null;
  }
}

export function isGameId(value: string): boolean {
  return /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);
}
