import Link from "next/link";

import { IconMenu } from "./icons";
import { ThemeToggle } from "./theme-toggle";

import styles from "./app-topbar.module.css";

type AppTopbarProps = {
  expanded: boolean;
  onToggle: () => void;
};

export function AppTopbar({ expanded, onToggle }: AppTopbarProps) {
  return (
    <header className={styles.bar}>
      <button
        type="button"
        className={styles.menu}
        onClick={onToggle}
        aria-expanded={expanded}
        aria-controls="app-sidebar"
        aria-label={expanded ? "Navigation schließen" : "Navigation öffnen"}
      >
        <IconMenu />
      </button>

      <Link href="/" className={styles.brand} aria-label="Class Arcade, Startseite">
        <span className={styles.mark} aria-hidden="true">
          CA
        </span>
        <span className={styles.wordmark}>Class Arcade</span>
      </Link>

      <div className={styles.spacer} />
      <ThemeToggle />
    </header>
  );
}
