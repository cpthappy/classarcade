import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { PlayExperience } from "@/components/play/play-experience";
import { I18nProvider } from "@/lib/i18n/context";
import {
  LOCALE_COOKIE_NAME,
  LOCALE_STORAGE_KEY,
} from "@/lib/i18n/locale";
import type { PlaySnapshot, PublicQuestion } from "@/lib/play-types";

const GAME_ID = "123e4567-e89b-12d3-a456-426614174000";
const PLAYER_ID = "223e4567-e89b-12d3-a456-426614174000";

const QUESTION: PublicQuestion = {
  ordinal: 1,
  type: "numeric",
  prompt: "Berechne 6 mal 7.",
  options: [],
  scrambled: null,
  text: null,
  blanks: null,
  time_limit_seconds: 20,
  skill: "apply",
  format: "plain",
  diagram_svg: null,
  alt_text: null,
  image_url: null,
  image_alt: null,
};

function snapshot(uiLanguage: string): PlaySnapshot {
  return {
    status: "ready",
    expected_question_count: 1,
    feedback: "immediate",
    time_limit_seconds: 20,
    created_at: "2026-12-18T10:00:00Z",
    expires_at: "2026-12-25T10:00:00Z",
    game: {
      schema_version: 1,
      game_id: GAME_ID,
      type: "quiz_race",
      title: "Test game",
      content_language: "de",
      ui_language: uiLanguage,
      grade_level: "Klasse 7",
      feedback: "immediate",
      questions: [QUESTION],
    },
  };
}

function okResponse(body: unknown): Response {
  return {
    ok: true,
    status: 200,
    json: async () => body,
  } as unknown as Response;
}

describe("Sprache der Spieleransicht", () => {
  beforeEach(() => {
    localStorage.setItem("classarcade.player.id", PLAYER_ID);
    localStorage.setItem("classarcade.player.name", "Mia");
    vi.stubGlobal("fetch", vi.fn());
    vi.stubGlobal(
      "matchMedia",
      vi.fn().mockReturnValue({
        matches: false,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      }),
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("nutzt ohne eigene Wahl die ui_language des Spiels, ohne sie zu speichern", async () => {
    vi.mocked(fetch).mockImplementation(async (input) => {
      const url = String(input);
      if (url === `/api/games/${GAME_ID}/play`) {
        return okResponse(snapshot("en"));
      }
      throw new Error(`Unerwarteter Aufruf: ${url}`);
    });

    render(
      <I18nProvider initialLocale="de">
        <PlayExperience gameId={GAME_ID} />
      </I18nProvider>,
    );

    expect(await screen.findByLabelText("Your number")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Submit" })).toBeInTheDocument();
    await waitFor(() => expect(document.documentElement.lang).toBe("en"));
    expect(localStorage.getItem(LOCALE_STORAGE_KEY)).toBeNull();
    expect(document.cookie).not.toContain(`${LOCALE_COOKIE_NAME}=en`);
  });

  it("nimmt die Übernahme der Spielsprache beim Verlassen zurück", async () => {
    vi.mocked(fetch).mockImplementation(async (input) => {
      const url = String(input);
      if (url === `/api/games/${GAME_ID}/play`) {
        return okResponse(snapshot("en"));
      }
      throw new Error(`Unerwarteter Aufruf: ${url}`);
    });

    function Wrapper({ showPlay }: { showPlay: boolean }) {
      return (
        <I18nProvider initialLocale="de">
          {showPlay ? (
            <PlayExperience gameId={GAME_ID} />
          ) : (
            <span>left play</span>
          )}
        </I18nProvider>
      );
    }

    const { rerender } = render(<Wrapper showPlay />);

    await screen.findByLabelText("Your number");
    await waitFor(() => expect(document.documentElement.lang).toBe("en"));

    rerender(<Wrapper showPlay={false} />);

    await waitFor(() => expect(document.documentElement.lang).toBe("de"));
    expect(localStorage.getItem(LOCALE_STORAGE_KEY)).toBeNull();
  });

  it("lässt eine gespeicherte Wahl der Schüler:in gewinnen", async () => {
    localStorage.setItem(LOCALE_STORAGE_KEY, "de");
    vi.mocked(fetch).mockImplementation(async (input) => {
      const url = String(input);
      if (url === `/api/games/${GAME_ID}/play`) {
        return okResponse(snapshot("en"));
      }
      throw new Error(`Unerwarteter Aufruf: ${url}`);
    });

    render(
      <I18nProvider initialLocale="de">
        <PlayExperience gameId={GAME_ID} />
      </I18nProvider>,
    );

    expect(await screen.findByLabelText("Deine Zahl")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Absenden" })).toBeInTheDocument();
    expect(document.documentElement.lang).toBe("de");
  });

  it("speichert eine eigene Umschaltung in der Spieleransicht dauerhaft", async () => {
    const user = userEvent.setup();
    vi.mocked(fetch).mockImplementation(async (input) => {
      const url = String(input);
      if (url === `/api/games/${GAME_ID}/play`) {
        return okResponse(snapshot("en"));
      }
      throw new Error(`Unerwarteter Aufruf: ${url}`);
    });

    render(
      <I18nProvider initialLocale="de">
        <PlayExperience gameId={GAME_ID} />
      </I18nProvider>,
    );

    await screen.findByLabelText("Your number");
    await user.click(
      screen.getByRole("button", {
        name: "Language: English. Switch to German.",
      }),
    );

    expect(await screen.findByLabelText("Deine Zahl")).toBeInTheDocument();
    expect(localStorage.getItem(LOCALE_STORAGE_KEY)).toBe("de");
    expect(document.documentElement.lang).toBe("de");
  });
});
