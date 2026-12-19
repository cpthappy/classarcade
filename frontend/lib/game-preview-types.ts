// Vollansicht für die Lehrkraft aus docs/api.md §4.4. Enthält im Unterschied
// zur Spieler-Sicht auch die Lösungen und Erklärungen.

import type {
  ContentFormat,
  GameStatus,
  HotspotArea,
  QuestionType,
  Skill,
} from "./play-types";

export type PreviewBlank = {
  options: string[];
  correct_index: number;
};

export type PreviewQuestion = {
  ordinal: number;
  type: QuestionType;
  prompt: string;
  // Bei anagram, true_false und cloze liefert das Backend null.
  options: string[] | null;
  text?: string | null;
  blanks?: PreviewBlank[] | null;
  correct_index?: number | null;
  correct_indices?: number[] | null;
  solution?: string | null;
  correct_value?: boolean | number | null;
  accepted_answers?: string[] | null;
  tolerance?: number | null;
  explanation: string;
  time_limit_seconds?: number;
  skill?: Skill;
  format?: ContentFormat;
  diagram_svg?: string | null;
  alt_text?: string | null;
  image_url?: string | null;
  image_alt?: string | null;
  hotspot?: HotspotArea | null;
};

export type PreviewEscapeClueSet = {
  seat: string;
  lines: string[];
};

export type PreviewEscapePuzzle = {
  kind: "cipher" | "code";
  prompt: string;
  answer: string;
  explanation: string;
  clues: PreviewEscapeClueSet[];
};

export type PreviewEscapeDoor = {
  label: string;
  locked_text: string;
  open_text: string;
};

export type PreviewEscapeItem = {
  id: string;
  name: string;
  description: string;
};

export type PreviewEscapeRoom = {
  id: string;
  ordinal: number;
  name: string;
  intro: string;
  questions?: PreviewQuestion[] | null;
  puzzle?: PreviewEscapePuzzle | null;
  door: PreviewEscapeDoor;
  item: PreviewEscapeItem;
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
  // escape_room: Schema v2, siehe docs/escape-room-konzept.md §8
  mode?: "solo" | "team" | null;
  team_size?: number | null;
  rooms?: PreviewEscapeRoom[];
  exit?: { label: string; finish_text: string } | null;
};

export type FullGameView = {
  status: GameStatus;
  expected_question_count: number;
  expected_room_count?: number | null;
  missing_ordinals: number[];
  created_at: string;
  expires_at: string;
  game: PreviewGame | null;
};
