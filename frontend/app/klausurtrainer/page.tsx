import { PageHead } from "@/components/page-head";

import styles from "./page.module.css";

export default function KlausurtrainerPage() {
  return (
    <div className={styles.page}>
      <PageHead
        title="Klausurtrainer"
        lead="Mehr Fragen, Rückmeldung erst am Ende. Dieser Modus ist noch nicht gebaut."
      />
      <p className={styles.note}>
        Der Ablauf wird derselbe wie beim Quiz: Thema, Klassenstufe, Generierung. Nur
        Anzahl der Fragen und Zeitpunkt der Rückmeldung ändern sich.
      </p>
    </div>
  );
}
