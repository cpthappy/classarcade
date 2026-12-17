export type ModeId = "quiz" | "probeklausuren" | "hausaufgaben";

export type Mode = {
  id: ModeId;
  href: string;
  name: string;
  description: string;
  questionCount: number;
  detail: string;
  available: boolean;
};

export const MODES: Mode[] = [
  {
    id: "quiz",
    href: "/create",
    name: "Quiz",
    description: "Fünf Fragen, alle Fragetypen.",
    questionCount: 5,
    detail:
      "Kurze Einheit für den Einstieg. Die Klasse spielt am Handy, nach jeder Antwort gibt es sofort eine Rückmeldung.",
    available: true,
  },
  {
    id: "probeklausuren",
    href: "/probeklausuren",
    name: "Probeklausuren",
    description: "Zehn Fragen, Rückmeldung am Ende.",
    questionCount: 10,
    detail:
      "Für die Vorbereitung auf eine Arbeit. Mehr Fragen am Stück, die Auswertung zeigt, wo es noch hakt.",
    available: true,
  },
  {
    id: "hausaufgaben",
    href: "/hausaufgaben",
    name: "Hausaufgaben",
    description: "Drei Fragen, sofortige Rückmeldung.",
    questionCount: 3,
    detail:
      "Für den Abschluss der Stunde. Kurz gehalten, mit sofortiger Rückmeldung zu jeder Antwort.",
    available: false,
  },
];

export function getMode(id: ModeId): Mode {
  const mode = MODES.find((entry) => entry.id === id);

  if (!mode) {
    throw new Error(`Unbekannter Modus: ${id}`);
  }

  return mode;
}
