"use client";

import { useId, useState, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

import styles from "./collapsible-preview.module.css";

type CollapsiblePreviewProps = {
  children: ReactNode;
  defaultOpen?: boolean;
};

export function CollapsiblePreview({ children, defaultOpen = false }: CollapsiblePreviewProps) {
  const [open, setOpen] = useState(defaultOpen);
  const panelId = useId();

  return (
    <section className={styles.section}>
      <Card className={styles.tile}>
        <div className={styles.bar}>
          <div className={styles.text}>
            <h2 className={styles.title}>Fragenvorschau</h2>
            <p className={styles.lead}>
              Ausklappen, um das Quiz zu sehen und einzelne Fragen neu zu erstellen.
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
        </div>
        <div id={panelId} hidden={!open} className={styles.panel}>
          {open ? children : null}
        </div>
      </Card>
    </section>
  );
}
