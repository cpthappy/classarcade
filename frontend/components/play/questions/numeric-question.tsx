"use client";

import { useEffect, useId, useState } from "react";

import { QuestionImage } from "@/components/content/question-image";
import { RichText } from "@/components/content/rich-text";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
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
  pending,
  error,
  onSubmit,
  onContinue,
}: RendererProps) {
  const headingId = useId();
  const inputId = useId();
  const [text, setText] = useState("");
  const [inputError, setInputError] = useState<string | null>(null);

  useEffect(() => {
    setText("");
    setInputError(null);
  }, [question.ordinal]);

  const shownText =
    feedback && given && "value" in given && typeof given.value === "number"
      ? String(given.value)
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
      setInputError("Bitte gib eine Zahl ein, z. B. 42 oder 3,5.");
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

      {question.image_url ? (
        <QuestionImage src={question.image_url} alt={question.image_alt} />
      ) : null}

      <form className={styles.form} onSubmit={submit}>
        <Input
          id={inputId}
          label="Deine Zahl"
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
          hint="Komma oder Punkt sind erlaubt, z. B. 3,5 oder 3.5."
        />
        {inputError ? (
          <p className={shared.error} role="alert">
            {inputError}
          </p>
        ) : null}
        {feedback ? null : (
          <Button
            variant="primary"
            type="submit"
            className={styles.submit}
            disabled={pending || text.trim().length === 0}
          >
            Absenden
          </Button>
        )}
      </form>

      {feedback && correctValue !== null ? (
        <p className={styles.solution}>
          <span className={styles.solutionLabel}>Lösung:</span>{" "}
          <b>
            {formatDecimal(correctValue)}
            {tolerance !== null && tolerance > 0
              ? ` ± ${formatDecimal(tolerance)}`
              : ""}
          </b>
        </p>
      ) : null}

      <QuestionFeedback
        feedback={feedback}
        pending={pending}
        error={error}
        hint="Gib die Zahl ein und tippe dann auf Absenden."
        format={question.format}
        onContinue={onContinue}
      />
    </section>
  );
}
