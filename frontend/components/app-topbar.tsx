import Link from "next/link";

import { IconMenu } from "./icons";
import { ThemeToggle } from "./theme-toggle";

import styles from "./app-topbar.module.css";

type AppTopbarProps = {
  collapsed: boolean;
  onToggle: () => void;
};

export function AppTopbar({ collapsed, onToggle }: AppTopbarProps) {
  return (
    <header className={styles.bar}>
      <button
        type="button"
        className={styles.menu}
        onClick={onToggle}
        aria-expanded={!collapsed}
        aria-controls="app-sidebar"
        aria-label={collapsed ? "Leiste ausklappen" : "Leiste einklappen"}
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
