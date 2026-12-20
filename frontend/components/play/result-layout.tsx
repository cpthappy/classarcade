"use client";

import type { ReactNode } from "react";

import { useI18n } from "@/lib/i18n/context";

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
  const { t } = useI18n();

  return (
    <div className={`${styles.layout} ${children ? styles.withQuestions : ""}`}>
      <div className={styles.summarySlot}>{summary}</div>
      <aside className={styles.leaderboardSlot} aria-label={t("leaderboard.title")}>
        {leaderboard}
      </aside>
      {children ? <div className={styles.questions}>{children}</div> : null}
    </div>
  );
}
