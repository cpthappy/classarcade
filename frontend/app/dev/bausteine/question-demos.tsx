"use client";

import { useState } from "react";

import { QuizRaceRenderer } from "@/components/play/quiz-race-renderer";
import { Card } from "@/components/ui/card";
import { useI18n } from "@/lib/i18n/context";
import type { MessageKey } from "@/lib/i18n/translate";
import type {
  AnswerFeedback,
  AnswerGiven,
  PublicGame,
  PublicQuestion,
} from "@/lib/play-types";

import styles from "./question-demos.module.css";

type Sample = {
  id: string;
  label?: string;
  labelKey?: MessageKey;
  question: PublicQuestion;
  evaluate: (given: AnswerGiven) => AnswerFeedback;
};

function question(
  fields: Pick<PublicQuestion, "ordinal" | "type" | "prompt"> &
    Partial<PublicQuestion>,
): PublicQuestion {
  return {
    options: [],
    scrambled: null,
    text: null,
    blanks: null,
    time_limit_seconds: 20,
    skill: "understand",
    format: "markdown",
    diagram_svg: null,
    alt_text: null,
    image_url: null,
    image_alt: null,
    ...fields,
  };
}

function feedback(
  correct: boolean,
  explanation: string,
  extra: Partial<AnswerFeedback> = {},
): AnswerFeedback {
  return {
    correct,
    correct_index: null,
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
    explanation,
    points: correct ? 1 : 0,
    total_score: correct ? 1 : 0,
    ...extra,
  };
}

const ORDERING_OPTIONS = [
  "Wasser wird gespalten",
  "Glucose wird gebildet",
  "Lichtenergie wird eingefangen",
  "Sauerstoff entsteht",
];
const ORDERING_CORRECT = [2, 0, 3, 1];

