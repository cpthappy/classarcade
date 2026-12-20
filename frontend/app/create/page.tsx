"use client";

import { CreateForm } from "@/components/create/create-form";
import { PageHead } from "@/components/page-head";
import { useI18n } from "@/lib/i18n/context";
import { getMode } from "@/lib/modes";

import styles from "./page.module.css";

export default function CreatePage() {
  const { t } = useI18n();

  return (
    <div className={styles.page}>
      <PageHead
        breadcrumb={
          <>
            <span>{t("create.breadcrumbNewGame")}</span>
            <span aria-hidden="true">›</span>
            <span>{t("modes.quiz.name")}</span>
          </>
        }
        title={t("create.quiz.title")}
        lead={t("create.quiz.lead")}
      />
      <CreateForm mode={getMode("quiz")} />
    </div>
  );
}
