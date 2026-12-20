import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { apiFetch, acceptLanguageHeader } from "@/lib/api";
import { setActiveLocale } from "@/lib/i18n/locale";
import { gameEventsUrl } from "@/lib/use-game-stream";

describe("apiFetch", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null)));
    setActiveLocale("de");
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    setActiveLocale(null);
  });

  it("schickt Accept-Language mit und erhält vorhandene Header", async () => {
    setActiveLocale("en");

    await apiFetch("/api/games/g1", {
      method: "POST",
      headers: {
        authorization: "Bearer token",
        "content-type": "application/json",
      },
    });

    const [url, init] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe("/api/games/g1");
    expect(init?.method).toBe("POST");
    const headers = init?.headers as Headers;
    expect(headers.get("Accept-Language")).toBe("en");
    expect(headers.get("authorization")).toBe("Bearer token");
    expect(headers.get("content-type")).toBe("application/json");
  });

  it("liefert die aktive Sprache als Header-Wert", () => {
    setActiveLocale("en");
    expect(acceptLanguageHeader()).toBe("en");
  });
});

describe("gameEventsUrl", () => {
  it("hängt die Sprache als locale an die SSE-URL", () => {
    expect(gameEventsUrl("abc", "de")).toBe("/api/games/abc/events?locale=de");
    expect(gameEventsUrl("abc", "en")).toBe("/api/games/abc/events?locale=en");
  });
});
