import type { ReactNode } from "react";

import styles from "./feedback.module.css";

type FeedbackProps = {
  tone: "good" | "bad";
  title: string;
  children?: ReactNode;
};

export function Feedback({ tone, title, children }: FeedbackProps) {
  return (
    <div className={`${styles.feedback} ${styles[tone]}`} role="status">
      <b>{title}</b>
      {children ? <> {children}</> : null}
    </div>
  );
}
