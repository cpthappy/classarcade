"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { useI18n } from "@/lib/i18n/context";
import { MODES, type ModeId } from "@/lib/modes";

import {
  IconDoor,
  IconExam,
  IconHomework,
  IconLayers,
  IconQuiz,
  IconStack,
} from "./icons";

import styles from "./app-sidebar.module.css";

const MODE_ICONS: Record<ModeId, typeof IconQuiz> = {
  quiz: IconQuiz,
  probeklausuren: IconExam,
  hausaufgaben: IconHomework,
};

type AppSidebarProps = {
  collapsed: boolean;
  mobileOpen: boolean;
};

export function AppSidebar({ collapsed, mobileOpen }: AppSidebarProps) {
  const pathname = usePathname();
  const { t } = useI18n();

  return (
    <aside
      id="app-sidebar"
      className={`${styles.sidebar} ${collapsed ? styles.collapsed : ""} ${
        mobileOpen ? styles.open : ""
      }`}
    >
      <nav className={styles.nav} aria-label={t("nav.mainNavigation")}>
        <span className={styles.groupLabel}>{t("nav.area")}</span>
        {MODES.map((mode) => {
          const Icon = MODE_ICONS[mode.id];
          const active = pathname === mode.href;
          const name = t(mode.nameKey);

          if (!mode.available) {
            return (
              <span
                key={mode.id}
                className={styles.item}
                aria-disabled="true"
                title={t("nav.inPreparation", { name })}
              >
                <span className={styles.icon}>
                  <Icon />
                </span>
                <span className={styles.itemText}>
                  <span className={styles.itemName}>{name}</span>
                  <span className={styles.itemDescription}>
                    {t("nav.inPreparationDescription")}
                  </span>
                </span>
                <span className={styles.badge}>{t("nav.soon")}</span>
              </span>
            );
          }

          return (
            <Link
              key={mode.id}
              href={mode.href}
              className={styles.item}
              aria-current={active ? "page" : undefined}
              aria-label={name}
              title={name}
            >
              <span className={styles.icon}>
                <Icon />
              </span>
              <span className={styles.itemText}>
                <span className={styles.itemName}>{name}</span>
                <span className={styles.itemDescription}>
                  {t(mode.descriptionKey)}
                </span>
              </span>
            </Link>
          );
        })}

        <span
          className={styles.item}
          aria-disabled="true"
          title={t("nav.inPreparation", { name: t("nav.escapeRoom") })}
        >
          <span className={styles.icon}>
            <IconDoor />
          </span>
          <span className={styles.itemText}>
            <span className={styles.itemName}>{t("nav.escapeRoom")}</span>
            <span className={styles.itemDescription}>
              {t("nav.inPreparationDescription")}
            </span>
          </span>
          <span className={styles.badge}>{t("nav.soon")}</span>
        </span>

        <span className={styles.groupLabel}>{t("nav.library")}</span>
        <Link
          href="/meine-spiele"
          className={styles.item}
          aria-current={pathname === "/meine-spiele" ? "page" : undefined}
          aria-label={t("nav.myGames")}
          title={t("nav.myGames")}
        >
          <span className={styles.icon}>
            <IconStack />
          </span>
          <span className={styles.itemText}>
            <span className={styles.itemName}>{t("nav.myGames")}</span>
            <span className={styles.itemDescription}>
              {t("nav.myGamesDescription")}
            </span>
          </span>
        </Link>
        <Link
          href="/vorlagen"
          className={styles.item}
          aria-current={pathname === "/vorlagen" ? "page" : undefined}
          aria-label={t("nav.templates")}
          title={t("nav.templates")}
        >
          <span className={styles.icon}>
            <IconLayers />
          </span>
          <span className={styles.itemText}>
            <span className={styles.itemName}>{t("nav.templates")}</span>
            <span className={styles.itemDescription}>
              {t("nav.templatesDescription")}
            </span>
          </span>
        </Link>
      </nav>
    </aside>
  );
}
