import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { QuizRaceRenderer } from "@/components/play/quiz-race-renderer";
import type { AnswerFeedback, PublicGame, PublicQuestion } from "@/lib/play-types";

const GAME: PublicGame = {
  schema_version: 1,
  game_id: "123e4567-e89b-12d3-a456-426614174000",
  type: "quiz_race",
  title: "Photosynthese Quiz",
  content_language: "de",
  ui_language: "de",
  grade_level: "Klasse 7",
  feedback: "immediate",
  questions: [],
};

const QUESTION: PublicQuestion = {
  ordinal: 1,
  type: "single_choice",
  prompt: "Welcher Teil der Pflanze fängt Licht ein?",
  options: ["Wurzel", "Stängel", "Blatt", "Blüte"],
  scrambled: null,
  text: null,
  blanks: null,
  time_limit_seconds: 20,
  skill: "recall",
  format: "plain",
  diagram_svg: null,
  alt_text: null,
  image_url: null,
  image_alt: null,
};

const FEEDBACK: AnswerFeedback = {
  correct: true,
  correct_index: 2,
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
  explanation: "Das Blatt enthält Chloroplasten.",
  points: 1,
  total_score: 3,
};

function renderQuiz(overrides: Partial<Parameters<typeof QuizRaceRenderer>[0]> = {}) {
  const onSubmit = vi.fn();
  const onContinue = vi.fn();
  const onSkip = vi.fn();

  render(
    <QuizRaceRenderer
      game={GAME}
      question={QUESTION}
      given={null}
      feedback={null}
      pending={false}
      error={null}
      onSubmit={onSubmit}
      onContinue={onContinue}
      onSkip={onSkip}
      {...overrides}
    />,
  );

  return { onSubmit, onContinue, onSkip };
}

describe("QuizRaceRenderer", () => {
  it("zeigt Frage und Antwortoptionen", () => {
    renderQuiz();

    expect(
      screen.getByRole("heading", {
        name: "Welcher Teil der Pflanze fängt Licht ein?",
      }),
    ).toBeInTheDocument();
    for (const option of QUESTION.options) {
      expect(screen.getByRole("button", { name: option })).toBeInTheDocument();
    }
  });

  it("meldet die gewählte Antwort mit Index", async () => {
    const user = userEvent.setup();
    const { onSubmit } = renderQuiz();

    await user.click(screen.getByRole("button", { name: "Blatt" }));

    expect(onSubmit).toHaveBeenCalledWith({ index: 2 });
  });

  it("wählt auch per Tastatur", async () => {
    const user = userEvent.setup();
    const { onSubmit } = renderQuiz();

    await user.keyboard("c");

    expect(onSubmit).toHaveBeenCalledWith({ index: 2 });
  });

  it("zeigt Feedback und Erklärung nach der Antwort", () => {
    renderQuiz({ given: { index: 2 }, feedback: FEEDBACK });

    expect(screen.getByText("Richtig!")).toBeInTheDocument();
    expect(screen.getByText("Das Blatt enthält Chloroplasten.")).toBeInTheDocument();
    expect(screen.getByText("Ein Punkt für diese Frage")).toBeInTheDocument();
    expect(screen.queryByText(/Gesamt:/)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Blatt/ })).toBeDisabled();
  });

  it("ruft Weiter auf", async () => {
    const user = userEvent.setup();
    const { onContinue } = renderQuiz({ given: { index: 2 }, feedback: FEEDBACK });

    await user.click(screen.getByRole("button", { name: "Weiter" }));

    expect(onContinue).toHaveBeenCalledTimes(1);
  });

  it("zeigt einen Fehler an", () => {
    renderQuiz({ error: "Die Antwort kam nicht an." });

    expect(screen.getByRole("alert")).toHaveTextContent("Die Antwort kam nicht an.");
  });

  it("zeigt den Ladehinweis am Absenden-Knopf, solange geprüft wird", () => {
    renderQuiz({
      question: { ...QUESTION, type: "multi_select" },
      pending: true,
    });

    const submit = screen.getByRole("button", {
      name: "Antwort wird geprüft …",
    });
    expect(submit).toHaveAttribute("aria-busy", "true");
  });

  it("zeigt ein hochgeladenes Bild mit Alternativtext", () => {
    renderQuiz({
      question: {
        ...QUESTION,
        image_url: "/api/media/questions/123/1?v=abcd1234",
        image_alt: "Skizze eines Blattes",
      },
    });

    const image = screen.getByRole("img", { name: "Skizze eines Blattes" });
    expect(image).toHaveAttribute(
      "src",
      "/api/media/questions/123/1?v=abcd1234",
    );
  });

  it("nutzt einen Ersatztext, wenn der Alternativtext fehlt", () => {
    renderQuiz({
      question: {
        ...QUESTION,
        image_url: "/api/media/questions/123/1?v=abcd1234",
        image_alt: null,
      },
    });

    expect(screen.getByRole("img", { name: "Bild zur Frage" })).toBeInTheDocument();
  });

  it("rendert ohne Bild kein Bild", () => {
    renderQuiz();

    expect(screen.queryByRole("img")).not.toBeInTheDocument();
  });
});

