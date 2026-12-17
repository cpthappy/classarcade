"use client";

import { useEffect, useRef, useState } from "react";

import { RichText } from "@/components/content/rich-text";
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
  const quiz = useRef<HTMLElement>(null);
  const firstQuestion = useRef(true);

  // Neue Frage, neue Auswahl. Nach "Weiter" landet der Fokus auf der ersten
  // Antwort, damit die Tastatur nicht im Nichts steht.
  useEffect(() => {
    setSelected(null);

    if (firstQuestion.current) {
      firstQuestion.current = false;
      return;
    }

    quiz.current?.querySelector<HTMLButtonElement>("button")?.focus();
  }, [question.ordinal]);

  // A bis D und 1 bis 4 wählen eine Antwort. Enter oder Leertaste auf einem
  // fokussierten Knopf funktioniert ohnehin.
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (pending || feedback || event.repeat) {
        return;
      }
      if (event.altKey || event.ctrlKey || event.metaKey) {
        return;
      }

      const target = event.target as HTMLElement | null;
      if (target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA")) {
        return;
      }

      const key = event.key.toUpperCase();
      let index = "ABCD".indexOf(key);
      if (index < 0 && /^[1-9]$/.test(key)) {
        index = Number(key) - 1;
      }

      if (index >= 0 && index < question.options.length) {
        event.preventDefault();
        choose(index);
      }
    }

    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [feedback, onSubmit, pending, question.ordinal, question.options.length]);

  function choose(index: number) {
    if (pending || feedback) {
      return;
    }
    setSelected(index);
    onSubmit({ index });
  }

  return (
    <section ref={quiz} className={styles.quiz} aria-labelledby="play-question">
      <h2 id="play-question" ref={heading} tabIndex={-1} className={styles.prompt}>
        <RichText text={question.prompt} format={question.format} inline />
      </h2>

      <div className={styles.options} role="group" aria-label="Antwortmöglichkeiten">
        {question.options.map((option, index) => {
          let state: AnswerState = "idle";

          if (feedback) {
            if (index === feedback.correct_index) {
              state = "correct";
            } else if (given && "index" in given && given.index === index) {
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
              <RichText text={option} format={question.format} inline />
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
              <RichText text={feedback.explanation} format={question.format} />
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
