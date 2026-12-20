"use client";

import { RichText } from "@/components/content/rich-text";
import { Button } from "@/components/ui/button";
import { Feedback } from "@/components/ui/feedback";
import { useI18n } from "@/lib/i18n/context";
import type {
  AnswerFeedback,
  ContentFormat,
  FeedbackMode,
} from "@/lib/play-types";

import styles from "./question-feedback.module.css";

type QuestionFeedbackProps = {
  feedback: AnswerFeedback | null;
  pending: boolean;
  error: string | null;
  hint: string;
  format?: ContentFormat;
  feedbackMode?: FeedbackMode;
  onContinue: () => void;
};

export function QuestionFeedback({
  feedback,
  pending,
  error,
  hint,
  format,
  feedbackMode = "immediate",
  onContinue,
}: QuestionFeedbackProps) {
  const { t } = useI18n();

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
              title={
                feedback.correct
                  ? t("feedback.correct")
                  : t("feedback.incorrect")
              }
            >
              <RichText text={feedback.explanation} format={format} />
            </Feedback>
            <div className={styles.scoreRow}>
              <span>
                {feedback.points === 1
                  ? t("feedback.onePointForQuestion")
                  : t("feedback.noPointForQuestion")}
              </span>
              <b className={styles.score}>
                {t("feedback.total", { score: feedback.total_score })}
              </b>
            </div>
            <Button
              variant="primary"
              className={styles.continue}
              autoFocus
              onClick={onContinue}
            >
              {t("common.next")}
            </Button>
          </>
        ) : (
          <p className={styles.hint}>
            {pending
              ? feedbackMode === "end"
                ? t("feedback.savingAnswer")
                : t("feedback.checkingAnswer")
              : hint}
          </p>
        )}
      </div>
    </>
  );
}
