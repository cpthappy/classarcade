"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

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

  return (
    <aside
      id="app-sidebar"
      className={`${styles.sidebar} ${collapsed ? styles.collapsed : ""} ${
        mobileOpen ? styles.open : ""
      }`}
    >
      <nav className={styles.nav} aria-label="Hauptnavigation">
        <span className={styles.groupLabel}>Bereich</span>
        {MODES.map((mode) => {
          const Icon = MODE_ICONS[mode.id];
          const active = pathname === mode.href;

          if (!mode.available) {
            return (
              <span
                key={mode.id}
                className={styles.item}
                aria-disabled="true"
                title={`${mode.name}, in Vorbereitung`}
              >
                <span className={styles.icon}>
                  <Icon />
                </span>
                <span className={styles.itemText}>
                  <span className={styles.itemName}>{mode.name}</span>
                  <span className={styles.itemDescription}>In Vorbereitung.</span>
                </span>
                <span className={styles.badge}>Bald</span>
              </span>
            );
          }

          return (
            <Link
              key={mode.id}
              href={mode.href}
              className={styles.item}
              aria-current={active ? "page" : undefined}
              aria-label={mode.name}
              title={mode.name}
            >
              <span className={styles.icon}>
                <Icon />
              </span>
              <span className={styles.itemText}>
                <span className={styles.itemName}>{mode.name}</span>
                <span className={styles.itemDescription}>{mode.description}</span>
              </span>
            </Link>
          );
        })}

        <span
          className={styles.item}
          aria-disabled="true"
          title="Escape Room, in Vorbereitung"
        >
          <span className={styles.icon}>
            <IconDoor />
          </span>
          <span className={styles.itemText}>
            <span className={styles.itemName}>Escape Room</span>
            <span className={styles.itemDescription}>In Vorbereitung.</span>
          </span>
          <span className={styles.badge}>Bald</span>
        </span>

        <span className={styles.groupLabel}>Bibliothek</span>
        <Link
          href="/meine-spiele"
          className={styles.item}
          aria-current={pathname === "/meine-spiele" ? "page" : undefined}
          aria-label="Meine Spiele"
          title="Meine Spiele"
        >
          <span className={styles.icon}>
            <IconStack />
          </span>
          <span className={styles.itemText}>
            <span className={styles.itemName}>Meine Spiele</span>
            <span className={styles.itemDescription}>Erstellte Spiele auf diesem Gerät.</span>
          </span>
        </Link>
        <Link
          href="/vorlagen"
          className={styles.item}
          aria-current={pathname === "/vorlagen" ? "page" : undefined}
          aria-label="Vorlagen"
          title="Vorlagen"
        >
          <span className={styles.icon}>
            <IconLayers />
          </span>
          <span className={styles.itemText}>
            <span className={styles.itemName}>Vorlagen</span>
            <span className={styles.itemDescription}>Fertige Quiz zum Nutzen.</span>
          </span>
        </Link>
      </nav>
    </aside>
  );
}
