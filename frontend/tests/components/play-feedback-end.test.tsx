import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { PlayExperience } from "@/components/play/play-experience";
import type {
  AnswerFeedback,
  FinishResult,
  PlaySnapshot,
  PublicQuestion,
} from "@/lib/play-types";

vi.mock("@/lib/use-game-stream", () => ({
  useGameStream: vi.fn(),
}));

const GAME_ID = "123e4567-e89b-12d3-a456-426614174000";
const PLAYER_ID = "223e4567-e89b-12d3-a456-426614174000";

const QUESTIONS: PublicQuestion[] = [
  {
    ordinal: 1,
    type: "single_choice",
    prompt: "Welcher Teil der Pflanze fängt Licht ein?",
    options: ["Wurzel", "Stängel", "Blatt", "Blüte"],
    scrambled: null,
    text: null,
    blanks: null,
    time_limit_seconds: 20,
    skill: "recall",
    format: "plain",
    diagram_svg: null,
    alt_text: null,
    image_url: null,
    image_alt: null,
  },
  {
    ordinal: 2,
    type: "true_false",
    prompt: "Pflanzen atmen.",
    options: [],
    scrambled: null,
    text: null,
    blanks: null,
    time_limit_seconds: 20,
    skill: "understand",
    format: "plain",
    diagram_svg: null,
    alt_text: null,
    image_url: null,
    image_alt: null,
  },
];

function snapshot(feedback: "end" | "immediate"): PlaySnapshot {
  return {
    status: "ready",
    expected_question_count: 2,
    feedback,
    time_limit_seconds: 20,
    created_at: "2026-12-16T10:00:00Z",
    expires_at: "2026-12-23T10:00:00Z",
    game: {
      schema_version: 1,
      game_id: GAME_ID,
      type: "quiz_race",
      title: "Photosynthese",
      content_language: "de",
      ui_language: "de",
      grade_level: "Klasse 7",
      feedback,
      questions: QUESTIONS,
    },
  };
}

function result(overrides: Partial<FinishResult> = {}): FinishResult {
  return {
    game_id: GAME_ID,
    player_id: PLAYER_ID,
    player_name: "Anna",
    finished_at: "2026-12-17T12:30:00Z",
    answered: 1,
    expected_question_count: 2,
    total_score: 1,
    answers: [
      {
        item_ref: "q1",
        ordinal: 1,
        given: { index: 2 },
        correct: true,
        correct_index: 2,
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
        explanation: "Das Blatt enthält Chloroplasten.",
        points: 1,
        total_score: 1,
      },
    ],
    ...overrides,
  };
}

function leaderboard() {
  return {
    game_id: GAME_ID,
    type: "quiz_race",
    title: "Photosynthese",
    status: "ready",
    closed_at: null,
    players: [
      {
        rank: 1,
        player_id: PLAYER_ID,
        player_name: "Anna",
        score: 1,
        answered: 1,
      },
    ],
  };
}

function feedback(): AnswerFeedback {
  return {
    correct: true,
    correct_index: 2,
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
    explanation: "Das Blatt enthält Chloroplasten.",
    points: 1,
    total_score: 1,
  };
}

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as unknown as Response;
}

function notFinished(): Response {
  return jsonResponse(
    {
      error: {
        code: "not_finished",
        message: "Diese Person hat noch nicht abgegeben.",
      },
    },
    409,
  );
}

function setupPlayer() {
  localStorage.setItem("classarcade.player.id", PLAYER_ID);
  localStorage.setItem("classarcade.player.name", "Anna");
}