describe("QuizRaceRenderer: short_answer", () => {
  const SHORT_ANSWER: PublicQuestion = {
    ...QUESTION,
    type: "short_answer",
    prompt: "Welches Wort beschreibt die Lichtreaktion?",
    options: [],
    format: "markdown",
  };

  it("sendet die Kurzantwort als Text", async () => {
    const user = userEvent.setup();
    const { onSubmit } = renderQuiz({ question: SHORT_ANSWER });

    await user.type(screen.getByLabelText("Deine Antwort"), "Photosynthese");
    await user.click(screen.getByRole("button", { name: "Absenden" }));

    expect(onSubmit).toHaveBeenCalledWith({ text: "Photosynthese" });
  });

  it("zeigt die akzeptierten Schreibweisen und die Erklärung", () => {
    renderQuiz({
      question: SHORT_ANSWER,
      given: { text: "Fotosynthese" },
      feedback: {
        ...FEEDBACK,
        correct_index: null,
        accepted_answers: ["Photosynthese", "Fotosynthese"],
        explanation: "Die **Lichtreaktion** liefert $E = h \\cdot f$.",
      },
    });

    expect(screen.getByText("Richtig!")).toBeInTheDocument();
    expect(screen.getByText("Lösung:")).toBeInTheDocument();
    expect(screen.getByText("Photosynthese")).toBeInTheDocument();
    expect(screen.getByText("Fotosynthese")).toBeInTheDocument();
    expect(document.querySelector("strong")?.textContent).toBe("Lichtreaktion");
    expect(document.querySelectorAll(".katex").length).toBeGreaterThan(0);
    expect(screen.getByLabelText("Deine Antwort")).toBeDisabled();
  });
});

describe("QuizRaceRenderer: numeric", () => {
  const NUMERIC: PublicQuestion = {
    ...QUESTION,
    type: "numeric",
    prompt: "Berechne $6 \\cdot 7$.",
    options: [],
    format: "markdown",
  };

  it("sendet eine Zahl mit Komma als number", async () => {
    const user = userEvent.setup();
    const { onSubmit } = renderQuiz({ question: NUMERIC });

    await user.type(screen.getByLabelText("Deine Zahl"), "3,5");
    await user.click(screen.getByRole("button", { name: "Absenden" }));

    expect(onSubmit).toHaveBeenCalledWith({ value: 3.5 });
  });

  it("sendet eine Zahl mit Punkt als number", async () => {
    const user = userEvent.setup();
    const { onSubmit } = renderQuiz({ question: NUMERIC });

    await user.type(screen.getByLabelText("Deine Zahl"), "3.5");
    await user.click(screen.getByRole("button", { name: "Absenden" }));

    expect(onSubmit).toHaveBeenCalledWith({ value: 3.5 });
  });

  it("weist ungültige Eingaben ab", async () => {
    const user = userEvent.setup();
    const { onSubmit } = renderQuiz({ question: NUMERIC });

    await user.type(screen.getByLabelText("Deine Zahl"), "sechs mal sieben");
    await user.click(screen.getByRole("button", { name: "Absenden" }));

    expect(onSubmit).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("Bitte gib eine Zahl ein");
  });

  it("zeigt Wert und Toleranz nach dem Feedback", () => {
    renderQuiz({
      question: NUMERIC,
      given: { value: 41.8 },
      feedback: {
        ...FEEDBACK,
        correct: false,
        correct_index: null,
        correct_value: 42,
        tolerance: 0.5,
        points: 0,
        explanation: "Das Produkt ist $42$.",
      },
    });

    expect(screen.getByText("Leider falsch.")).toBeInTheDocument();
    expect(screen.getByText("Lösung:")).toBeInTheDocument();
    expect(screen.getByText("42 ± 0,5")).toBeInTheDocument();
    expect(document.querySelectorAll(".katex").length).toBeGreaterThan(0);
    expect(screen.getByLabelText("Deine Zahl")).toBeDisabled();
  });
});

