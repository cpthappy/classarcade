import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { LanguageToggle } from "@/components/language-toggle";
import { I18nProvider } from "@/lib/i18n/context";
import { useGameStream } from "@/lib/use-game-stream";

class FakeEventSource {
  static urls: string[] = [];
  url: string;
  closed = false;
  onerror: (() => void) | null = null;

  constructor(url: string) {
    this.url = url;
    FakeEventSource.urls.push(url);
  }

  addEventListener() {}

  close() {
    this.closed = true;
  }
}

function StreamProbe() {
  useGameStream("game-1", true, () => {});
  return <span>stream</span>;
}

describe("useGameStream", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    FakeEventSource.urls = [];
  });

  it("hängt ?locale= an und abonniert bei Sprachwechsel neu", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("EventSource", FakeEventSource);

    render(
      <I18nProvider initialLocale="de">
        <LanguageToggle />
        <StreamProbe />
      </I18nProvider>,
    );

    expect(FakeEventSource.urls[0]).toBe(
      "/api/games/game-1/events?locale=de",
    );

    await user.click(
      screen.getByRole("button", {
        name: "Sprache: Deutsch. Umschalten auf Englisch.",
      }),
    );

    expect(FakeEventSource.urls.at(-1)).toBe(
      "/api/games/game-1/events?locale=en",
    );
    expect(FakeEventSource.urls.length).toBeGreaterThanOrEqual(2);
  });
});
