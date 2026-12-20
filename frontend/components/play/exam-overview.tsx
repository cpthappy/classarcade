"use client";

import { Button } from "@/components/ui/button";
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
  const available = new Set(questions.map((question) => question.ordinal));
  const ordinals = Array.from({ length: Math.max(expected, 1) }, (_, index) => index + 1);

  return (
    <nav className={styles.overview} aria-label="Fragenübersicht">
      <span className={styles.label}>Fragen</span>
      <div className={styles.items}>
        {ordinals.map((ordinal) => {
          const exists = available.has(ordinal);
          const answered = answeredOrdinals.has(ordinal);
          const current = ordinal === currentOrdinal;
          const status = !exists
            ? "wird noch erzeugt"
            : answered
              ? "beantwortet"
              : "offen";
          const visibleStatus = !exists
            ? "wartet"
            : answered
              ? "beantwortet"
              : "offen";

          return (
            <Button
              key={ordinal}
              variant="ghost"
              className={styles.item}
              data-state={
                !exists ? "missing" : answered ? "answered" : "open"
              }
              aria-label={`Frage ${ordinal}, ${status}`}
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
