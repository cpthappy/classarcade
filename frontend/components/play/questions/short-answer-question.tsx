"use client";

import { Fragment, useEffect, useId, useState } from "react";

import { QuestionImage } from "@/components/content/question-image";
import { RichText } from "@/components/content/rich-text";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { RendererProps } from "@/lib/renderers";

import { QuestionFeedback } from "./question-feedback";
import styles from "./short-answer-question.module.css";

export function ShortAnswerQuestion({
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

  useEffect(() => {
    setText("");
  }, [question.ordinal]);

  const shownText =
    feedback && given && "text" in given ? given.text : text;
  const accepted = feedback?.accepted_answers ?? [];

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

      <form className={styles.form} onSubmit={submit}>
        <Input
          id={inputId}
          label="Deine Antwort"
          value={shownText}
          onChange={(event) => setText(event.target.value)}
          maxLength={60}
          autoComplete="off"
          autoCapitalize="none"
          spellCheck={false}
          disabled={pending || feedback !== null}
          hint="Bis zu 60 Zeichen. Groß- und Kleinschreibung spielt keine Rolle."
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

      {feedback && accepted.length > 0 ? (
        <p className={styles.solution}>
          <span className={styles.solutionLabel}>Lösung:</span>{" "}
          {accepted.map((answer, index) => (
            <Fragment key={answer}>
              {index > 0 ? " oder " : null}
              <b>{answer}</b>
            </Fragment>
          ))}
        </p>
      ) : null}

      <QuestionFeedback
        feedback={feedback}
        pending={pending}
        error={error}
        hint="Tippe deine Antwort ein und tippe dann auf Absenden."
        format={question.format}
        onContinue={onContinue}
      />
    </section>
  );
}
