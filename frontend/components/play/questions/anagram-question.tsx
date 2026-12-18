"use client";

import { useEffect, useId, useState } from "react";

import { QuestionImage } from "@/components/content/question-image";
import { RichText } from "@/components/content/rich-text";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { RendererProps } from "@/lib/renderers";

import { QuestionFeedback } from "./question-feedback";
import styles from "./anagram-question.module.css";

export function AnagramQuestion({
  question,
  feedback,
  pending,
  error,
  onSubmit,
  onContinue,
}: RendererProps) {
  const headingId = useId();
  const [text, setText] = useState("");
  const scrambled = question.scrambled ?? "";

  useEffect(() => {
    setText("");
  }, [question.ordinal]);

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const clean = text.trim();
    if (pending || feedback || !clean) {
      return;
    }
    onSubmit({ text: clean });
  }

  return (
    <section className={styles.quiz} aria-labelledby={headingId}>
      <h2 id={headingId} tabIndex={-1} className={styles.prompt}>
        <RichText text={question.prompt} format={question.format} inline />
      </h2>

      {question.image_url ? (
        <QuestionImage src={question.image_url} alt={question.image_alt} />
      ) : null}

      <div className={styles.scrambledBox}>
        <span className={styles.scrambledLabel}>Buchstaben</span>
        <p
          className={styles.scrambled}
          aria-label={`Buchstaben: ${scrambled.split("").join(" ")}`}
        >
          {scrambled.split("").map((letter, index) => (
            <span key={`${letter}-${index}`} className={styles.letter} aria-hidden="true">
              {letter}
            </span>
          ))}
        </p>
      </div>

      <form className={styles.form} onSubmit={submit}>
        <Input
          id={`anagram-${question.ordinal}`}
          label="Dein Lösungswort"
          value={text}
          onChange={(event) => setText(event.target.value)}
          maxLength={60}
          autoComplete="off"
          autoCapitalize="none"
          spellCheck={false}
          disabled={pending || feedback !== null}
          hint="Bis zu 60 Zeichen."
        />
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

      {feedback ? (
        <p className={styles.solution}>
          Lösung: <b>{feedback.solution ?? ""}</b>
        </p>
      ) : null}

      <QuestionFeedback
        feedback={feedback}
        pending={pending}
        error={error}
        hint="Bringe die Buchstaben in die richtige Reihenfolge."
        format={question.format}
        onContinue={onContinue}
      />
    </section>
  );
}
