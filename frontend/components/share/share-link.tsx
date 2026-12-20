"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { useI18n } from "@/lib/i18n/context";

import styles from "./share-link.module.css";

type ShareLinkProps = {
  url: string;
};

export function ShareLink({ url }: ShareLinkProps) {
  const { t } = useI18n();
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");

  async function copy() {
    try {
      await navigator.clipboard.writeText(url);
      setState("copied");
      window.setTimeout(() => setState("idle"), 2000);
    } catch {
      setState("failed");
    }
  }

  return (
    <div className={styles.wrap}>
      <div className={styles.row}>
        <input
          className={styles.input}
          value={url}
          readOnly
          aria-label={t("share.linkAria")}
        />
        <Button onClick={copy}>
          {state === "copied" ? t("share.copied") : t("share.copy")}
        </Button>
      </div>
      {state === "failed" ? (
        <p className={styles.failed} role="status">
          {t("share.copyFailedShare")}
        </p>
      ) : null}
    </div>
  );
}
