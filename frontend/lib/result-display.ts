// Anzeigehilfen für das Abschlussergebnis. Die Bewertung kommt aus dem Backend;
// hier werden nur gespeicherte Antworten und Lösungen in Text übersetzt.

import type {
  AnswerFeedback,
  FinishAnswer,
  PublicQuestion,
} from "./play-types";

function optionAt(question: PublicQuestion, index: number | undefined): string | null {
  if (index === undefined || index < 0 || index >= question.options.length) {
    return null;
  }
  return question.options[index] ?? null;
}

function joinOptions(parts: (string | null)[], separator = " → "): string | null {
  const clean = parts.filter((part): part is string => part !== null && part !== "");
  return clean.length > 0 ? clean.join(separator) : null;
}

function formatCloze(
  question: PublicQuestion,
  indices: number[] | null | undefined,
): string | null {
  if (!indices || !question.blanks) {
    return null;
  }
  const parts = indices.map((index, blankIndex) => {
    const option = question.blanks?.[blankIndex]?.options[index];
    return option === undefined
      ? `Lücke ${blankIndex + 1}: —`
      : `Lücke ${blankIndex + 1}: ${option}`;
  });
  return parts.length > 0 ? parts.join(" · ") : null;
}

export function formatGivenAnswer(
  question: PublicQuestion,
  answer: Pick<FinishAnswer, "given" | "correct_order">,
): string | null {
  const given = answer.given;

  switch (question.type) {
    case "single_choice":
      return "index" in given ? optionAt(question, given.index) : null;
    case "multi_select":
      if (!("indices" in given)) {
        return null;
      }
      return joinOptions(
        [...given.indices]
          .sort((a, b) => a - b)
          .map((index) => optionAt(question, index)),
        ", ",
      );
    case "ordering": {
      if (!("order" in given)) {
        return null;
      }
      // Das Backend speichert ordering-Antworten in Original-Indizes der Optionen.
      // correct_order bildet Original-Index -> öffentlichen Index ab.
      const map = answer.correct_order;
      const publicOrder =
        map && map.length === question.options.length
          ? given.order.map((originalIndex) => map[originalIndex] ?? originalIndex)
          : given.order;
      return joinOptions(publicOrder.map((index) => optionAt(question, index)));
    }
    case "true_false":
      return "value" in given ? (given.value ? "Richtig" : "Falsch") : null;
    case "cloze":
      return "blanks" in given
        ? formatCloze(question, given.blanks)
        : null;
    case "anagram":
      return "text" in given ? given.text : null;
    default:
      return null;
  }
}

export function formatCorrectAnswer(
  question: PublicQuestion,
  feedback: AnswerFeedback,
): string | null {
  switch (question.type) {
    case "single_choice":
      return optionAt(question, feedback.correct_index ?? undefined);
    case "multi_select":
      return joinOptions(
        (feedback.correct_indices ?? []).map((index) => optionAt(question, index)),
        ", ",
      );
    case "ordering":
      return joinOptions(
        (feedback.correct_order ?? []).map((index) => optionAt(question, index)),
      );
    case "true_false":
      return feedback.correct_value === null
        ? null
        : feedback.correct_value
          ? "Richtig"
          : "Falsch";
    case "cloze":
      return formatCloze(question, feedback.correct_blanks);
    case "anagram":
      return feedback.solution;
    default:
      return null;
  }
}
