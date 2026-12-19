// Renderer-Registry: type aus dem Spiel-JSON auf eine Komponente abbilden.
// Ein neuer Spieltyp braucht nur einen Eintrag hier und seine eigene Komponente.

import type { ComponentType } from "react";

import { QuizRaceRenderer } from "@/components/play/quiz-race-renderer";

import type {
  AnswerFeedback,
  AnswerGiven,
  FeedbackMode,
  PublicGame,
  PublicQuestion,
} from "./play-types";

export type RendererProps = {
  game: PublicGame;
  question: PublicQuestion;
  given: AnswerGiven | null;
  feedback: AnswerFeedback | null;
  feedbackMode?: FeedbackMode;
  pending: boolean;
  error: string | null;
  onSubmit: (given: AnswerGiven) => void;
  onContinue: () => void;
  onDraftChange?: () => void;
  onSkip: () => void;
};

export type GameRenderer = ComponentType<RendererProps>;

const RENDERERS: Record<string, GameRenderer> = {
  quiz_race: QuizRaceRenderer,
};

export function getRenderer(type: string): GameRenderer | null {
  return RENDERERS[type] ?? null;
}
