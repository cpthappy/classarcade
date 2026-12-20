"use client";

import { useEffect, useId, useState } from "react";

import { QuestionImage } from "@/components/content/question-image";
import { RichText } from "@/components/content/rich-text";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { pendingAnswerLabel } from "@/lib/answer-utils";
import { formatTolerance } from "@/lib/format";
import { useI18n } from "@/lib/i18n/context";
import type { MessageKey } from "@/lib/i18n/translate";
import { formatDecimal } from "@/lib/question-display";
import type { RendererProps } from "@/lib/renderers";

import { QuestionFeedback } from "./question-feedback";
import shared from "./question-feedback.module.css";
import styles from "./numeric-question.module.css";

function parseNumber(raw: string): number | null {
  const normalized = raw.trim().replace(",", ".");
  if (!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/.test(normalized)) {
    return null;
  }
  const value = Number(normalized);
  return Number.isFinite(value) ? value : null;
}

export function NumericQuestion({
  question,
  given,
  feedback,
  feedbackMode = "immediate",
  pending,
  error,
  onSubmit,
  onContinue,
}: RendererProps) {
  const { locale, t } = useI18n();
  const isEnd = feedbackMode === "end";
  const headingId = useId();
  const inputId = useId();
  const [text, setText] = useState("");
  const [inputError, setInputError] = useState<MessageKey | null>(null);

  useEffect(() => {
    setText("");
    setInputError(null);
  }, [question.ordinal]);

  const shownText =
    feedback && given && "value" in given && typeof given.value === "number"
      ? formatDecimal(given.value, 10, locale)
      : text;
  const correctValue =
    feedback && typeof feedback.correct_value === "number"
      ? feedback.correct_value
      : null;
  const tolerance = feedback?.tolerance ?? null;

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending || feedback) {
      return;
    }
    const value = parseNumber(text);
    if (value === null) {
      setInputError("question.numeric.invalid");
      return;
    }
    setInputError(null);
    onSubmit({ value });
  }

  return (
    <section className={styles.quiz} aria-labelledby={headingId}>
      <h2 id={headingId} tabIndex={-1} className={styles.prompt}>
        <RichText text={question.prompt} format={question.format} inline />
      </h2>

      <QuestionImage src={question.image_url} alt={question.image_alt} />

      <form className={styles.form} onSubmit={submit}>
        <Input
          id={inputId}
          label={t("question.numeric.label")}
          value={shownText}
          onChange={(event) => {
            setText(event.target.value);
            setInputError(null);
          }}
          inputMode="decimal"
          autoComplete="off"
          spellCheck={false}
          disabled={pending || feedback !== null}
          aria-invalid={inputError ? true : undefined}
          hint={t("question.numeric.hint")}
        />
        {inputError ? (
          <p className={shared.error} role="alert">
            {t(inputError)}
          </p>
        ) : null}
        {feedback ? null : (
          <Button
            variant="primary"
            type="submit"
            className={styles.submit}
            loading={pending}
            disabled={pending || text.trim().length === 0}
          >
            {pending
              ? pendingAnswerLabel(isEnd, t)
              : t("common.submitAnswer")}
          </Button>
        )}
      </form>

      {feedback && correctValue !== null ? (
        <p className={styles.solution}>
          <span className={styles.solutionLabel}>{t("question.solution")}</span>{" "}
          <b>{formatTolerance(correctValue, tolerance, locale)}</b>
        </p>
      ) : null}

      <QuestionFeedback
        feedback={feedback}
        pending={pending}
        error={error}
        hint={t("question.numeric.feedbackHint")}
        format={question.format}
        feedbackMode={feedbackMode}
        onContinue={onContinue}
      />
    </section>
  );
}
