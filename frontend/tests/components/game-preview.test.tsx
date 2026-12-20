import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { GamePreview } from "@/components/game/game-preview";
import type { FullGameView, PreviewQuestion } from "@/lib/game-preview-types";
import { readMyGames } from "@/lib/my-games";
import { saveResultToken } from "@/lib/share";

vi.mock("@/lib/use-game-stream", () => ({
  useGameStream: vi.fn(),
}));

const GAME_ID = "123e4567-e89b-12d3-a456-426614174000";
const TOKEN = "geheim-token";
const IMAGE_URL = `/api/media/questions/${GAME_ID}/1?v=alt12345`;
const NEW_IMAGE_URL = `/api/media/questions/${GAME_ID}/1?v=neu12345`;

type ProgressHandler = ((event: ProgressEvent) => void) | null;

class FakeXMLHttpRequest {
  static instances: FakeXMLHttpRequest[] = [];
  method = "";
  url = "";
  headers: Record<string, string> = {};
  body: Document | XMLHttpRequestBodyInit | null = null;
  status = 0;
  responseText = "";
  upload: { onprogress: ProgressHandler } = { onprogress: null };
  onload: (() => void) | null = null;
  onerror: (() => void) | null = null;
  onabort: (() => void) | null = null;

  open(method: string, url: string) {
    this.method = method;
    this.url = url;
  }

  setRequestHeader(name: string, value: string) {
    this.headers[name.toLowerCase()] = value;
  }

  send(body: Document | XMLHttpRequestBodyInit | null) {
    this.body = body;
    FakeXMLHttpRequest.instances.push(this);
  }

  respond(status: number, body: unknown) {
    this.status = status;
    this.responseText = JSON.stringify(body);
    this.onload?.();
  }

  fail() {
    this.onerror?.();
  }
}

function readyView(questionOverrides: Partial<PreviewQuestion> = {}): FullGameView {
  return {
    status: "ready",
    expected_question_count: 1,
    missing_ordinals: [],
    created_at: "2026-12-16T10:00:00Z",
    expires_at: "2026-12-23T10:00:00Z",
    game: {
      schema_version: 1,
      game_id: GAME_ID,
      type: "quiz_race",
      title: "Photosynthese Quiz",
      content_language: "de",
      ui_language: "de",
      grade_level: "Klasse 7",
      questions: [
        {
          ordinal: 1,
          type: "single_choice",
          prompt: "Welcher Teil der Pflanze fängt Licht ein?",
          options: ["Wurzel", "Stängel", "Blatt", "Blüte"],
          correct_index: 2,
          explanation: "Das Blatt enthält Chloroplasten.",
          time_limit_seconds: 20,
          ...questionOverrides,
        },
      ],
    },
  };
}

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
    json: async () => ({ error: { code: "invalid_token", message } }),
  } as unknown as Response;
}

