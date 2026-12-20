import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { CreateForm } from "@/components/create/create-form";
import { LanguageToggle } from "@/components/language-toggle";
import { I18nProvider } from "@/lib/i18n/context";
import { getMode, MODES, type ModeId } from "@/lib/modes";
import type { FeedbackMode } from "@/lib/play-types";

const EXPECTED_FEEDBACK: Record<ModeId, FeedbackMode> = {
  quiz: "immediate",
  probeklausuren: "end",
  hausaufgaben: "immediate",
};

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
      feedback: "immediate",
    });
    await waitFor(() => expect(routerPush).toHaveBeenCalledWith("/game/g1"));
  });

  it("wählt die Spielsprache und leitet ui_language aus der Oberfläche ab", async () => {
    const user = userEvent.setup();
    vi.mocked(fetch).mockResolvedValue(
      okResponse({ game_id: "g1", result_token: "t1" }),
    );

    render(
      <I18nProvider initialLocale="en">
        <CreateForm mode={getMode("quiz")} />
      </I18nProvider>,
    );

    expect(screen.getByRole("button", { name: "English" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByRole("button", { name: "Deutsch" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );

    await user.type(screen.getByLabelText("Topic"), "Photosynthesis");
    await user.click(screen.getByRole("button", { name: "Deutsch" }));
    expect(screen.getByText("Quiz · Klasse 7")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Create game" }));

    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    const [, init] = vi.mocked(fetch).mock.calls[0];
    expect(JSON.parse(String(init?.body))).toMatchObject({
      grade_level: "Klasse 7",
      content_language: "de",
      ui_language: "en",
    });
  });

  it("bildet die Klassenstufe bei englischer Spielsprache auf Deutsch", async () => {
    const user = userEvent.setup();
    vi.mocked(fetch).mockResolvedValue(
      okResponse({ game_id: "g1", result_token: "t1" }),
    );

    render(
      <I18nProvider initialLocale="de">
        <CreateForm mode={getMode("quiz")} />
      </I18nProvider>,
    );

    await user.type(screen.getByLabelText("Thema"), "Photosynthese");
    await user.click(screen.getByRole("button", { name: "English" }));
    expect(screen.getByText("Quiz · Grade 7")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Spiel erzeugen" }));

    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    const [, init] = vi.mocked(fetch).mock.calls[0];
    expect(JSON.parse(String(init?.body))).toMatchObject({
      grade_level: "Grade 7",
      content_language: "en",
      ui_language: "de",
    });
  });

  it("zeigt die Backend-Fehlermeldung unverändert an", async () => {
    const user = userEvent.setup();
    vi.mocked(fetch).mockResolvedValue({
      ok: false,
      status: 422,
      json: async () => ({
        error: {
          code: "source_unreadable",
          message: "Die Quelle konnte nicht gelesen werden.",
        },
      }),
    } as unknown as Response);

    render(<CreateForm mode={getMode("quiz")} />);

    await user.type(screen.getByLabelText("Thema"), "Photosynthese");
    await user.click(screen.getByRole("button", { name: "Spiel erzeugen" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Die Quelle konnte nicht gelesen werden.",
    );
  });

  it.each(MODES)(
    "sendet feedback=$id im JSON-Weg passend zum Modus",
    async (mode) => {
      const user = userEvent.setup();
      vi.mocked(fetch).mockResolvedValue(
        okResponse({ game_id: "g1", result_token: "t1" }),
      );

      render(<CreateForm mode={mode} />);

      await user.type(screen.getByLabelText("Thema"), "Photosynthese");
      await user.click(screen.getByRole("button", { name: "Spiel erzeugen" }));

      await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
      const [url, init] = vi.mocked(fetch).mock.calls[0];
      expect(url).toBe("/api/games");
      expect(JSON.parse(String(init?.body))).toMatchObject({
        feedback: EXPECTED_FEEDBACK[mode.id],
      });
    },
  );

  it.each(MODES.filter((mode) => mode.id !== "quiz"))(
    "sendet feedback=$id im Upload-Weg passend zum Modus",
    async (mode) => {
      const user = userEvent.setup();
      vi.mocked(fetch).mockResolvedValue(
        okResponse({ game_id: "g1", result_token: "t1" }),
      );

      render(<CreateForm mode={mode} />);

      await user.type(screen.getByLabelText("Thema"), "Photosynthese");
      const fileInput = screen.getByLabelText(/Datei auswählen/);
      await user.upload(
        fileInput,
        new File(["Inhalt"], "blatt.pdf", { type: "application/pdf" }),
      );
      await user.click(screen.getByRole("button", { name: "Spiel erzeugen" }));

      await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
      const [url, init] = vi.mocked(fetch).mock.calls[0];
      expect(url).toBe("/api/games/upload");
      const form = init?.body as FormData;
      expect(form.get("feedback")).toBe(EXPECTED_FEEDBACK[mode.id]);
    },
  );

  it("sendet die Spielsprache auch beim Upload als FormData", async () => {
    const user = userEvent.setup();
    vi.mocked(fetch).mockResolvedValue(
      okResponse({ game_id: "g1", result_token: "t1" }),
    );

    render(
      <I18nProvider initialLocale="en">
        <CreateForm mode={getMode("probeklausuren")} />
      </I18nProvider>,
    );

    await user.type(screen.getByLabelText("Topic"), "Photosynthesis");
    const fileInput = screen.getByLabelText(/Choose a file/);
    await user.upload(
      fileInput,
      new File(["Inhalt"], "blatt.pdf", { type: "application/pdf" }),
    );
    await user.click(screen.getByRole("button", { name: "Create game" }));

    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    const [url, init] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe("/api/games/upload");
    const form = init?.body as FormData;
    expect(form.get("grade_level")).toBe("Grade 7");
    expect(form.get("content_language")).toBe("en");
    expect(form.get("ui_language")).toBe("en");
    expect((init?.headers as Headers).get("Accept-Language")).toBe("en");
  });

  it("sendet die Klassenstufe beim Upload in der Spielsprache", async () => {
    const user = userEvent.setup();
    vi.mocked(fetch).mockResolvedValue(
      okResponse({ game_id: "g1", result_token: "t1" }),
    );

    render(
      <I18nProvider initialLocale="en">
        <CreateForm mode={getMode("probeklausuren")} />
      </I18nProvider>,
    );

    await user.type(screen.getByLabelText("Topic"), "Photosynthesis");
    await user.click(screen.getByRole("button", { name: "Deutsch" }));
    const fileInput = screen.getByLabelText(/Choose a file/);
    await user.upload(
      fileInput,
      new File(["Inhalt"], "blatt.pdf", { type: "application/pdf" }),
    );
    await user.click(screen.getByRole("button", { name: "Create game" }));

    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    const [, init] = vi.mocked(fetch).mock.calls[0];
    const form = init?.body as FormData;
    expect(form.get("grade_level")).toBe("Klasse 7");
    expect(form.get("content_language")).toBe("de");
    expect(form.get("ui_language")).toBe("en");
  });

  it("sendet die Klassenstufe beim Upload mit englischer Spielsprache auf Deutsch", async () => {
    const user = userEvent.setup();
    vi.mocked(fetch).mockResolvedValue(
      okResponse({ game_id: "g1", result_token: "t1" }),
    );

    render(
      <I18nProvider initialLocale="de">
        <CreateForm mode={getMode("probeklausuren")} />
      </I18nProvider>,
    );

    await user.type(screen.getByLabelText("Thema"), "Photosynthese");
    await user.click(screen.getByRole("button", { name: "English" }));
    const fileInput = screen.getByLabelText(/Datei auswählen/);
    await user.upload(
      fileInput,
      new File(["Inhalt"], "blatt.pdf", { type: "application/pdf" }),
    );
    await user.click(screen.getByRole("button", { name: "Spiel erzeugen" }));

    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    const [, init] = vi.mocked(fetch).mock.calls[0];
    const form = init?.body as FormData;
    expect(form.get("grade_level")).toBe("Grade 7");
    expect(form.get("content_language")).toBe("en");
    expect(form.get("ui_language")).toBe("de");
  });

  it("lässt die Spielsprache der Oberfläche folgen, bis sie manuell gewählt wird", async () => {
    const user = userEvent.setup();
    render(
      <I18nProvider initialLocale="de">
        <LanguageToggle />
        <CreateForm mode={getMode("quiz")} />
      </I18nProvider>,
    );

    expect(screen.getByRole("button", { name: "Deutsch" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );

    await user.click(
      screen.getByRole("button", {
        name: "Sprache: Deutsch. Umschalten auf Englisch.",
      }),
    );

    expect(screen.getByRole("button", { name: "English" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );

    await user.click(screen.getByRole("button", { name: "Deutsch" }));
    await user.click(
      screen.getByRole("button", {
        name: "Language: English. Switch to German.",
      }),
    );

    expect(screen.getByRole("button", { name: "Deutsch" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });
});
