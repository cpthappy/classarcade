import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { QuizRaceRenderer } from "@/components/play/quiz-race-renderer";
import type {
  AnswerGiven,
  PublicGame,
  PublicQuestion,
} from "@/lib/play-types";

const GAME: PublicGame = {
  schema_version: 1,
  game_id: "123e4567-e89b-12d3-a456-426614174000",
  type: "quiz_race",
  title: "Probeklausur",
  content_language: "de",
  ui_language: "de",
  grade_level: "Klasse 7",
  feedback: "end",
  questions: [],
};

function makeQuestion(overrides: Partial<PublicQuestion>): PublicQuestion {
  return {
    ordinal: 1,
    type: "single_choice",
    prompt: "Frage",
    options: [],
    scrambled: null,
    text: null,
    blanks: null,
    time_limit_seconds: 20,
    skill: "understand",
    format: "plain",
    diagram_svg: null,
    alt_text: null,
    ...overrides,
    image_url: overrides.image_url ?? null,
    image_alt: overrides.image_alt ?? null,
  };
}

function renderEnd(
  question: PublicQuestion,
  given: AnswerGiven | null = null,
) {
  const onSubmit = vi.fn();
  render(
    <QuizRaceRenderer
      game={GAME}
      question={question}
      given={given}
      feedback={null}
      feedbackMode="end"
      pending={false}
      error={null}
      onSubmit={onSubmit}
      onContinue={vi.fn()}
      onSkip={vi.fn()}
    />,
  );
  return { onSubmit };
}

describe("QuizRaceRenderer im Modus end", () => {
  it("single_choice zeigt die gespeicherte Auswahl und erlaubt Ändern", async () => {
    const user = userEvent.setup();
    const { onSubmit } = renderEnd(
      makeQuestion({ options: ["Wurzel", "Stängel", "Blatt", "Blüte"] }),
      { index: 1 },
    );

    expect(screen.getByRole("button", { name: "Stängel" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await user.click(screen.getByRole("button", { name: "Blatt" }));

    expect(onSubmit).toHaveBeenCalledWith({ index: 2 });
    expect(screen.queryByText("Richtig!")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Weiter" })).not.toBeInTheDocument();
  });

  it("single_choice zeigt den Ladezustand an der neu gewählten Antwort", async () => {
    const user = userEvent.setup();
    const question = makeQuestion({ options: ["A", "B"] });
    const { rerender } = render(
      <QuizRaceRenderer
        game={GAME}
        question={question}
        given={{ index: 0 }}
        feedback={null}
        feedbackMode="end"
        pending={false}
        error={null}
        onSubmit={vi.fn()}
        onContinue={vi.fn()}
        onSkip={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "B" }));
    rerender(
      <QuizRaceRenderer
        game={GAME}
        question={question}
        given={{ index: 0 }}
        feedback={null}
        feedbackMode="end"
        pending
        error={null}
        onSubmit={vi.fn()}
        onContinue={vi.fn()}
        onSkip={vi.fn()}
      />,
    );

    const chosen = screen.getByRole("button", { name: /B/ });
    expect(chosen).toHaveAttribute("aria-busy", "true");
    expect(within(chosen).getByText("Antwort wird gespeichert …")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "A" })).not.toHaveAttribute("aria-busy");
  });

  it("short_answer zeigt im Endmodus den Speichern-Hinweis statt Prüfen", () => {
    render(
      <QuizRaceRenderer
        game={GAME}
        question={makeQuestion({ type: "short_answer", prompt: "Nenne das Gas." })}
        given={{ text: "Sauerstoff" }}
        feedback={null}
        feedbackMode="end"
        pending
        error={null}
        onSubmit={vi.fn()}
        onContinue={vi.fn()}
        onSkip={vi.fn()}
      />,
    );

    expect(
      screen.getByRole("button", { name: "Antwort wird gespeichert …" }),
    ).toHaveAttribute("aria-busy", "true");
    expect(screen.queryByText("Antwort wird geprüft …")).not.toBeInTheDocument();
  });

  it("true_false erlaubt das Umwählen ohne Sperre", async () => {
    const user = userEvent.setup();
    const { onSubmit } = renderEnd(
      makeQuestion({ type: "true_false", prompt: "Aussage" }),
      { value: true },
    );

    await user.click(screen.getByRole("button", { name: "Falsch" }));

    expect(onSubmit).toHaveBeenCalledWith({ value: false });
    expect(screen.getByRole("button", { name: "Richtig" })).not.toBeDisabled();
  });

  it("multi_select speichert eine geänderte Auswahl über den sekundären Knopf", async () => {
    const user = userEvent.setup();
    const { onSubmit } = renderEnd(
      makeQuestion({
        type: "multi_select",
        options: ["A", "B", "C", "D"],
      }),
      { indices: [0, 1] },
    );

    await user.click(screen.getByRole("button", { name: "C" }));
    await user.click(screen.getByRole("button", { name: "Änderung speichern" }));

    expect(onSubmit).toHaveBeenCalledWith({ indices: [0, 1, 2] });
    expect(screen.queryByRole("button", { name: "Absenden" })).not.toBeInTheDocument();
  });

  it("ordering startet mit der gespeicherten Reihenfolge und speichert Änderungen", async () => {
    const user = userEvent.setup();
    const { onSubmit } = renderEnd(
      makeQuestion({ type: "ordering", options: ["A", "B", "C"] }),
      { order: [2, 0, 1] },
    );

    const list = screen.getByRole("list", { name: "Aktuelle Reihenfolge" });
    expect(within(list).getAllByRole("listitem")[0]).toHaveTextContent("C");

    await user.click(
      screen.getByRole("button", { name: "C nach unten verschieben" }),
    );
    await user.click(screen.getByRole("button", { name: "Änderung speichern" }));

    expect(onSubmit).toHaveBeenCalledWith({ order: [0, 2, 1] });
  });

  it("anagram zeigt die gespeicherte Eingabe und speichert Änderungen", async () => {
    const user = userEvent.setup();
    const { onSubmit } = renderEnd(
      makeQuestion({ type: "anagram", scrambled: "TALB" }),
      { text: "blatt" },
    );

    const input = screen.getByLabelText("Dein Lösungswort");
    expect(input).toHaveValue("blatt");
    await user.clear(input);
    await user.type(input, "blatt2");
    await user.click(screen.getByRole("button", { name: "Änderung speichern" }));

    expect(onSubmit).toHaveBeenCalledWith({ text: "blatt2" });
  });

  it("cloze zeigt die gespeicherten Lücken und speichert Änderungen", async () => {
    const user = userEvent.setup();
    const { onSubmit } = renderEnd(
      makeQuestion({
        type: "cloze",
        text: "{{1}} und {{2}}",
        blanks: [
          { options: ["CO2", "O2"] },
          { options: ["Glucose", "Wasser"] },
        ],
      }),
      { blanks: [0, 1] },
    );

    const firstBlank = screen.getByRole("group", { name: "Lücke 1" });
    await user.click(within(firstBlank).getByRole("button", { name: "O2" }));
    await user.click(screen.getByRole("button", { name: "Änderung speichern" }));

    expect(onSubmit).toHaveBeenCalledWith({ blanks: [1, 1] });
  });
});
