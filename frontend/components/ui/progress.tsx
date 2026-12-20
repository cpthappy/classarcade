"use client";

import { useI18n } from "@/lib/i18n/context";

import styles from "./progress.module.css";

type ProgressProps = {
  value: number;
  max?: number;
  label?: string;
};

export function Progress({ value, max = 100, label }: ProgressProps) {
  const { locale, t } = useI18n();
  const percent = Math.max(0, Math.min(100, Math.round((value / max) * 100)));

  return (
    <div className={styles.wrap}>
      {label ? (
        <div className={styles.labelRow}>
          <span>{label}</span>
          <b>{locale === "en" ? `${percent}%` : `${percent} %`}</b>
        </div>
      ) : null}
      <div
        className={styles.bar}
        role="progressbar"
        aria-label={label ?? t("common.progress")}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent}
      >
        <span style={{ width: `${percent}%` }} />
      </div>
    </div>
  );
}
