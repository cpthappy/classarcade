"use client";

import { useEffect, useRef, useState } from "react";

import { Answer, type AnswerState } from "@/components/ui/answer";
import { Button } from "@/components/ui/button";
import { Feedback } from "@/components/ui/feedback";
import type { RendererProps } from "@/lib/renderers";

import styles from "./quiz-race-renderer.module.css";

export function QuizRaceRenderer({
  question,
  given,
  feedback,
  pending,
  error,
  onSubmit,
  onContinue,
}: RendererProps) {
  const [selected, setSelected] = useState<number | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);

  // Neue Frage, neue Auswahl.
  useEffect(() => {
    setSelected(null);
  }, [question.ordinal]);

  function choose(index: number) {
    if (pending || feedback) {
      return;
    }
    setSelected(index);
    onSubmit({ index });
  }

  return (
    <section className={styles.quiz} aria-labelledby="play-question">
      <h2 id="play-question" ref={heading} tabIndex={-1} className={styles.prompt}>
        {question.prompt}
      </h2>

      <div className={styles.options} role="group" aria-label="Antwortmöglichkeiten">
        {question.options.map((option, index) => {
          let state: AnswerState = "idle";

          if (feedback) {
            if (index === feedback.correct_index) {
              state = "correct";
            } else if (given?.index === index) {
              state = "wrong";
            }
          } else if (selected === index) {
            state = "selected";
          }

          return (
            <Answer
              key={`${question.ordinal}-${index}`}
              index={index}
              state={state}
              disabled={pending || feedback !== null}
              aria-pressed={selected === index}
              onClick={() => choose(index)}
            >
              {option}
            </Answer>
          );
        })}
      </div>

      {error ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : null}

      <div className={styles.feedbackSlot}>
        {feedback ? (
          <>
            <Feedback
              tone={feedback.correct ? "good" : "bad"}
              title={feedback.correct ? "Richtig!" : "Leider falsch."}
            >
              {feedback.explanation}
            </Feedback>
            <div className={styles.scoreRow}>
              <span>
                {feedback.points === 1 ? "Ein Punkt" : "Kein Punkt"} für diese Frage
              </span>
              <b className={styles.score}>Gesamt: {feedback.total_score}</b>
            </div>
            <Button variant="primary" className={styles.continue} autoFocus onClick={onContinue}>
              Weiter
            </Button>
          </>
        ) : (
          <p className={styles.hint}>
            {pending ? "Antwort wird geprüft …" : "Tippe auf die Antwort, die passt."}
          </p>
        )}
      </div>
    </section>
  );
}
