import { render, screen } from "@testing-library/react";
import { renderToString } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { ShareView } from "@/components/share/share-view";
import { saveResultToken } from "@/lib/share";

const GAME_ID = "123e4567-e89b-12d3-a456-426614174000";

describe("ShareView", () => {
  it("zeigt vor dem Lesen des Tokens keinen Fehlerzustand", () => {
    const html = renderToString(<ShareView gameId={GAME_ID} />);

    expect(html).toContain("Auswertungslink wird vorbereitet");
    expect(html).not.toContain("nicht gespeichert");
  });

  it("zeigt ohne gespeicherten Token den Hinweis", async () => {
    localStorage.clear();

    render(<ShareView gameId={GAME_ID} />);

    expect(
      await screen.findByText(/Auswertungslink ist auf diesem Gerät nicht gespeichert/),
    ).toBeInTheDocument();
  });

  it("zeigt mit gespeichertem Token den Auswertungslink", async () => {
    localStorage.clear();
    saveResultToken(GAME_ID, "geheim-token");

    render(<ShareView gameId={GAME_ID} />);

    expect(await screen.findByText(/\/results\/geheim-token/)).toBeInTheDocument();
    expect(
      screen.queryByText(/Auswertungslink ist auf diesem Gerät nicht gespeichert/),
    ).not.toBeInTheDocument();
  });
});
