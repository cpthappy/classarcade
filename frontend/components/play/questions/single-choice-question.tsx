"use client";

import { useEffect, useId, useState } from "react";

import { QuestionImage } from "@/components/content/question-image";
import { RichText } from "@/components/content/rich-text";
import { Answer, type AnswerState } from "@/components/ui/answer";
import { pendingAnswerLabel } from "@/lib/answer-utils";
import { useI18n } from "@/lib/i18n/context";
import type { RendererProps } from "@/lib/renderers";

import { QuestionFeedback } from "./question-feedback";
import shared from "./question-feedback.module.css";
import styles from "./single-choice-question.module.css";

export function SingleChoiceQuestion({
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
  const [selected, setSelected] = useState<number | null>(null);
  const isEnd = feedbackMode === "end";

  useEffect(() => {
    setSelected(null);
  }, [question.ordinal]);

  const chosen = isEnd
    ? given && "index" in given
      ? given.index
      : null
    : feedback && given && "index" in given
      ? given.index
      : selected;

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (pending || (!isEnd && feedback) || event.repeat) {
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
        if (isEnd && chosen === index) {
          return;
        }
        setSelected(index);
        onSubmit({ index });
      }
    }

    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [chosen, feedback, isEnd, onSubmit, pending, question.options.length]);

  function choose(index: number) {
    if (pending || (!isEnd && feedback)) {
      return;
    }
    if (isEnd && chosen === index) {
      return;
    }
    setSelected(index);
    onSubmit({ index });
  }

  return (
    <section className={styles.quiz} aria-labelledby={headingId}>
      <h2 id={headingId} tabIndex={-1} className={styles.prompt}>
        <RichText text={question.prompt} format={question.format} inline />
      </h2>

      <QuestionImage src={question.image_url} alt={question.image_alt} />

      <div
        className={styles.options}
        role="group"
        aria-label={t("play.answerOptions")}
      >
        {question.options.map((option, index) => {
          let state: AnswerState = "idle";

          if (feedback) {
            if (index === feedback.correct_index) {
              state = "correct";
            } else if (chosen === index) {
              state = "wrong";
            }
          } else if (chosen === index) {
            state = "selected";
          }

          return (
            <Answer
              key={`${question.ordinal}-${index}`}
              index={index}
              state={state}
              loading={pending && selected === index}
              loadingLabel={
                pending && selected === index
                  ? pendingAnswerLabel(isEnd, t)
                  : undefined
              }
              disabled={pending || (!isEnd && feedback !== null)}
              aria-pressed={chosen === index}
              onClick={() => choose(index)}
            >
              <RichText text={option} format={question.format} inline />
              {state === "correct" ? (
                <span className={`${shared.mark} ${shared.markGood}`}>
                  {t("common.correct")}
                </span>
              ) : null}
              {state === "wrong" ? (
                <span className={`${shared.mark} ${shared.markBad}`}>
                  {t("common.incorrect")}
                </span>
              ) : null}
            </Answer>
          );
        })}
      </div>

      <QuestionFeedback
        feedback={feedback}
        pending={pending}
        error={error}
        hint={t("question.singleChoice.hint")}
        format={question.format}
        feedbackMode={feedbackMode}
        onContinue={onContinue}
      />
    </section>
  );
}
