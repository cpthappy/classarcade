export type Theme = "auto" | "light" | "dark";

export const THEME_STORAGE_KEY = "classarcade.theme";

export const THEME_LABELS: { value: Theme; label: string }[] = [
  { value: "auto", label: "Auto" },
  { value: "light", label: "Hell" },
  { value: "dark", label: "Dunkel" },
];
