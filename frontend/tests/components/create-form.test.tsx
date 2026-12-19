import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { CreateForm } from "@/components/create/create-form";
import { getMode } from "@/lib/modes";

const { routerPush } = vi.hoisted(() => ({ routerPush: vi.fn() }));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: routerPush }),
}));

function okResponse(body: unknown): Response {
  return {
    ok: true,
    status: 201,
    json: async () => body,
  } as unknown as Response;
}

describe("CreateForm Optionen", () => {
  beforeEach(() => {
    routerPush.mockReset();
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("zeigt Schwierigkeit, Fragetypen und Kurzmodus", () => {
    render(<CreateForm mode={getMode("quiz")} />);

    expect(screen.getAllByText("Schwierigkeit").length).toBeGreaterThan(0);
    expect(screen.getByText("Fragetypen")).toBeInTheDocument();
    expect(screen.getAllByText("Kurzmodus").length).toBeGreaterThan(0);

    for (const label of [
      "Leicht",
      "Mittel",
      "Schwer",
      "Eine Antwort",
      "Mehrfachauswahl",
      "Sortieren",
      "Anagramm",
      "Richtig oder falsch",
      "Lückentext",
    ]) {
      expect(screen.getByRole("button", { name: label })).toBeInTheDocument();
    }

    expect(screen.getByRole("button", { name: "Mittel" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByRole("button", { name: "Eine Antwort" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByRole("switch", { name: "Kurzmodus" })).toHaveAttribute(
      "aria-checked",
      "false",
    );
  });

  it("verlangt mindestens einen Fragetyp", async () => {
    const user = userEvent.setup();
    render(<CreateForm mode={getMode("quiz")} />);

    await user.type(screen.getByLabelText("Thema"), "Photosynthese");
    await user.click(screen.getByRole("button", { name: "Eine Antwort" }));
    await user.click(screen.getByRole("button", { name: "Spiel erzeugen" }));

    expect(
      await screen.findByRole("alert"),
    ).toHaveTextContent("Bitte mindestens einen Fragetyp wählen.");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("sendet Schwierigkeit, Fragetypen und Kurzmodus an die API", async () => {
    const user = userEvent.setup();
    vi.mocked(fetch).mockResolvedValue(
      okResponse({ game_id: "g1", result_token: "t1" }),
    );

    render(<CreateForm mode={getMode("quiz")} />);

    await user.type(screen.getByLabelText("Thema"), "Photosynthese");
    await user.click(screen.getByRole("button", { name: "Schwer" }));
    await user.click(screen.getByRole("button", { name: "Lückentext" }));
    await user.click(screen.getByRole("button", { name: "Mehrfachauswahl" }));
    await user.click(screen.getByRole("switch", { name: "Kurzmodus" }));
    await user.click(screen.getByRole("button", { name: "Spiel erzeugen" }));

    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    const [url, init] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe("/api/games");
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual({
      topic: "Photosynthese",
      grade_level: "Klasse 7",
      question_count: 5,
      content_language: "de",
      ui_language: "de",
      difficulty: "hard",
      compact: true,
      question_types: ["single_choice", "multi_select", "cloze"],
    });
    await waitFor(() => expect(routerPush).toHaveBeenCalledWith("/game/g1"));
  });

  it("zeigt im Escape Room die Spielform und sendet Modus und Teamgröße", async () => {
    const user = userEvent.setup();
    vi.mocked(fetch).mockResolvedValue(
      okResponse({ game_id: "g2", result_token: "t2" }),
    );

    render(<CreateForm mode={getMode("escape_room")} />);

    expect(screen.getByRole("button", { name: "Team zu 2" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.queryByRole("switch", { name: "Kurzmodus" })).not.toBeInTheDocument();

    await user.type(screen.getByLabelText("Thema"), "Photosynthese");
    await user.click(screen.getByRole("button", { name: "Team zu 3" }));
    await user.click(screen.getByRole("button", { name: "Spiel erzeugen" }));

    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    const [url, init] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe("/api/games");
    expect(JSON.parse(String(init?.body))).toEqual({
      type: "escape_room",
      mode: "team",
      team_size: 3,
      room_count: 3,
      topic: "Photosynthese",
      grade_level: "Klasse 7",
      question_count: 9,
      content_language: "de",
      ui_language: "de",
      difficulty: "medium",
      compact: false,
      question_types: ["single_choice"],
    });
    await waitFor(() => expect(routerPush).toHaveBeenCalledWith("/game/g2"));
  });

  it("blendet im Escape Room Team die Quiz Felder aus und zeigt den Modus Umschalter", () => {
    render(<CreateForm mode={getMode("escape_room")} />);

    expect(screen.getByRole("link", { name: "Escape Room" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(screen.getByRole("link", { name: "Quiz" })).toHaveAttribute(
      "href",
      "/create",
    );
    expect(screen.queryByText("Fragetypen")).not.toBeInTheDocument();
    expect(screen.getByText("Räume")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "3 Räume" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByText(/jede Person kennt nur ihre eigenen Hinweise/)).toBeInTheDocument();
  });

  it("sendet im Escape Room allein keinen team_size", async () => {
    const user = userEvent.setup();
    vi.mocked(fetch).mockResolvedValue(
      okResponse({ game_id: "g3", result_token: "t3" }),
    );

    render(<CreateForm mode={getMode("escape_room")} />);

    await user.type(screen.getByLabelText("Thema"), "Photosynthese");
    await user.click(screen.getByRole("button", { name: "Allein" }));
    await user.click(screen.getByRole("button", { name: "Spiel erzeugen" }));

    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    const [, init] = vi.mocked(fetch).mock.calls[0];
    const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
    expect(body.type).toBe("escape_room");
    expect(body.mode).toBe("solo");
    expect(body.room_count).toBe(3);
    expect(body.question_count).toBe(6);
    expect(body).not.toHaveProperty("team_size");
  });

  it("erlaubt im Escape Room 3 bis 6 Räume und rechnet die Fragen mit", async () => {
    const user = userEvent.setup();
    vi.mocked(fetch).mockResolvedValue(
      okResponse({ game_id: "g4", result_token: "t4" }),
    );

    render(<CreateForm mode={getMode("escape_room")} />);

    await user.type(screen.getByLabelText("Thema"), "Photosynthese");
    await user.click(screen.getByRole("button", { name: "5 Räume" }));
    await user.click(screen.getByRole("button", { name: "Spiel erzeugen" }));

    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    const [, init] = vi.mocked(fetch).mock.calls[0];
    const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
    expect(body.room_count).toBe(5);
    expect(body.question_count).toBe(10);
  });
});
