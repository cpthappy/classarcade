import type { MessageKey } from "./i18n/translate";

export type ModeId = "quiz" | "probeklausuren" | "hausaufgaben" | "escape_room";

export type Mode = {
  id: ModeId;
  href: string;
  nameKey: MessageKey;
  descriptionKey: MessageKey;
  detailKey: MessageKey;
  questionCount: number;
  available: boolean;
};

export const MODES: Mode[] = [
  {
    id: "quiz",
    href: "/create",
    nameKey: "modes.quiz.name",
    descriptionKey: "modes.quiz.description",
    detailKey: "modes.quiz.detail",
    questionCount: 5,
    available: true,
  },
  {
    id: "probeklausuren",
    href: "/probeklausuren",
    nameKey: "modes.probeklausuren.name",
    descriptionKey: "modes.probeklausuren.description",
    detailKey: "modes.probeklausuren.detail",
    questionCount: 10,
    available: true,
  },
  {
    id: "hausaufgaben",
    href: "/hausaufgaben",
    nameKey: "modes.hausaufgaben.name",
    descriptionKey: "modes.hausaufgaben.description",
    detailKey: "modes.hausaufgaben.detail",
    questionCount: 3,
    available: true,
  },
  {
    id: "escape_room",
    href: "/escape-room",
    nameKey: "modes.escape_room.name",
    descriptionKey: "modes.escape_room.description",
    detailKey: "modes.escape_room.detail",
    questionCount: 6,
    available: true,
  },
];

export function getMode(id: ModeId): Mode {
  const mode = MODES.find((entry) => entry.id === id);

  if (!mode) {
    throw new Error(`Unknown mode: ${id}`);
  }

  return mode;
}
