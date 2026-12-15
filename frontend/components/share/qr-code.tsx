"use client";

import QRCode from "qrcode";
import { useEffect, useState } from "react";

import styles from "./qr-code.module.css";

type QrCodeProps = {
  value: string;
  label: string;
};

export function QrCode({ value, label }: QrCodeProps) {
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
        Der QR Code ließ sich nicht erzeugen. Nutze bitte den Link daneben.
      </p>
    );
  }

  return (
    <div className={styles.frame}>
      {src ? (
        <img className={styles.image} src={src} alt={label} width={1024} height={1024} />
      ) : (
        <span className={styles.pending} role="status">
          QR Code wird erzeugt
        </span>
      )}
    </div>
  );
}
