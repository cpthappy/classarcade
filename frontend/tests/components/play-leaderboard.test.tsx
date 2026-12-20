import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { PlayExperience } from "@/components/play/play-experience";
import type {
  AnswerFeedback,
  FinishResult,
  LeaderboardView,
  PlaySnapshot,
  PublicQuestion,
} from "@/lib/play-types";

vi.mock("@/lib/use-game-stream", () => ({
  useGameStream: vi.fn(),
}));

const GAME_ID = "123e4567-e89b-12d3-a456-426614174000";
const PLAYER_ID = "223e4567-e89b-12d3-a456-426614174000";
const OTHER_ID = "323e4567-e89b-12d3-a456-426614174000";

const QUESTION: PublicQuestion = {
  ordinal: 1,
  type: "single_choice",
  prompt: "Welcher Teil der Pflanze fängt Licht ein?",
  options: ["Wurzel", "Stängel", "Blatt", "Blüte"],
  scrambled: null,
  text: null,
  blanks: null,
  time_limit_seconds: 20,
  skill: "recall",
  format: "plain",
  diagram_svg: null,
  alt_text: null,
  image_url: null,
  image_alt: null,
};

function snapshot(): PlaySnapshot {
  return {
    status: "ready",
    expected_question_count: 1,
    feedback: "immediate",
    time_limit_seconds: 20,
    created_at: "2026-12-16T10:00:00Z",
    expires_at: "2026-12-23T10:00:00Z",
    game: {
      schema_version: 1,
      game_id: GAME_ID,
      type: "quiz_race",
      title: "Photosynthese",
      content_language: "de",
      ui_language: "de",
      grade_level: "Klasse 7",
      feedback: "immediate",
      questions: [QUESTION],
    },
  };
}

function endSnapshot(): PlaySnapshot {
  const base = snapshot();
  return {
    ...base,
    feedback: "end",
    game: base.game ? { ...base.game, feedback: "end" } : null,
  };
}

const RESULT: FinishResult = {
  game_id: GAME_ID,
  player_id: PLAYER_ID,
  player_name: "Anna",
  finished_at: "2026-12-17T12:30:00Z",
  answered: 1,
  expected_question_count: 1,
  total_score: 1,
  answers: [
    {
      item_ref: "q1",
      ordinal: 1,
      given: { index: 2 },
      correct: true,
      correct_index: 2,
      correct_indices: null,
      correct_order: null,
      solution: null,
      correct_value: null,
      accepted_answers: null,
      tolerance: null,
      correct_blanks: null,
      blank_results: null,
      correct_right_id: null,
      correct_hotspot: null,
      explanation: "Das Blatt enthält Chloroplasten.",
      points: 1,
      total_score: 1,
    },
  ],
};

const FEEDBACK: AnswerFeedback = {
  correct: true,
  correct_index: 2,
  correct_indices: null,
  correct_order: null,
  solution: null,
  correct_value: null,
  accepted_answers: null,
  tolerance: null,
  correct_blanks: null,
  blank_results: null,
  correct_right_id: null,
  correct_hotspot: null,
  explanation: "Das Blatt enthält Chloroplasten.",
  points: 1,
  total_score: 1,
};

const LEADERBOARD: LeaderboardView = {
  game_id: GAME_ID,
  type: "quiz_race",
  title: "Photosynthese",
  status: "ready",
  closed_at: null,
  players: [
    {
      rank: 1,
      player_id: PLAYER_ID,
      player_name: "Anna",
      score: 1,
      answered: 1,
    },
    {
      rank: 2,
      player_id: OTHER_ID,
      player_name: "Ben",
      score: 0,
      answered: 1,
    },
  ],
};

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as unknown as Response;
}