const SAMPLES: Sample[] = [
  {
    id: "single_choice",
    label: "single_choice",
    question: question({
      ordinal: 1,
      type: "single_choice",
      prompt: "Welcher Teil der Pflanze fängt Licht mit Energie $E = h \\cdot f$ ein?",
      options: ["Wurzel", "Stängel", "Blatt", "Blüte"],
    }),
    evaluate: (given) => {
      const correct = "index" in given && given.index === 2;
      return feedback(
        correct,
        "Das **Blatt** enthält Chloroplasten und liegt flach im Licht.",
        { correct_index: 2 },
      );
    },
  },
  {
    id: "multi_select",
    label: "multi_select",
    question: question({
      ordinal: 2,
      type: "multi_select",
      prompt: "Welche Stoffe sind an der Photosynthese $6\\,\\mathrm{CO_2} + 6\\,\\mathrm{H_2O}$ beteiligt?",
      options: [
        "Kohlenstoffdioxid ($\\mathrm{CO_2}$)",
        "Sauerstoff ($\\mathrm{O_2}$)",
        "Stickstoff ($\\mathrm{N_2}$)",
        "Wasserstoff ($\\mathrm{H_2}$)",
      ],
    }),
    evaluate: (given) => {
      const chosen =
        "indices" in given ? [...given.indices].sort((a, b) => a - b) : [];
      const correct = chosen.length === 2 && chosen[0] === 0 && chosen[1] === 1;
      return feedback(
        correct,
        "Pflanzen nehmen $\\mathrm{CO_2}$ auf und geben $\\mathrm{O_2}$ ab.",
        { correct_indices: [0, 1] },
      );
    },
  },
  {
    id: "true_false",
    label: "true_false",
    question: question({
      ordinal: 3,
      type: "true_false",
      prompt: "Bei der Photosynthese entsteht $\\mathrm{O_2}$.",
    }),
    evaluate: (given) => {
      const correct = "value" in given && given.value === true;
      return feedback(
        correct,
        "$\\mathrm{O_2}$ ist das Gas, das dabei freigesetzt wird.",
        { correct_value: true },
      );
    },
  },
  {
    id: "cloze",
    label: "cloze",
    question: question({
      ordinal: 4,
      type: "cloze",
      prompt: "Ergänze den Lückentext.",
      text: "Pflanzen nehmen {{1}} auf und geben {{2}} ab.",
      blanks: [
        { options: ["Kohlenstoffdioxid", "Sauerstoff"] },
        { options: ["Sauerstoff", "Kohlenstoffdioxid"] },
      ],
    }),
    evaluate: (given) => {
      const chosen = "blanks" in given ? given.blanks : [];
      const results = [chosen[0] === 0, chosen[1] === 0];
      const correct = results.every(Boolean);
      return feedback(
        correct,
        "Kohlenstoffdioxid wird aufgenommen, Sauerstoff entsteht dabei.",
        { correct_blanks: [0, 0], blank_results: results },
      );
    },
  },
  {
    id: "ordering",
    label: "ordering",
    question: question({
      ordinal: 5,
      type: "ordering",
      prompt: "Bringe die Schritte der Photosynthese mit $6\\,\\mathrm{CO_2} + 6\\,\\mathrm{H_2O}$ in die richtige Reihenfolge.",
      options: ORDERING_OPTIONS,
    }),
    evaluate: (given) => {
      const order = "order" in given ? given.order : [];
      const correct =
        order.length === ORDERING_CORRECT.length &&
        order.every((value, index) => value === ORDERING_CORRECT[index]);
      return feedback(
        correct,
        "Zuerst wird Licht eingefangen, dann Wasser gespalten, Sauerstoff freigesetzt und Glucose gebildet.",
        { correct_order: ORDERING_CORRECT },
      );
    },
  },
  {
    id: "anagram",
    label: "anagram",
    question: question({
      ordinal: 6,
      type: "anagram",
      prompt: "Welches Wort ist hier durcheinander? **Tipp:** $E = h \\cdot f$",
      scrambled: "TALB",
    }),
    evaluate: (given) => {
      const text = "text" in given ? given.text.trim().toLowerCase() : "";
      const correct = text === "blatt";
      return feedback(correct, "Aus den Buchstaben T, A, L und B wird **Blatt**.", {
        solution: "Blatt",
      });
    },
  },
  {
    id: "short_answer",
    label: "short_answer",
    question: question({
      ordinal: 7,
      type: "short_answer",
      prompt: "Welches Wort beschreibt die Lichtreaktion? **Hinweis:** $E = h \\cdot f$",
    }),
    evaluate: (given) => {
      const text = "text" in given ? given.text.trim().toLowerCase() : "";
      const correct = text === "photosynthese" || text === "fotosynthese";
      return feedback(
        correct,
        "Pflanzen wandeln Lichtenergie $E = h \\cdot f$ in chemische Energie um.",
        { accepted_answers: ["Photosynthese", "Fotosynthese"] },
      );
    },
  },
  {
    id: "numeric",
    label: "numeric",
    question: question({
      ordinal: 8,
      type: "numeric",
      prompt: "Berechne $6 \\cdot 7$.",
    }),
    evaluate: (given) => {
      const value =
        "value" in given && typeof given.value === "number" ? given.value : NaN;
      const correct = Number.isFinite(value) && Math.abs(value - 42) <= 0.5;
      return feedback(correct, "Das Produkt ist $42$.", {
        correct_value: 42,
        tolerance: 0.5,
      });
    },
  },
  {
    id: "hotspot",
    label: "hotspot",
    question: question({
      ordinal: 9,
      type: "hotspot",
      prompt: "Tippe auf das **linke Blatt** im Diagramm.",
      diagram_svg:
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect x="4" y="4" width="92" height="92" rx="8" fill="none" stroke="currentColor" stroke-opacity="0.25"/><path d="M50 78 C48 58 48 42 50 28" stroke="currentColor" stroke-width="4" fill="none"/><ellipse cx="36" cy="48" rx="16" ry="9" transform="rotate(-25 36 48)" fill="currentColor" fill-opacity="0.15" stroke="currentColor" stroke-width="2"/><ellipse cx="64" cy="48" rx="16" ry="9" transform="rotate(25 64 48)" fill="currentColor" fill-opacity="0.15" stroke="currentColor" stroke-width="2"/></svg>',
      alt_text: "Diagramm einer Pflanze mit zwei Blättern",
    }),
    evaluate: (given) => {
      const x = "x" in given ? given.x : NaN;
      const y = "y" in given ? given.y : NaN;
      const target = { x: 0.36, y: 0.48, radius: 0.12 };
      const correct =
        Number.isFinite(x) &&
        Number.isFinite(y) &&
        Math.hypot(x - target.x, y - target.y) <= target.radius;
      return feedback(
        correct,
        "Der Zielbereich liegt bei $x = 0{,}36$ und $y = 0{,}48$.",
        { correct_hotspot: target },
      );
    },
  },
  {
    id: "unknown",
    labelKey: "dev.unknownTypeFallback",
    question: question({
      ordinal: 10,
      type: "unbekannt" as unknown as PublicQuestion["type"],
      prompt: "Eine Frage aus einer **neueren** Version mit $x^2$.",
    }),
    evaluate: () => feedback(false, "Nicht bewertet."),
  },
];

function Demo({ sample }: { sample: Sample }) {
  const { t } = useI18n();
  const [given, setGiven] = useState<AnswerGiven | null>(null);
  const [answerFeedback, setAnswerFeedback] = useState<AnswerFeedback | null>(null);
  const [attempt, setAttempt] = useState(0);

  const game: PublicGame = {
    schema_version: 1,
    game_id: "00000000-0000-4000-8000-000000000077",
    type: "quiz_race",
    title: "Bausteine",
    content_language: "de",
    ui_language: "de",
    grade_level: "Klasse 7",
    feedback: "immediate",
    questions: [sample.question],
  };

  function submit(next: AnswerGiven) {
    setGiven(next);
    setAnswerFeedback(sample.evaluate(next));
  }

  function reset() {
    setGiven(null);
    setAnswerFeedback(null);
    setAttempt((value) => value + 1);
  }

  return (
    <Card className={styles.demoCard}>
      <span className={styles.demoLabel}>
        {sample.labelKey ? t(sample.labelKey) : sample.label}
      </span>
      <QuizRaceRenderer
        key={attempt}
        game={game}
        question={sample.question}
        given={given}
        feedback={answerFeedback}
        pending={false}
        error={null}
        onSubmit={submit}
        onContinue={reset}
        onSkip={reset}
      />
    </Card>
  );
}

export function QuestionDemos() {
  return (
    <div className={styles.demos}>
      {SAMPLES.map((sample) => (
        <Demo key={sample.id} sample={sample} />
      ))}
    </div>
  );
}
