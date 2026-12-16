"use client";

import { useEffect, useState } from "react";

import { Card } from "@/components/ui/card";
import { joinBaseUrl, teacherBaseUrl } from "@/lib/hosts";
import { readResultToken } from "@/lib/share";

import { QrCode } from "./qr-code";
import { ShareLink } from "./share-link";

import styles from "./share-view.module.css";

type ShareViewProps = {
  gameId: string;
};

export function ShareView({ gameId }: ShareViewProps) {
  const [origin, setOrigin] = useState<string | null>(null);
  const [token, setToken] = useState<string | null>(null);

  useEffect(() => {
    setOrigin(window.location.origin);
    setToken(readResultToken(gameId));
  }, [gameId]);

  // Der Spiel Link zeigt immer auf die Join Domain, der Auswertungslink bleibt
  // auf der Lehrkraft Domain.
  const playUrl = origin ? `${joinBaseUrl(origin)}/play/${gameId}` : "";
  const resultUrl = origin && token ? `${teacherBaseUrl(origin)}/results/${token}` : "";

  return (
    <div className={styles.layout}>
      <Card className={styles.main}>
        <div className={styles.qrBlock}>
          <div className={styles.qrText}>
            <span className={styles.eyebrow}>Für den Beamer</span>
            <h2 className={styles.title}>QR Code scannen</h2>
            <p className={styles.lead}>
              Mit der Handykamera scannen, dann ist die Klasse direkt im Spiel.
            </p>
          </div>
          {playUrl ? (
            <QrCode value={playUrl} label={`QR Code für ${playUrl}`} />
          ) : (
            <div className={styles.qrPlaceholder} aria-hidden="true" />
          )}
        </div>

        <div className={styles.linkBlock}>
          <span className={styles.eyebrow}>Zum Teilen</span>
          <h2 className={styles.title}>Link zum Spiel</h2>
          <p className={styles.lead}>
            Der Link öffnet das Spiel auf jedem Gerät. Er ist für die ganze Klasse gedacht.
          </p>
          {playUrl ? (
            <ShareLink url={playUrl} />
          ) : (
            <p className={styles.pending} role="status">
              Link wird vorbereitet
            </p>
          )}
        </div>
      </Card>

      <div className={styles.side}>
        <Card className={styles.secret}>
          <div className={styles.secretHead}>
            <span className={styles.secretBadge}>Geheim</span>
            <h2 className={styles.secretTitle}>Auswertung</h2>
          </div>
          <p className={styles.secretLead}>
            Dieser Link zeigt Ergebnisse und Lösungen. Zeige ihn nicht am Beamer und gib ihn
            nicht an die Klasse weiter.
          </p>
          {resultUrl ? (
            <ShareLink url={resultUrl} />
          ) : (
            <p className={styles.secretMissing} role="status">
              Der Auswertungslink ist auf diesem Gerät nicht gespeichert. Öffne diese Seite auf
              dem Gerät, auf dem du das Spiel erzeugt hast.
            </p>
          )}
        </Card>

        <Card className={styles.steps}>
          <h2 className={styles.stepsTitle}>So geht es weiter</h2>
          <ol className={styles.stepsList}>
            <li>QR Code zeigen</li>
            <li>Klasse spielt am Handy</li>
            <li>Auswertung öffnen</li>
          </ol>
        </Card>
      </div>
    </div>
  );
}
