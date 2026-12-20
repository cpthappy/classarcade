"use client";

import Link from "next/link";

import { useI18n } from "@/lib/i18n/context";

import { IconMenu } from "./icons";
import { LanguageToggle } from "./language-toggle";
import { ThemeToggle } from "./theme-toggle";

import styles from "./app-topbar.module.css";

type AppTopbarProps = {
  expanded: boolean;
  onToggle: () => void;
};

export function AppTopbar({ expanded, onToggle }: AppTopbarProps) {
  const { t } = useI18n();

  return (
    <header className={styles.bar}>
      <button
        type="button"
        className={styles.menu}
        onClick={onToggle}
        aria-expanded={expanded}
        aria-controls="app-sidebar"
        aria-label={t(expanded ? "nav.closeNavigation" : "nav.openNavigation")}
      >
        <IconMenu />
      </button>

      <Link href="/" className={styles.brand} aria-label={t("nav.brandLabel")}>
        <span className={styles.mark} aria-hidden="true">
          CA
        </span>
        <span className={styles.wordmark}>Class Arcade</span>
      </Link>

      <div className={styles.spacer} />
      <LanguageToggle />
      <ThemeToggle />
    </header>
  );
}
