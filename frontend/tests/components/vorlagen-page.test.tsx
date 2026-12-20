import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import VorlagenPage from "@/app/vorlagen/page";
import { readResultToken } from "@/lib/share";

const { pushMock } = vi.hoisted(() => ({ pushMock: vi.fn() }));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: pushMock }),
}));

const GAME_ID = "123e4567-e89b-12d3-a456-426614174000";
const TOKEN = "geheim-token";

const TEMPLATES = {
  templates: [
    {
      id: "photosynthese_klasse_7",
      title: "Photosynthese",
      topic: "Photosynthese",
      grade_level: "Klasse 7",
      content_language: "de",
      question_count: 5,
      description: "Wie Pflanzen aus Licht Glucose herstellen.",
    },
    {
      id: "lineare_gleichungen_klasse_8",
      title: "Lineare Gleichungen",
      topic: "Lineare Gleichungen",
      grade_level: "Klasse 8",
      content_language: "de",
      question_count: 5,
      description: "Gleichungen erkennen und lösen.",
    },
  ],
};

function okResponse(body: unknown, status = 200): Response {
  return {
    ok: true,
    status,
    json: async () => body,
  } as unknown as Response;
}

function errorResponse(status: number, message: string): Response {
  return {
    ok: false,
    status,
    json: async () => ({ error: { code: "template_not_found", message } }),
  } as unknown as Response;
}

describe("VorlagenPage", () => {
  beforeEach(() => {
    pushMock.mockReset();
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("zeigt die Vorlagen als Karten", async () => {
    vi.mocked(fetch).mockResolvedValue(okResponse(TEMPLATES));

    render(<VorlagenPage />);

    expect(await screen.findByRole("heading", { name: "Photosynthese" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Lineare Gleichungen" })).toBeInTheDocument();
    expect(screen.getByText("Klasse 7")).toBeInTheDocument();
    expect(screen.getAllByText("5 Fragen")).toHaveLength(2);
    expect(screen.getByText("Wie Pflanzen aus Licht Glucose herstellen.")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Quiz nutzen" })).toHaveLength(2);
    expect(vi.mocked(fetch)).toHaveBeenCalledWith(
      "/api/templates",
      expect.objectContaining({
        cache: "no-store",
        headers: expect.any(Headers),
      }),
    );
  });

  it("übernimmt eine Vorlage und leitet zum Spiel weiter", async () => {
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockResolvedValueOnce(okResponse(TEMPLATES));
    fetchMock.mockResolvedValueOnce(
      okResponse(
        {
          game_id: GAME_ID,
          status: "ready",
          result_token: TOKEN,
          expected_question_count: 5,
        },
        201,
      ),
    );

    render(<VorlagenPage />);

    const buttons = await screen.findAllByRole("button", { name: "Quiz nutzen" });
    await userEvent.click(buttons[0]);

    await waitFor(() => expect(pushMock).toHaveBeenCalledWith(`/game/${GAME_ID}`));
    expect(fetchMock).toHaveBeenLastCalledWith(
      "/api/templates/photosynthese_klasse_7/copy",
      expect.objectContaining({
        method: "POST",
        headers: expect.any(Headers),
      }),
    );
    expect(readResultToken(GAME_ID)).toBe(TOKEN);
  });

  it("zeigt die Backend-Meldung, wenn die Vorlagen nicht geladen werden", async () => {
    vi.mocked(fetch).mockResolvedValue(errorResponse(500, "kaputt"));

    render(<VorlagenPage />);

    expect(await screen.findByRole("alert")).toHaveTextContent("kaputt");
    expect(screen.getByRole("button", { name: "Erneut versuchen" })).toBeInTheDocument();
  });

  it("zeigt bei einem Verbindungsfehler die lokale Meldung", async () => {
    vi.mocked(fetch).mockRejectedValue(new Error("offline"));

    render(<VorlagenPage />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Die Vorlagen lassen sich gerade nicht laden.",
    );
  });

  it("zeigt die Meldung des Backends, wenn das Kopieren scheitert", async () => {
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockResolvedValueOnce(okResponse(TEMPLATES));
    fetchMock.mockResolvedValueOnce(errorResponse(404, "Diese Vorlage gibt es nicht."));

    render(<VorlagenPage />);

    const buttons = await screen.findAllByRole("button", { name: "Quiz nutzen" });
    await userEvent.click(buttons[0]);

    expect(await screen.findByRole("alert")).toHaveTextContent("Diese Vorlage gibt es nicht.");
    expect(pushMock).not.toHaveBeenCalled();
    expect(screen.getAllByRole("button", { name: "Quiz nutzen" })).toHaveLength(2);
  });
});
