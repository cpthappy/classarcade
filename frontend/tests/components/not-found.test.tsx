import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import ErrorPage from "@/app/error";
import NotFound from "@/app/not-found";

describe("NotFound", () => {
  it("zeigt die deutsche 404 Seite mit Wegen zurück", () => {
    render(<NotFound />);

    expect(
      screen.getByRole("heading", { name: "Diese Seite gibt es nicht" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Zur Startseite" })).toHaveAttribute("href", "/");
    expect(screen.getByRole("link", { name: "Neues Spiel anlegen" })).toHaveAttribute(
      "href",
      "/create",
    );
  });
});

describe("ErrorPage", () => {
  it("zeigt die Fehlermeldung und setzt auf Knopfdruck zurück", async () => {
    const user = userEvent.setup();
    const reset = vi.fn();

    render(<ErrorPage error={new Error("Etwas ging schief.")} reset={reset} />);

    expect(screen.getByRole("alert")).toHaveTextContent("Etwas ging schief.");
    await user.click(screen.getByRole("button", { name: "Nochmal versuchen" }));
    expect(reset).toHaveBeenCalledTimes(1);
  });
});
