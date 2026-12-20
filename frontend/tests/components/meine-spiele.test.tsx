import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import MeineSpielePage from "@/app/meine-spiele/page";
import { addMyGame, readMyGames } from "@/lib/my-games";

const GAME_ID = "123e4567-e89b-12d3-a456-426614174000";

function daysAgo(days: number): string {
  return new Date(Date.now() - days * 24 * 60 * 60 * 1000).toISOString();
}

describe("MeineSpielePage", () => {
  it("zeigt ohne Spiele den leeren Zustand mit Link zum Anlegen", async () => {
    render(<MeineSpielePage />);

    expect(await screen.findByText("Noch keine Spiele")).toBeInTheDocument();
    const link = screen.getByRole("link", { name: "Neues Spiel anlegen" });
    expect(link).toHaveAttribute("href", "/create");
  });

  it("zeigt ein Spiel mit Metadaten, Teilen und Auswertung", async () => {
    addMyGame({
      gameId: GAME_ID,
      resultToken: "geheim",
      title: "Photosynthese Quiz",
      topic: "Photosynthese",
      gradeLevel: "Klasse 7",
      createdAt: daysAgo(1),
    });

    render(<MeineSpielePage />);

    expect(await screen.findByText("Photosynthese Quiz")).toBeInTheDocument();
    expect(screen.getByText("Photosynthese")).toBeInTheDocument();
    expect(screen.getByText("Klasse 7")).toBeInTheDocument();

    expect(screen.getByRole("link", { name: "Photosynthese Quiz teilen" })).toHaveAttribute(
      "href",
      `/game/${GAME_ID}`,
    );
    expect(
      screen.getByRole("link", { name: "Auswertung von Photosynthese Quiz" }),
    ).toHaveAttribute("href", "/results/geheim");
    expect(screen.queryByText("Abgelaufen")).not.toBeInTheDocument();
  });

  it("zeigt ohne Auswertungstoken keinen Auswertungslink", async () => {
    addMyGame({
      gameId: GAME_ID,
      resultToken: null,
      title: "Ohne Token",
      topic: "Thema",
      gradeLevel: "Klasse 8",
      createdAt: daysAgo(1),
    });

    render(<MeineSpielePage />);

    expect(await screen.findByText("Ohne Token")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Auswertung/ })).not.toBeInTheDocument();
  });

  it("weist auf den Ablauf nach sieben Tagen hin", async () => {
    addMyGame({
      gameId: GAME_ID,
      resultToken: "geheim",
      title: "Altes Spiel",
      topic: "Thema",
      gradeLevel: "Klasse 9",
      createdAt: daysAgo(8),
    });

    render(<MeineSpielePage />);

    expect(await screen.findByText("Altes Spiel")).toBeInTheDocument();
    expect(screen.getByText("Abgelaufen")).toBeInTheDocument();
    expect(
      screen.queryByRole("link", { name: "Altes Spiel teilen" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("link", { name: "Auswertung von Altes Spiel" }),
    ).not.toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Altes Spiel entfernen" }),
    ).toBeInTheDocument();
  });

  it("entfernt ein Spiel erst nach Bestätigung", async () => {
    const user = userEvent.setup();
    addMyGame({
      gameId: GAME_ID,
      resultToken: "geheim",
      title: "Zum Entfernen",
      topic: "Thema",
      gradeLevel: "Klasse 7",
      createdAt: daysAgo(1),
    });

    render(<MeineSpielePage />);

    await user.click(await screen.findByRole("button", { name: "Zum Entfernen entfernen" }));
    expect(screen.getByText("Wirklich entfernen?")).toBeInTheDocument();
    expect(readMyGames()).toHaveLength(1);

    await user.click(screen.getByRole("button", { name: "Abbrechen" }));
    expect(screen.queryByText("Wirklich entfernen?")).not.toBeInTheDocument();
    expect(readMyGames()).toHaveLength(1);

    await user.click(screen.getByRole("button", { name: "Zum Entfernen entfernen" }));
    await user.click(screen.getByRole("button", { name: "Entfernen" }));

    await waitFor(() => expect(screen.queryByText("Zum Entfernen")).not.toBeInTheDocument());
    expect(readMyGames()).toEqual([]);
    expect(screen.getByText("Noch keine Spiele")).toBeInTheDocument();
  });
});
