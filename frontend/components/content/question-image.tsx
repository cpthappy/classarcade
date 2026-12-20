"use client";

import { useI18n } from "@/lib/i18n/context";

import styles from "./question-image.module.css";

type QuestionImageProps = {
  src?: string | null;
  alt?: string | null;
};

export function QuestionImage({ src, alt }: QuestionImageProps) {
  const { t } = useI18n();

  if (!src) {
    return null;
  }

  const label = alt?.trim() ? alt.trim() : t("common.questionImageAlt");

  return (
    <figure className={styles.frame}>
      <img
        className={styles.image}
        src={src}
        alt={label}
        loading="lazy"
        decoding="async"
      />
    </figure>
  );
}