describe("GamePreview", () => {
  beforeEach(() => {
    FakeXMLHttpRequest.instances = [];
    vi.stubGlobal("fetch", vi.fn());
    vi.stubGlobal("XMLHttpRequest", FakeXMLHttpRequest);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("zeigt Fragen mit richtiger Antwort und Erklärung", async () => {
    saveResultToken(GAME_ID, TOKEN);
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockResolvedValue(okResponse(readyView()));

    render(<GamePreview gameId={GAME_ID} />);

    expect(await screen.findByText("Photosynthese Quiz")).toBeInTheDocument();
    expect(
      screen.getByText("Welcher Teil der Pflanze fängt Licht ein?"),
    ).toBeInTheDocument();
    expect(screen.getByText("Blatt")).toBeInTheDocument();
    expect(screen.getByText("Richtig")).toBeInTheDocument();
    expect(screen.getByText("Das Blatt enthält Chloroplasten.")).toBeInTheDocument();
    expect(screen.getByText("Fertig")).toBeInTheDocument();

    expect(fetchMock).toHaveBeenCalledWith(
      `/api/games/${GAME_ID}`,
      expect.objectContaining({
        headers: expect.any(Headers),
      }),
    );
    const loadInit = fetchMock.mock.calls[0][1];
    expect((loadInit?.headers as Headers).get("authorization")).toBe(
      `Bearer ${TOKEN}`,
    );
    expect((loadInit?.headers as Headers).get("Accept-Language")).toBe("de");
  });

  it("merkt sich das Spiel nach dem Laden unter Meine Spiele", async () => {
    saveResultToken(GAME_ID, TOKEN);
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockResolvedValue(okResponse(readyView()));

    render(<GamePreview gameId={GAME_ID} />);

    await screen.findByText("Photosynthese Quiz");
    await waitFor(() => expect(readMyGames()).toHaveLength(1));
    expect(readMyGames()[0]).toEqual({
      gameId: GAME_ID,
      resultToken: TOKEN,
      title: "Photosynthese Quiz",
      topic: "Photosynthese Quiz",
      gradeLevel: "Klasse 7",
      createdAt: "2026-12-16T10:00:00Z",
    });
  });

  it("merkt sich ein Spiel nicht bei einem Fehler", async () => {
    saveResultToken(GAME_ID, TOKEN);
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockResolvedValue(errorResponse(401, "Der Zugang ist ungültig."));

    render(<GamePreview gameId={GAME_ID} />);

    await screen.findByText("Nicht mehr verfügbar");
    expect(readMyGames()).toEqual([]);
  });

  it("zeigt ohne Token eine klare Meldung und fragt nicht ab", async () => {
    const fetchMock = vi.mocked(fetch);

    render(<GamePreview gameId={GAME_ID} />);

    expect(
      await screen.findByText("Vorschau nur auf dem Erstellgerät"),
    ).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("verwirft die Vorschau bei einem terminalen Fehler", async () => {
    saveResultToken(GAME_ID, TOKEN);
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockResolvedValue(errorResponse(401, "Der Zugang ist ungültig."));

    render(<GamePreview gameId={GAME_ID} />);

    expect(await screen.findByText("Nicht mehr verfügbar")).toBeInTheDocument();
    expect(screen.getByText("Der Zugang ist ungültig.")).toBeInTheDocument();
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
  });

  it("ruft beim Neu erzeugen den Regenerate Endpunkt auf", async () => {
    saveResultToken(GAME_ID, TOKEN);
    const user = userEvent.setup();
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/regenerate")) {
        return okResponse({ ordinal: 1, status: "generating" }, 202);
      }
      return okResponse(readyView());
    });

    render(<GamePreview gameId={GAME_ID} />);

    const button = await screen.findByRole("button", { name: "Neu erzeugen" });
    await user.click(button);

    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(
        `/api/games/${GAME_ID}/questions/1/regenerate`,
        expect.objectContaining({
          method: "POST",
          headers: expect.any(Headers),
        }),
      ),
    );
    const regenerateCall = fetchMock.mock.calls.find(([url]) =>
      String(url).endsWith("/regenerate"),
    );
    expect(
      (regenerateCall?.[1]?.headers as Headers).get("authorization"),
    ).toBe(`Bearer ${TOKEN}`);
  });

  it("zeigt ein hochgeladenes Bild in der Vorschau", async () => {
    saveResultToken(GAME_ID, TOKEN);
    vi.mocked(fetch).mockResolvedValue(
      okResponse(
        readyView({ image_url: IMAGE_URL, image_alt: "Skizze eines Blattes" }),
      ),
    );

    render(<GamePreview gameId={GAME_ID} />);

    const image = await screen.findByRole("img", { name: "Skizze eines Blattes" });
    expect(image).toHaveAttribute("src", IMAGE_URL);
  });

  it("lädt ein Bild mit Alternativtext und Fortschritt hoch", async () => {
    saveResultToken(GAME_ID, TOKEN);
    const user = userEvent.setup();
    vi.mocked(fetch).mockResolvedValue(okResponse(readyView()));

    render(<GamePreview gameId={GAME_ID} />);

    const fileInput = await screen.findByLabelText(/Bild auswählen/);
    await user.upload(
      fileInput,
      new File([new Uint8Array([0x89, 0x50, 0x4e, 0x47])], "blatt.png", {
        type: "image/png",
      }),
    );
    await user.type(screen.getByLabelText(/Alternativtext/), "Skizze eines Blattes");
    await user.click(screen.getByRole("button", { name: "Bild hochladen" }));

    const xhr = FakeXMLHttpRequest.instances[0];
    expect(xhr.method).toBe("POST");
    expect(xhr.url).toBe(`/api/games/${GAME_ID}/questions/1/image`);
    expect(xhr.url).not.toContain(TOKEN);
    expect(xhr.headers.authorization).toBe(`Bearer ${TOKEN}`);
    expect(xhr.headers["accept-language"]).toBe("de");
    const form = xhr.body as FormData;
    expect(form.get("alt_text")).toBe("Skizze eines Blattes");
    expect((form.get("file") as File).name).toBe("blatt.png");

    act(() => {
      xhr.upload.onprogress?.({
        lengthComputable: true,
        loaded: 50,
        total: 100,
      } as ProgressEvent);
    });
    expect(
      screen.getByRole("progressbar", { name: "Bild wird hochgeladen …" }),
    ).toHaveAttribute("aria-valuenow", "50");

    act(() => {
      xhr.respond(200, {
        game_id: GAME_ID,
        ordinal: 1,
        image_url: NEW_IMAGE_URL,
        content_type: "image/png",
        size_bytes: 4,
        alt_text: "Skizze eines Blattes",
      });
    });

    const image = await screen.findByRole("img", { name: "Skizze eines Blattes" });
    expect(image).toHaveAttribute("src", NEW_IMAGE_URL);
  });

  it("lehnt zu große Dateien und falsche Formate im Browser ab", async () => {
    saveResultToken(GAME_ID, TOKEN);
    const user = userEvent.setup({ applyAccept: false });
    vi.mocked(fetch).mockResolvedValue(okResponse(readyView()));

    render(<GamePreview gameId={GAME_ID} />);

    const fileInput = await screen.findByLabelText(/Bild auswählen/);
    const tooBig = new File(["x"], "gross.png", { type: "image/png" });
    Object.defineProperty(tooBig, "size", { value: 2 * 1024 * 1024 + 1 });
    await user.upload(fileInput, tooBig);

    expect(await screen.findByRole("alert")).toHaveTextContent("2 MB");
    expect(FakeXMLHttpRequest.instances).toHaveLength(0);

    const svg = new File(["<svg/>"], "bild.svg", { type: "image/svg+xml" });
    await user.upload(fileInput, svg);

    expect(await screen.findByRole("alert")).toHaveTextContent("JPEG, PNG oder WebP");
    expect(FakeXMLHttpRequest.instances).toHaveLength(0);
  });

  it("verlangt einen Alternativtext", async () => {
    saveResultToken(GAME_ID, TOKEN);
    const user = userEvent.setup();
    vi.mocked(fetch).mockResolvedValue(okResponse(readyView()));

    render(<GamePreview gameId={GAME_ID} />);

    const fileInput = await screen.findByLabelText(/Bild auswählen/);
    await user.upload(
      fileInput,
      new File([new Uint8Array([0x89, 0x50, 0x4e, 0x47])], "blatt.png", {
        type: "image/png",
      }),
    );
    await user.click(screen.getByRole("button", { name: "Bild hochladen" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Alternativtext");
    expect(FakeXMLHttpRequest.instances).toHaveLength(0);
  });

  it("ersetzt ein vorhandenes Bild und belegt den Alternativtext vor", async () => {
    saveResultToken(GAME_ID, TOKEN);
    const user = userEvent.setup();
    vi.mocked(fetch).mockResolvedValue(
      okResponse(readyView({ image_url: IMAGE_URL, image_alt: "Altes Bild" })),
    );

    render(<GamePreview gameId={GAME_ID} />);

    const altInput = await screen.findByLabelText(/Alternativtext/);
    expect(altInput).toHaveValue("Altes Bild");

    await user.upload(
      screen.getByLabelText(/Bild auswählen/),
      new File([new Uint8Array([0xff, 0xd8, 0xff])], "neu.jpg", {
        type: "image/jpeg",
      }),
    );
    await user.clear(altInput);
    await user.type(altInput, "Neues Bild");
    await user.click(screen.getByRole("button", { name: "Bild ersetzen" }));

    const xhr = FakeXMLHttpRequest.instances[0];
    act(() => {
      xhr.respond(200, {
        game_id: GAME_ID,
        ordinal: 1,
        image_url: NEW_IMAGE_URL,
        content_type: "image/jpeg",
        size_bytes: 3,
        alt_text: "Neues Bild",
      });
    });

    const image = await screen.findByRole("img", { name: "Neues Bild" });
    expect(image).toHaveAttribute("src", NEW_IMAGE_URL);
    expect(altInput).toHaveValue("Neues Bild");
  });

  it("deaktiviert den Upload während einer laufenden Regenerierung", async () => {
    saveResultToken(GAME_ID, TOKEN);
    const user = userEvent.setup();
    let finishRegenerate: (() => void) | null = null;
    vi.mocked(fetch).mockImplementation((input) => {
      const url = String(input);
      if (url.endsWith("/regenerate")) {
        return new Promise<Response>((resolve) => {
          finishRegenerate = () =>
            resolve(okResponse({ ordinal: 1, status: "generating" }, 202));
        });
      }
      return Promise.resolve(okResponse(readyView()));
    });

    render(<GamePreview gameId={GAME_ID} />);

    await user.click(await screen.findByRole("button", { name: "Neu erzeugen" }));

    await waitFor(() =>
      expect(screen.getByLabelText(/Bild auswählen/)).toBeDisabled(),
    );
    expect(screen.getByLabelText(/Alternativtext/)).toBeDisabled();
    expect(screen.getByRole("button", { name: "Bild hochladen" })).toBeDisabled();

    act(() => {
      finishRegenerate?.();
    });
  });

  it.each([404, 410])(
    "lädt die Vorschau bei Status %s nach dem Upload neu",
    async (status) => {
      saveResultToken(GAME_ID, TOKEN);
      const user = userEvent.setup();
      const fetchMock = vi.mocked(fetch);
      fetchMock.mockResolvedValue(okResponse(readyView()));

      render(<GamePreview gameId={GAME_ID} />);

      await user.upload(
        await screen.findByLabelText(/Bild auswählen/),
        new File([new Uint8Array([0x89, 0x50, 0x4e, 0x47])], "blatt.png", {
          type: "image/png",
        }),
      );
      await user.type(screen.getByLabelText(/Alternativtext/), "Skizze");
      await user.click(screen.getByRole("button", { name: "Bild hochladen" }));

      act(() => {
        FakeXMLHttpRequest.instances[0].respond(status, {
          error: {
            code: status === 404 ? "question_not_found" : "game_expired",
            message: "Nicht verfügbar.",
          },
        });
      });

      await waitFor(() =>
        expect(fetchMock.mock.calls.length).toBeGreaterThanOrEqual(2),
      );
    },
  );

  it.each([
    [422, "image_invalid", "Nur JPEG, PNG oder WebP werden unterstützt."],
    [409, "game_not_ready", "Diese Frage wird noch erzeugt."],
    [404, "question_not_found", "Diese Frage gibt es nicht."],
    [410, "game_expired", "Dieses Spiel ist nicht mehr verfügbar."],
    [410, "game_closed", "Dieses Spiel wurde beendet."],
    [429, "rate_limited", "Zu viele Anfragen. Bitte kurz warten."],
  ])(
    "zeigt für %s %s die Backend-Meldung ohne Statuscode",
    async (status, code, backendMessage) => {
      saveResultToken(GAME_ID, TOKEN);
      const user = userEvent.setup();
      vi.mocked(fetch).mockResolvedValue(okResponse(readyView()));

      render(<GamePreview gameId={GAME_ID} />);

      await user.upload(
        await screen.findByLabelText(/Bild auswählen/),
        new File([new Uint8Array([0x89, 0x50, 0x4e, 0x47])], "blatt.png", {
          type: "image/png",
        }),
      );
      await user.type(screen.getByLabelText(/Alternativtext/), "Skizze");
      await user.click(screen.getByRole("button", { name: "Bild hochladen" }));

      act(() => {
        FakeXMLHttpRequest.instances[0].respond(status, {
          error: { code, message: backendMessage },
        });
      });

      const alert = await screen.findByRole("alert");
      expect(alert).toHaveTextContent(backendMessage);
      expect(alert).not.toHaveTextContent(String(status));
    },
  );

  it("zeigt die Meldung des Backends, wenn sie mitkommt", async () => {
    saveResultToken(GAME_ID, TOKEN);
    const user = userEvent.setup();
    vi.mocked(fetch).mockResolvedValue(okResponse(readyView()));

    render(<GamePreview gameId={GAME_ID} />);

    await user.upload(
      await screen.findByLabelText(/Bild auswählen/),
      new File([new Uint8Array([0x89, 0x50, 0x4e, 0x47])], "blatt.png", {
        type: "image/png",
      }),
    );
    await user.type(screen.getByLabelText(/Alternativtext/), "Skizze");
    await user.click(screen.getByRole("button", { name: "Bild hochladen" }));

    act(() => {
      FakeXMLHttpRequest.instances[0].respond(422, {
        error: {
          code: "image_invalid",
          message: "Only JPEG, PNG or WebP are supported.",
        },
      });
    });

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Only JPEG, PNG or WebP are supported.",
    );
  });

  it("zeigt Serverfehler ohne Statuscode und mit Handlungsanweisung", async () => {
    saveResultToken(GAME_ID, TOKEN);
    const user = userEvent.setup();
    vi.mocked(fetch).mockResolvedValue(okResponse(readyView()));

    render(<GamePreview gameId={GAME_ID} />);

    await user.upload(
      await screen.findByLabelText(/Bild auswählen/),
      new File([new Uint8Array([0x89, 0x50, 0x4e, 0x47])], "blatt.png", {
        type: "image/png",
      }),
    );
    await user.type(screen.getByLabelText(/Alternativtext/), "Skizze");
    await user.click(screen.getByRole("button", { name: "Bild hochladen" }));

    act(() => {
      FakeXMLHttpRequest.instances[0].respond(413, {
        error: {
          code: "image_too_large",
          message: "Das Bild ist zu groß (maximal 2 MB).",
        },
      });
    });
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("2 MB");
    expect(alert).not.toHaveTextContent("413");

    await user.click(screen.getByRole("button", { name: "Bild hochladen" }));
    act(() => {
      FakeXMLHttpRequest.instances[1].respond(401, {
        error: { code: "invalid_token", message: "Der Zugang ist ungültig." },
      });
    });
    expect(await screen.findByRole("alert")).toHaveTextContent("Zugang");
    expect(screen.getByRole("alert")).not.toHaveTextContent("401");

    await user.click(screen.getByRole("button", { name: "Bild hochladen" }));
    act(() => {
      FakeXMLHttpRequest.instances[2].fail();
    });
    expect(await screen.findByRole("alert")).toHaveTextContent("Verbindung");
  });

  it("zeigt Escape Room Räume mit verteilten Hinweisen und Lösung", async () => {
    saveResultToken(GAME_ID, TOKEN);
    const escapeView: FullGameView = {
      status: "ready",
      expected_question_count: 6,
      missing_ordinals: [],
      created_at: "2026-12-19T10:00:00Z",
      expires_at: "2026-12-26T10:00:00Z",
      game: {
        schema_version: 2,
        game_id: GAME_ID,
        type: "escape_room",
        title: "Die drei Kammern",
        content_language: "de",
        ui_language: "de",
        grade_level: "Klasse 7",
        mode: "team",
        team_size: 2,
        questions: [],
        rooms: [
          {
            id: "r1",
            ordinal: 1,
            name: "Die dunkle Kammer",
            intro: "Du erwachst in einem Raum ohne Licht.",
            puzzle: {
              kind: "code",
              prompt: "Findet den Code für das erste Schloss.",
              answer: "47",
              explanation: "Vier und sieben ergeben 47.",
              clues: [
                { seat: "A", lines: ["Die erste Ziffer ist die Zahl der Himmelsrichtungen."] },
                { seat: "B", lines: ["Die zweite Ziffer ist die Zahl der Wochentage."] },
              ],
            },
            door: {
              label: "Tür zur nächsten Kammer",
              locked_text: "Die Tür bleibt zu, bis das Rätsel gelöst ist.",
              open_text: "Ein Klicken, die Tür schwingt auf.",
            },
            item: {
              id: "i1",
              name: "Blattlinse",
              description: "Eine Linse aus Blattgrün.",
            },
          },
        ],
      },
    };
    vi.mocked(fetch).mockResolvedValue(okResponse(escapeView));

    render(<GamePreview gameId={GAME_ID} />);

    expect(await screen.findByText("Die drei Kammern")).toBeInTheDocument();
    expect(screen.getByText("1 von 3 Räumen fertig")).toBeInTheDocument();
    expect(screen.getByText("Die dunkle Kammer")).toBeInTheDocument();
    expect(
      screen.getByText("Findet den Code für das erste Schloss."),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Die erste Ziffer ist die Zahl der Himmelsrichtungen."),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Die zweite Ziffer ist die Zahl der Wochentage."),
    ).toBeInTheDocument();
    expect(screen.getByText("47")).toBeInTheDocument();
    expect(screen.getByText(/Blattlinse/)).toBeInTheDocument();
  });
});