describe("PlayExperience mit Rangliste", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
    Object.defineProperty(window, "matchMedia", {
      writable: true,
      value: vi.fn().mockImplementation((query: string) => ({
        matches: false,
        media: query,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      })),
    });
    localStorage.setItem("classarcade.player.id", PLAYER_ID);
    localStorage.setItem("classarcade.player.name", "Anna");
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("zeigt die Rangliste im Modus immediate erst nach der letzten Frage", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockImplementation(async (input) => {
      const url = String(input);
      if (url === `/api/games/${GAME_ID}/play`) {
        return jsonResponse(snapshot());
      }
      if (url === "/api/answers") {
        return jsonResponse(FEEDBACK);
      }
      if (url.startsWith(`/api/games/${GAME_ID}/leaderboard`)) {
        return jsonResponse(LEADERBOARD);
      }
      throw new Error(`Unerwarteter Aufruf: ${url}`);
    });

    render(<PlayExperience gameId={GAME_ID} />);

    await screen.findByRole("heading", {
      name: "Welcher Teil der Pflanze fängt Licht ein?",
    });
    expect(
      fetchMock.mock.calls.some(([url]) => String(url).includes("/leaderboard")),
    ).toBe(false);

    await user.click(screen.getByRole("button", { name: "Blatt" }));
    expect(await screen.findByText("Richtig!")).toBeInTheDocument();
    expect(
      fetchMock.mock.calls.some(([url]) => String(url).includes("/leaderboard")),
    ).toBe(false);

    await user.click(screen.getByRole("button", { name: "Weiter" }));

    expect(
      await screen.findByRole("heading", { name: "Geschafft!" }),
    ).toBeInTheDocument();
    const table = await screen.findByRole("table", { name: "Rangliste" });
    expect(fetchMock).toHaveBeenCalledWith(
      `/api/games/${GAME_ID}/leaderboard?player_id=${PLAYER_ID}`,
      expect.objectContaining({
        cache: "no-store",
        headers: expect.any(Headers),
      }),
    );
    const rows = within(table).getAllByRole("row").slice(1);
    expect(within(rows[0]).getByText("Du")).toBeInTheDocument();
  });

  it("zeigt die Rangliste im Modus end nach dem Neuladen und lädt bei 409 per Aktualisieren nach", async () => {
    const user = userEvent.setup();
    let boardCalls = 0;
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockImplementation(async (input) => {
      const url = String(input);
      if (url === `/api/games/${GAME_ID}/play`) {
        return jsonResponse(endSnapshot());
      }
      if (url.startsWith(`/api/games/${GAME_ID}/result`)) {
        return jsonResponse(RESULT);
      }
      if (url.startsWith(`/api/games/${GAME_ID}/leaderboard`)) {
        boardCalls += 1;
        return boardCalls === 1
          ? jsonResponse(
              {
                error: {
                  code: "leaderboard_not_available",
                  message:
                    "Die Rangliste ist erst nach dem Spielende verfügbar.",
                },
              },
              409,
            )
          : jsonResponse(LEADERBOARD);
      }
      throw new Error(`Unerwarteter Aufruf: ${url}`);
    });

    render(<PlayExperience gameId={GAME_ID} />);

    expect(
      await screen.findByRole("heading", { name: "Ergebnis" }),
    ).toBeInTheDocument();
    expect(
      await screen.findByText(
        "Die Rangliste erscheint, sobald deine Lehrkraft das Spiel beendet.",
      ),
    ).toBeInTheDocument();
    expect(boardCalls).toBe(1);

    await user.click(screen.getByRole("button", { name: "Aktualisieren" }));

    const table = await screen.findByRole("table", { name: "Rangliste" });
    expect(within(table).getByText("Du")).toBeInTheDocument();
    expect(boardCalls).toBe(2);
    expect(fetchMock).toHaveBeenCalledWith(
      `/api/games/${GAME_ID}/leaderboard?player_id=${PLAYER_ID}`,
      expect.objectContaining({
        cache: "no-store",
        headers: expect.any(Headers),
      }),
    );
  });
});