describe("PlayExperience im Modus end", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
    Object.defineProperty(window, "matchMedia", {
      writable: true,
      value: vi.fn().mockImplementation((query: string) => ({
        matches: false,
        media: query,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      })),
    });
    setupPlayer();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("zeigt Übersicht, speichert Antworten und erlaubt Überschreiben", async () => {
    const user = userEvent.setup();
    let answered = 0;
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockImplementation(async (input, init) => {
      const url = String(input);
      if (url === `/api/games/${GAME_ID}/play`) {
        return jsonResponse(snapshot("end"));
      }
      if (url.startsWith(`/api/games/${GAME_ID}/result`)) {
        return notFinished();
      }
      if (url === "/api/answers" && init?.method === "POST") {
        answered += 1;
        const payload = JSON.parse(String(init.body)) as {
          item_ref: string;
          given: unknown;
        };
        return jsonResponse({
          accepted: true,
          item_ref: payload.item_ref,
          answered,
        });
      }
      throw new Error(`Unerwarteter Aufruf: ${url}`);
    });

    render(<PlayExperience gameId={GAME_ID} />);

    expect(
      await screen.findByRole("heading", {
        name: "Welcher Teil der Pflanze fängt Licht ein?",
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("navigation", { name: "Fragenübersicht" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Frage 1, offen" }),
    ).toBeInTheDocument();
    expect(screen.getByText("0 von 2 beantwortet")).toBeInTheDocument();
    expect(screen.queryByText("Richtig!")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Blatt" }));

    expect(await screen.findByText("Antwort gespeichert.")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Frage 1, beantwortet" }),
    ).toBeInTheDocument();
    expect(screen.getByText("1 von 2 beantwortet")).toBeInTheDocument();

    const firstCall = fetchMock.mock.calls.find(
      ([url]) => String(url) === "/api/answers",
    );
    expect(JSON.parse(String(firstCall?.[1]?.body))).toMatchObject({
      game_id: GAME_ID,
      player_id: PLAYER_ID,
      item_ref: "q1",
      given: { index: 2 },
    });

    await user.click(screen.getByRole("button", { name: "Frage 2, offen" }));
    expect(
      await screen.findByRole("heading", { name: "Pflanzen atmen." }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Zurück" }));
    expect(
      await screen.findByRole("heading", {
        name: "Welcher Teil der Pflanze fängt Licht ein?",
      }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Blüte" }));
    expect(await screen.findByText("Änderung gespeichert.")).toBeInTheDocument();

    await waitFor(() => {
      const stored = JSON.parse(
        localStorage.getItem(`classarcade.exam.${GAME_ID}.${PLAYER_ID}`) ?? "{}",
      ) as Record<string, unknown>;
      expect(stored).toEqual({ "1": { index: 3 } });
    });
  });

  it("bestätigt die Abgabe mit offener Frage und zeigt danach das Ergebnis", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockImplementation(async (input, init) => {
      const url = String(input);
      if (url === `/api/games/${GAME_ID}/play`) {
        return jsonResponse(snapshot("end"));
      }
      if (url.startsWith(`/api/games/${GAME_ID}/result`)) {
        return notFinished();
      }
      if (url === "/api/answers") {
        return jsonResponse({ accepted: true, item_ref: "q1", answered: 1 });
      }
      if (url === `/api/games/${GAME_ID}/finish` && init?.method === "POST") {
        return jsonResponse(result());
      }
      if (url.startsWith(`/api/games/${GAME_ID}/leaderboard`)) {
        return jsonResponse(leaderboard());
      }
      throw new Error(`Unerwarteter Aufruf: ${url}`);
    });

    render(<PlayExperience gameId={GAME_ID} />);
    await screen.findByRole("heading", {
      name: "Welcher Teil der Pflanze fängt Licht ein?",
    });
    await user.click(screen.getByRole("button", { name: "Blatt" }));
    await screen.findByText("Antwort gespeichert.");

    await user.click(screen.getByRole("button", { name: "Abgeben" }));

    const dialog = screen.getByRole("group", { name: "Abgeben?" });
    expect(
      within(dialog).getByText(/Eine Frage ist noch offen/),
    ).toBeInTheDocument();
    await user.keyboard("{Escape}");
    expect(
      screen.queryByRole("group", { name: "Abgeben?" }),
    ).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Abgeben" })).toHaveFocus();

    await user.click(screen.getByRole("button", { name: "Abgeben" }));
    await user.click(
      within(screen.getByRole("group", { name: "Abgeben?" })).getByRole(
        "button",
        { name: "Ja, abgeben" },
      ),
    );

    expect(
      await screen.findByRole("heading", { name: "Ergebnis" }),
    ).toBeInTheDocument();
    expect(screen.getAllByText("1 Punkt").length).toBeGreaterThan(0);
    expect(
      screen.getByText("Du hast 1 von 2 Fragen beantwortet."),
    ).toBeInTheDocument();
    expect(screen.getByText("Richtig")).toBeInTheDocument();
    expect(screen.getByText("Das Blatt enthält Chloroplasten.")).toBeInTheDocument();
    expect(screen.getByText("Nicht beantwortet.")).toBeInTheDocument();
    expect(
      await screen.findByRole("table", { name: "Rangliste" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Abgeben" })).not.toBeInTheDocument();

    const finishCall = fetchMock.mock.calls.find(
      ([url]) => String(url) === `/api/games/${GAME_ID}/finish`,
    );
    expect(JSON.parse(String(finishCall?.[1]?.body))).toEqual({
      player_id: PLAYER_ID,
      player_name: "Anna",
    });
  });

  it("lädt das Ergebnis nach dem Neuladen über GET result", async () => {
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockImplementation(async (input) => {
      const url = String(input);
      if (url === `/api/games/${GAME_ID}/play`) {
        return jsonResponse(snapshot("end"));
      }
      if (url.startsWith(`/api/games/${GAME_ID}/result`)) {
        return jsonResponse(result());
      }
      if (url.startsWith(`/api/games/${GAME_ID}/leaderboard`)) {
        return jsonResponse(leaderboard());
      }
      throw new Error(`Unerwarteter Aufruf: ${url}`);
    });

    render(<PlayExperience gameId={GAME_ID} />);

    expect(
      await screen.findByRole("heading", { name: "Ergebnis" }),
    ).toBeInTheDocument();
    expect(
      await screen.findByRole("table", { name: "Rangliste" }),
    ).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      `/api/games/${GAME_ID}/result?player_id=${PLAYER_ID}`,
      expect.objectContaining({
        cache: "no-store",
        headers: expect.any(Headers),
      }),
    );
    expect(
      screen.queryByRole("navigation", { name: "Fragenübersicht" }),
    ).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Abgeben" })).not.toBeInTheDocument();
  });

  it("lädt bei 409 answers_locked automatisch das Ergebnis", async () => {
    const user = userEvent.setup();
    let resultCalls = 0;
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockImplementation(async (input) => {
      const url = String(input);
      if (url === `/api/games/${GAME_ID}/play`) {
        return jsonResponse(snapshot("end"));
      }
      if (url.startsWith(`/api/games/${GAME_ID}/result`)) {
        resultCalls += 1;
        return resultCalls === 1 ? notFinished() : jsonResponse(result());
      }
      if (url === "/api/answers") {
        return jsonResponse(
          {
            error: {
              code: "answers_locked",
              message: "Die Antworten sind nach der Abgabe gesperrt.",
            },
          },
          409,
        );
      }
      if (url.startsWith(`/api/games/${GAME_ID}/leaderboard`)) {
        return jsonResponse(leaderboard());
      }
      throw new Error(`Unerwarteter Aufruf: ${url}`);
    });

    render(<PlayExperience gameId={GAME_ID} />);
    await screen.findByRole("heading", {
      name: "Welcher Teil der Pflanze fängt Licht ein?",
    });
    await user.click(screen.getByRole("button", { name: "Blatt" }));

    expect(
      await screen.findByRole("heading", { name: "Ergebnis" }),
    ).toBeInTheDocument();
    expect(resultCalls).toBe(2);
  });

  it("zeigt einen Fehler beim Ergebnis-Laden und lädt per Knopf neu", async () => {
    const user = userEvent.setup();
    let resultCalls = 0;
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockImplementation(async (input) => {
      const url = String(input);
      if (url === `/api/games/${GAME_ID}/play`) {
        return jsonResponse(snapshot("end"));
      }
      if (url.startsWith(`/api/games/${GAME_ID}/result`)) {
        resultCalls += 1;
        if (resultCalls === 1) {
          return jsonResponse(
            { error: { code: "upstream_unavailable", message: "Kurz weg." } },
            503,
          );
        }
        return jsonResponse(result());
      }
      if (url.startsWith(`/api/games/${GAME_ID}/leaderboard`)) {
        return jsonResponse(leaderboard());
      }
      throw new Error(`Unerwarteter Aufruf: ${url}`);
    });

    render(<PlayExperience gameId={GAME_ID} />);

    expect(
      await screen.findByRole("heading", { name: "Das hat nicht geklappt" }),
    ).toBeInTheDocument();
    await user.click(
      screen.getByRole("button", { name: "Nochmal versuchen" }),
    );
    expect(
      await screen.findByRole("heading", { name: "Ergebnis" }),
    ).toBeInTheDocument();
    expect(resultCalls).toBe(2);
  });

  it("zeigt einen Speicherfehler an und behält den alten Stand", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockImplementation(async (input) => {
      const url = String(input);
      if (url === `/api/games/${GAME_ID}/play`) {
        return jsonResponse(snapshot("end"));
      }
      if (url.startsWith(`/api/games/${GAME_ID}/result`)) {
        return notFinished();
      }
      if (url === "/api/answers") {
        return jsonResponse(
          {
            error: {
              code: "upstream_unavailable",
              message: "Die Antwort kam nicht an.",
            },
          },
          503,
        );
      }
      throw new Error(`Unerwarteter Aufruf: ${url}`);
    });

    render(<PlayExperience gameId={GAME_ID} />);
    await screen.findByRole("heading", {
      name: "Welcher Teil der Pflanze fängt Licht ein?",
    });
    await user.click(screen.getByRole("button", { name: "Blatt" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Die Antwort kam nicht an. Bitte tippe nochmal.",
    );
    expect(screen.getByText("0 von 2 beantwortet")).toBeInTheDocument();
    expect(
      localStorage.getItem(`classarcade.exam.${GAME_ID}.${PLAYER_ID}`),
    ).toBeNull();
  });

  it("lässt den Modus immediate unverändert", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockImplementation(async (input) => {
      const url = String(input);
      if (url === `/api/games/${GAME_ID}/play`) {
        return jsonResponse(snapshot("immediate"));
      }
      if (url === "/api/answers") {
        return jsonResponse(feedback());
      }
      throw new Error(`Unerwarteter Aufruf: ${url}`);
    });

    render(<PlayExperience gameId={GAME_ID} />);
    await screen.findByRole("heading", {
      name: "Welcher Teil der Pflanze fängt Licht ein?",
    });
    expect(
      screen.queryByRole("navigation", { name: "Fragenübersicht" }),
    ).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Abgeben" })).not.toBeInTheDocument();
    expect(
      fetchMock.mock.calls.some(([url]) => String(url).includes("/result")),
    ).toBe(false);

    await user.click(screen.getByRole("button", { name: "Blatt" }));

    expect(await screen.findByText("Richtig!")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Weiter" })).toBeInTheDocument();
  });
});
