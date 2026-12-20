import type { AnswerFeedback, AnswerGiven } from "./play-types";

export type StoredAnswer = {
  given: AnswerGiven;
  feedback: AnswerFeedback;
};

function answersKey(gameId: string, playerId: string) {
  return `classarcade.play.${gameId}.${playerId}`;
}

export function readStoredAnswers(
  gameId: string,
  playerId: string,
): Record<number, StoredAnswer> {
  try {
    const raw = localStorage.getItem(answersKey(gameId, playerId));
    if (!raw) {
      return {};
    }

    const parsed = JSON.parse(raw) as Record<string, StoredAnswer>;
    const clean: Record<number, StoredAnswer> = {};

    for (const [key, value] of Object.entries(parsed)) {
      const ordinal = Number(key);
      if (!Number.isInteger(ordinal) || ordinal < 1) {
        continue;
      }
      if (
        typeof value?.given !== "object" ||
        value.given === null ||
        typeof value?.feedback?.points !== "number"
      ) {
        continue;
      }
      clean[ordinal] = value;
    }

    return clean;
  } catch {
    return {};
  }
}

export function writeStoredAnswers(
  gameId: string,
  playerId: string,
  answers: Record<number, StoredAnswer>,
) {
  try {
    localStorage.setItem(answersKey(gameId, playerId), JSON.stringify(answers));
  } catch {
    // Speicher voll oder gesperrt: das Spiel läuft ohne Wiederaufnahme weiter.
  }
}

function examAnswersKey(gameId: string, playerId: string) {
  return `classarcade.exam.${gameId}.${playerId}`;
}

function isAnswerGiven(value: unknown): value is AnswerGiven {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    return false;
  }
  const given = value as Record<string, unknown>;
  if (typeof given.index === "number") {
    return true;
  }
  if (
    Array.isArray(given.indices) &&
    given.indices.every((item) => typeof item === "number")
  ) {
    return true;
  }
  if (
    Array.isArray(given.order) &&
    given.order.every((item) => typeof item === "number")
  ) {
    return true;
  }
  if (typeof given.value === "boolean") {
    return true;
  }
  if (
    Array.isArray(given.blanks) &&
    given.blanks.every((item) => typeof item === "number")
  ) {
    return true;
  }
  return typeof given.text === "string";
}

export function readExamAnswers(
  gameId: string,
  playerId: string,
): Record<number, AnswerGiven> {
  try {
    const raw = localStorage.getItem(examAnswersKey(gameId, playerId));
    if (!raw) {
      return {};
    }

    const parsed = JSON.parse(raw) as Record<string, unknown>;
    const clean: Record<number, AnswerGiven> = {};
    for (const [key, value] of Object.entries(parsed)) {
      const ordinal = Number(key);
      if (!Number.isInteger(ordinal) || ordinal < 1) {
        continue;
      }
      if (isAnswerGiven(value)) {
        clean[ordinal] = value;
      }
    }
    return clean;
  } catch {
    return {};
  }
}

export function writeExamAnswers(
  gameId: string,
  playerId: string,
  answers: Record<number, AnswerGiven>,
) {
  try {
    localStorage.setItem(
      examAnswersKey(gameId, playerId),
      JSON.stringify(answers),
    );
  } catch {
    // Speicher voll oder gesperrt: die Antwort bleibt auf dem Server gespeichert.
  }
}
