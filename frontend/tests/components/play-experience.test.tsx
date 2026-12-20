import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { PlayExperience } from "@/components/play/play-experience";
import type { PlaySnapshot, PublicQuestion } from "@/lib/play-types";

const GAME_ID = "123e4567-e89b-12d3-a456-426614174000";
const PLAYER_ID = "223e4567-e89b-12d3-a456-426614174000";

function question(fields: Partial<PublicQuestion> & Pick<PublicQuestion, "ordinal" | "type" | "prompt">): PublicQuestion {
  return {
    options: [],
    scrambled: null,
    text: null,
    blanks: null,
    time_limit_seconds: 20,
    skill: "understand",
    format: "markdown",
    diagram_svg: null,
    alt_text: null,
    image_url: null,
    image_alt: null,
    ...fields,
  };
}

function snapshot(questions: PublicQuestion[]): PlaySnapshot {
  return {
    status: "ready",
    expected_question_count: questions.length,
    feedback: "immediate",
    time_limit_seconds: 20,
    created_at: "2026-12-18T10:00:00Z",
    expires_at: "2026-12-25T10:00:00Z",
    game: {
      schema_version: 1,
      game_id: GAME_ID,
      type: "quiz_race",
      title: "Testspiel",
      content_language: "de",
      ui_language: "de",
      grade_level: "Klasse 7",
      feedback: "immediate",
      questions,
    },
  };
}

function okResponse(body: unknown): Response {
  return {
    ok: true,
    status: 200,
    json: async () => body,
  } as unknown as Response;
}

