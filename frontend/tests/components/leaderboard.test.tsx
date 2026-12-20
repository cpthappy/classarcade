import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Leaderboard } from "@/components/play/leaderboard";
import type { LeaderboardView } from "@/lib/play-types";

const GAME_ID = "123e4567-e89b-12d3-a456-426614174000";
const PLAYER_ID = "223e4567-e89b-12d3-a456-426614174000";

const LEADERBOARD: LeaderboardView = {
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
      score: 4,
      answered: 5,
    },
    {
      rank: 1,
      player_id: "323e4567-e89b-12d3-a456-426614174000",
      player_name: "Ben",
      score: 4,
      answered: 5,
    },
    {
      rank: 3,
      player_id: "423e4567-e89b-12d3-a456-426614174000",
      player_name: "Cara",
      score: 2,
      answered: 5,
    },
  ],
};

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as unknown as Response;
}

describe("Leaderboard", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("zeigt beim Laden einen Hinweis und einen bedienbaren Aktualisieren-Knopf", async () => {
    let resolveFetch!: (value: Response) => void;
    vi.mocked(fetch).mockReturnValue(
      new Promise<Response>((resolve) => {
        resolveFetch = resolve;
      }),
    );

    render(<Leaderboard gameId={GAME_ID} playerId={PLAYER_ID} />);

    expect(screen.getByText("Rangliste wird geladen …")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Aktualisieren" }),
    ).toBeEnabled();

    await act(async () => {
      resolveFetch(jsonResponse(LEADERBOARD));
    });

    expect(
      await screen.findByRole("table", { name: "Rangliste" }),
    ).toBeInTheDocument();
  });

  it("zeigt Rang, Name und Punkte mit Gleichstand und markiert den eigenen Eintrag", async () => {
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockResolvedValue(jsonResponse(LEADERBOARD));

    render(<Leaderboard gameId={GAME_ID} playerId={PLAYER_ID} />);

    const table = await screen.findByRole("table", { name: "Rangliste" });
    expect(fetchMock).toHaveBeenCalledWith(
      `/api/games/${GAME_ID}/leaderboard?player_id=${PLAYER_ID}`,
      expect.objectContaining({
        cache: "no-store",
        headers: expect.any(Headers),
      }),
    );
    const init = fetchMock.mock.calls[0][1];
    expect((init?.headers as Headers).get("Accept-Language")).toBe("de");
    expect(
      screen.getByRole("columnheader", { name: "Rang" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("columnheader", { name: "Name" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("columnheader", { name: "Punkte" }),
    ).toBeInTheDocument();

    const rows = within(table).getAllByRole("row").slice(1);
    expect(rows).toHaveLength(3);

    expect(within(rows[0]).getByRole("rowheader", { name: /Anna/ })).toBeInTheDocument();
    expect(within(rows[0]).getByText("Du")).toBeInTheDocument();
    expect(within(rows[0]).getByText("1")).toBeInTheDocument();
    expect(within(rows[0]).getByText("4")).toBeInTheDocument();

    expect(within(rows[1]).getByRole("rowheader", { name: /Ben/ })).toBeInTheDocument();
    expect(within(rows[1]).queryByText("Du")).not.toBeInTheDocument();
    expect(within(rows[1]).getByText("1")).toBeInTheDocument();
    expect(within(rows[1]).getByText("4")).toBeInTheDocument();

    expect(within(rows[2]).getByRole("rowheader", { name: /Cara/ })).toBeInTheDocument();
    expect(within(rows[2]).getByText("3")).toBeInTheDocument();
    expect(within(rows[2]).getByText("2")).toBeInTheDocument();
  });

  it("erklärt bei 409 leaderboard_not_available den Hinweis und lädt per Aktualisieren nach", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.mocked(fetch);
    fetchMock
      .mockResolvedValueOnce(
        jsonResponse(
          {
            error: {
              code: "leaderboard_not_available",
              message: "Die Rangliste ist erst nach dem Spielende verfügbar.",
            },
          },
          409,
        ),
      )
      .mockResolvedValueOnce(jsonResponse(LEADERBOARD));

    render(<Leaderboard gameId={GAME_ID} playerId={PLAYER_ID} />);

    expect(
      await screen.findByText(
        "Die Rangliste erscheint, sobald deine Lehrkraft das Spiel beendet.",
      ),
    ).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();

    const refresh = screen.getByRole("button", { name: "Aktualisieren" });
    await user.click(refresh);
    expect(refresh).toHaveFocus();

    expect(
      await screen.findByRole("table", { name: "Rangliste" }),
    ).toBeInTheDocument();
    expect(refresh).toHaveFocus();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it.each([404, 410])(
    "zeigt bei Status %i einen Hinweis ohne Aktualisieren",
    async (status) => {
      const fetchMock = vi.mocked(fetch);
      fetchMock.mockResolvedValue(
        jsonResponse(
          {
            error: {
              code: status === 404 ? "game_not_found" : "game_expired",
              message: "Dieses Spiel ist nicht mehr verfügbar.",
            },
          },
          status,
        ),
      );

      render(<Leaderboard gameId={GAME_ID} playerId={PLAYER_ID} />);

      expect(
        await screen.findByText(
          "Die Rangliste ist nicht mehr verfügbar, weil das Spiel abgelaufen oder nicht mehr vorhanden ist.",
        ),
      ).toBeInTheDocument();
      expect(
        screen.queryByRole("button", { name: "Aktualisieren" }),
      ).not.toBeInTheDocument();
    },
  );

  it("zeigt bei einem Serverfehler einen Hinweis und lädt per Aktualisieren erneut", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.mocked(fetch);
    fetchMock
      .mockResolvedValueOnce(
        jsonResponse(
          {
            error: {
              code: "upstream_unavailable",
              message: "Kurz weg.",
            },
          },
          503,
        ),
      )
      .mockResolvedValueOnce(jsonResponse(LEADERBOARD));

    render(<Leaderboard gameId={GAME_ID} playerId={PLAYER_ID} />);

    expect(
      await screen.findByText(
        "Die Rangliste konnte nicht geladen werden. Prüfe deine Verbindung und tippe auf Aktualisieren.",
      ),
    ).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Aktualisieren" }));

    expect(
      await screen.findByRole("table", { name: "Rangliste" }),
    ).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("zeigt bei einem Verbindungsfehler einen Hinweis und lädt per Aktualisieren erneut", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.mocked(fetch);
    fetchMock
      .mockRejectedValueOnce(new Error("offline"))
      .mockResolvedValueOnce(jsonResponse(LEADERBOARD));

    render(<Leaderboard gameId={GAME_ID} playerId={PLAYER_ID} />);

    expect(
      await screen.findByText(
        "Die Rangliste konnte nicht geladen werden. Prüfe deine Verbindung und tippe auf Aktualisieren.",
      ),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Aktualisieren" }));

    expect(
      await screen.findByRole("table", { name: "Rangliste" }),
    ).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("zeigt bei leerer Rangliste einen Hinweis", async () => {
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockResolvedValue(
      jsonResponse({ ...LEADERBOARD, players: [] }),
    );

    render(<Leaderboard gameId={GAME_ID} playerId={PLAYER_ID} />);

    expect(await screen.findByText("Noch keine Einträge.")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });
});
