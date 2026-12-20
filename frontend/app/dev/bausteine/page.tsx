"use client";

import { notFound } from "next/navigation";

import { PageHead } from "@/components/page-head";
import { Answer } from "@/components/ui/answer";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Chip } from "@/components/ui/chip";
import { Feedback } from "@/components/ui/feedback";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { Tile } from "@/components/ui/tile";
import { useI18n } from "@/lib/i18n/context";
import { formatDecimal } from "@/lib/question-display";

import { QuestionDemos } from "./question-demos";
import styles from "./page.module.css";

// Arbeitsseite fuer die Entwicklung, in der Produktion nicht erreichbar.
export default function BausteinePage() {
  const { locale, t } = useI18n();

  if (process.env.NODE_ENV === "production") {
    notFound();
  }

  return (
    <div className={styles.page}>
      <PageHead title={t("dev.title")} lead={t("dev.lead")} />

      <section className={styles.section}>
        <h2 className={styles.heading}>{t("dev.actions")}</h2>
        <div className={styles.row}>
          <Button variant="primary">{t("dev.createGame")}</Button>
          <Button>{t("dev.cancel")}</Button>
          <Button variant="soft">{t("dev.regenerate")}</Button>
          <Button variant="danger">{t("dev.discard")}</Button>
          <Button variant="primary" disabled>
            {t("dev.disabled")}
          </Button>
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.heading}>{t("dev.chips")}</h2>
        <div className={styles.row}>
          <Chip>5</Chip>
          <Chip>6</Chip>
          <Chip selected>7</Chip>
          <Chip>8</Chip>
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.heading}>{t("dev.input")}</h2>
        <Card className={styles.narrow}>
          <Input
            id="demo-thema"
            label={t("dev.topicLabel")}
            placeholder={t("dev.topicPlaceholder")}
          />
        </Card>
      </section>

      <section className={styles.section}>
        <h2 className={styles.heading}>{t("dev.answers")}</h2>
        <div className={styles.answers}>
          <Answer index={0}>{t("dev.answerOxygen")}</Answer>
          <Answer index={1} state="selected">
            {t("dev.answerCarbonDioxide")}
          </Answer>
          <Answer index={2} state="correct">
            {t("dev.answerNitrogen")}
          </Answer>
          <Answer index={3} state="wrong">
            {t("dev.answerWater")}
          </Answer>
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.heading}>{t("dev.feedback")}</h2>
        <div className={styles.answers}>
          <Feedback tone="good" title={t("dev.feedbackCorrectTitle")}>
            {t("dev.feedbackCorrectText")}
          </Feedback>
          <Feedback tone="bad" title={t("dev.feedbackWrongTitle")}>
            {t("dev.feedbackWrongText")}
          </Feedback>
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.heading}>{t("dev.progress")}</h2>
        <Progress value={3} max={5} label={t("dev.progressLabel")} />
      </section>

      <section className={styles.section}>
        <h2 className={styles.heading}>{t("dev.questionTypes")}</h2>
        <QuestionDemos />
      </section>

      <section className={styles.section}>
        <h2 className={styles.heading}>{t("dev.tiles")}</h2>
        <div className={styles.tiles}>
          <Tile
            label={t("dev.tileParticipants")}
            value="24"
            note={t("dev.tileParticipantsNote")}
          />
          <Tile
            label={t("dev.tileAverage")}
            value={formatDecimal(7.8, 1, locale)}
            unit="/ 10"
            note={t("dev.tileAverageNote")}
          />
          <Tile
            label={t("dev.tileHardest")}
            value={t("dev.tileHardestValue")}
            note={t("dev.tileHardestNote")}
          />
        </div>
      </section>
    </div>
  );
}
