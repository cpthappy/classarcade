import Link from "next/link";

import {
  IconChevronRight,
  IconDoor,
  IconExam,
  IconPlus,
  IconQuiz,
} from "@/components/icons";
import { getMode } from "@/lib/modes";

import styles from "./page.module.css";

const quiz = getMode("quiz");
const exam = getMode("probeklausuren");
const escape = getMode("escape_room");

export default function Home() {
  return (
    <div className={styles.page}>
      <section className={styles.hero} aria-labelledby="start-title">
        <span className={styles.eyebrow}>Für Lehrkräfte</span>
        <h1 id="start-title">Ein Thema rein, ein Spiel raus.</h1>
        <p className={styles.lead}>
          Thema und Klassenstufe eingeben, in Sekunden steht ein spielbares Quiz für deine
          Klasse. Die Klasse kommt per Link oder QR Code hinein, ohne Konto und ohne
          Vorbereitung.
        </p>
        <div className={styles.actions}>
          <Link className={styles.primary} href="/create">
            <IconPlus />
            Neues Spiel erzeugen
          </Link>
          <span className={styles.hint}>Erste Frage in unter 3 Sekunden.</span>
        </div>
      </section>

      <section className={styles.modes} aria-labelledby="modes-title">
        <div className={styles.modesHead}>
          <h2 id="modes-title">Welcher Modus passt zur Stunde?</h2>
          <p className={styles.modesLead}>
            Beide Modi laufen am Handy und liefern dir danach eine Auswertung für die Klasse.
          </p>
        </div>

        <div className={styles.grid}>
          <Link className={styles.modeCard} href={quiz.href}>
            <span className={styles.modeIcon} aria-hidden="true">
              <IconQuiz />
            </span>
            <span className={styles.modeText}>
              <span className={styles.modeName}>{quiz.name}</span>
              <span className={styles.modeDescription}>{quiz.description}</span>
              <span className={styles.modeDetail}>{quiz.detail}</span>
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
              <span className={styles.modeName}>{exam.name}</span>
              <span className={styles.modeDescription}>{exam.description}</span>
              <span className={styles.modeDetail}>{exam.detail}</span>
            </span>
            <span className={styles.modeArrow} aria-hidden="true">
              <IconChevronRight />
            </span>
          </Link>

          <Link className={styles.modeCard} href={escape.href}>
            <span className={styles.modeIcon} aria-hidden="true">
              <IconDoor />
            </span>
            <span className={styles.modeText}>
              <span className={styles.modeName}>{escape.name}</span>
              <span className={styles.modeDescription}>{escape.description}</span>
              <span className={styles.modeDetail}>{escape.detail}</span>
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
