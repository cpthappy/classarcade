"use client";

import { useEffect, useId, useState } from "react";

import { QuestionImage } from "@/components/content/question-image";
import { RichText } from "@/components/content/rich-text";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { saveAnswerLabel } from "@/lib/answer-utils";
import type { AnswerGiven } from "@/lib/play-types";
import type { RendererProps } from "@/lib/renderers";

import { QuestionFeedback } from "./question-feedback";
import styles from "./anagram-question.module.css";

function textFromGiven(given: AnswerGiven | null): string {
  return given && "text" in given ? given.text : "";
}

export function AnagramQuestion({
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
  const [text, setText] = useState(() => (isEnd ? textFromGiven(given) : ""));
  const scrambled = question.scrambled ?? "";

  useEffect(() => {
    if (!isEnd) {
      setText("");
    }
  }, [isEnd, question.ordinal]);

  useEffect(() => {
    if (isEnd) {
      setText(textFromGiven(given));
    }
  }, [given, isEnd, question.ordinal]);

  const savedText = isEnd && given && "text" in given ? given.text : null;
  const isSaved = savedText !== null && text.trim() === savedText;

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const clean = text.trim();
    if (pending || (!isEnd && feedback) || !clean) {
      return;
    }
    onSubmit({ text: clean });
  }

  return (
    <section className={styles.quiz} aria-labelledby={headingId}>
      <h2 id={headingId} tabIndex={-1} className={styles.prompt}>
        <RichText text={question.prompt} format={question.format} inline />
      </h2>

      <QuestionImage src={question.image_url} alt={question.image_alt} />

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
          onChange={(event) => {
            onDraftChange?.();
            setText(event.target.value);
          }}
          maxLength={60}
          autoComplete="off"
          autoCapitalize="none"
          spellCheck={false}
          disabled={pending || (!isEnd && feedback !== null)}
          hint="Bis zu 60 Zeichen."
        />
        {feedback ? null : (
          <Button
            variant={isEnd ? "ghost" : "primary"}
            type="submit"
            className={styles.submit}
            disabled={pending || text.trim().length === 0 || isSaved}
          >
            {isEnd
              ? saveAnswerLabel(isSaved, savedText !== null)
              : "Absenden"}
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
        feedbackMode={feedbackMode}
        onContinue={onContinue}
      />
    </section>
  );
}
