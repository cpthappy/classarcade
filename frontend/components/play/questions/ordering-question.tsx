"use client";

import { useEffect, useRef, useId, useState } from "react";

import { QuestionImage } from "@/components/content/question-image";
import { RichText } from "@/components/content/rich-text";
import { IconArrowDown, IconArrowUp } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { sameNumberOrder, saveAnswerLabel } from "@/lib/answer-utils";
import { useI18n } from "@/lib/i18n/context";
import type { AnswerGiven } from "@/lib/play-types";
import type { RendererProps } from "@/lib/renderers";

import { QuestionFeedback } from "./question-feedback";
import shared from "./question-feedback.module.css";
import styles from "./ordering-question.module.css";

function initialOrder(options: string[], given: AnswerGiven | null): number[] {
  if (
    given &&
    "order" in given &&
    given.order.length === options.length &&
    [...given.order].sort((a, b) => a - b).every((value, index) => value === index)
  ) {
    return [...given.order];
  }
  return options.map((_, index) => index);
}

export function OrderingQuestion({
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
  const options = question.options;
  const isEnd = feedbackMode === "end";
  const [order, setOrder] = useState<number[]>(() =>
    isEnd ? initialOrder(options, given) : options.map((_, index) => index),
  );
  const listRef = useRef<HTMLOListElement>(null);
  const focusAfterMove = useRef<{
    optionIndex: number;
    direction: "up" | "down";
  } | null>(null);

  useEffect(() => {
    if (!isEnd) {
      setOrder(options.map((_, index) => index));
    }
  }, [isEnd, options.length, question.ordinal]);

  useEffect(() => {
    if (isEnd) {
      setOrder(initialOrder(options, given));
    }
  }, [given, isEnd, options.length, question.ordinal]);

  // Nach dem Verschieben bleibt der Fokus am verschobenen Element, auch wenn
  // die DOM-Knoten ihre Position tauschen.
  useEffect(() => {
    const pendingFocus = focusAfterMove.current;
    if (!pendingFocus) {
      return;
    }
    focusAfterMove.current = null;

    const buttons = Array.from(
      listRef.current?.querySelectorAll<HTMLButtonElement>(
        `button[data-option="${pendingFocus.optionIndex}"]`,
      ) ?? [],
    );
    const preferred =
      buttons.find(
        (button) =>
          button.dataset.dir === pendingFocus.direction && !button.disabled,
      ) ?? buttons.find((button) => !button.disabled);
    preferred?.focus();
  }, [order]);

  const shownOrder =
    feedback && given && "order" in given ? given.order : order;
  const correctOrder = feedback?.correct_order ?? null;
  const savedOrder =
    isEnd && given && "order" in given ? given.order : null;
  const isSaved = isEnd && sameNumberOrder(order, savedOrder);

  function move(position: number, delta: number) {
    if (pending || (!isEnd && feedback)) {
      return;
    }
    onDraftChange?.();
    const target = position + delta;
    if (target < 0 || target >= order.length) {
      return;
    }
    focusAfterMove.current = {
      optionIndex: order[position],
      direction: delta < 0 ? "up" : "down",
    };
    setOrder((current) => {
      const next = [...current];
      [next[position], next[target]] = [next[target], next[position]];
      return next;
    });
  }

  function submit() {
    if (pending || (!isEnd && feedback)) {
      return;
    }
    onSubmit({ order });
  }

  return (
    <section className={styles.quiz} aria-labelledby={headingId}>
      <h2 id={headingId} tabIndex={-1} className={styles.prompt}>
        <RichText text={question.prompt} format={question.format} inline />
      </h2>

      <QuestionImage src={question.image_url} alt={question.image_alt} />

      <p className={styles.instruction}>
        {t("question.ordering.instruction")}
      </p>

      <ol
        ref={listRef}
        className={styles.list}
        aria-label={t("question.ordering.listAria")}
      >
        {shownOrder.map((optionIndex, position) => {
          const option = options[optionIndex];
          if (option === undefined) {
            return null;
          }

          const state = feedback
            ? correctOrder && correctOrder[position] === optionIndex
              ? "correct"
              : "wrong"
            : "idle";

          return (
            <li
              key={optionIndex}
              className={styles.item}
              data-state={state}
            >
              <span className={styles.position} aria-hidden="true">
                {position + 1}
              </span>
              <span className={styles.text}>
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
              </span>
              {feedback ? null : (
                <span className={styles.actions}>
                  <Button
                    variant="ghost"
                    className={styles.moveButton}
                    data-option={optionIndex}
                    data-dir="up"
                    aria-label={t("question.ordering.moveUp", { option })}
                    disabled={pending || position === 0}
                    onClick={() => move(position, -1)}
                  >
                    <IconArrowUp />
                  </Button>
                  <Button
                    variant="ghost"
                    className={styles.moveButton}
                    data-option={optionIndex}
                    data-dir="down"
                    aria-label={t("question.ordering.moveDown", { option })}
                    disabled={pending || position === order.length - 1}
                    onClick={() => move(position, 1)}
                  >
                    <IconArrowDown />
                  </Button>
                </span>
              )}
            </li>
          );
        })}
      </ol>

      {feedback ? null : (
        <Button
          variant={isEnd ? "ghost" : "primary"}
          className={styles.submit}
          loading={pending}
          disabled={pending || isSaved}
          onClick={submit}
        >
          {pending
            ? t(isEnd ? "feedback.savingAnswer" : "feedback.checkingAnswer")
            : isEnd
              ? saveAnswerLabel(isSaved, savedOrder !== null, t)
              : t("question.ordering.submit")}
        </Button>
      )}

      {feedback && correctOrder ? (
        <div className={styles.solution}>
          <p className={styles.solutionLabel}>
            {t("question.ordering.correctOrder")}
          </p>
          <ol className={styles.solutionList}>
            {correctOrder.map((optionIndex) => (
              <li key={optionIndex}>
                <RichText text={options[optionIndex] ?? ""} format={question.format} inline />
              </li>
            ))}
          </ol>
        </div>
      ) : null}

      <QuestionFeedback
        feedback={feedback}
        pending={pending}
        error={error}
        hint={t("question.ordering.feedbackHint")}
        format={question.format}
        feedbackMode={feedbackMode}
        onContinue={onContinue}
      />
    </section>
  );
}
