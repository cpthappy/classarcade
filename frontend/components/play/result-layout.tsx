import type { ReactNode } from "react";

import styles from "./result-layout.module.css";

type ResultLayoutProps = {
  summary: ReactNode;
  leaderboard: ReactNode;
  children?: ReactNode;
};

export function ResultLayout({
  summary,
  leaderboard,
  children,
}: ResultLayoutProps) {
  return (
    <div className={`${styles.layout} ${children ? styles.withQuestions : ""}`}>
      <div className={styles.summarySlot}>{summary}</div>
      <aside className={styles.leaderboardSlot} aria-label="Rangliste">
        {leaderboard}
      </aside>
      {children ? <div className={styles.questions}>{children}</div> : null}
    </div>
  );
}
