import Link from "next/link";

import { PageHead } from "@/components/page-head";
import buttonStyles from "@/components/ui/button.module.css";
import { Card } from "@/components/ui/card";

import styles from "./not-found.module.css";

export default function NotFound() {
  return (
    <div className={styles.page}>
      <PageHead
        title="Diese Seite gibt es nicht"
        lead="Vielleicht ist der Link unvollständig oder das Spiel wurde entfernt."
      />
      <Card className={styles.card}>
        <p className={styles.text}>
          Prüfe die Adresse oder starte neu: auf der Startseite findest du alle Wege zu
          deinen Spielen.
        </p>
        <div className={styles.actions}>
          <Link href="/" className={`${buttonStyles.btn} ${buttonStyles.primary}`}>
            Zur Startseite
          </Link>
          <Link href="/create" className={`${buttonStyles.btn} ${buttonStyles.ghost}`}>
            Neues Spiel anlegen
          </Link>
        </div>
      </Card>
    </div>
  );
}
