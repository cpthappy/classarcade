"use client";

import Link from "next/link";

import {
  IconChevronRight,
  IconDoor,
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
const escape = getMode("escape_room");

const MODE_CARDS = [
  { mode: quiz, Icon: IconQuiz, iconClassName: styles.modeIcon },
  {
    mode: exam,
    Icon: IconExam,
    iconClassName: `${styles.modeIcon} ${styles.examIcon}`,
  },
  {
    mode: homework,
    Icon: IconHomework,
    iconClassName: `${styles.modeIcon} ${styles.homeworkIcon}`,
  },
  {
    mode: escape,
    Icon: IconDoor,
    iconClassName: `${styles.modeIcon} ${styles.escapeIcon}`,
  },
];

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
          {MODE_CARDS.map(({ mode, Icon, iconClassName }) => (
            <Link key={mode.id} className={styles.modeCard} href={mode.href}>
              <span className={iconClassName} aria-hidden="true">
                <Icon />
              </span>
              <span className={styles.modeText}>
                <span className={styles.modeName}>{t(mode.nameKey)}</span>
                <span className={styles.modeDescription}>
                  {t(mode.descriptionKey)}
                </span>
                <span className={styles.modeDetail}>{t(mode.detailKey)}</span>
              </span>
              <span className={styles.modeArrow} aria-hidden="true">
                <IconChevronRight />
              </span>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
