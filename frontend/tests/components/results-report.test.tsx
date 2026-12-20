import { render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ResultsReport } from "@/app/results/[token]/results-report";

const TOKEN = "geheim-token";

function resultsView() {
  return {
    game: {
      game_id: "123e4567-e89b-12d3-a456-426614174000",
      title: "Photosynthese Quiz",
      topic: "Photosynthese",
      grade_level: "Klasse 7",
      content_language: "de",
      ui_language: "de",
      status: "ready",
      created_at: "2026-12-16T10:00:00Z",
      expires_at: "2026-12-23T10:00:00Z",
    },
    players: [
      {
        player_id: "223e4567-e89b-12d3-a456-426614174000",
        player_name: "Mia",
        answered: 8,
        correct: 6,
        score: 6,
        answers: [
          {
            ordinal: 1,
            given_index: null,
            given_indices: [0, 1],
            given_order: null,
            given_text: null,
            given_value: null,
            given_blanks: null,
            correct: false,
            points: 0,
          },
          {
            ordinal: 2,
            given_index: null,
            given_indices: null,
            given_order: [0, 1, 2],
            given_text: null,
            given_value: null,
            given_blanks: null,
            correct: true,
            points: 1,
          },
          {
            ordinal: 3,
            given_index: null,
            given_indices: null,
            given_order: null,
            given_text: "photosynthese",
            given_value: null,
            given_blanks: null,
            correct: true,
            points: 1,
          },
          {
            ordinal: 4,
            given_index: null,
            given_indices: null,
            given_order: null,
            given_text: null,
            given_value: false,
            given_blanks: null,
            correct: false,
            points: 0,
          },
          {
            ordinal: 5,
            given_index: null,
            given_indices: null,
            given_order: null,
            given_text: null,
            given_value: null,
            given_blanks: [0, 0],
            correct: true,
            points: 1,
          },
          {
            ordinal: 6,
            given_index: null,
            given_indices: null,
            given_order: null,
            given_text: "sauerstoff",
            given_value: null,
            given_blanks: null,
            correct: true,
            points: 1,
          },
          {
            ordinal: 7,
            given_index: null,
            given_indices: null,
            given_order: null,
            given_text: null,
            given_value: null,
            given_number: 42,
            given_blanks: null,
            correct: true,
            points: 1,
          },
          {
            ordinal: 8,
            given_index: null,
            given_indices: null,
            given_order: null,
            given_text: null,
            given_value: null,
            given_blanks: null,
            given_x: 0.52,
            given_y: 0.5,
            correct: true,
            points: 1,
          },
        ],
      },
    ],
    questions: [
      {
        ordinal: 1,
        type: "multi_select",
        skill: "recall",
        prompt: "Welche Teile gehören zur Pflanze?",
        options: ["Wurzel", "Blatt", "Stein", "Blüte"],
        correct_index: null,
        correct_indices: [0, 1, 3],
        correct_order: null,
        solution: null,
        text: null,
        blanks: null,
        correct_value: null,
        correct_blanks: null,
        blank_counts: null,
        explanation: "Wurzel, Blatt und Blüte sind Pflanzenteile.",
        answered: 1,
        correct: 0,
        correct_rate: 0,
        given_counts: [1, 1, 0, 0],
      },
      {
        ordinal: 2,
        type: "ordering",
        skill: "understand",
        prompt: "Bringe die Schritte in Reihenfolge.",
        options: ["Samen", "Keimling", "Pflanze"],
        correct_index: null,
        correct_indices: null,
        correct_order: [0, 1, 2],
        solution: null,
        text: null,
        blanks: null,
        correct_value: null,
        correct_blanks: null,
        blank_counts: null,
        explanation: "Aus dem Samen wächst erst ein Keimling.",
        answered: 1,
        correct: 1,
        correct_rate: 1,
        given_counts: [1, 1, 1],
      },
      {
        ordinal: 3,
        type: "anagram",
        skill: "recall",
        prompt: "Ordne die Buchstaben.",
        options: [],
        correct_index: null,
        correct_indices: null,
        correct_order: null,
        solution: "Photosynthese",
        text: null,
        blanks: null,
        correct_value: null,
        correct_blanks: null,
        blank_counts: null,
        explanation: "So heißt der Vorgang in der Pflanze.",
        answered: 1,
        correct: 1,
        correct_rate: 1,
        given_counts: [],
      },
      {
        ordinal: 4,
        type: "true_false",
        skill: "understand",
        prompt: "Pflanzen atmen.",
        options: [],
        correct_index: null,
        correct_indices: null,
        correct_order: null,
        solution: null,
        text: null,
        blanks: null,
        correct_value: true,
        correct_blanks: null,
        blank_counts: null,
        explanation: "Pflanzen nehmen Sauerstoff auf.",
        answered: 1,
        correct: 0,
        correct_rate: 0,
        given_counts: [1, 0],
      },
      {
        ordinal: 5,
        type: "cloze",
        skill: "apply",
        prompt: "Ergänze den Satz.",
        options: [],
        correct_index: null,
        correct_indices: null,
        correct_order: null,
        solution: null,
        text: "Pflanzen nehmen {{1}} auf und geben {{2}} ab.",
        blanks: [
          ["Wasser", "Licht"],
          ["Sauerstoff", "Stickstoff"],
        ],
        correct_value: null,
        correct_blanks: [0, 0],
        blank_counts: [
          [1, 0],
          [1, 0],
        ],
        explanation: "Pflanzen nehmen Wasser auf.",
        answered: 1,
        correct: 1,
        correct_rate: 1,
        given_counts: [],
      },
      {
        ordinal: 6,
        type: "short_answer",
        skill: "recall",
        prompt: "Nenne das Gas.",
        options: [],
        correct_index: null,
        correct_indices: null,
        correct_order: null,
        solution: null,
        text: null,
        blanks: null,
        correct_value: null,
        accepted_answers: ["Sauerstoff", "O2"],
        tolerance: null,
        correct_blanks: null,
        blank_counts: null,
        hotspot: null,
        explanation: "Sauerstoff entsteht dabei.",
        answered: 1,
        correct: 1,
        correct_rate: 1,
        given_counts: [],
      },
      {
        ordinal: 7,
        type: "numeric",
        skill: "apply",
        prompt: "Berechne 6 mal 7.",
        options: [],
        correct_index: null,
        correct_indices: null,
        correct_order: null,
        solution: null,
        text: null,
        blanks: null,
        correct_value: 42,
        accepted_answers: null,
        tolerance: 0.5,
        correct_blanks: null,
        blank_counts: null,
        hotspot: null,
        explanation: "Das Produkt ist 42.",
        answered: 1,
        correct: 1,
        correct_rate: 1,
        given_counts: [],
      },
      {
        ordinal: 8,
        type: "hotspot",
        skill: "apply",
        prompt: "Tippe auf das Blatt.",
        options: [],
        correct_index: null,
        correct_indices: null,
        correct_order: null,
        solution: null,
        text: null,
        blanks: null,
        correct_value: null,
        accepted_answers: null,
        tolerance: null,
        correct_blanks: null,
        blank_counts: null,
        hotspot: { x: 0.5, y: 0.5, radius: 0.1 },
        explanation: "Der Zielbereich ist markiert.",
        answered: 1,
        correct: 1,
        correct_rate: 1,
        given_counts: [],
      },
    ],
  };
}

