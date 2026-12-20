"use client";

import { Fragment, useEffect, useId, useState } from "react";

import { QuestionImage } from "@/components/content/question-image";
import { RichText } from "@/components/content/rich-text";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { pendingAnswerLabel } from "@/lib/answer-utils";
import { useI18n } from "@/lib/i18n/context";
import type { RendererProps } from "@/lib/renderers";

import { QuestionFeedback } from "./question-feedback";
import styles from "./short-answer-question.module.css";

export function ShortAnswerQuestion({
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
  const isEnd = feedbackMode === "end";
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

      <QuestionImage src={question.image_url} alt={question.image_alt} />

      <form className={styles.form} onSubmit={submit}>
        <Input
          id={inputId}
          label={t("question.shortAnswer.label")}
          value={shownText}
          onChange={(event) => setText(event.target.value)}
          maxLength={60}
          autoComplete="off"
          autoCapitalize="none"
          spellCheck={false}
          disabled={pending || feedback !== null}
          hint={t("question.shortAnswer.hint")}
        />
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

      {feedback && accepted.length > 0 ? (
        <p className={styles.solution}>
          <span className={styles.solutionLabel}>{t("question.solution")}</span>{" "}
          {accepted.map((answer, index) => (
            <Fragment key={answer}>
              {index > 0 ? t("question.or") : null}
              <b>{answer}</b>
            </Fragment>
          ))}
        </p>
      ) : null}

      <QuestionFeedback
        feedback={feedback}
        pending={pending}
        error={error}
        hint={t("question.shortAnswer.feedbackHint")}
        format={question.format}
        feedbackMode={feedbackMode}
        onContinue={onContinue}
      />
    </section>
  );
}
