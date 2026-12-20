"use client";

import QRCode from "qrcode";
import { useEffect, useState } from "react";

import { useI18n } from "@/lib/i18n/context";

import styles from "./qr-code.module.css";

type QrCodeProps = {
  value: string;
  label: string;
};

export function QrCode({ value, label }: QrCodeProps) {
  const { t } = useI18n();
  const [src, setSrc] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;

    // Immer schwarz auf weiß, unabhängig vom Theme. Nur so bleibt der Code
    // zuverlässig scanbar, auch auf einem dunklen Beamerbild.
    QRCode.toDataURL(value, {
      errorCorrectionLevel: "M",
      margin: 2,
      width: 1024,
      color: { dark: "#111111", light: "#ffffff" },
    })
      .then((dataUrl) => {
        if (active) {
          setSrc(dataUrl);
        }
      })
      .catch(() => {
        if (active) {
          setFailed(true);
        }
      });

    return () => {
      active = false;
    };
  }, [value]);

  if (failed) {
    return (
      <p className={styles.failed} role="status">
        {t("share.qrFailed")}
      </p>
    );
  }

  return (
    <div className={styles.frame}>
      {src ? (
        <img className={styles.image} src={src} alt={label} width={1024} height={1024} />
      ) : (
        <span className={styles.pending} role="status">
          {t("share.qrPending")}
        </span>
      )}
    </div>
  );
}
