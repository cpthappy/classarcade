"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { ThemeSwitch } from "./theme-switch";

import styles from "./app-sidebar.module.css";

type ModeItem = {
  href: string;
  name: string;
  description: string;
  available: boolean;
};

const MODES: ModeItem[] = [
  {
    href: "/create",
    name: "Quiz",
    description: "Fünf Fragen, Mehrfachauswahl.",
    available: true,
  },
  {
    href: "/create?mode=klausur",
    name: "Klausurtrainer",
    description: "Mehr Fragen, Rückmeldung am Ende.",
    available: false,
  },
  {
    href: "/create?mode=hausaufgaben",
    name: "Hausaufgaben",
    description: "Kurze Einheit, sofortige Rückmeldung.",
    available: false,
  },
];

export function AppSidebar() {
  const pathname = usePathname();

  return (
    <aside className={styles.sidebar}>
      <Link href="/" className={styles.brand} aria-label="Class Arcade, Startseite">
        <span className={styles.mark} aria-hidden="true">
          CA
        </span>
        <span className={styles.wordmark}>Class Arcade</span>
      </Link>

      <nav className={styles.nav} aria-label="Modus">
        <span className={styles.groupLabel}>Modus</span>
        {MODES.map((mode) => {
          if (!mode.available) {
            return (
              <span key={mode.name} className={styles.item} aria-disabled="true">
                <span className={styles.itemTop}>
                  <span className={styles.itemName}>{mode.name}</span>
                  <span className={styles.soon}>Später</span>
                </span>
                <span className={styles.itemDescription}>{mode.description}</span>
              </span>
            );
          }

          const active = pathname === mode.href;

          return (
            <Link
              key={mode.name}
              href={mode.href}
              className={styles.item}
              aria-current={active ? "page" : undefined}
            >
              <span className={styles.itemTop}>
                <span className={styles.itemName}>{mode.name}</span>
              </span>
              <span className={styles.itemDescription}>{mode.description}</span>
            </Link>
          );
        })}
      </nav>

      <div className={styles.footer}>
        <ThemeSwitch />
      </div>
    </aside>
  );
}
