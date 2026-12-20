"use client";

import type { ReactNode } from "react";

import { useI18n } from "@/lib/i18n/context";

import styles from "./page-head.module.css";

type PageHeadProps = {
  title: ReactNode;
  lead?: ReactNode;
  aside?: ReactNode;
  breadcrumb?: ReactNode;
};

export function PageHead({ title, lead, aside, breadcrumb }: PageHeadProps) {
  const { t } = useI18n();

  return (
    <header className={styles.head}>
      <div className={styles.text}>
        {breadcrumb ? (
          <nav className={styles.crumbs} aria-label={t("pageHead.breadcrumb")}>
            {breadcrumb}
          </nav>
        ) : null}
        <h1>{title}</h1>
        {lead ? <p className={styles.lead}>{lead}</p> : null}
      </div>
      {aside ? <div className={styles.aside}>{aside}</div> : null}
    </header>
  );
}
