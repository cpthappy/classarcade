"use client";

import { Button } from "@/components/ui/button";
import { useI18n } from "@/lib/i18n/context";
import type { PublicQuestion } from "@/lib/play-types";

import styles from "./exam-overview.module.css";

type ExamOverviewProps = {
  expected: number;
  questions: PublicQuestion[];
  answeredOrdinals: Set<number>;
  currentOrdinal: number | null;
  onSelect: (ordinal: number) => void;
};

export function ExamOverview({
  expected,
  questions,
  answeredOrdinals,
  currentOrdinal,
  onSelect,
}: ExamOverviewProps) {
  const { t } = useI18n();
  const available = new Set(questions.map((question) => question.ordinal));
  const ordinals = Array.from({ length: Math.max(expected, 1) }, (_, index) => index + 1);

  return (
    <nav className={styles.overview} aria-label={t("exam.overviewAria")}>
      <span className={styles.label}>{t("exam.questions")}</span>
      <div className={styles.items}>
        {ordinals.map((ordinal) => {
          const exists = available.has(ordinal);
          const answered = answeredOrdinals.has(ordinal);
          const current = ordinal === currentOrdinal;
          const status = !exists
            ? t("exam.statusGenerating")
            : answered
              ? t("exam.statusAnswered")
              : t("exam.statusOpen");
          const visibleStatus = !exists
            ? t("exam.waiting")
            : answered
              ? t("exam.statusAnswered")
              : t("exam.statusOpen");

          return (
            <Button
              key={ordinal}
              variant="ghost"
              className={styles.item}
              data-state={
                !exists ? "missing" : answered ? "answered" : "open"
              }
              aria-label={t("exam.itemAria", { ordinal, status })}
              aria-current={current ? "step" : undefined}
              disabled={!exists}
              onClick={() => onSelect(ordinal)}
            >
              <span className={styles.number}>{ordinal}</span>
              <span className={styles.state}>{visibleStatus}</span>
            </Button>
          );
        })}
      </div>
    </nav>
  );
}
