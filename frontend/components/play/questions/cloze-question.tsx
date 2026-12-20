"use client";

import { Fragment, useEffect, useId, useState, type ReactNode } from "react";

import { QuestionImage } from "@/components/content/question-image";
import { RichText } from "@/components/content/rich-text";
import { Button } from "@/components/ui/button";
import { Chip } from "@/components/ui/chip";
import { sameNumberOrder, saveAnswerLabel } from "@/lib/answer-utils";
import { useI18n } from "@/lib/i18n/context";
import type { AnswerGiven } from "@/lib/play-types";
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

function initialBlanks(
  blanks: { options: string[] }[],
  given: AnswerGiven | null,
): (number | null)[] {
  if (
    given &&
    "blanks" in given &&
    given.blanks.length === blanks.length
  ) {
    return [...given.blanks];
  }
  return blanks.map(() => null);
}

export function ClozeQuestion({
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
  const { t } = useI18n();
  const headingId = useId();
  const blanks = question.blanks ?? [];
  const isEnd = feedbackMode === "end";
  const [selected, setSelected] = useState<(number | null)[]>(() =>
    isEnd ? initialBlanks(blanks, given) : blanks.map(() => null),
  );

  useEffect(() => {
    setSelected(
      isEnd ? initialBlanks(blanks, given) : blanks.map(() => null),
    );
  }, [given, isEnd, question.ordinal, blanks.length]);

  const chosen: (number | null)[] = isEnd
    ? selected
    : feedback && given && "blanks" in given
      ? given.blanks
      : selected;

  const complete = selected.every((value) => value !== null);
  const savedBlanks =
    isEnd && given && "blanks" in given ? given.blanks : null;
  const isSaved = isEnd && sameNumberOrder(selected, savedBlanks);

  function choose(blankIndex: number, optionIndex: number) {
    if (pending || (!isEnd && feedback)) {
      return;
    }
    onDraftChange?.();
    setSelected((current) =>
      current.map((value, index) =>
        index === blankIndex ? optionIndex : value,
      ),
    );
  }

  function submit() {
    if (pending || (!isEnd && feedback) || !complete) {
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
        <QuestionImage src={question.image_url} alt={question.image_alt} />
        <p className={styles.fallback}>{t("question.cloze.fallback")}</p>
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
          t("question.cloze.blank", { number: segment.number })
        )}
      </span>
    );
  }

  return (
    <section className={styles.quiz} aria-labelledby={headingId}>
      <h2 id={headingId} tabIndex={-1} className={styles.prompt}>
        <RichText text={question.prompt} format={question.format} inline />
      </h2>

      <QuestionImage src={question.image_url} alt={question.image_alt} />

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
                {t("question.cloze.blank", { number: blankIndex + 1 })}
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
                      disabled={pending || (!isEnd && feedback !== null)}
                      onClick={() => choose(blankIndex, optionIndex)}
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
          variant={isEnd ? "ghost" : "primary"}
          className={styles.submit}
          loading={pending}
          disabled={pending || !complete || isSaved}
          onClick={submit}
        >
          {pending
            ? t(isEnd ? "feedback.savingAnswer" : "feedback.checkingAnswer")
            : isEnd
              ? saveAnswerLabel(isSaved, savedBlanks !== null, t)
              : t("common.submitAnswer")}
        </Button>
      )}

      <QuestionFeedback
        feedback={feedback}
        pending={pending}
        error={error}
        hint={
          isEnd
            ? isSaved
              ? t("question.cloze.saved")
              : t("question.cloze.saveHint")
            : t("question.cloze.submitHint")
        }
        format={question.format}
        feedbackMode={feedbackMode}
        onContinue={onContinue}
      />
    </section>
  );
}
