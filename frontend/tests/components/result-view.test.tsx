import { render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ResultView } from "@/components/play/result-view";
import type {
  FinishResult,
  LeaderboardView,
  PublicGame,
} from "@/lib/play-types";

const GAME: PublicGame = {
  schema_version: 1,
  game_id: "123e4567-e89b-12d3-a456-426614174000",
  type: "quiz_race",
  title: "Probeklausur",
  content_language: "de",
  ui_language: "de",
  grade_level: "Klasse 7",
  feedback: "end",
  questions: [
    {
      ordinal: 1,
      type: "single_choice",
      prompt: "Welche Antwort stimmt?",
      options: ["A", "B"],
      scrambled: null,
      text: null,
      blanks: null,
      time_limit_seconds: 20,
      skill: "understand",
      format: "markdown",
      diagram_svg: null,
      alt_text: null,
      image_url: null,
      image_alt: null,
    },
    {
      ordinal: 2,
      type: "true_false",
      prompt: "Offene Aussage.",
      options: [],
      scrambled: null,
      text: null,
      blanks: null,
      time_limit_seconds: 20,
      skill: "understand",
      format: "plain",
      diagram_svg: null,
      alt_text: null,
      image_url: null,
      image_alt: null,
    },
  ],
};

const RESULT: FinishResult = {
  game_id: GAME.game_id,
  player_id: "223e4567-e89b-12d3-a456-426614174000",
  player_name: "Anna",
  finished_at: "2026-12-17T12:30:00Z",
  answered: 1,
  expected_question_count: 2,
  total_score: 0,
  answers: [
    {
      item_ref: "q1",
      ordinal: 1,
      given: { index: 0 },
      correct: false,
      correct_index: 1,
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
      explanation: "Das ist **wichtig**.",
      points: 0,
      total_score: 0,
    },
  ],
};

const LEADERBOARD: LeaderboardView = {
  game_id: GAME.game_id,
  type: "quiz_race",
  title: "Probeklausur",
  status: "ready",
  closed_at: null,
  players: [
    {
      rank: 1,
      player_id: "323e4567-e89b-12d3-a456-426614174000",
      player_name: "Ben",
      score: 1,
      answered: 2,
    },
    {
      rank: 2,
      player_id: RESULT.player_id,
      player_name: "Anna",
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

describe("ResultView", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("zeigt falsche Antworten mit Wort, Lösung und RichText-Erklärung", async () => {
    vi.mocked(fetch).mockResolvedValue(jsonResponse(LEADERBOARD));

    render(<ResultView game={GAME} result={RESULT} />);

    expect(screen.getByText("Falsch")).toBeInTheDocument();
    expect(screen.getByText("Kein Punkt")).toBeInTheDocument();
    expect(screen.getByText("Deine Antwort")).toBeInTheDocument();
    expect(screen.getByText("Richtige Antwort")).toBeInTheDocument();
    expect(screen.getByText("B").closest("dd")).toBeInTheDocument();
    expect(screen.getByText("wichtig").tagName).toBe("STRONG");
    expect(screen.getByText("Nicht beantwortet.")).toBeInTheDocument();
    expect(
      await screen.findByRole("table", { name: "Rangliste" }),
    ).toBeInTheDocument();
  });

  it("zeigt die Rangliste mit der eigenen Person", async () => {
    vi.mocked(fetch).mockResolvedValue(jsonResponse(LEADERBOARD));

    render(<ResultView game={GAME} result={RESULT} />);

    const table = await screen.findByRole("table", { name: "Rangliste" });
    const rows = within(table).getAllByRole("row").slice(1);
    expect(within(rows[1]).getByRole("rowheader", { name: /Anna/ })).toBeInTheDocument();
    expect(within(rows[1]).getByText("Du")).toBeInTheDocument();
    expect(within(rows[0]).queryByText("Du")).not.toBeInTheDocument();
  });
});
