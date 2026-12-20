export type Theme = "auto" | "light" | "dark";

export const THEME_STORAGE_KEY = "classarcade.theme";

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
