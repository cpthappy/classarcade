import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { EscapeRoomExperience } from "@/components/play/escape-room-experience";
import type {
  AnswerFeedback,
  EscapeState,
  PlaySnapshot,
  PublicEscapeRoom,
  PublicGame,
  PublicQuestion,
} from "@/lib/play-types";

const GAME_ID = "123e4567-e89b-12d3-a456-426614174000";
const PLAYER_ID = "223e4567-e89b-12d3-a456-426614174000";
const TEAM_ID = "323e4567-e89b-12d3-a456-426614174000";

function question(ordinal: number, prompt: string): PublicQuestion {
  return {
    ordinal,
    type: "single_choice",
    prompt,
    options: ["Wurzel", "Stängel", "Blatt", "Blüte"],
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
  };
}

function room(ordinal: number, name: string): PublicEscapeRoom {
  return {
    id: `r${ordinal}`,
    ordinal,
    name,
    intro: `Du betrittst ${name} und siehst eine Pflanze.`,
    questions: [
      question(1, `Frage 1 aus ${name}`),
      question(2, `Frage 2 aus ${name}`),
    ],
    puzzle: {
      kind: ordinal === 2 ? "cipher" : "code",
      prompt: `Gemeinsames Rätsel in ${name}`,
      clues: [
        {
          seat: "A",
          lines: [`Hinweis A aus ${name}`, `Zweiter Hinweis A aus ${name}`],
        },
      ],
    },
    door: {
      label: `Tür aus ${name}`,
      locked_text: "Die Tür bleibt zu, bis das Rätsel gelöst ist.",
      open_text: "Ein Klicken, die Tür schwingt auf.",
    },
    item: {
      id: `i${ordinal}`,
      name: `Gegenstand ${ordinal}`,
      description: `Ein Fundstück aus ${name}.`,
    },
  };
}

function game(mode: "team" | "solo"): PublicGame {
  return {
    schema_version: 2,
    game_id: GAME_ID,
    type: "escape_room",
    mode,
    team_size: mode === "team" ? 2 : null,
    title: "Die drei Kammern",
    content_language: "de",
    ui_language: "de",
    grade_level: "Klasse 7",
    feedback: "immediate",
    questions: [],
    rooms: [
      room(1, "Die dunkle Kammer"),
      room(2, "Die grüne Kammer"),
      room(3, "Die helle Kammer"),
    ],
    exit: { label: "Ausgang", finish_text: "Frischer Sauerstoff strömt herein." },
  };
}

function teamState(overrides: Partial<EscapeState> = {}): EscapeState {
  return {
    game_id: GAME_ID,
    player_id: PLAYER_ID,
    mode: "team",
    seat: "A",
    team_id: TEAM_ID,
    team_code: "K7M2QX",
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
    members: [
      { seat: "A", player_name: "Mia", occupied: true, solved_count: 0, current_room: "r1" },
      { seat: "B", player_name: "Ben", occupied: true, solved_count: 0, current_room: "r1" },
    ],
    game: game("team"),
    ...overrides,
  };
}

function snapshot(): PlaySnapshot {
  return {
    status: "ready",
    expected_question_count: 6,
    feedback: "immediate",
    time_limit_seconds: 20,
    created_at: "2026-12-19T10:00:00Z",
    expires_at: "2026-12-26T10:00:00Z",
    game: game("team"),
  };
}

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as unknown as Response;
}

function feedback(overrides: Partial<AnswerFeedback> = {}): AnswerFeedback {
  return {
    correct: true,
    correct_index: null,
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
    explanation: "Vier und sieben ergeben 47.",
    points: 2,
    total_score: 2,
    door_opened: false,
    item_gained: null,
    room_ready: false,
    finished: false,
    state: null,
    ...overrides,
  };
}

function renderExperience() {
  return render(
    <EscapeRoomExperience
      gameId={GAME_ID}
      snapshot={snapshot()}
      playerId={PLAYER_ID}
      playerName="Mia"
    />,
  );
}

