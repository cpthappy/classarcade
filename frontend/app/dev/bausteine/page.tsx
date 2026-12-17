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

import { QuestionDemos } from "./question-demos";
import styles from "./page.module.css";

// Arbeitsseite fuer die Entwicklung, in der Produktion nicht erreichbar.
export default function BausteinePage() {
  if (process.env.NODE_ENV === "production") {
    notFound();
  }

  return (
    <div className={styles.page}>
      <PageHead
        title="Bausteine"
        lead="Alle gemeinsamen Bausteine in ihren Zustaenden. Nur in der Entwicklung erreichbar."
      />

      <section className={styles.section}>
        <h2 className={styles.heading}>Aktionen</h2>
        <div className={styles.row}>
          <Button variant="primary">Spiel erzeugen</Button>
          <Button>Abbrechen</Button>
          <Button variant="soft">Neu erzeugen</Button>
          <Button variant="danger">Verwerfen</Button>
          <Button variant="primary" disabled>
            Gesperrt
          </Button>
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.heading}>Chips</h2>
        <div className={styles.row}>
          <Chip>5</Chip>
          <Chip>6</Chip>
          <Chip selected>7</Chip>
          <Chip>8</Chip>
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.heading}>Eingabe</h2>
        <Card className={styles.narrow}>
          <Input id="demo-thema" label="Thema" placeholder="z. B. Photosynthese, Klasse 7" />
        </Card>
      </section>

      <section className={styles.section}>
        <h2 className={styles.heading}>Antworten</h2>
        <div className={styles.answers}>
          <Answer index={0}>Sauerstoff</Answer>
          <Answer index={1} state="selected">
            Kohlenstoffdioxid
          </Answer>
          <Answer index={2} state="correct">
            Stickstoff
          </Answer>
          <Answer index={3} state="wrong">
            Wasser
          </Answer>
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.heading}>Rückmeldung</h2>
        <div className={styles.answers}>
          <Feedback tone="good" title="Richtig.">
            Die Pflanze holt das Gas über die Spaltöffnungen.
          </Feedback>
          <Feedback tone="bad" title="Nicht ganz.">
            Richtig ist Kohlenstoffdioxid.
          </Feedback>
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.heading}>Fortschritt</h2>
        <Progress value={3} max={5} label="Frage 3 von 5" />
      </section>

      <section className={styles.section}>
        <h2 className={styles.heading}>Fragetypen</h2>
        <QuestionDemos />
      </section>

      <section className={styles.section}>
        <h2 className={styles.heading}>Kacheln</h2>
        <div className={styles.tiles}>
          <Tile label="Teilgenommen" value="24" note="von 27" />
          <Tile label="Ø Punkte" value="7,8" unit="/ 10" note="78 % richtig" />
          <Tile label="Schwierigste" value="Ort der Photosynthese" note="42 % richtig" />
        </div>
      </section>
    </div>
  );
}
