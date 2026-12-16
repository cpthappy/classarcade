// Spieler-Sicht aus docs/api.md §4.2 und §4.6. Bewusst ohne correct_index und
// explanation: die kommen ausschließlich in der Antwort auf POST /answers.

export type GameStatus = "generating" | "ready" | "partial" | "failed";

export type ContentFormat = "markdown" | "plain";

export type PublicQuestion = {
  ordinal: number;
  prompt: string;
  options: string[];
  time_limit_seconds: number;
  format?: ContentFormat;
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

// Typagnostisch wie die Antwort-Tabelle im Backend. quiz_race nutzt { index }.
export type AnswerGiven = { index: number };

export type AnswerFeedback = {
  correct: boolean;
  correct_index: number;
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
