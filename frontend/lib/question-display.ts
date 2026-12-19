// Gemeinsame Anzeigehilfen für Vorschau und Auswertung. Die Fragetypen kommen
// aus dem Spiel-JSON (backend/schemas/game.py); hier stehen nur die deutschen
// Bezeichnungen und das Zerlegen von Lückentexten.

import type { QuestionType } from "./play-types";

export const QUESTION_TYPE_LABELS: Record<QuestionType, string> = {
  single_choice: "Eine Antwort",
  multi_select: "Mehrfachauswahl",
  ordering: "Sortieren",
  anagram: "Anagramm",
  true_false: "Richtig oder falsch",
  cloze: "Lückentext",
  short_answer: "Kurzantwort",
  numeric: "Zahl",
  hotspot: "Hotspot",
};

export function normalizeQuestionType(type: string | null | undefined): QuestionType {
  return type && type in QUESTION_TYPE_LABELS
    ? (type as QuestionType)
    : "single_choice";
}

export function questionTypeLabel(type: string | null | undefined): string {
  return QUESTION_TYPE_LABELS[normalizeQuestionType(type)];
}

export function formatDecimal(
  value: number,
  maximumFractionDigits = 10,
): string {
  return new Intl.NumberFormat("de-DE", { maximumFractionDigits }).format(value);
}

export function formatPercent(
  value: number,
  maximumFractionDigits = 2,
): string {
  return `${formatDecimal(value * 100, maximumFractionDigits)} %`;
}

export type ClozeSegment =
  | { kind: "text"; text: string }
  | { kind: "blank"; number: number };

const PLACEHOLDER = /\{\{(\d+)\}\}/g;

export function clozeSegments(text: string): ClozeSegment[] {
  const segments: ClozeSegment[] = [];
  let lastIndex = 0;

  for (const match of text.matchAll(PLACEHOLDER)) {
    const start = match.index ?? 0;
    if (start > lastIndex) {
      segments.push({ kind: "text", text: text.slice(lastIndex, start) });
    }
    segments.push({ kind: "blank", number: Number(match[1]) });
    lastIndex = start + match[0].length;
  }

  if (lastIndex < text.length) {
    segments.push({ kind: "text", text: text.slice(lastIndex) });
  }

  return segments;
}

// Ersetzt {{1}}, {{2}} … durch die gewählten Optionen. Fehlt eine Auswahl,
// bleibt der Platzhalter sichtbar, damit die Lücke nicht verschwindet.
export function fillCloze(text: string, choices: (string | undefined)[]): string {
  return text.replace(PLACEHOLDER, (whole, digits: string) => {
    const value = choices[Number(digits) - 1];
    return value ?? whole;
  });
}
