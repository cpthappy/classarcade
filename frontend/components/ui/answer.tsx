import type { ButtonHTMLAttributes } from "react";

import styles from "./answer.module.css";

export type AnswerState = "idle" | "selected" | "correct" | "wrong";

const LETTERS = ["A", "B", "C", "D"];
const KEY_CLASSES = [styles.keyA, styles.keyB, styles.keyC, styles.keyD];

type AnswerProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  index: number;
  state?: AnswerState;
  loading?: boolean;
  loadingLabel?: string;
};

export function Answer({
  index,
  state = "idle",
  loading = false,
  loadingLabel,
  className,
  type = "button",
  children,
  ...props
}: AnswerProps) {
  const letter = LETTERS[index] ?? String(index + 1);
  const keyClass = KEY_CLASSES[index % KEY_CLASSES.length];
  const classes = [styles.answer, className].filter(Boolean).join(" ");

  return (
    <button
      type={type}
      data-state={state}
      className={classes}
      {...props}
      aria-busy={loading || undefined}
    >
      <span className={`${styles.key} ${keyClass}`} aria-hidden="true">
        {letter}
      </span>
      <span className={styles.text}>{children}</span>
      {loading && loadingLabel ? (
        <span className={styles.loadingLabel}>{loadingLabel}</span>
      ) : null}
    </button>
  );
}
