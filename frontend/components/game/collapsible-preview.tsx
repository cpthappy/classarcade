"use client";

import { useId, useState, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

import styles from "./collapsible-preview.module.css";

type CollapsiblePreviewProps = {
  children: ReactNode;
};

export function CollapsiblePreview({ children }: CollapsiblePreviewProps) {
  const [open, setOpen] = useState(false);
  const panelId = useId();

  return (
    <section className={styles.section}>
      <Card className={styles.bar}>
        <div className={styles.text}>
          <h2 className={styles.title}>Fragenvorschau</h2>
          <p className={styles.lead}>
            Alle Fragen im Spiel. Eingeklappt, damit am Beamer der QR Code im Blick bleibt.
          </p>
        </div>
        <Button
          variant="ghost"
          aria-expanded={open}
          aria-controls={panelId}
          onClick={() => setOpen((value) => !value)}
        >
          {open ? "Fragen ausblenden" : "Fragen anzeigen"}
        </Button>
      </Card>
      <div id={panelId} hidden={!open} className={styles.panel}>
        {open ? children : null}
      </div>
    </section>
  );
}
