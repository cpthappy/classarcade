"use client";

import { useId } from "react";

import { Button } from "@/components/ui/button";
import { useI18n } from "@/lib/i18n/context";

import styles from "./finish-confirmation.module.css";

type FinishConfirmationProps = {
  openCount: number;
  pending: boolean;
  error: string | null;
  onConfirm: () => void;
  onCancel: () => void;
};

export function FinishConfirmation({
  openCount,
  pending,
  error,
  onConfirm,
  onCancel,
}: FinishConfirmationProps) {
  const { t } = useI18n();
  const headingId = useId();
  const descriptionId = useId();
  const openText =
    openCount === 0
      ? t("finish.allAnswered")
      : openCount === 1
        ? t("finish.oneOpen")
        : t("finish.someOpen", { count: openCount });

  return (
    <section
      className={styles.confirm}
      role="group"
      aria-labelledby={headingId}
      aria-describedby={descriptionId}
    >
      <h2 id={headingId} className={styles.title}>
        {t("finish.title")}
      </h2>
      <p id={descriptionId} className={styles.text}>
        {openText} {t("finish.cannotChange")}
      </p>

      {error ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : null}

      <div className={styles.actions}>
        <Button variant="ghost" disabled={pending} autoFocus onClick={onCancel}>
          {t("finish.continueEditing")}
        </Button>
        <Button variant="primary" disabled={pending} onClick={onConfirm}>
          {pending ? t("finish.submitting") : t("finish.confirm")}
        </Button>
      </div>
    </section>
  );
}
