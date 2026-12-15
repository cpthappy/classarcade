export type Theme = "auto" | "light" | "dark";

export const THEME_STORAGE_KEY = "classarcade.theme";

export const THEME_LABELS: { value: Theme; label: string }[] = [
  { value: "auto", label: "Auto" },
  { value: "light", label: "Hell" },
  { value: "dark", label: "Dunkel" },
];

// Nur im Browser aufrufen.
export function applyTheme(theme: Theme) {
  if (theme === "auto") {
    localStorage.removeItem(THEME_STORAGE_KEY);
    delete document.documentElement.dataset.theme;
  } else {
    localStorage.setItem(THEME_STORAGE_KEY, theme);
    document.documentElement.dataset.theme = theme;
  }
}
