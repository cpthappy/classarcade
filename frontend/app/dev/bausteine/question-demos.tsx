"use client";

import { useState } from "react";

import { QuizRaceRenderer } from "@/components/play/quiz-race-renderer";
import { Card } from "@/components/ui/card";
import type {
  AnswerFeedback,
  AnswerGiven,
  PublicGame,
  PublicQuestion,
} from "@/lib/play-types";

import styles from "./question-demos.module.css";

type Sample = {
  id: string;
  label: string;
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
    format: "plain",
    diagram_svg: null,
    alt_text: null,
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
      prompt: "Welcher Teil der Pflanze fängt Licht ein?",
      options: ["Wurzel", "Stängel", "Blatt", "Blüte"],
    }),
    evaluate: (given) => {
      const correct = "index" in given && given.index === 2;
      return feedback(correct, "Das Blatt enthält Chloroplasten und liegt flach im Licht.", {
        correct_index: 2,
      });
    },
  },
  {
    id: "multi_select",
    label: "multi_select",
    question: question({
      ordinal: 2,
      type: "multi_select",
      prompt: "Welche Stoffe sind an der Photosynthese beteiligt?",
      options: ["Kohlenstoffdioxid", "Sauerstoff", "Stickstoff", "Wasserstoff"],
    }),
    evaluate: (given) => {
      const chosen =
        "indices" in given ? [...given.indices].sort((a, b) => a - b) : [];
      const correct = chosen.length === 2 && chosen[0] === 0 && chosen[1] === 1;
      return feedback(
        correct,
        "Pflanzen nehmen Kohlenstoffdioxid auf und geben Sauerstoff ab.",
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
      prompt: "Pflanzen nehmen bei der Photosynthese Kohlenstoffdioxid auf.",
    }),
    evaluate: (given) => {
      const correct = "value" in given && given.value === true;
      return feedback(correct, "Kohlenstoffdioxid ist der Ausgangsstoff für Glucose.", {
        correct_value: true,
      });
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
      prompt: "Bringe die Schritte der Photosynthese in die richtige Reihenfolge.",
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
      prompt: "Welches Wort ist hier durcheinander?",
      scrambled: "TALB",
    }),
    evaluate: (given) => {
      const text = "text" in given ? given.text.trim().toLowerCase() : "";
      const correct = text === "blatt";
      return feedback(correct, "Aus den Buchstaben T, A, L und B wird „Blatt“.", {
        solution: "Blatt",
      });
    },
  },
];

function Demo({ sample }: { sample: Sample }) {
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
      <span className={styles.demoLabel}>{sample.label}</span>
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
