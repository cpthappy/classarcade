import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { RichText, safeUrl } from "@/components/content/rich-text";
import { QuizRaceRenderer } from "@/components/play/quiz-race-renderer";
import type { AnswerFeedback, PublicGame, PublicQuestion } from "@/lib/play-types";

const GAME: PublicGame = {
  schema_version: 1,
  game_id: "123e4567-e89b-12d3-a456-426614174000",
  type: "quiz_race",
  title: "Test",
  content_language: "de",
  ui_language: "de",
  grade_level: "Klasse 7",
  feedback: "immediate",
  questions: [],
};

const QUESTION: PublicQuestion = {
  ordinal: 1,
  type: "single_choice",
  prompt: "Was ist **x**?",
  options: ["$x^2$", "Wurzel"],
  scrambled: null,
  text: null,
  blanks: null,
  time_limit_seconds: 20,
  skill: "recall",
  format: "markdown",
  diagram_svg: null,
  alt_text: null,
  image_url: null,
  image_alt: null,
};

const FEEDBACK: AnswerFeedback = {
  correct: true,
  correct_index: 0,
  correct_indices: null,
  correct_order: null,
  solution: null,
  correct_value: null,
  accepted_answers: null,
  tolerance: null,
  correct_blanks: null,
  blank_results: null,
  correct_right_id: null,
  correct_hotspot: null,
  explanation: "Weil $x^2$ gilt.",
  points: 1,
  total_score: 1,
};

describe("safeUrl", () => {
  it("blockt javascript und Mischformen mit Steuerzeichen", () => {
    expect(safeUrl("javascript:alert(1)")).toBe("");
    expect(safeUrl("java\tscript:alert(1)")).toBe("");
    expect(safeUrl("java\nscript:alert(1)")).toBe("");
    expect(safeUrl(" \u0001javascript:alert(1)")).toBe("");
    expect(safeUrl("data:text/html,<script>alert(1)</script>")).toBe("");
    expect(safeUrl("vbscript:msgbox(1)")).toBe("");
  });

  it("blockt Protokoll relative Ziele und Backslash Umwege", () => {
    expect(safeUrl("//evil.example/pfad")).toBe("");
    expect(safeUrl("\\\\evil.example/pfad")).toBe("");
    expect(safeUrl("\\\\evil.example")).toBe("");
  });

  it("erlaubt http, https, mailto, tel und relative Pfade", () => {
    expect(safeUrl("https://example.org/a?b=1")).toBe("https://example.org/a?b=1");
    expect(safeUrl("http://example.org")).toBe("http://example.org");
    expect(safeUrl("mailto:test@example.org")).toBe("mailto:test@example.org");
    expect(safeUrl("tel:+4912345")).toBe("tel:+4912345");
    expect(safeUrl("/pfad#anker")).toBe("/pfad#anker");
    expect(safeUrl("#anker")).toBe("#anker");
    expect(safeUrl("./pfad")).toBe("./pfad");
    expect(safeUrl("../pfad")).toBe("../pfad");
  });
});

describe("RichText", () => {
  it("rendert plain als Text ohne Markdown", () => {
    render(<RichText text={"**fett** $x^2$"} format="plain" />);

    expect(screen.getByText("**fett** $x^2$")).toBeInTheDocument();
  });

  it("setzt nur erlaubte Ziele als href", () => {
    render(<RichText text={"[a](javascript:alert(1)) [b](https://example.org)"} />);

    const blocked = Array.from(document.querySelectorAll("a")).find(
      (link) => link.textContent === "a",
    );
    expect(blocked?.getAttribute("href") || "").toBe("");
    expect(screen.getByRole("link", { name: "b" })).toHaveAttribute(
      "href",
      "https://example.org",
    );
  });

  it("laedt keine Bilder und zeigt nur den Alternativtext", () => {
    render(<RichText text={"![Ein Diagramm](https://example.org/bild.png)"} />);

    expect(screen.getByText("Ein Diagramm")).toBeInTheDocument();
    expect(document.querySelector("img")).toBeNull();
  });

  it("rendert Markdown und Formeln in der Spieleransicht", () => {
    render(
      <QuizRaceRenderer
        game={GAME}
        question={QUESTION}
        given={null}
        feedback={FEEDBACK}
        pending={false}
        error={null}
        onSubmit={vi.fn()}
        onContinue={vi.fn()}
        onSkip={vi.fn()}
      />,
    );

    expect(screen.getByRole("heading", { name: "Was ist x?" })).toBeInTheDocument();
    expect(screen.getByRole("heading").querySelector("strong")?.textContent).toBe("x");
    expect(document.querySelectorAll(".katex").length).toBeGreaterThan(0);
  });
});
