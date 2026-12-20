"use client";

import Link from "next/link";

import {
  IconChevronRight,
  IconExam,
  IconHomework,
  IconPlus,
  IconQuiz,
} from "@/components/icons";
import { useI18n } from "@/lib/i18n/context";
import { getMode } from "@/lib/modes";

import styles from "./page.module.css";

const quiz = getMode("quiz");
const exam = getMode("probeklausuren");
const homework = getMode("hausaufgaben");

export default function Home() {
  const { t } = useI18n();

  return (
    <div className={styles.page}>
      <section className={styles.hero} aria-labelledby="start-title">
        <span className={styles.eyebrow}>{t("home.eyebrow")}</span>
        <h1 id="start-title">{t("home.title")}</h1>
        <p className={styles.lead}>{t("home.lead")}</p>
        <div className={styles.actions}>
          <Link className={styles.primary} href="/create">
            <IconPlus />
            {t("home.primary")}
          </Link>
          <span className={styles.hint}>{t("home.hint")}</span>
        </div>
      </section>

      <section className={styles.modes} aria-labelledby="modes-title">
        <div className={styles.modesHead}>
          <h2 id="modes-title">{t("home.modesTitle")}</h2>
          <p className={styles.modesLead}>{t("home.modesLead")}</p>
        </div>

        <div className={styles.grid}>
          <Link className={styles.modeCard} href={quiz.href}>
            <span className={styles.modeIcon} aria-hidden="true">
              <IconQuiz />
            </span>
            <span className={styles.modeText}>
              <span className={styles.modeName}>{t(quiz.nameKey)}</span>
              <span className={styles.modeDescription}>
                {t(quiz.descriptionKey)}
              </span>
              <span className={styles.modeDetail}>{t(quiz.detailKey)}</span>
            </span>
            <span className={styles.modeArrow} aria-hidden="true">
              <IconChevronRight />
            </span>
          </Link>

          <Link className={styles.modeCard} href={exam.href}>
            <span className={`${styles.modeIcon} ${styles.examIcon}`} aria-hidden="true">
              <IconExam />
            </span>
            <span className={styles.modeText}>
              <span className={styles.modeName}>{t(exam.nameKey)}</span>
              <span className={styles.modeDescription}>
                {t(exam.descriptionKey)}
              </span>
              <span className={styles.modeDetail}>{t(exam.detailKey)}</span>
            </span>
            <span className={styles.modeArrow} aria-hidden="true">
              <IconChevronRight />
            </span>
          </Link>

          <Link className={styles.modeCard} href={homework.href}>
            <span className={`${styles.modeIcon} ${styles.homeworkIcon}`} aria-hidden="true">
              <IconHomework />
            </span>
            <span className={styles.modeText}>
              <span className={styles.modeName}>{t(homework.nameKey)}</span>
              <span className={styles.modeDescription}>
                {t(homework.descriptionKey)}
              </span>
              <span className={styles.modeDetail}>{t(homework.detailKey)}</span>
            </span>
            <span className={styles.modeArrow} aria-hidden="true">
              <IconChevronRight />
            </span>
          </Link>
        </div>
      </section>
    </div>
  );
}
