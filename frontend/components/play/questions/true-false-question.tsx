"use client";

import { useEffect, useId, useState } from "react";

import { QuestionImage } from "@/components/content/question-image";
import { RichText } from "@/components/content/rich-text";
import { Button } from "@/components/ui/button";
import { pendingAnswerLabel } from "@/lib/answer-utils";
import { useI18n } from "@/lib/i18n/context";
import type { RendererProps } from "@/lib/renderers";

import { QuestionFeedback } from "./question-feedback";
import shared from "./question-feedback.module.css";
import styles from "./true-false-question.module.css";

export function TrueFalseQuestion({
  question,
  given,
  feedback,
  feedbackMode = "immediate",
  pending,
  error,
  onSubmit,
  onContinue,
}: RendererProps) {
  const { t } = useI18n();
  const headingId = useId();
  const [selected, setSelected] = useState<boolean | null>(null);
  const isEnd = feedbackMode === "end";

  useEffect(() => {
    setSelected(null);
  }, [question.ordinal]);

  const chosen = isEnd
    ? given && "value" in given
      ? given.value
      : null
    : feedback && given && "value" in given
      ? given.value
      : selected;

  function choose(value: boolean) {
    if (pending || (!isEnd && feedback)) {
      return;
    }
    if (isEnd && chosen === value) {
      return;
    }
    setSelected(value);
    onSubmit({ value });
  }

  const options: { value: boolean; label: string }[] = [
    { value: true, label: t("question.trueFalse.true") },
    { value: false, label: t("question.trueFalse.false") },
  ];

  return (
    <section className={styles.quiz} aria-labelledby={headingId}>
      <h2 id={headingId} tabIndex={-1} className={styles.prompt}>
        <RichText text={question.prompt} format={question.format} inline />
      </h2>

      <QuestionImage src={question.image_url} alt={question.image_alt} />

      <div
        className={styles.choices}
        role="group"
        aria-label={t("question.trueFalse.groupAria")}
      >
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
              loading={pending && selected === option.value}
              loadingLabel={
                pending && selected === option.value
                  ? pendingAnswerLabel(isEnd, t)
                  : undefined
              }
              disabled={pending || (!isEnd && feedback !== null)}
              aria-pressed={chosen === option.value}
              onClick={() => choose(option.value)}
            >
              {option.label}
              {state === "correct" ? (
                <span className={`${shared.mark} ${shared.markGood}`}>
                  {t("question.trueFalse.correctAnswer")}
                </span>
              ) : null}
              {state === "wrong" ? (
                <span className={`${shared.mark} ${shared.markBad}`}>
                  {t("common.incorrect")}
                </span>
              ) : null}
            </Button>
          );
        })}
      </div>

      <QuestionFeedback
        feedback={feedback}
        pending={pending}
        error={error}
        hint={t("question.trueFalse.hint")}
        format={question.format}
        feedbackMode={feedbackMode}
        onContinue={onContinue}
      />
    </section>
  );
}
