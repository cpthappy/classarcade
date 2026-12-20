import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AppTopbar } from "@/components/app-topbar";
import { I18nProvider } from "@/lib/i18n/context";
import { LOCALE_COOKIE_NAME, LOCALE_STORAGE_KEY } from "@/lib/i18n/locale";

function stubMatchMedia() {
  vi.stubGlobal(
    "matchMedia",
    vi.fn().mockReturnValue({
      matches: false,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }),
  );
}

describe("Sprachumschalter in der Kopfleiste", () => {
  beforeEach(() => {
    stubMatchMedia();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("wechselt die Sprache, setzt lang, Cookie und localStorage", async () => {
    const user = userEvent.setup();
    render(
      <I18nProvider initialLocale="de">
        <AppTopbar expanded={false} onToggle={() => {}} />
      </I18nProvider>,
    );

    const toggle = screen.getByRole("button", {
      name: "Sprache: Deutsch. Umschalten auf Englisch.",
    });
    expect(toggle).toHaveTextContent("DE");
    expect(document.documentElement.lang).toBe("de");

    await user.click(toggle);

    expect(document.documentElement.lang).toBe("en");
    expect(localStorage.getItem(LOCALE_STORAGE_KEY)).toBe("en");
    expect(document.cookie).toContain(`${LOCALE_COOKIE_NAME}=en`);
    expect(
      screen.getByRole("button", {
        name: "Language: English. Switch to German.",
      }),
    ).toHaveTextContent("EN");
    expect(
      screen.getByRole("button", { name: "Open navigation" }),
    ).toBeInTheDocument();
  });

  it("übernimmt eine gespeicherte Wahl beim Start", async () => {
    localStorage.setItem(LOCALE_STORAGE_KEY, "en");
    render(
      <I18nProvider initialLocale="de">
        <AppTopbar expanded={false} onToggle={() => {}} />
      </I18nProvider>,
    );

    expect(
      await screen.findByRole("button", {
        name: "Language: English. Switch to German.",
      }),
    ).toBeInTheDocument();
    expect(document.documentElement.lang).toBe("en");
    expect(document.cookie).toContain(`${LOCALE_COOKIE_NAME}=en`);
  });
});
