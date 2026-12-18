"use client";

import { useEffect, useId, useState } from "react";

import { QuestionImage } from "@/components/content/question-image";
import { RichText } from "@/components/content/rich-text";
import { Button } from "@/components/ui/button";
import type { RendererProps } from "@/lib/renderers";

import { QuestionFeedback } from "./question-feedback";
import shared from "./question-feedback.module.css";
import styles from "./true-false-question.module.css";

export function TrueFalseQuestion({
  question,
  given,
  feedback,
  pending,
  error,
  onSubmit,
  onContinue,
}: RendererProps) {
  const headingId = useId();
  const [selected, setSelected] = useState<boolean | null>(null);

  useEffect(() => {
    setSelected(null);
  }, [question.ordinal]);

  const chosen =
    feedback && given && "value" in given ? given.value : selected;

  function choose(value: boolean) {
    if (pending || feedback) {
      return;
    }
    setSelected(value);
    onSubmit({ value });
  }

  const options: { value: boolean; label: string }[] = [
    { value: true, label: "Richtig" },
    { value: false, label: "Falsch" },
  ];

  return (
    <section className={styles.quiz} aria-labelledby={headingId}>
      <h2 id={headingId} tabIndex={-1} className={styles.prompt}>
        <RichText text={question.prompt} format={question.format} inline />
      </h2>

      {question.image_url ? (
        <QuestionImage src={question.image_url} alt={question.image_alt} />
      ) : null}

      <div className={styles.choices} role="group" aria-label="Aussage bewerten">
        {options.map((option) => {
          let state: "idle" | "selected" | "correct" | "wrong" = "idle";

          if (feedback) {
            if (option.value === feedback.correct_value) {
              state = "correct";
            } else if (option.value === chosen) {
              state = "wrong";
            }
          } else if (option.value === chosen) {
            state = "selected";
          }

          return (
            <Button
              key={String(option.value)}
              variant="ghost"
              className={styles.choice}
              data-state={state}
              disabled={pending || feedback !== null}
              aria-pressed={chosen === option.value}
              onClick={() => choose(option.value)}
            >
              {option.label}
              {state === "correct" ? (
                <span className={`${shared.mark} ${shared.markGood}`}>
                  Richtige Antwort
                </span>
              ) : null}
              {state === "wrong" ? (
                <span className={`${shared.mark} ${shared.markBad}`}>Falsch</span>
              ) : null}
            </Button>
          );
        })}
      </div>

      <QuestionFeedback
        feedback={feedback}
        pending={pending}
        error={error}
        hint="Entscheide, ob die Aussage stimmt."
        format={question.format}
        onContinue={onContinue}
      />
    </section>
  );
}
