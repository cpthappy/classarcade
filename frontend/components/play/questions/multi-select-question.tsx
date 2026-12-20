"use client";

import { useEffect, useId, useState } from "react";

import { QuestionImage } from "@/components/content/question-image";
import { RichText } from "@/components/content/rich-text";
import { Answer, type AnswerState } from "@/components/ui/answer";
import { Button } from "@/components/ui/button";
import { sameNumberOrder, saveAnswerLabel } from "@/lib/answer-utils";
import type { AnswerGiven } from "@/lib/play-types";
import type { RendererProps } from "@/lib/renderers";

import { QuestionFeedback } from "./question-feedback";
import shared from "./question-feedback.module.css";
import styles from "./multi-select-question.module.css";

function indicesFromGiven(given: AnswerGiven | null): number[] {
  return given && "indices" in given ? [...given.indices] : [];
}

export function MultiSelectQuestion({
  question,
  given,
  feedback,
  feedbackMode = "immediate",
  pending,
  error,
  onSubmit,
  onContinue,
  onDraftChange,
}: RendererProps) {
  const headingId = useId();
  const isEnd = feedbackMode === "end";
  const [selected, setSelected] = useState<number[]>(() =>
    isEnd ? indicesFromGiven(given) : [],
  );

  useEffect(() => {
    if (!isEnd) {
      setSelected([]);
    }
  }, [isEnd, question.ordinal]);

  useEffect(() => {
    if (isEnd) {
      setSelected(indicesFromGiven(given));
    }
  }, [given, isEnd, question.ordinal]);

  const chosen = isEnd
    ? selected
    : feedback && given && "indices" in given
      ? given.indices
      : selected;

  const savedIndices =
    isEnd && given && "indices" in given ? given.indices : null;
  const sortedSelected = [...selected].sort((a, b) => a - b);
  const sortedSaved = savedIndices
    ? [...savedIndices].sort((a, b) => a - b)
    : null;
  const isSaved = isEnd && sameNumberOrder(sortedSelected, sortedSaved);

  function toggle(index: number) {
    if (pending || (!isEnd && feedback)) {
      return;
    }
    onDraftChange?.();
    setSelected((current) =>
      current.includes(index)
        ? current.filter((item) => item !== index)
        : [...current, index],
    );
  }

  function submit() {
    if (pending || (!isEnd && feedback) || selected.length < 2) {
      return;
    }
    onSubmit({ indices: [...selected].sort((a, b) => a - b) });
  }

  const hint = isEnd
    ? selected.length < 2
      ? "Wähle mindestens zwei Antworten aus."
      : isSaved
        ? "Deine Auswahl ist gespeichert."
        : "Tippe auf Antwort speichern, wenn deine Auswahl passt."
    : selected.length < 2
      ? "Wähle mindestens zwei Antworten aus."
      : "Tippe auf Absenden, wenn deine Auswahl passt.";

  return (
    <section className={styles.quiz} aria-labelledby={headingId}>
      <h2 id={headingId} tabIndex={-1} className={styles.prompt}>
        <RichText text={question.prompt} format={question.format} inline />
      </h2>

      <QuestionImage src={question.image_url} alt={question.image_alt} />

      <p className={styles.instruction}>
        Mehrere Antworten sind möglich. Wähle mindestens zwei.
      </p>

      <div className={styles.options} role="group" aria-label="Antwortmöglichkeiten">
        {question.options.map((option, index) => {
          let state: AnswerState = "idle";
          const isChosen = chosen.includes(index);

          if (feedback) {
            if (feedback.correct_indices?.includes(index)) {
              state = "correct";
            } else if (isChosen) {
              state = "wrong";
            }
          } else if (isChosen) {
            state = "selected";
          }

          return (
            <Answer
              key={`${question.ordinal}-${index}`}
              index={index}
              state={state}
              disabled={pending || (!isEnd && feedback !== null)}
              aria-pressed={isChosen}
              onClick={() => toggle(index)}
            >
              <RichText text={option} format={question.format} inline />
              {state === "correct" ? (
                <span className={`${shared.mark} ${shared.markGood}`}>Richtig</span>
              ) : null}
              {state === "wrong" ? (
                <span className={`${shared.mark} ${shared.markBad}`}>Falsch</span>
              ) : null}
            </Answer>
          );
        })}
      </div>

      {feedback ? null : (
        <div className={styles.submitRow}>
          <span className={styles.count} aria-live="polite">
            {selected.length} ausgewählt
          </span>
          <Button
            variant={isEnd ? "ghost" : "primary"}
            className={styles.submit}
            disabled={pending || selected.length < 2 || isSaved}
            onClick={submit}
          >
            {isEnd
              ? saveAnswerLabel(isSaved, savedIndices !== null)
              : "Absenden"}
          </Button>
        </div>
      )}

      <QuestionFeedback
        feedback={feedback}
        pending={pending}
        error={error}
        hint={hint}
        format={question.format}
        feedbackMode={feedbackMode}
        onContinue={onContinue}
      />
    </section>
  );
}
