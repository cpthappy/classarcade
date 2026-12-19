// Spieler-Sicht aus docs/api.md §4.2 und §4.6, abgeglichen mit
// backend/schemas/game.py und backend/schemas/api.py. Bewusst ohne Lösungen:
// correct_* und explanation kommen ausschließlich in der Antwort auf POST /answers
// oder nach der Abgabe über finish/result.

export type GameStatus = "generating" | "ready" | "partial" | "failed";

export type FeedbackMode = "immediate" | "end";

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

export type EscapeClue = {
  value: string;
  text: string;
};

export type PublicEscapeClueSet = {
  seat: string;
  lines: string[];
};

export type PublicEscapePuzzle = {
  kind: "cipher" | "code";
  prompt: string;
  clues: PublicEscapeClueSet[];
};

export type PublicEscapeDoor = {
  label: string;
  locked_text: string;
  open_text: string;
};

export type EscapeItem = {
  id: string;
  name: string;
  description: string;
};

export type PublicEscapeRoom = {
  id: string;
  ordinal: number;
  name: string;
  intro: string;
  questions: PublicQuestion[];
  puzzle?: PublicEscapePuzzle | null;
  door: PublicEscapeDoor;
  item: EscapeItem;
};

export type PublicGame = {
  schema_version: number;
  game_id: string;
  type: string;
  title: string;
  content_language: string;
  ui_language: string;
  grade_level: string;
  feedback: FeedbackMode;
  questions: PublicQuestion[];
  // escape_room: Schema v2, siehe docs/escape-room-konzept.md §8
  mode?: "solo" | "team";
  team_size?: number | null;
  rooms?: PublicEscapeRoom[];
  exit?: { label: string; finish_text: string };
};

export type EscapeTeamMember = {
  seat: string;
  player_name: string | null;
  occupied: boolean;
  solved_count: number;
  current_room: string | null;
};

export type EscapeState = {
  game_id: string;
  player_id: string;
  mode: "solo" | "team";
  seat: string | null;
  team_id: string | null;
  team_code: string | null;
  team_size: number | null;
  current_room: string;
  unlocked_rooms: string[];
  solved_items: string[];
  released_seats: string[];
  inventory: string[];
  attempts: Record<string, number>;
  door_attempts: number;
  room_ready: boolean;
  finished: boolean;
  members: EscapeTeamMember[];
  game: PublicGame | null;
};

export type TeamView = {
  game_id: string;
  team_id: string;
  code: string;
  seat: string;
  team_size: number;
  state: EscapeState;
};

export type PlaySnapshot = {
  status: GameStatus;
  expected_question_count: number;
  feedback: FeedbackMode;
  time_limit_seconds: number;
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
  | { x: number; y: number }
  | { code: string };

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
  clue?: EscapeClue | null;
  door_opened?: boolean;
  item_gained?: string | null;
  room_ready?: boolean;
  finished?: boolean;
  state?: EscapeState | null;
};

// Schlanke Antwort im Modus feedback="end" — ohne jede Lösung.
export type AnswerAck = {
  accepted: boolean;
  item_ref: string;
  answered: number;
};

export type FinishAnswer = AnswerFeedback & {
  item_ref: string;
  ordinal: number;
  given: AnswerGiven;
};

export type FinishResult = {
  game_id: string;
  player_id: string;
  player_name: string;
  finished_at: string;
  answered: number;
  expected_question_count: number;
  total_score: number;
  answers: FinishAnswer[];
};

export type LeaderboardEntry = {
  rank: number;
  player_id: string;
  player_name: string;
  score: number;
  answered: number;
};

export type LeaderboardView = {
  game_id: string;
  type: string;
  title: string;
  status: string;
  closed_at: string | null;
  players: LeaderboardEntry[];
};

export type ApiErrorBody = {
  error?: {
    code?: string;
    message?: string;
  };
};
