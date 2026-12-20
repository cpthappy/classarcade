"use client";

import { useId, useState, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useI18n } from "@/lib/i18n/context";

import styles from "./collapsible-preview.module.css";

type CollapsiblePreviewProps = {
  children: ReactNode;
  defaultOpen?: boolean;
};

export function CollapsiblePreview({ children, defaultOpen = false }: CollapsiblePreviewProps) {
  const { t } = useI18n();
  const [open, setOpen] = useState(defaultOpen);
  const panelId = useId();

  return (
    <section className={styles.section}>
      <Card className={styles.tile}>
        <div className={styles.bar}>
          <div className={styles.text}>
            <h2 className={styles.title}>{t("preview.title")}</h2>
            <p className={styles.lead}>{t("preview.lead")}</p>
          </div>
          <Button
            variant="ghost"
            aria-expanded={open}
            aria-controls={panelId}
            onClick={() => setOpen((value) => !value)}
          >
            {open ? t("preview.hideQuestions") : t("preview.showQuestions")}
          </Button>
        </div>
        <div id={panelId} hidden={!open} className={styles.panel}>
          {open ? children : null}
        </div>
      </Card>
    </section>
  );
}
