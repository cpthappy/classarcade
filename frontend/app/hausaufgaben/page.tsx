import { PageHead } from "@/components/page-head";

import styles from "./page.module.css";

export default function HausaufgabenPage() {
  return (
    <div className={styles.page}>
      <PageHead
        title="Hausaufgaben"
        lead="Kurze Einheit mit sofortiger Rückmeldung. Dieser Modus ist noch nicht gebaut."
      />
      <p className={styles.note}>
        Der Ablauf wird derselbe wie beim Quiz: Thema, Klassenstufe, Generierung. Nur
        Anzahl der Fragen und Zeitpunkt der Rückmeldung ändern sich.
      </p>
    </div>
  );
}
