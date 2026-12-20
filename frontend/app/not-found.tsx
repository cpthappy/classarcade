"use client";

import Link from "next/link";

import { PageHead } from "@/components/page-head";
import buttonStyles from "@/components/ui/button.module.css";
import { Card } from "@/components/ui/card";
import { useI18n } from "@/lib/i18n/context";

import styles from "./not-found.module.css";

export default function NotFound() {
  const { t } = useI18n();

  return (
    <div className={styles.page}>
      <PageHead title={t("notFound.title")} lead={t("notFound.lead")} />
      <Card className={styles.card}>
        <p className={styles.text}>{t("notFound.text")}</p>
        <div className={styles.actions}>
          <Link href="/" className={`${buttonStyles.btn} ${buttonStyles.primary}`}>
            {t("notFound.home")}
          </Link>
          <Link href="/create" className={`${buttonStyles.btn} ${buttonStyles.ghost}`}>
            {t("notFound.create")}
          </Link>
        </div>
      </Card>
    </div>
  );
}
