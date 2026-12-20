import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { GamePreview } from "@/components/game/game-preview";
import type { FullGameView } from "@/lib/game-preview-types";
import { saveResultToken } from "@/lib/share";

vi.mock("@/lib/use-game-stream", () => ({
  useGameStream: vi.fn(),
}));

const GAME_ID = "123e4567-e89b-12d3-a456-426614174000";
const TOKEN = "geheim-token";

function readyView(): FullGameView {
  return {
    status: "ready",
    expected_question_count: 8,
    missing_ordinals: [],
    created_at: "2026-12-16T10:00:00Z",
    expires_at: "2026-12-23T10:00:00Z",
    game: {
      schema_version: 1,
      game_id: GAME_ID,
      type: "quiz_race",
      title: "Photosynthese Quiz",
      content_language: "de",
      ui_language: "de",
      grade_level: "Klasse 7",
      questions: [
        {
          ordinal: 1,
          type: "multi_select",
          prompt: "Welche Teile gehören zur Pflanze?",
          options: ["Wurzel", "Blatt", "Stein", "Blüte"],
          correct_indices: [0, 1, 3],
          explanation: "Wurzel, Blatt und Blüte sind Pflanzenteile.",
          time_limit_seconds: 20,
        },
        {
          ordinal: 2,
          type: "ordering",
          prompt: "Bringe die Schritte in Reihenfolge.",
          options: ["Samen", "Keimling", "Pflanze"],
          explanation: "Aus dem Samen wächst erst ein Keimling.",
          time_limit_seconds: 20,
        },
        {
          ordinal: 3,
          type: "anagram",
          prompt: "Ordne die Buchstaben.",
          options: null,
          solution: "Photosynthese",
          explanation: "So heißt der Vorgang in der Pflanze.",
          time_limit_seconds: 20,
        },
        {
          ordinal: 4,
          type: "true_false",
          prompt: "Pflanzen atmen.",
          options: null,
          correct_value: true,
          explanation: "Pflanzen nehmen Sauerstoff auf.",
          time_limit_seconds: 20,
        },
        {
          ordinal: 5,
          type: "cloze",
          prompt: "Ergänze den Satz.",
          options: null,
          text: "Pflanzen nehmen {{1}} auf und geben {{2}} ab.",
          blanks: [
            { options: ["Wasser", "Licht"], correct_index: 0 },
            { options: ["Sauerstoff", "Stickstoff"], correct_index: 0 },
          ],
          explanation: "Pflanzen nehmen Wasser auf.",
          time_limit_seconds: 20,
        },
        {
          ordinal: 6,
          type: "short_answer",
          prompt: "Nenne das Gas.",
          options: null,
          accepted_answers: ["Sauerstoff", "O2"],
          explanation: "Sauerstoff entsteht dabei.",
          time_limit_seconds: 20,
        },
        {
          ordinal: 7,
          type: "numeric",
          prompt: "Berechne 6 mal 7.",
          options: null,
          correct_value: 42,
          tolerance: 0.5,
          explanation: "Das Produkt ist 42.",
          time_limit_seconds: 20,
        },
        {
          ordinal: 8,
          type: "hotspot",
          prompt: "Tippe auf das Blatt.",
          options: null,
          diagram_svg:
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><circle cx="50" cy="50" r="10"/></svg>',
          alt_text: "Diagramm einer Pflanze",
          hotspot: { x: 0.5, y: 0.5, radius: 0.1 },
          explanation: "Der Zielbereich ist markiert.",
          time_limit_seconds: 20,
        },
      ],
    },
  };
}

function okResponse(body: unknown, status = 200): Response {
  return {
    ok: true,
    status,
    json: async () => body,
  } as unknown as Response;
}

describe("GamePreview mit allen Fragetypen", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("stellt alle Fragetypen dar", async () => {
    saveResultToken(GAME_ID, TOKEN);
    vi.mocked(fetch).mockResolvedValue(okResponse(readyView()));

    render(<GamePreview gameId={GAME_ID} />);

    expect(await screen.findByText("Photosynthese Quiz")).toBeInTheDocument();
    expect(screen.getByText("Mehrfachauswahl")).toBeInTheDocument();
    expect(screen.getByText("Sortieren")).toBeInTheDocument();
    expect(screen.getByText("Anagramm")).toBeInTheDocument();
    expect(screen.getByText("Richtig oder falsch")).toBeInTheDocument();
    expect(screen.getByText("Lückentext")).toBeInTheDocument();
    expect(screen.getByText("Kurzantwort")).toBeInTheDocument();
    expect(screen.getByText("Zahl")).toBeInTheDocument();
    expect(screen.getByText("Hotspot")).toBeInTheDocument();

    expect(screen.getByText("Mehr als eine Antwort ist richtig.")).toBeInTheDocument();
    expect(screen.getByText("Richtige Reihenfolge")).toBeInTheDocument();
    expect(screen.getByText("Keimling")).toBeInTheDocument();
    expect(screen.getByText("Lösungswort")).toBeInTheDocument();
    expect(screen.getByText("Richtige Antwort")).toBeInTheDocument();
    expect(screen.getByText("Falsch")).toBeInTheDocument();
    expect(screen.getByText("Lücke 1")).toBeInTheDocument();
    expect(screen.getByText("Lücke 2")).toBeInTheDocument();
    expect(screen.getAllByText("Wasser").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Sauerstoff").length).toBeGreaterThan(0);
    expect(screen.getByText("Akzeptierte Antworten")).toBeInTheDocument();
    expect(screen.getByText("Sauerstoff oder O2")).toBeInTheDocument();
    expect(screen.getByText("42 ± 0,5")).toBeInTheDocument();
    expect(screen.getByText("Zielbereich")).toBeInTheDocument();
    expect(
      screen.getByText("x 50 %, y 50 %, Radius 10 %"),
    ).toBeInTheDocument();
  });
});
