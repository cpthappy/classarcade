"use client";

import { useEffect, useState } from "react";

import { applyTheme, THEME_STORAGE_KEY, type Theme } from "@/lib/theme";

import { IconMoon, IconSun } from "./icons";

import styles from "./theme-toggle.module.css";

export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>("auto");
  const [systemDark, setSystemDark] = useState(false);

  useEffect(() => {
    const stored = localStorage.getItem(THEME_STORAGE_KEY);
    if (stored === "light" || stored === "dark") {
      setTheme(stored);
    }

    const media = window.matchMedia("(prefers-color-scheme: dark)");
    setSystemDark(media.matches);

    function onChange(event: MediaQueryListEvent) {
      setSystemDark(event.matches);
    }

    media.addEventListener("change", onChange);
    return () => media.removeEventListener("change", onChange);
  }, []);

  const isDark = theme === "dark" || (theme === "auto" && systemDark);
  const next: Theme = isDark ? "light" : "dark";

  function toggle() {
    setTheme(next);
    applyTheme(next);
  }

  return (
    <button
      type="button"
      className={styles.toggle}
      onClick={toggle}
      aria-label={`Darstellung: ${isDark ? "Dunkel" : "Hell"}. Umschalten auf ${
        next === "dark" ? "Dunkel" : "Hell"
      }.`}
      title={isDark ? "Zu Hell wechseln" : "Zu Dunkel wechseln"}
    >
      {isDark ? <IconMoon /> : <IconSun />}
    </button>
  );
}
