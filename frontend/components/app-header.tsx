import Link from "next/link";

import { AppNav } from "./app-nav";
import { ThemeSwitch } from "./theme-switch";

import styles from "./app-header.module.css";

export function AppHeader() {
  return (
    <header className={styles.bar}>
      <Link href="/" className={styles.brand} aria-label="Class Arcade, Startseite">
        <span className={styles.mark} aria-hidden="true">
          CA
        </span>
        <span className={styles.wordmark}>Class Arcade</span>
      </Link>
      <AppNav />
      <ThemeSwitch />
    </header>
  );
}
