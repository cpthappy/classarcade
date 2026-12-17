import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import GameSharePage from "@/app/game/[id]/page";

vi.mock("@/components/share/share-view", () => ({
  ShareView: ({ gameId }: { gameId: string }) => <div data-testid="share-view">{gameId}</div>,
}));

vi.mock("@/components/game/game-preview", () => ({
  GamePreview: ({ gameId }: { gameId: string }) => (
    <div data-testid="game-preview">{gameId}</div>
  ),
}));

const GAME_ID = "123e4567-e89b-12d3-a456-426614174000";

async function renderPage() {
  const element = await GameSharePage({ params: Promise.resolve({ id: GAME_ID }) });
  return render(element);
}

describe("GameSharePage", () => {
  it("zeigt zuerst den Share Bereich und die Vorschau eingeklappt", async () => {
    await renderPage();

    const share = screen.getByTestId("share-view");
    const toggle = screen.getByRole("button", { name: "Fragen anzeigen" });
    expect(share.compareDocumentPosition(toggle) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByTestId("game-preview")).not.toBeInTheDocument();
  });

  it("klappt die Vorschau nach Klick auf und wieder zu", async () => {
    await renderPage();

    await userEvent.click(screen.getByRole("button", { name: "Fragen anzeigen" }));

    const open = screen.getByRole("button", { name: "Fragen ausblenden" });
    expect(open).toHaveAttribute("aria-expanded", "true");
    const panelId = open.getAttribute("aria-controls");
    expect(panelId).toBeTruthy();
    expect(document.getElementById(panelId ?? "")).toContainElement(
      screen.getByTestId("game-preview"),
    );

    await userEvent.click(open);
    expect(screen.queryByTestId("game-preview")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Fragen anzeigen" })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
  });
});