describe("QuizRaceRenderer: hotspot", () => {
  const HOTSPOT: PublicQuestion = {
    ...QUESTION,
    type: "hotspot",
    prompt: "Tippe auf **das Blatt** im Diagramm.",
    options: [],
    format: "markdown",
    diagram_svg:
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect x="10" y="10" width="80" height="80" fill="#9be7a0"/></svg>',
    alt_text: "Diagramm einer Pflanze",
  };

  it("setzt per Klick einen Punkt und sendet normalisierte Koordinaten", async () => {
    const user = userEvent.setup();
    const { onSubmit } = renderQuiz({ question: HOTSPOT });

    const diagram = screen.getByRole("img", { name: "Diagramm einer Pflanze" });
    vi.spyOn(diagram, "getBoundingClientRect").mockReturnValue({
      left: 0,
      top: 0,
      width: 200,
      height: 100,
      right: 200,
      bottom: 100,
      x: 0,
      y: 0,
      toJSON: () => ({}),
    } as DOMRect);

    fireEvent.click(diagram, { clientX: 100, clientY: 25 });
    await user.click(screen.getByRole("button", { name: "Absenden" }));

    expect(onSubmit).toHaveBeenCalledWith({ x: 0.5, y: 0.25 });
  });

  it("bietet Regler als Tastatur-Alternative an", async () => {
    const user = userEvent.setup();
    const { onSubmit } = renderQuiz({ question: HOTSPOT });

    const horizontal = screen.getByRole("slider", { name: /Waagerecht/ });
    const vertical = screen.getByRole("slider", { name: /Senkrecht/ });

    fireEvent.change(horizontal, { target: { value: "25" } });
    fireEvent.change(vertical, { target: { value: "75" } });
    await user.click(screen.getByRole("button", { name: "Absenden" }));

    expect(onSubmit).toHaveBeenCalledWith({ x: 0.25, y: 0.75 });
  });

  it("zeigt Zielbereich und Erklärung nach dem Feedback", () => {
    renderQuiz({
      question: HOTSPOT,
      given: { x: 0.5, y: 0.5 },
      feedback: {
        ...FEEDBACK,
        correct_index: null,
        correct_hotspot: { x: 0.5, y: 0.5, radius: 0.1 },
        explanation: "Der **Zielpunkt** liegt bei $x = 0{,}5$.",
      },
    });

    expect(screen.getByText("Richtig!")).toBeInTheDocument();
    expect(screen.getByText(/Zielbereich/)).toBeInTheDocument();
    expect(screen.getByText("Zielpunkt").tagName).toBe("STRONG");
    expect(document.querySelectorAll(".katex").length).toBeGreaterThan(0);
    expect(screen.getByRole("slider", { name: /Waagerecht/ })).toBeDisabled();
  });

  it("zeigt ein hochgeladenes Bild zusätzlich zum Diagramm", () => {
    renderQuiz({
      question: {
        ...HOTSPOT,
        image_url: "/api/media/questions/123/1?v=abcd1234",
        image_alt: "Foto der Pflanze",
      },
    });

    expect(screen.getByRole("img", { name: "Foto der Pflanze" })).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: "Diagramm einer Pflanze" }),
    ).toBeInTheDocument();
  });

  it("bietet bei fehlendem Diagramm einen Ausweg an", async () => {
    const user = userEvent.setup();
    const { onSkip } = renderQuiz({
      question: { ...HOTSPOT, diagram_svg: null },
    });

    expect(
      screen.getByText("Dieses Diagramm konnte nicht dargestellt werden."),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Weiter" }));

    expect(onSkip).toHaveBeenCalledTimes(1);
  });
});

describe("QuizRaceRenderer: unbekannter Typ", () => {
  const UNKNOWN: PublicQuestion = {
    ...QUESTION,
    type: "unbekannt" as unknown as PublicQuestion["type"],
  };

  it("zeigt eine neutrale Meldung und lässt das Spiel weiterlaufen", async () => {
    const user = userEvent.setup();
    const { onSkip } = renderQuiz({ question: UNKNOWN });

    expect(
      screen.getByRole("heading", { name: QUESTION.prompt }),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Diese Frage kann hier nicht angezeigt werden."),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("group", { name: "Antwortmöglichkeiten" }),
    ).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Weiter" }));

    expect(onSkip).toHaveBeenCalledTimes(1);
  });
});
