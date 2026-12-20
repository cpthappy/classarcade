"use client";

import { useId } from "react";

import { QuestionImage } from "@/components/content/question-image";
import { RichText } from "@/components/content/rich-text";
import { Button } from "@/components/ui/button";
import { useI18n } from "@/lib/i18n/context";
import type { RendererProps } from "@/lib/renderers";

import styles from "./unsupported-question.module.css";

export function UnsupportedQuestion({
  question,
  onSkip,
}: Pick<RendererProps, "question" | "onSkip">) {
  const { t } = useI18n();
  const headingId = useId();

  return (
    <section className={styles.quiz} aria-labelledby={headingId}>
      <h2 id={headingId} tabIndex={-1} className={styles.prompt}>
        <RichText text={question.prompt} format={question.format} inline />
      </h2>
      <QuestionImage src={question.image_url} alt={question.image_alt} />
      <p className={styles.notice}>{t("question.unsupported.notice")}</p>
      <p className={styles.hint}>{t("question.unsupported.hint")}</p>
      <Button variant="primary" className={styles.continue} onClick={onSkip}>
        {t("common.next")}
      </Button>
    </section>
  );
}
