"use client";

import { CreateForm } from "@/components/create/create-form";
import { PageHead } from "@/components/page-head";
import { useI18n } from "@/lib/i18n/context";
import { getMode } from "@/lib/modes";

import styles from "./page.module.css";

export default function HausaufgabenPage() {
  const { t } = useI18n();

  return (
    <div className={styles.page}>
      <PageHead
        breadcrumb={
          <>
            <span>{t("create.breadcrumbNewGame")}</span>
            <span aria-hidden="true">›</span>
            <span>{t("modes.hausaufgaben.name")}</span>
          </>
        }
        title={t("create.homework.title")}
        lead={t("create.homework.lead")}
      />
      <CreateForm mode={getMode("hausaufgaben")} />
    </div>
  );
}
