"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";

import styles from "./secret-link.module.css";

type SecretLinkProps = {
  url: string;
};

// Der Auswertungslink ist geheim: Er bleibt geblurrt, bis die Lehrkraft ihn
// bewusst anzeigt. Kopieren und Öffnen gehen auch ohne Anzeigen.
export function SecretLink({ url }: SecretLinkProps) {
  const [revealed, setRevealed] = useState(false);
  const [copyState, setCopyState] = useState<"idle" | "copied" | "failed">("idle");

  async function copy() {
    try {
      await navigator.clipboard.writeText(url);
      setCopyState("copied");
      window.setTimeout(() => setCopyState("idle"), 2000);
    } catch {
      setCopyState("failed");
    }
  }

  function openInNewTab() {
    window.open(url, "_blank", "noopener,noreferrer");
  }

  return (
    <div className={styles.wrap}>
      <p
        className={`${styles.url} ${revealed ? "" : styles.blurred}`}
        data-revealed={revealed ? "true" : "false"}
      >
        {url}
      </p>

      <div className={styles.actions}>
        <Button
          variant="soft"
          aria-pressed={revealed}
          onClick={() => setRevealed((current) => !current)}
        >
          {revealed ? "Verbergen" : "Anzeigen"}
        </Button>
        <Button onClick={copy}>{copyState === "copied" ? "Kopiert" : "Kopieren"}</Button>
        <Button onClick={openInNewTab}>In neuem Tab öffnen</Button>
      </div>

      {copyState === "failed" ? (
        <p className={styles.failed} role="status">
          Kopieren ging nicht. Zeige den Link an und kopiere ihn von Hand.
        </p>
      ) : null}
    </div>
  );
}
