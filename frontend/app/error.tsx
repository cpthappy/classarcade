"use client";

import Link from "next/link";

import { PageHead } from "@/components/page-head";
import { Button } from "@/components/ui/button";
import buttonStyles from "@/components/ui/button.module.css";
import { Card } from "@/components/ui/card";

import styles from "./not-found.module.css";

type ErrorPageProps = {
  error: Error & { digest?: string };
  reset: () => void;
};

export default function ErrorPage({ error, reset }: ErrorPageProps) {
  return (
    <div className={styles.page}>
      <PageHead
        title="Da ist etwas schiefgelaufen"
        lead="Die Seite konnte nicht geladen werden. Versuch es nochmal oder starte neu."
      />
      <Card className={styles.card}>
        <p className={styles.text} role="alert">
          {error.message || "Ein unerwarteter Fehler ist aufgetreten."}
        </p>
        <div className={styles.actions}>
          <Button variant="primary" onClick={reset}>
            Nochmal versuchen
          </Button>
          <Link href="/" className={`${buttonStyles.btn} ${buttonStyles.ghost}`}>
            Zur Startseite
          </Link>
        </div>
      </Card>
    </div>
  );
}
