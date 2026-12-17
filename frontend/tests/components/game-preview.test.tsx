import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { GamePreview } from "@/components/game/game-preview";
import type { FullGameView } from "@/lib/game-preview-types";
import { readMyGames } from "@/lib/my-games";
import { saveResultToken } from "@/lib/share";

vi.mock("@/lib/use-game-stream", () => ({
  useGameStream: vi.fn(),
}));

const GAME_ID = "123e4567-e89b-12d3-a456-426614174000";
const TOKEN = "geheim-token";

function readyView(): FullGameView {
  return {
    status: "ready",
    expected_question_count: 1,
    missing_ordinals: [],
    created_at: "2026-12-16T10:00:00Z",
    expires_at: "2026-12-23T10:00:00Z",
    game: {
      schema_version: 1,
      game_id: GAME_ID,
      type: "quiz_race",
      title: "Photosynthese Quiz",
      content_language: "de",
      ui_language: "de",
      grade_level: "Klasse 7",
      questions: [
        {
          ordinal: 1,
          type: "single_choice",
          prompt: "Welcher Teil der Pflanze fängt Licht ein?",
          options: ["Wurzel", "Stängel", "Blatt", "Blüte"],
          correct_index: 2,
          explanation: "Das Blatt enthält Chloroplasten.",
          time_limit_seconds: 20,
        },
      ],
    },
  };
}

function okResponse(body: unknown, status = 200): Response {
  return {
    ok: true,
    status,
    json: async () => body,
  } as unknown as Response;
}

function errorResponse(status: number, message: string): Response {
  return {
    ok: false,
    status,
    json: async () => ({ error: { code: "invalid_token", message } }),
  } as unknown as Response;
}

describe("GamePreview", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("zeigt Fragen mit richtiger Antwort und Erklärung", async () => {
    saveResultToken(GAME_ID, TOKEN);
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockResolvedValue(okResponse(readyView()));

    render(<GamePreview gameId={GAME_ID} />);

    expect(await screen.findByText("Photosynthese Quiz")).toBeInTheDocument();
    expect(
      screen.getByText("Welcher Teil der Pflanze fängt Licht ein?"),
    ).toBeInTheDocument();
    expect(screen.getByText("Blatt")).toBeInTheDocument();
    expect(screen.getByText("Richtig")).toBeInTheDocument();
    expect(screen.getByText("Das Blatt enthält Chloroplasten.")).toBeInTheDocument();
    expect(screen.getByText("Fertig")).toBeInTheDocument();

    expect(fetchMock).toHaveBeenCalledWith(
      `/api/games/${GAME_ID}`,
      expect.objectContaining({
        headers: { authorization: `Bearer ${TOKEN}` },
      }),
    );
  });

  it("merkt sich das Spiel nach dem Laden unter Meine Spiele", async () => {
    saveResultToken(GAME_ID, TOKEN);
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockResolvedValue(okResponse(readyView()));

    render(<GamePreview gameId={GAME_ID} />);

    await screen.findByText("Photosynthese Quiz");
    await waitFor(() => expect(readMyGames()).toHaveLength(1));
    expect(readMyGames()[0]).toEqual({
      gameId: GAME_ID,
      resultToken: TOKEN,
      title: "Photosynthese Quiz",
      topic: "Photosynthese Quiz",
      gradeLevel: "Klasse 7",
      createdAt: "2026-12-16T10:00:00Z",
    });
  });

  it("merkt sich ein Spiel nicht bei einem Fehler", async () => {
    saveResultToken(GAME_ID, TOKEN);
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockResolvedValue(errorResponse(401, "Der Zugang ist ungültig."));

    render(<GamePreview gameId={GAME_ID} />);

    await screen.findByText("Nicht mehr verfügbar");
    expect(readMyGames()).toEqual([]);
  });

  it("zeigt ohne Token eine klare Meldung und fragt nicht ab", async () => {
    const fetchMock = vi.mocked(fetch);

    render(<GamePreview gameId={GAME_ID} />);

    expect(
      await screen.findByText("Vorschau nur auf dem Erstellgerät"),
    ).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("verwirft die Vorschau bei einem terminalen Fehler", async () => {
    saveResultToken(GAME_ID, TOKEN);
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockResolvedValue(errorResponse(401, "Der Zugang ist ungültig."));

    render(<GamePreview gameId={GAME_ID} />);

    expect(await screen.findByText("Nicht mehr verfügbar")).toBeInTheDocument();
    expect(screen.getByText("Der Zugang ist ungültig.")).toBeInTheDocument();
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
  });

  it("ruft beim Neu erzeugen den Regenerate Endpunkt auf", async () => {
    saveResultToken(GAME_ID, TOKEN);
    const user = userEvent.setup();
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/regenerate")) {
        return okResponse({ ordinal: 1, status: "generating" }, 202);
      }
      return okResponse(readyView());
    });

    render(<GamePreview gameId={GAME_ID} />);

    const button = await screen.findByRole("button", { name: "Neu erzeugen" });
    await user.click(button);

    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(
        `/api/games/${GAME_ID}/questions/1/regenerate`,
        expect.objectContaining({
          method: "POST",
          headers: { authorization: `Bearer ${TOKEN}` },
        }),
      ),
    );
  });
});
