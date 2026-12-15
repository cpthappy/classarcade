"use client";

import { useEffect, useState } from "react";

import { THEME_LABELS, THEME_STORAGE_KEY, type Theme } from "@/lib/theme";

import styles from "./theme-switch.module.css";

export function ThemeSwitch() {
  const [theme, setTheme] = useState<Theme>("auto");

  // Die Wahl liegt im localStorage und wird vor dem ersten Zeichnen gesetzt.
  // Hier nur nachziehen, damit der gedrueckte Knopf stimmt.
  useEffect(() => {
    const stored = localStorage.getItem(THEME_STORAGE_KEY);
    if (stored === "light" || stored === "dark") {
      setTheme(stored);
    }
  }, []);

  function choose(next: Theme) {
    setTheme(next);
    if (next === "auto") {
      localStorage.removeItem(THEME_STORAGE_KEY);
      delete document.documentElement.dataset.theme;
    } else {
      localStorage.setItem(THEME_STORAGE_KEY, next);
      document.documentElement.dataset.theme = next;
    }
  }

  return (
    <div className={styles.switch} role="group" aria-label="Darstellung">
      {THEME_LABELS.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={theme === option.value}
          onClick={() => choose(option.value)}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}
