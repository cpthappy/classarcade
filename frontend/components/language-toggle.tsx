"use client";

import { useI18n } from "@/lib/i18n/context";

import styles from "./language-toggle.module.css";

export function LanguageToggle() {
  const { locale, setLocale, t } = useI18n();
  const next = locale === "de" ? "en" : "de";
  const currentName = t(locale === "de" ? "language.de" : "language.en");
  const targetName = t(next === "de" ? "language.de" : "language.en");
  const aria = t("header.languageSwitch", {
    current: currentName,
    target: targetName,
  });
  const title = t("header.languageSwitchTitle", { target: targetName });

  return (
    <button
      type="button"
      className={styles.toggle}
      onClick={() => setLocale(next)}
      aria-label={aria}
      title={title}
    >
      {locale.toUpperCase()}
    </button>
  );
}
