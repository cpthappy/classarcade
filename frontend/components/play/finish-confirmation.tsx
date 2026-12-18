"use client";

import { useId } from "react";

import { Button } from "@/components/ui/button";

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
  const headingId = useId();
  const descriptionId = useId();
  const openText =
    openCount === 0
      ? "Alle Fragen sind beantwortet."
      : openCount === 1
        ? "Eine Frage ist noch offen."
        : `${openCount} Fragen sind noch offen.`;

  return (
    <section
      className={styles.confirm}
      role="group"
      aria-labelledby={headingId}
      aria-describedby={descriptionId}
      onKeyDown={(event) => {
        if (event.key === "Escape" && !pending) {
          event.preventDefault();
          onCancel();
        }
      }}
    >
      <h2 id={headingId} className={styles.title}>
        Abgeben?
      </h2>
      <p id={descriptionId} className={styles.text}>
        {openText} Nach der Abgabe kannst du deine Antworten nicht mehr ändern.
      </p>

      {error ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : null}

      <div className={styles.actions}>
        <Button variant="ghost" disabled={pending} autoFocus onClick={onCancel}>
          Weiter bearbeiten
        </Button>
        <Button variant="primary" disabled={pending} onClick={onConfirm}>
          {pending ? "Wird abgegeben …" : "Ja, abgeben"}
        </Button>
      </div>
    </section>
  );
}
