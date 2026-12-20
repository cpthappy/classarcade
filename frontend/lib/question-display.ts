// Gemeinsame Anzeigehilfen für Vorschau und Auswertung. Die Fragetypen kommen
// aus dem Spiel-JSON (backend/schemas/game.py); hier stehen nur die
// Bezeichnungen und das Zerlegen von Lückentexten.

import { intlLocale, type Locale } from "./i18n/locale";
import { translate, type MessageKey } from "./i18n/translate";
import type { QuestionType } from "./play-types";

export const QUESTION_TYPE_KEYS: Record<QuestionType, MessageKey> = {
  single_choice: "questionType.single_choice",
  multi_select: "questionType.multi_select",
  ordering: "questionType.ordering",
  anagram: "questionType.anagram",
  true_false: "questionType.true_false",
  cloze: "questionType.cloze",
  short_answer: "questionType.short_answer",
  numeric: "questionType.numeric",
  hotspot: "questionType.hotspot",
};

export function normalizeQuestionType(type: string | null | undefined): QuestionType {
  return type && type in QUESTION_TYPE_KEYS
    ? (type as QuestionType)
    : "single_choice";
}

export function questionTypeLabel(
  type: string | null | undefined,
  locale: Locale = "de",
): string {
  return translate(locale, QUESTION_TYPE_KEYS[normalizeQuestionType(type)]);
}

export function formatDecimal(
  value: number,
  maximumFractionDigits = 10,
  locale: Locale = "de",
): string {
  return new Intl.NumberFormat(intlLocale(locale), {
    maximumFractionDigits,
  }).format(value);
}

export function formatPercent(
  value: number,
  maximumFractionDigits = 2,
  locale: Locale = "de",
): string {
  const formatted = formatDecimal(value * 100, maximumFractionDigits, locale);
  return locale === "en" ? `${formatted}%` : `${formatted} %`;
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
