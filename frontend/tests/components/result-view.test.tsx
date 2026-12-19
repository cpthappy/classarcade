import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ResultView } from "@/components/play/result-view";
import type { FinishResult, PublicGame } from "@/lib/play-types";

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

describe("ResultView", () => {
  it("zeigt falsche Antworten mit Wort, Lösung und RichText-Erklärung", () => {
    render(<ResultView game={GAME} result={RESULT} />);

    expect(screen.getByText("Falsch")).toBeInTheDocument();
    expect(screen.getByText("Kein Punkt")).toBeInTheDocument();
    expect(screen.getByText("Deine Antwort")).toBeInTheDocument();
    expect(screen.getByText("Richtige Antwort")).toBeInTheDocument();
    expect(screen.getByText("B").closest("dd")).toBeInTheDocument();
    expect(screen.getByText("wichtig").tagName).toBe("STRONG");
    expect(screen.getByText("Nicht beantwortet.")).toBeInTheDocument();
  });
});
