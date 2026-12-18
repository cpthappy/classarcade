// Spieler-Sicht aus docs/api.md §4.2 und §4.6, abgeglichen mit
// backend/schemas/game.py und backend/schemas/api.py. Bewusst ohne Lösungen:
// correct_* und explanation kommen ausschließlich in der Antwort auf POST /answers.

export type GameStatus = "generating" | "ready" | "partial" | "failed";

export type QuestionType =
  | "single_choice"
  | "multi_select"
  | "ordering"
  | "anagram"
  | "true_false"
  | "cloze"
  | "short_answer"
  | "numeric"
  | "hotspot";

export type Skill = "recall" | "understand" | "apply" | "analyze";

export type ContentFormat = "plain" | "markdown";

export type PublicBlank = {
  options: string[];
};

export type PublicQuestion = {
  ordinal: number;
  type: QuestionType;
  prompt: string;
  options: string[];
  scrambled: string | null;
  text: string | null;
  blanks: PublicBlank[] | null;
  time_limit_seconds: number;
  skill: Skill;
  format: ContentFormat;
  diagram_svg: string | null;
  alt_text: string | null;
  image_url: string | null;
  image_alt: string | null;
};

export type PublicGame = {
  schema_version: number;
  game_id: string;
  type: string;
  title: string;
  content_language: string;
  ui_language: string;
  grade_level: string;
  questions: PublicQuestion[];
};

export type PlaySnapshot = {
  status: GameStatus;
  expected_question_count: number;
  created_at: string;
  expires_at: string;
  game: PublicGame | null;
};

// Typagnostisch wie die Antwort-Tabelle im Backend. Welche Variante gilt,
// hängt vom question.type ab.
export type AnswerGiven =
  | { index: number }
  | { indices: number[] }
  | { order: number[] }
  | { value: boolean }
  | { value: number }
  | { blanks: number[] }
  | { text: string }
  | { x: number; y: number };

export type HotspotArea = {
  x: number;
  y: number;
  radius: number;
};

export type AnswerFeedback = {
  correct: boolean;
  correct_index: number | null;
  correct_indices: number[] | null;
  correct_order: number[] | null;
  solution: string | null;
  correct_value: boolean | number | null;
  accepted_answers: string[] | null;
  tolerance: number | null;
  correct_blanks: number[] | null;
  blank_results: boolean[] | null;
  correct_right_id: string | null;
  correct_hotspot: HotspotArea | null;
  explanation: string;
  points: number;
  total_score: number;
};

export type ApiErrorBody = {
  error?: {
    code?: string;
    message?: string;
  };
};
