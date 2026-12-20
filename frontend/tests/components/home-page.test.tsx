import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import Home from "@/app/page";

describe("Startseite", () => {
  it("zeigt Hauptaktion und die vier Modi", () => {
    render(<Home />);

    expect(
      screen.getByRole("heading", { name: "Ein Thema rein, ein Spiel raus." }),
    ).toBeInTheDocument();

    const primary = screen.getByRole("link", { name: /Neues Spiel erzeugen/ });
    expect(primary).toHaveAttribute("href", "/create");

    const quiz = screen.getByRole("link", { name: /Quiz/ });
    expect(quiz).toHaveAttribute("href", "/create");
    expect(screen.getByText("Fünf Fragen, alle Fragetypen.")).toBeInTheDocument();

    const exam = screen.getByRole("link", { name: /Probeklausuren/ });
    expect(exam).toHaveAttribute("href", "/probeklausuren");

    const homework = screen.getByRole("link", { name: /Hausaufgaben/ });
    expect(homework).toHaveAttribute("href", "/hausaufgaben");

    const escape = screen.getByRole("link", { name: /Escape Room/ });
    expect(escape).toHaveAttribute("href", "/escape-room");
    expect(
      screen.getByRole("heading", { name: "Welcher Modus passt zur Stunde?" }),
    ).toBeInTheDocument();
  });
});
