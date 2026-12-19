"use client";

import { RichText } from "@/components/content/rich-text";
import { Card } from "@/components/ui/card";
import { Feedback } from "@/components/ui/feedback";
import { formatPoints } from "@/lib/format";
import type { FinishResult, PublicGame } from "@/lib/play-types";
import {
  formatCorrectAnswer,
  formatGivenAnswer,
} from "@/lib/result-display";

import styles from "./result-view.module.css";

type ResultViewProps = {
  game: PublicGame;
  result: FinishResult;
};

export function ResultView({ game, result }: ResultViewProps) {
  const questions = [...game.questions].sort(
    (left, right) => left.ordinal - right.ordinal,
  );
  const answersByOrdinal = new Map(
    result.answers.map((answer) => [answer.ordinal, answer]),
  );
  const scoreText = formatPoints(result.total_score);

  return (
    <div className={styles.layout}>
      <div className={styles.column}>
        <Card className={styles.summary}>
          <span className={styles.kicker}>{game.title}</span>
          <h1 className={styles.title}>Ergebnis</h1>
          <p className={styles.bigScore}>{scoreText}</p>
          <p className={styles.lead}>
            Du hast {result.answered} von {result.expected_question_count} Fragen
            beantwortet.
          </p>
        </Card>

        {questions.map((question) => {
          const answer = answersByOrdinal.get(question.ordinal);
          const ownAnswer = answer
            ? formatGivenAnswer(question, answer)
            : null;
          const correctAnswer = answer
            ? formatCorrectAnswer(question, answer)
            : null;

          return (
            <Card key={question.ordinal} className={styles.question}>
              <span className={styles.kicker}>Frage {question.ordinal}</span>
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
                    title={answer.correct ? "Richtig" : "Falsch"}
                  >
                    {answer.points === 1 ? "Ein Punkt" : "Kein Punkt"}
                  </Feedback>

                  <dl className={styles.details}>
                    <div>
                      <dt className={styles.label}>Deine Antwort</dt>
                      <dd className={styles.value}>
                        <RichText
                          text={ownAnswer ?? "—"}
                          format={question.format}
                          inline
                        />
                      </dd>
                    </div>
                    <div>
                      <dt className={styles.label}>Richtige Antwort</dt>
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
                    <span className={styles.label}>Erklärung</span>
                    <RichText
                      text={answer.explanation}
                      format={question.format}
                    />
                  </div>
                </>
              ) : (
                <p className={styles.unanswered}>Nicht beantwortet.</p>
              )}
            </Card>
          );
        })}
      </div>

      {/* Platz für die Rangliste (#112). */}
      <aside className={styles.leaderboardSlot} aria-hidden="true" />
    </div>
  );
}
