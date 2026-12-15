import { PageHead } from "@/components/page-head";
import { ShareLink } from "@/components/share/share-link";
import { Card } from "@/components/ui/card";

import styles from "./page.module.css";

const DEMO_URL = "https://joinclassarcade.com/play/demo";

export default function ShareDemoPage() {
  return (
    <div className={styles.page}>
      <PageHead
        breadcrumb={
          <>
            <span>Werkzeuge</span>
            <span aria-hidden="true">›</span>
            <span>Teilen</span>
          </>
        }
        title="Teilen"
        lead="Link und QR Code für die Klasse."
        aside={<span className={styles.badge}>Demo</span>}
      />

      <div className={styles.layout}>
        <Card>
          <h2 className={styles.cardTitle}>Link</h2>
          <p className={styles.cardLead}>Der Link öffnet das Spiel auf dem Handy.</p>
          <ShareLink url={DEMO_URL} />

          <div className={styles.qrRow}>
            <div className={styles.qr} role="img" aria-label="QR Code Platzhalter">
              <span className={styles.qrMark}>QR</span>
              <span className={styles.qrHint}>Platzhalter</span>
            </div>
            <div>
              <b>QR Code für den Beamer</b>
              <p className={styles.qrText}>
                Der echte Code kommt mit der Spieleransicht. Bis dahin ist das ein Platzhalter.
              </p>
            </div>
          </div>

          <p className={styles.note} role="status">
            Dies ist eine Demo. Der Link führt ins Spiel, sobald die Spieleransicht steht.
          </p>
        </Card>

        <Card className={styles.aside}>
          <h2 className={styles.cardTitle}>So geht es weiter</h2>
          <ol className={styles.steps}>
            <li>Spiel erzeugen</li>
            <li>Link oder QR Code zeigen</li>
            <li>Klasse spielt am Handy</li>
            <li>Auswertung ansehen</li>
          </ol>
        </Card>
      </div>
    </div>
  );
}
