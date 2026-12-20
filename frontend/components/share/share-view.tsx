"use client";

import { useEffect, useState } from "react";

import { Card } from "@/components/ui/card";
import { joinBaseUrl, teacherBaseUrl } from "@/lib/hosts";
import { useI18n } from "@/lib/i18n/context";
import { readResultToken } from "@/lib/share";

import { QrCode } from "./qr-code";
import { SecretLink } from "./secret-link";
import { ShareLink } from "./share-link";

import styles from "./share-view.module.css";

type ShareViewProps = {
  gameId: string;
};

export function ShareView({ gameId }: ShareViewProps) {
  const { t } = useI18n();
  const [origin, setOrigin] = useState<string | null>(null);
  // undefined: noch nicht aus dem Speicher gelesen, null: nicht vorhanden.
  const [token, setToken] = useState<string | null | undefined>(undefined);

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
            <span className={styles.eyebrow}>{t("share.forProjector")}</span>
            <h2 className={styles.title}>{t("share.scanTitle")}</h2>
            <p className={styles.lead}>{t("share.scanLead")}</p>
          </div>
          {playUrl ? (
            <QrCode
              value={playUrl}
              label={t("share.qrLabel", { url: playUrl })}
            />
          ) : (
            <div className={styles.qrPlaceholder} aria-hidden="true" />
          )}
        </div>

        <div className={styles.linkBlock}>
          <span className={styles.eyebrow}>{t("share.toShare")}</span>
          <h2 className={styles.title}>{t("share.linkTitle")}</h2>
          <p className={styles.lead}>{t("share.linkLead")}</p>
          {playUrl ? (
            <ShareLink url={playUrl} />
          ) : (
            <p className={styles.pending} role="status">
              {t("share.linkPending")}
            </p>
          )}
        </div>
      </Card>

      <div className={styles.side}>
        <Card className={styles.secret}>
          <h2 className={styles.secretTitle}>{t("share.reportTitle")}</h2>
          <p className={styles.secretLead}>{t("share.reportLead")}</p>
          {resultUrl ? (
            <SecretLink url={resultUrl} />
          ) : token === null ? (
            <p className={styles.secretMissing} role="status">
              {t("share.reportMissing")}
            </p>
          ) : (
            <p className={styles.pending} role="status">
              {t("share.reportPending")}
            </p>
          )}
        </Card>

        <Card className={styles.steps}>
          <h2 className={styles.stepsTitle}>{t("share.nextTitle")}</h2>
          <ol className={styles.stepsList}>
            <li>{t("share.nextQr")}</li>
            <li>{t("share.nextPlay")}</li>
            <li>{t("share.nextReport")}</li>
          </ol>
        </Card>
      </div>
    </div>
  );
}
