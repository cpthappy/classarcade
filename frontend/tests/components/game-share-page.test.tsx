import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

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

function stubStatus(status: string) {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ status }),
    }),
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

async function renderPage() {
  const element = await GameSharePage({ params: Promise.resolve({ id: GAME_ID }) });
  return render(element);
}

describe("GameSharePage", () => {
  it("zeigt bei frischer Generierung die Fragen offen und laesst sie einklappen", async () => {
    stubStatus("generating");
    await renderPage();

    expect(screen.getByTestId("game-preview")).toBeInTheDocument();
    const hide = screen.getByRole("button", { name: "Fragen ausblenden" });
    expect(hide).toHaveAttribute("aria-expanded", "true");

    await userEvent.click(hide);
    expect(screen.queryByTestId("game-preview")).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Fragen anzeigen" }));
    expect(screen.getByTestId("game-preview")).toBeInTheDocument();
  });

  it("zeigt die Vorschau eingeklappt, wenn das Spiel nicht mehr generiert wird", async () => {
    stubStatus("ready");
    await renderPage();

    expect(screen.queryByTestId("game-preview")).not.toBeInTheDocument();
  });

  it("bleibt eingeklappt, wenn der Status nicht geladen werden kann", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
    await renderPage();

    expect(screen.queryByTestId("game-preview")).not.toBeInTheDocument();
  });

  it("zeigt zuerst den Share Bereich und die Vorschau eingeklappt", async () => {
    stubStatus("ready");
    await renderPage();

    const share = screen.getByTestId("share-view");
    const toggle = screen.getByRole("button", { name: "Fragen anzeigen" });
    expect(share.compareDocumentPosition(toggle) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByTestId("game-preview")).not.toBeInTheDocument();
  });

  it("klappt die Vorschau nach Klick auf und wieder zu", async () => {
    stubStatus("ready");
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