describe("PlayExperience", () => {
  beforeEach(() => {
    localStorage.setItem("classarcade.player.id", PLAYER_ID);
    localStorage.setItem("classarcade.player.name", "Mia");
    vi.stubGlobal("fetch", vi.fn());
    vi.stubGlobal(
      "matchMedia",
      vi.fn().mockReturnValue({
        matches: false,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      }),
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("zeigt bei einem ungültigen Link eine verständliche Meldung ohne Retry", async () => {
    vi.mocked(fetch).mockResolvedValue({
      ok: false,
      status: 422,
      json: async () => ({
        error: {
          code: "validation_error",
          message: "Die Anfrage ist ungültig.",
        },
      }),
    } as unknown as Response);

    render(<PlayExperience gameId="not-a-uuid" />);

    expect(
      await screen.findByRole("heading", { name: "Der Link ist ungültig" }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "Prüfe die Adresse oder frag deine Lehrkraft nach dem richtigen Link.",
      ),
    ).toBeInTheDocument();
    expect(screen.queryByText("Die Anfrage ist ungültig.")).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Nochmal versuchen" }),
    ).not.toBeInTheDocument();
  });

  it("zeigt eine Meldung, wenn der Name fehlt", async () => {
    const user = userEvent.setup();
    localStorage.removeItem("classarcade.player.name");
    const next = question({
      ordinal: 1,
      type: "single_choice",
      prompt: "Welche Farbe hat der Himmel?",
      options: ["Blau", "Grün"],
    });
    vi.mocked(fetch).mockImplementation(async (input) => {
      const url = String(input);
      if (url === `/api/games/${GAME_ID}/play`) {
        return okResponse(snapshot([next]));
      }
      throw new Error(`Unerwartete Anfrage: ${url}`);
    });

    render(<PlayExperience gameId={GAME_ID} />);

    const input = await screen.findByLabelText("Dein Name");
    await user.click(screen.getByRole("button", { name: "Los geht es" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Bitte gib deinen Namen ein.",
    );
    expect(input).toHaveAttribute("aria-invalid", "true");

    await user.type(input, "   ");
    await user.click(screen.getByRole("button", { name: "Los geht es" }));
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Bitte gib deinen Namen ein.",
    );

    await user.clear(input);
    await user.type(input, "Mia");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Los geht es" }));
    expect(
      await screen.findByRole("heading", { name: "Welche Farbe hat der Himmel?" }),
    ).toBeInTheDocument();
  });

  it("überspringt eine unbekannte Frage und zeigt die nächste", async () => {
    const user = userEvent.setup();
    const unknown = question({
      ordinal: 1,
      type: "unbekannt" as unknown as PublicQuestion["type"],
      prompt: "Diese Frage kommt aus einer neueren Version.",
    });
    const next = question({
      ordinal: 2,
      type: "single_choice",
      prompt: "Welche Farbe hat der Himmel?",
      options: ["Blau", "Grün"],
    });

    vi.mocked(fetch).mockImplementation(async (input) => {
      const url = String(input);
      if (url === `/api/games/${GAME_ID}/play`) {
        return okResponse(snapshot([unknown, next]));
      }
      throw new Error(`Unerwartete Anfrage: ${url}`);
    });

    render(<PlayExperience gameId={GAME_ID} />);

    expect(
      await screen.findByText("Diese Frage kommt aus einer neueren Version."),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Weiter" }));

    expect(
      await screen.findByRole("heading", { name: "Welche Farbe hat der Himmel?" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Blau" })).toBeInTheDocument();
    expect(
      vi.mocked(fetch).mock.calls.some(([input]) => String(input) === "/api/answers"),
    ).toBe(false);
  });

  it("zeigt an der gewählten Antwort einen Ladezustand, solange geprüft wird", async () => {
    const user = userEvent.setup();
    const choice = question({
      ordinal: 1,
      type: "single_choice",
      prompt: "Welche Farbe hat der Himmel?",
      options: ["Blau", "Grün"],
    });
    let resolveAnswer: ((response: Response) => void) | null = null;
    vi.mocked(fetch).mockImplementation(async (input) => {
      const url = String(input);
      if (url === `/api/games/${GAME_ID}/play`) {
        return okResponse(snapshot([choice]));
      }
      if (url === "/api/answers") {
        return new Promise<Response>((resolve) => {
          resolveAnswer = resolve;
        });
      }
      throw new Error(`Unerwartete Anfrage: ${url}`);
    });

    render(<PlayExperience gameId={GAME_ID} />);

    const blue = await screen.findByRole("button", { name: "Blau" });
    await user.click(blue);

    const busyBlue = screen.getByRole("button", { name: /Blau/ });
    expect(busyBlue).toHaveAttribute("aria-busy", "true");
    expect(within(busyBlue).getByText("Antwort wird geprüft …")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Grün" })).not.toHaveAttribute(
      "aria-busy",
    );

    await act(async () => {
      resolveAnswer?.(
        okResponse({
          correct: true,
          correct_index: 0,
          correct_indices: null,
          correct_order: null,
          solution: null,
          correct_value: null,
          accepted_answers: null,
          tolerance: null,
          correct_blanks: null,
          blank_results: null,
          correct_right_id: null,
          correct_hotspot: null,
          explanation: "Blau ist richtig.",
          points: 1,
          total_score: 1,
        }),
      );
    });

    expect(await screen.findByText("Richtig!")).toBeInTheDocument();
    expect(screen.getByText("1 Punkt")).toBeInTheDocument();
    expect(screen.queryByText("1")).not.toBeInTheDocument();
    expect(screen.queryByText(/Gesamt:/)).not.toBeInTheDocument();
  });

  it("sendet eine Zahl und zeigt das Feedback", async () => {
    const user = userEvent.setup();
    const numeric = question({
      ordinal: 1,
      type: "numeric",
      prompt: "Berechne $6 \\cdot 7$.",
    });
    const answerBodies: unknown[] = [];

    vi.mocked(fetch).mockImplementation(async (input, init) => {
      const url = String(input);
      if (url === `/api/games/${GAME_ID}/play`) {
        return okResponse(snapshot([numeric]));
      }
      if (url === "/api/answers") {
        answerBodies.push(JSON.parse(String(init?.body)));
        return okResponse({
          correct: true,
          correct_index: null,
          correct_indices: null,
          correct_order: null,
          solution: null,
          correct_value: 42,
          accepted_answers: null,
          tolerance: 0.5,
          correct_blanks: null,
          blank_results: null,
          correct_right_id: null,
          correct_hotspot: null,
          explanation: "Das Produkt ist $42$.",
          points: 1,
          total_score: 1,
        });
      }
      throw new Error(`Unerwartete Anfrage: ${url}`);
    });

    render(<PlayExperience gameId={GAME_ID} />);

    const input = await screen.findByLabelText("Deine Zahl");
    await user.type(input, "42");
    await user.click(screen.getByRole("button", { name: "Absenden" }));

    expect(await screen.findByText("Richtig!")).toBeInTheDocument();
    expect(screen.getByText("42 ± 0,5")).toBeInTheDocument();
    await waitFor(() => expect(answerBodies).toHaveLength(1));
    expect(answerBodies[0]).toMatchObject({
      game_id: GAME_ID,
      player_id: PLAYER_ID,
      item_ref: "q1",
      given: { value: 42 },
    });
  });

  it("zeigt während der Generierung einen Hinweis und danach die Escape Room Lobby", async () => {
    const user = userEvent.setup();
    let playCalls = 0;
    const escapeSnapshot: PlaySnapshot = {
      status: "ready",
      expected_question_count: 6,
      feedback: "immediate",
      time_limit_seconds: 20,
      created_at: "2026-12-19T10:00:00Z",
      expires_at: "2026-12-26T10:00:00Z",
      game: {
        schema_version: 2,
        game_id: GAME_ID,
        type: "escape_room",
        title: "Die drei Kammern",
        content_language: "de",
        ui_language: "de",
        grade_level: "Klasse 7",
        feedback: "immediate",
        questions: [],
        mode: "team",
        team_size: 2,
        rooms: [],
        exit: { label: "Ausgang", finish_text: "Du bist draußen!" },
      },
    };
    const lobbyState = {
      game_id: GAME_ID,
      player_id: PLAYER_ID,
      mode: "team",
      seat: null,
      team_id: null,
      team_code: null,
      team_size: 2,
      current_room: "r1",
      unlocked_rooms: ["r1"],
      solved_items: [],
      released_seats: [],
      inventory: [],
      attempts: {},
      door_attempts: 0,
      room_ready: false,
      finished: false,
      own_clue: null,
      members: [],
      game: escapeSnapshot.game,
    };

    vi.mocked(fetch).mockImplementation(async (input) => {
      const url = String(input);
      if (url === `/api/games/${GAME_ID}/play`) {
        playCalls += 1;
        if (playCalls === 1) {
          return okResponse({
            ...escapeSnapshot,
            status: "generating",
            game: null,
          });
        }
        return okResponse(escapeSnapshot);
      }
      if (url.startsWith(`/api/games/${GAME_ID}/state`)) {
        return okResponse(lobbyState);
      }
      throw new Error(`Unerwartete Anfrage: ${url}`);
    });

    render(<PlayExperience gameId={GAME_ID} />);

    expect(
      await screen.findByRole("heading", {
        name: "Die erste Frage entsteht gerade",
      }),
    ).toBeInTheDocument();
    expect(
      screen.queryByText("Dieser Spieltyp geht hier noch nicht"),
    ).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Nochmal verbinden" }));

    expect(
      await screen.findByRole("heading", { name: "Spiel im Team" }),
    ).toBeInTheDocument();
  });
});
