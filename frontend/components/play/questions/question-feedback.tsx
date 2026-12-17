"use client";

import { Button } from "@/components/ui/button";
import { Feedback } from "@/components/ui/feedback";
import type { AnswerFeedback } from "@/lib/play-types";

import styles from "./question-feedback.module.css";

type QuestionFeedbackProps = {
  feedback: AnswerFeedback | null;
  pending: boolean;
  error: string | null;
  hint: string;
  onContinue: () => void;
};

export function QuestionFeedback({
  feedback,
  pending,
  error,
  hint,
  onContinue,
}: QuestionFeedbackProps) {
  return (
    <>
      {error ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : null}

      <div className={styles.feedbackSlot}>
        {feedback ? (
          <>
            <Feedback
              tone={feedback.correct ? "good" : "bad"}
              title={feedback.correct ? "Richtig!" : "Leider falsch."}
            >
              {feedback.explanation}
            </Feedback>
            <div className={styles.scoreRow}>
              <span>
                {feedback.points === 1 ? "Ein Punkt" : "Kein Punkt"} für diese Frage
              </span>
              <b className={styles.score}>Gesamt: {feedback.total_score}</b>
            </div>
            <Button
              variant="primary"
              className={styles.continue}
              autoFocus
              onClick={onContinue}
            >
              Weiter
            </Button>
          </>
        ) : (
          <p className={styles.hint}>
            {pending ? "Antwort wird geprüft …" : hint}
          </p>
        )}
      </div>
    </>
  );
}