describe("EscapeRoomExperience", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("zeigt die Teamlobby und legt ein Team an", async () => {
    const user = userEvent.setup();
    const lobby = teamState({
      seat: null,
      team_id: null,
      team_code: null,
      members: [],
      game: { ...game("team"), rooms: [] },
    });
    const inRoom = teamState();
    const fetchMock = fetch as unknown as ReturnType<typeof vi.fn>;
    fetchMock.mockImplementation(async (input: RequestInfo, init?: RequestInit) => {
      const url = String(input);
      if (url.includes("/state")) {
        return jsonResponse(lobby);
      }
      if (url.includes("/teams") && init?.method === "POST") {
        return jsonResponse(
          {
            game_id: GAME_ID,
            team_id: TEAM_ID,
            code: "K7M2QX",
            seat: "A",
            team_size: 2,
            state: inRoom,
          },
          201,
        );
      }
      throw new Error(`Unerwarteter Aufruf: ${url}`);
    });

    renderExperience();

    expect(
      await screen.findByRole("heading", { name: "Spiel im Team" }),
    ).toBeInTheDocument();
    expect(screen.queryByLabelText("Teamcode")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Team erstellen" }));

    expect(await screen.findByText("Die dunkle Kammer")).toBeInTheDocument();
    expect(screen.getByText("Gemeinsames Rätsel in Die dunkle Kammer")).toBeInTheDocument();
    expect(screen.getByText("Hinweis A aus Die dunkle Kammer")).toBeInTheDocument();
    expect(screen.getByText("Deine Hinweise · Sitz A")).toBeInTheDocument();
    expect(screen.queryByText(/Hinweis B/)).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Team einladen" }));
    expect(
      screen.getByRole("link", { name: /\?team=K7M2QX/ }),
    ).toBeInTheDocument();
  });

  it("tritt über den Team-Link automatisch bei und zeigt die eigenen Hinweise", async () => {
    const user = userEvent.setup();
    window.history.replaceState(null, "", `/play/${GAME_ID}?team=K7M2QX`);
    const lobby = teamState({
      seat: null,
      team_id: null,
      team_code: null,
      members: [],
      game: { ...game("team"), rooms: [] },
    });
    const inRoom = teamState();
    const fetchMock = fetch as unknown as ReturnType<typeof vi.fn>;
    const joinBodies: unknown[] = [];
    fetchMock.mockImplementation(async (input: RequestInfo, init?: RequestInit) => {
      const url = String(input);
      if (url.includes("/state")) {
        return jsonResponse(lobby);
      }
      if (url.includes("/teams/join") && init?.method === "POST") {
        joinBodies.push(JSON.parse(String(init.body)));
        return jsonResponse({
          game_id: GAME_ID,
          team_id: TEAM_ID,
          code: "K7M2QX",
          seat: "B",
          team_size: 2,
          state: inRoom,
        });
      }
      throw new Error(`Unerwarteter Aufruf: ${url}`);
    });

    try {
      renderExperience();

      expect(await screen.findByText("Die dunkle Kammer")).toBeInTheDocument();
      expect(joinBodies).toHaveLength(1);
      expect(joinBodies[0]).toMatchObject({
        player_id: PLAYER_ID,
        player_name: "Mia",
        code: "K7M2QX",
      });
      expect(window.location.search).toBe("");
      expect(screen.queryByLabelText("Teamcode")).not.toBeInTheDocument();
    } finally {
      window.history.replaceState(null, "", "/");
    }
  });

  it("prüft die gemeinsame Lösung und öffnet bei Treffer die nächste Tür", async () => {
    const user = userEvent.setup();
    const solvedState = teamState({
      solved_items: ["r1_puzzle"],
      current_room: "r2",
      unlocked_rooms: ["r1", "r2"],
      inventory: ["i1"],
      door_attempts: 1,
      game: {
        ...game("team"),
        rooms: [
          game("team").rooms![0],
          {
            ...game("team").rooms![1],
            puzzle: {
              kind: "cipher",
              prompt: "Gemeinsames Rätsel in Die grüne Kammer",
              clues: [{ seat: "A", lines: ["Hinweis A aus Raum 2"] }],
            },
          },
          game("team").rooms![2],
        ],
      },
    });
    const fetchMock = fetch as unknown as ReturnType<typeof vi.fn>;
    fetchMock.mockImplementation(async (input: RequestInfo, init?: RequestInit) => {
      const url = String(input);
      if (url.includes("/state")) {
        return jsonResponse(teamState());
      }
      if (url === "/api/answers" && init?.method === "POST") {
        const body = JSON.parse(String(init.body)) as {
          item_ref: string;
          given: { text: string };
        };
        expect(body.item_ref).toBe("r1_puzzle");
        if (body.given.text === "00") {
          return jsonResponse(
            feedback({
              correct: false,
              explanation: "Das ist noch nicht die Lösung.",
              points: 0,
              total_score: 0,
              state: { ...teamState(), door_attempts: 1 },
            }),
          );
        }
        return jsonResponse(
          feedback({
            explanation: "Vier und sieben ergeben 47.",
            door_opened: true,
            item_gained: "i1",
            state: solvedState,
          }),
        );
      }
      throw new Error(`Unerwarteter Aufruf: ${url}`);
    });

    renderExperience();

    expect(
      await screen.findByText("Gemeinsames Rätsel in Die dunkle Kammer"),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Gemeinsame Lösung")).toHaveAttribute(
      "maxlength",
      "24",
    );

    await user.type(screen.getByLabelText("Gemeinsame Lösung"), "00");
    await user.click(screen.getByRole("button", { name: "Lösung prüfen" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Das ist noch nicht die Lösung.",
    );
    expect(screen.getByText("Fehlversuche an diesem Rätsel: 1")).toBeInTheDocument();

    await user.clear(screen.getByLabelText("Gemeinsame Lösung"));
    await user.type(screen.getByLabelText("Gemeinsame Lösung"), "47");
    await user.click(screen.getByRole("button", { name: "Lösung prüfen" }));

    expect(await screen.findByText("Vier und sieben ergeben 47.")).toBeInTheDocument();
    expect(screen.getByText("Gegenstand gefunden: Gegenstand 1")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Weiter" }));

    await waitFor(() =>
      expect(screen.getByText("Die grüne Kammer")).toBeInTheDocument(),
    );
  });

  it("klappt den Einladen Bereich mit dem Button auf und zu", async () => {
    const user = userEvent.setup();
    const freeSeat = teamState({
      members: [
        { seat: "A", player_name: "Mia", occupied: true, solved_count: 0, current_room: "r1" },
        { seat: "B", player_name: null, occupied: false, solved_count: 0, current_room: null },
      ],
    });
    const fetchMock = fetch as unknown as ReturnType<typeof vi.fn>;
    fetchMock.mockImplementation(async (input: RequestInfo) => {
      const url = String(input);
      if (url.includes("/state")) {
        return jsonResponse(freeSeat);
      }
      throw new Error(`Unerwarteter Aufruf: ${url}`);
    });

    renderExperience();

    expect(
      await screen.findByRole("link", { name: /\?team=K7M2QX/ }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Einladen schließen" }));
    expect(
      screen.queryByRole("link", { name: /\?team=K7M2QX/ }),
    ).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Team einladen" }));
    expect(
      screen.getByRole("link", { name: /\?team=K7M2QX/ }),
    ).toBeInTheDocument();
  });

  it("spielt im Einzelspielermodus die Fragen wie bisher", async () => {
    const user = userEvent.setup();
    const soloState = teamState({
      mode: "solo",
      seat: null,
      team_id: null,
      team_code: null,
      team_size: null,
      members: [],
      game: game("solo"),
    });
    const fetchMock = fetch as unknown as ReturnType<typeof vi.fn>;
    fetchMock.mockImplementation(async (input: RequestInfo, init?: RequestInit) => {
      const url = String(input);
      if (url.includes("/state")) {
        return jsonResponse(soloState);
      }
      if (url === "/api/answers" && init?.method === "POST") {
        const body = JSON.parse(String(init.body)) as { item_ref: string };
        expect(body.item_ref).toBe("r1_q1");
        return jsonResponse(
          feedback({
            explanation: "Das Blatt fängt Licht ein.",
            points: 1,
            total_score: 1,
            state: {
              ...soloState,
              solved_items: ["r1_q1"],
            },
          }),
        );
      }
      throw new Error(`Unerwarteter Aufruf: ${url}`);
    });

    renderExperience();

    expect(
      await screen.findByText("Frage 1 aus Die dunkle Kammer"),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Blatt/ }));
    expect(await screen.findByText("Das Blatt fängt Licht ein.")).toBeInTheDocument();
  });
});
