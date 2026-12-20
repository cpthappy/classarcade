"use client";

import Link from "next/link";

import { PageHead } from "@/components/page-head";
import { Button } from "@/components/ui/button";
import buttonStyles from "@/components/ui/button.module.css";
import { Card } from "@/components/ui/card";
import { useI18n } from "@/lib/i18n/context";

import styles from "./not-found.module.css";

type ErrorPageProps = {
  error: Error & { digest?: string };
  reset: () => void;
};

export default function ErrorPage({ error, reset }: ErrorPageProps) {
  const { t } = useI18n();

  return (
    <div className={styles.page}>
      <PageHead title={t("error.title")} lead={t("error.lead")} />
      <Card className={styles.card}>
        <p className={styles.text} role="alert">
          {error.message || t("error.fallback")}
        </p>
        <div className={styles.actions}>
          <Button variant="primary" onClick={reset}>
            {t("error.retry")}
          </Button>
          <Link href="/" className={`${buttonStyles.btn} ${buttonStyles.ghost}`}>
            {t("notFound.home")}
          </Link>
        </div>
      </Card>
    </div>
  );
}
