"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";

import styles from "./share-link.module.css";

type ShareLinkProps = {
  url: string;
};

export function ShareLink({ url }: ShareLinkProps) {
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
        <input className={styles.input} value={url} readOnly aria-label="Teilen Link" />
        <Button onClick={copy}>{state === "copied" ? "Kopiert" : "Kopieren"}</Button>
      </div>
      {state === "failed" ? (
        <p className={styles.failed} role="status">
          Kopieren ging nicht. Markiere den Link und kopiere ihn von Hand.
        </p>
      ) : null}
    </div>
  );
}
