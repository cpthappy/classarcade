import { describe, expect, it } from "vitest";

import {
  formatCorrectAnswer,
  formatGivenAnswer,
} from "@/lib/result-display";
import type {
  AnswerFeedback,
  AnswerGiven,
  FinishAnswer,
  PublicQuestion,
} from "@/lib/play-types";

function question(overrides: Partial<PublicQuestion>): PublicQuestion {
  return {
    ordinal: 1,
    type: "single_choice",
    prompt: "Frage",
    options: [],
    scrambled: null,
    text: null,
    blanks: null,
    time_limit_seconds: 20,
    skill: "understand",
    format: "plain",
    diagram_svg: null,
    alt_text: null,
    ...overrides,
    image_url: overrides.image_url ?? null,
    image_alt: overrides.image_alt ?? null,
  };
}

function feedback(overrides: Partial<AnswerFeedback>): AnswerFeedback {
  return {
    correct: true,
    correct_index: null,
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
    explanation: "Erklärung",
    points: 1,
    total_score: 1,
    ...overrides,
  };
}

function answer(given: AnswerGiven, overrides: Partial<FinishAnswer> = {}): FinishAnswer {
  return {
    ...feedback({}),
    item_ref: "q1",
    ordinal: 1,
    given,
    ...overrides,
  };
}

describe("formatGivenAnswer", () => {
  it("zeigt die gewählte Option bei single_choice", () => {
    const q = question({ options: ["A", "B", "C"] });
    expect(formatGivenAnswer(q, answer({ index: 1 }))).toBe("B");
  });

  it("listet gewählte Optionen bei multi_select", () => {
    const q = question({ type: "multi_select", options: ["A", "B", "C", "D"] });
    expect(formatGivenAnswer(q, answer({ indices: [0, 2] }))).toBe("A, C");
  });

  it("übersetzt die gespeicherte ordering-Reihenfolge über correct_order", () => {
    // Öffentliche Optionen sind gemischt: ["Glucose", "Licht", "Wasser"].
    // Backend speichert given.order in Original-Indizes, correct_order bildet
    // Original-Index -> öffentlicher Index ab: [1, 2, 0].
    const q = question({
      type: "ordering",
      options: ["Glucose", "Licht", "Wasser"],
    });
    const result = answer(
      { order: [2, 0, 1] },
      { correct_order: [1, 2, 0], correct: false },
    );
    expect(formatGivenAnswer(q, result)).toBe("Glucose → Licht → Wasser");
  });

  it("zeigt Richtig oder Falsch bei true_false", () => {
    const q = question({ type: "true_false" });
    expect(formatGivenAnswer(q, answer({ value: false }))).toBe("Falsch");
  });

  it("zeigt die gewählten Lücken-Optionen bei cloze", () => {
    const q = question({
      type: "cloze",
      text: "{{1}} und {{2}}",
      blanks: [
        { options: ["CO2", "O2"] },
        { options: ["Glucose", "Wasser"] },
      ],
    });
    expect(formatGivenAnswer(q, answer({ blanks: [0, 1] }))).toBe(
      "Lücke 1: CO2 · Lücke 2: Wasser",
    );
  });

  it("zeigt das eingegebene Wort bei anagram", () => {
    const q = question({ type: "anagram", scrambled: "TALB" });
    expect(formatGivenAnswer(q, answer({ text: "blatt" }))).toBe("blatt");
  });
});

describe("formatCorrectAnswer", () => {
  it("zeigt die richtige Option bei single_choice", () => {
    const q = question({ options: ["A", "B", "C"] });
    expect(
      formatCorrectAnswer(q, feedback({ correct_index: 2 })),
    ).toBe("C");
  });

  it("listet richtige Optionen bei multi_select", () => {
    const q = question({ type: "multi_select", options: ["A", "B", "C", "D"] });
    expect(
      formatCorrectAnswer(q, feedback({ correct_indices: [0, 3] })),
    ).toBe("A, D");
  });

  it("zeigt die richtige Reihenfolge bei ordering", () => {
    const q = question({
      type: "ordering",
      options: ["Glucose", "Licht", "Wasser"],
    });
    expect(
      formatCorrectAnswer(q, feedback({ correct_order: [1, 2, 0] })),
    ).toBe("Licht → Wasser → Glucose");
  });

  it("zeigt Richtig oder Falsch bei true_false", () => {
    const q = question({ type: "true_false" });
    expect(formatCorrectAnswer(q, feedback({ correct_value: true }))).toBe(
      "Richtig",
    );
  });

  it("zeigt die richtigen Lücken bei cloze", () => {
    const q = question({
      type: "cloze",
      text: "{{1}} und {{2}}",
      blanks: [
        { options: ["CO2", "O2"] },
        { options: ["Glucose", "Wasser"] },
      ],
    });
    expect(
      formatCorrectAnswer(q, feedback({ correct_blanks: [0, 0] })),
    ).toBe("Lücke 1: CO2 · Lücke 2: Glucose");
  });

  it("zeigt das Lösungswort bei anagram", () => {
    const q = question({ type: "anagram", scrambled: "TALB" });
    expect(formatCorrectAnswer(q, feedback({ solution: "Blatt" }))).toBe("Blatt");
  });
});
