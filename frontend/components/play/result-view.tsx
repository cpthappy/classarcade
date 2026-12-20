"use client";

import { RichText } from "@/components/content/rich-text";
import { Card } from "@/components/ui/card";
import { Feedback } from "@/components/ui/feedback";
import { formatPoints } from "@/lib/format";
import { useI18n } from "@/lib/i18n/context";
import type { FinishResult, PublicGame } from "@/lib/play-types";
import {
  formatCorrectAnswer,
  formatGivenAnswer,
} from "@/lib/result-display";

import { Leaderboard } from "./leaderboard";
import { ResultLayout } from "./result-layout";
import styles from "./result-view.module.css";

type ResultViewProps = {
  game: PublicGame;
  result: FinishResult;
};

export function ResultView({ game, result }: ResultViewProps) {
  const { locale, t } = useI18n();
  const questions = [...game.questions].sort(
    (left, right) => left.ordinal - right.ordinal,
  );
  const answersByOrdinal = new Map(
    result.answers.map((answer) => [answer.ordinal, answer]),
  );
  const scoreText = formatPoints(result.total_score, locale);

  return (
    <ResultLayout
      summary={
        <Card className={styles.summary}>
          <span className={styles.kicker}>{game.title}</span>
          <h1 className={styles.title}>{t("play.result")}</h1>
          <p className={styles.bigScore}>{scoreText}</p>
          <p className={styles.lead}>
            {t("play.doneLead", {
              answered: result.answered,
              expected: result.expected_question_count,
            })}
          </p>
        </Card>
      }
      leaderboard={
        <Leaderboard gameId={game.game_id} playerId={result.player_id} />
      }
    >
      {questions.map((question) => {
        const answer = answersByOrdinal.get(question.ordinal);
        const ownAnswer = answer
          ? formatGivenAnswer(question, answer, locale)
          : null;
        const correctAnswer = answer
          ? formatCorrectAnswer(question, answer, locale)
          : null;

        return (
          <Card key={question.ordinal} className={styles.question}>
            <span className={styles.kicker}>
              {t("gamePreview.questionNumber", { number: question.ordinal })}
            </span>
            <h2 className={styles.prompt}>
              <RichText
                text={question.prompt}
                format={question.format}
                inline
              />
            </h2>

            {answer ? (
              <>
                <Feedback
                  tone={answer.correct ? "good" : "bad"}
                  title={
                    answer.correct
                      ? t("common.correct")
                      : t("common.incorrect")
                  }
                >
                  {answer.points === 1
                    ? t("common.onePoint")
                    : t("common.noPoint")}
                </Feedback>

                <dl className={styles.details}>
                  <div>
                    <dt className={styles.label}>{t("result.yourAnswer")}</dt>
                    <dd className={styles.value}>
                      <RichText
                        text={ownAnswer ?? "—"}
                        format={question.format}
                        inline
                      />
                    </dd>
                  </div>
                  <div>
                    <dt className={styles.label}>
                      {t("result.correctAnswer")}
                    </dt>
                    <dd className={styles.value}>
                      <RichText
                        text={correctAnswer ?? "—"}
                        format={question.format}
                        inline
                      />
                    </dd>
                  </div>
                </dl>

                <div className={styles.explanation}>
                  <span className={styles.label}>
                    {t("result.explanation")}
                  </span>
                  <RichText
                    text={answer.explanation}
                    format={question.format}
                  />
                </div>
              </>
            ) : (
              <p className={styles.unanswered}>{t("result.unanswered")}</p>
            )}
          </Card>
        );
      })}
    </ResultLayout>
  );
}
