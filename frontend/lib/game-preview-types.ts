// Vollansicht für die Lehrkraft aus docs/api.md §4.4. Enthält im Unterschied
// zur Spieler-Sicht auch die Lösungen und Erklärungen.

import type { GameStatus } from "./play-types";

export type PreviewQuestion = {
  ordinal: number;
  type?: "single_choice" | "multi_select";
  prompt: string;
  options: string[];
  correct_index?: number | null;
  correct_indices?: number[] | null;
  explanation: string;
  time_limit_seconds?: number;
  format?: string;
  diagram_svg?: string | null;
  alt_text?: string | null;
};

export type PreviewGame = {
  schema_version: number;
  game_id: string;
  type: string;
  title: string;
  // Die Vollansicht liefert das Thema noch nicht immer mit. Fehlt es, dient
  // der Titel als Ersatz in "Meine Spiele".
  topic?: string;
  content_language: string;
  ui_language: string;
  grade_level: string;
  questions: PreviewQuestion[];
};

export type FullGameView = {
  status: GameStatus;
  expected_question_count: number;
  missing_ordinals: number[];
  created_at: string;
  expires_at: string;
  game: PreviewGame | null;
};
