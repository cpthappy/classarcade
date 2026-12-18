"use client";

import { Fragment, useEffect, useId, useState, type ReactNode } from "react";

import { QuestionImage } from "@/components/content/question-image";
import { RichText } from "@/components/content/rich-text";
import { Button } from "@/components/ui/button";
import { Chip } from "@/components/ui/chip";
import type { RendererProps } from "@/lib/renderers";

import { QuestionFeedback } from "./question-feedback";
import shared from "./question-feedback.module.css";
import styles from "./cloze-question.module.css";

type Segment =
  | { kind: "text"; value: string }
  | { kind: "blank"; number: number };

function parseCloze(text: string): Segment[] {
  const segments: Segment[] = [];
  const pattern = /\{\{(\d+)\}\}/g;
  let lastIndex = 0;

  for (const match of text.matchAll(pattern)) {
    const start = match.index ?? 0;
    if (start > lastIndex) {
      segments.push({ kind: "text", value: text.slice(lastIndex, start) });
    }
    segments.push({ kind: "blank", number: Number(match[1]) });
    lastIndex = start + match[0].length;
  }

  if (lastIndex < text.length) {
    segments.push({ kind: "text", value: text.slice(lastIndex) });
  }

  return segments;
}

export function ClozeQuestion({
  question,
  given,
  feedback,
  pending,
  error,
  onSubmit,
  onContinue,
}: RendererProps) {
  const headingId = useId();
  const blanks = question.blanks ?? [];
  const [selected, setSelected] = useState<(number | null)[]>(() =>
    blanks.map(() => null),
  );

  useEffect(() => {
    setSelected(blanks.map(() => null));
  }, [question.ordinal, blanks.length]);

  const chosen: (number | null)[] =
    feedback && given && "blanks" in given
      ? given.blanks
      : selected;

  const complete = selected.every((value) => value !== null);

  function choose(blankIndex: number, optionIndex: number) {
    if (pending || feedback) {
      return;
    }
    setSelected((current) =>
      current.map((value, index) =>
        index === blankIndex ? optionIndex : value,
      ),
    );
  }

  function submit() {
    if (pending || feedback || !complete) {
      return;
    }
    const answers = selected.filter((value): value is number => value !== null);
    if (answers.length !== blanks.length) {
      return;
    }
    onSubmit({ blanks: answers });
  }

  if (!question.text || blanks.length === 0) {
    return (
      <section className={styles.quiz} aria-labelledby={headingId}>
        <h2 id={headingId} tabIndex={-1} className={styles.prompt}>
          <RichText text={question.prompt} format={question.format} inline />
        </h2>
        {question.image_url ? (
          <QuestionImage src={question.image_url} alt={question.image_alt} />
        ) : null}
        <p className={styles.fallback}>
          Diese Lückentext-Frage konnte nicht dargestellt werden.
        </p>
      </section>
    );
  }

  const segments = parseCloze(question.text);

  function renderSegment(segment: Segment, index: number): ReactNode {
    if (segment.kind === "text") {
      return (
        <Fragment key={`text-${index}`}>
          <RichText text={segment.value} format={question.format} inline />
        </Fragment>
      );
    }

    const blankIndex = segment.number - 1;
    const blank = blanks[blankIndex];
    if (!blank) {
      return null;
    }

    const optionIndex = chosen[blankIndex];
    const value =
      optionIndex !== null && optionIndex !== undefined
        ? blank.options[optionIndex]
        : null;
    const result = feedback?.blank_results?.[blankIndex];

    return (
      <span
        key={`blank-${index}`}
        className={styles.blankSlot}
        data-state={result === undefined ? "idle" : result ? "correct" : "wrong"}
      >
        {value !== null ? (
          <RichText text={value} format={question.format} inline />
        ) : (
          `Lücke ${segment.number}`
        )}
      </span>
    );
  }

  return (
    <section className={styles.quiz} aria-labelledby={headingId}>
      <h2 id={headingId} tabIndex={-1} className={styles.prompt}>
        <RichText text={question.prompt} format={question.format} inline />
      </h2>

      {question.image_url ? (
        <QuestionImage src={question.image_url} alt={question.image_alt} />
      ) : null}

      <p className={styles.text}>{segments.map(renderSegment)}</p>

      <div className={styles.blanks}>
        {blanks.map((blank, blankIndex) => {
          const chosenIndex = chosen[blankIndex];
          const correctIndex = feedback?.correct_blanks?.[blankIndex];

          return (
            <fieldset
              key={`${question.ordinal}-${blankIndex}`}
              className={styles.blankGroup}
            >
              <legend className={styles.blankLabel}>
                Lücke {blankIndex + 1}
              </legend>
              <div className={styles.options}>
                {blank.options.map((option, optionIndex) => {
                  let state: "idle" | "selected" | "correct" | "wrong" = "idle";

                  if (feedback) {
                    if (optionIndex === correctIndex) {
                      state = "correct";
                    } else if (optionIndex === chosenIndex) {
                      state = "wrong";
                    }
                  } else if (optionIndex === chosenIndex) {
                    state = "selected";
                  }

                  return (
                    <Chip
                      key={`${blankIndex}-${optionIndex}`}
                      className={styles.option}
                      data-state={state}
                      selected={optionIndex === chosenIndex}
                      disabled={pending || feedback !== null}
                      onClick={() => choose(blankIndex, optionIndex)}
                    >
                      <RichText text={option} format={question.format} inline />
                      {state === "correct" ? (
                        <span className={`${shared.mark} ${shared.markGood}`}>
                          Richtig
                        </span>
                      ) : null}
                      {state === "wrong" ? (
                        <span className={`${shared.mark} ${shared.markBad}`}>
                          Falsch
                        </span>
                      ) : null}
                    </Chip>
                  );
                })}
              </div>
            </fieldset>
          );
        })}
      </div>

      {feedback ? null : (
        <Button
          variant="primary"
          className={styles.submit}
          disabled={pending || !complete}
          onClick={submit}
        >
          Absenden
        </Button>
      )}

      <QuestionFeedback
        feedback={feedback}
        pending={pending}
        error={error}
        hint="Fülle alle Lücken aus und tippe dann auf Absenden."
        format={question.format}
        onContinue={onContinue}
      />
    </section>
  );
}
