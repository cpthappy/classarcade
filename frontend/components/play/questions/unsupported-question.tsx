"use client";

import { useId } from "react";

import { QuestionImage } from "@/components/content/question-image";
import { RichText } from "@/components/content/rich-text";
import { Button } from "@/components/ui/button";
import type { RendererProps } from "@/lib/renderers";

import styles from "./unsupported-question.module.css";

export function UnsupportedQuestion({
  question,
  onSkip,
}: Pick<RendererProps, "question" | "onSkip">) {
  const headingId = useId();

  return (
    <section className={styles.quiz} aria-labelledby={headingId}>
      <h2 id={headingId} tabIndex={-1} className={styles.prompt}>
        <RichText text={question.prompt} format={question.format} inline />
      </h2>
      {question.image_url ? (
        <QuestionImage src={question.image_url} alt={question.image_alt} />
      ) : null}
      <p className={styles.notice}>Diese Frage kann hier nicht angezeigt werden.</p>
      <p className={styles.hint}>
        Du kannst sie überspringen und mit der nächsten Frage weitermachen.
      </p>
      <Button variant="primary" className={styles.continue} onClick={onSkip}>
        Weiter
      </Button>
    </section>
  );
}