function okResponse(body: unknown): Response {
  return {
    ok: true,
    status: 200,
    json: async () => body,
  } as unknown as Response;
}

describe("ResultsReport mit allen Fragetypen", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("zeigt richtige Antworten, Verteilungen und gegebene Antworten je Typ", async () => {
    vi.mocked(fetch).mockResolvedValue(okResponse(resultsView()));

    render(<ResultsReport token={TOKEN} />);

    expect((await screen.findAllByText("Photosynthese Quiz")).length).toBeGreaterThan(0);

    expect(screen.getByText("Mehrfachauswahl")).toBeInTheDocument();
    expect(screen.getByText("Sortieren")).toBeInTheDocument();
    expect(screen.getByText("Anagramm")).toBeInTheDocument();
    expect(screen.getByText("Richtig oder falsch")).toBeInTheDocument();
    expect(screen.getByText("Lückentext")).toBeInTheDocument();
    expect(screen.getByText("Kurzantwort")).toBeInTheDocument();
    expect(screen.getByText("Zahl")).toBeInTheDocument();
    expect(screen.getByText("Hotspot")).toBeInTheDocument();

    expect(
      screen.getByText("So oft wurde jede Option gewählt (Mehrfachauswahl)"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("So oft stand die Option an der richtigen Stelle"),
    ).toBeInTheDocument();
    expect(screen.getByText("So oft wurde geantwortet")).toBeInTheDocument();
    expect(screen.getByText("So oft wurde je Lücke gewählt")).toBeInTheDocument();

    expect(screen.getByText("Wurzel · Blatt · Blüte")).toBeInTheDocument();
    expect(screen.getAllByText("Samen → Keimling → Pflanze").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Photosynthese").length).toBeGreaterThan(0);
    expect(
      screen.getAllByText("Pflanzen nehmen Wasser auf und geben Sauerstoff ab.").length,
    ).toBeGreaterThan(0);

    expect(screen.getByText("Gegebene Antworten")).toBeInTheDocument();
    expect(screen.getByText("Lücke 1")).toBeInTheDocument();
    expect(screen.getByText("Lücke 2")).toBeInTheDocument();
    expect(screen.getByText("Sauerstoff oder O2")).toBeInTheDocument();
    expect(screen.getAllByText("42 ± 0,5").length).toBeGreaterThan(0);
    expect(
      screen.getByText("x 50 %, y 50 %, Radius 10 %"),
    ).toBeInTheDocument();
    expect(screen.getByText("x 52 %, y 50 %")).toBeInTheDocument();
  });

  it("zeigt ein Bild an der Frage, wenn der Vertrag die Felder liefert", async () => {
    const view = resultsView();
    Object.assign(view.questions[0], {
      image_url: "/api/media/questions/123/1?v=abcd1234",
      image_alt: "Foto der Pflanze",
    });
    vi.mocked(fetch).mockResolvedValue(okResponse(view));

    render(<ResultsReport token={TOKEN} />);

    const image = await screen.findByRole("img", { name: "Foto der Pflanze" });
    expect(image).toHaveAttribute(
      "src",
      "/api/media/questions/123/1?v=abcd1234",
    );
  });

  it("zeigt die Escape Room Auswertung mit Teams und verteilten Hinweisen", async () => {
    const escapeView = {
      game: {
        game_id: "123e4567-e89b-12d3-a456-426614174000",
        type: "escape_room",
        title: "Die drei Kammern",
        topic: "Photosynthese",
        grade_level: "Klasse 7",
        content_language: "de",
        ui_language: "de",
        mode: "team",
        team_size: 2,
        status: "ready",
        created_at: "2026-12-19T10:00:00Z",
        expires_at: "2026-12-26T10:00:00Z",
      },
      players: [
        {
          player_id: "223e4567-e89b-12d3-a456-426614174000",
          player_name: "Anna",
          answered: 1,
          correct: 1,
          score: 2,
          answers: [],
          seat: "A",
          team_code: "K7M2QX",
          current_room: "r2",
          inventory: ["i1"],
        },
        {
          player_id: "323e4567-e89b-12d3-a456-426614174000",
          player_name: "Ben",
          answered: 1,
          correct: 1,
          score: 2,
          answers: [],
          seat: "B",
          team_code: "K7M2QX",
          current_room: "r2",
          inventory: ["i1"],
        },
      ],
      questions: [],
      escape_teams: [
        {
          team_id: "423e4567-e89b-12d3-a456-426614174000",
          code: "K7M2QX",
          current_room: "r2",
          unlocked_rooms: ["r1", "r2"],
          solved_items: ["r1_puzzle"],
          released_seats: [],
          inventory: ["i1"],
          door_attempts: 1,
          finished: false,
          members: [
            { seat: "A", player_id: "223e4567-e89b-12d3-a456-426614174000", player_name: "Anna", occupied: true, solved: 1, score: 2 },
            { seat: "B", player_id: "323e4567-e89b-12d3-a456-426614174000", player_name: "Ben", occupied: true, solved: 1, score: 2 },
          ],
        },
      ],
      escape_rooms: [
        {
          id: "r1",
          ordinal: 1,
          name: "Die dunkle Kammer",
          intro: "Du erwachst in einem Raum ohne Licht.",
          door_label: "Tür zur nächsten Kammer",
          item_id: "i1",
          item_name: "Blattlinse",
          item_description: "Eine Linse aus Blattgrün.",
          questions: [],
          puzzle: {
            kind: "code",
            prompt: "Findet den Code für das erste Schloss.",
            answer: "47",
            explanation: "Vier und sieben ergeben 47.",
            clues: [
              { seat: "A", lines: ["Die erste Ziffer ist die Zahl der Himmelsrichtungen."] },
              { seat: "B", lines: ["Die zweite Ziffer ist die Zahl der Wochentage."] },
            ],
            solved: 1,
          },
        },
      ],
    };
    vi.mocked(fetch).mockResolvedValue(okResponse(escapeView));

    render(<ResultsReport token={TOKEN} />);

    expect((await screen.findAllByText("Die drei Kammern")).length).toBeGreaterThan(0);
    expect(screen.getByText("Teams")).toBeInTheDocument();
    expect(screen.getByText("Team K7M2QX")).toBeInTheDocument();
    expect(screen.getByText("Türversuche: 1")).toBeInTheDocument();
    expect(screen.getByText("Gemeinsames Rätsel · Code")).toBeInTheDocument();
    expect(
      screen.getByText("Die erste Ziffer ist die Zahl der Himmelsrichtungen."),
    ).toBeInTheDocument();
    expect(screen.getByText("47")).toBeInTheDocument();
    expect(screen.getByText("Gelöst von 1 Team")).toBeInTheDocument();
    expect(screen.getByText("Räume im Detail")).toBeInTheDocument();
  });

  it("rendert ohne Bildfelder kein Bild", async () => {
    vi.mocked(fetch).mockResolvedValue(okResponse(resultsView()));

    render(<ResultsReport token={TOKEN} />);

    await screen.findAllByText("Photosynthese Quiz");
    expect(document.querySelector("img")).toBeNull();
  });

  it("markiert bei Richtig/Falsch die richtige Antwort mit richtig", async () => {
    const view = resultsView();
    view.questions = view.questions.filter(
      (question) => question.type === "true_false",
    );
    vi.mocked(fetch).mockResolvedValue(okResponse(view));

    render(<ResultsReport token={TOKEN} />);

    const label = await screen.findByText("So oft wurde geantwortet");
    const list = label.nextElementSibling as HTMLElement;
    const correctRow = within(list)
      .getAllByRole("listitem")
      .find((item) => item.textContent?.includes("Richtig"));
    expect(correctRow).toBeDefined();
    expect(within(correctRow as HTMLElement).getByText("richtig")).toBeInTheDocument();
  });

  it("zeigt bei 404 den lokalisierten Titel, die Backend-Meldung und den Hinweis", async () => {
    vi.mocked(fetch).mockResolvedValue({
      ok: false,
      status: 404,
      json: async () => ({
        error: {
          code: "game_not_found",
          message: "Backend: Auswertung nicht gefunden.",
        },
      }),
    } as unknown as Response);

    render(<ResultsReport token={TOKEN} />);

    expect(
      await screen.findByRole("heading", { name: "Diese Auswertung gibt es nicht." }),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Backend: Auswertung nicht gefunden."),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Der Link enthält einen geheimen Schlüssel/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "Frage die Person, die das Spiel angelegt hat, nach dem vollständigen Link.",
      ),
    ).toBeInTheDocument();
  });

  it("zeigt bei 410 den lokalisierten Titel und die Backend-Meldung", async () => {
    vi.mocked(fetch).mockResolvedValue({
      ok: false,
      status: 410,
      json: async () => ({
        error: {
          code: "game_expired",
          message: "Backend: Spiel abgelaufen.",
        },
      }),
    } as unknown as Response);

    render(<ResultsReport token={TOKEN} />);

    expect(
      await screen.findByRole("heading", {
        name: "Dieses Spiel ist nicht mehr verfügbar.",
      }),
    ).toBeInTheDocument();
    expect(screen.getByText("Backend: Spiel abgelaufen.")).toBeInTheDocument();
    expect(
      screen.getByText(
        "Auswertungen bleiben sieben Tage nach dem Anlegen abrufbar. Danach werden die Antworten gelöscht.",
      ),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Erneut versuchen" }),
    ).not.toBeInTheDocument();
  });
});
