export const de = {
  "meta.description": "Ein Thema rein, ein Spiel raus.",

  "language.de": "Deutsch",
  "language.en": "Englisch",
  "language.deNative": "Deutsch",
  "language.enNative": "English",

  "header.languageSwitch": "Sprache: {current}. Umschalten auf {target}.",
  "header.languageSwitchTitle": "Auf {target} umschalten",
  "header.themeAria": "Darstellung: {current}. Umschalten auf {target}.",
  "header.themeTitleToLight": "Zu Hell wechseln",
  "header.themeTitleToDark": "Zu Dunkel wechseln",
  "header.themeLight": "Hell",
  "header.themeDark": "Dunkel",

  "nav.openNavigation": "Navigation öffnen",
  "nav.closeNavigation": "Navigation schließen",
  "nav.brandLabel": "Class Arcade, Startseite",

  "stream.interrupted": "Die Generierung wurde unterbrochen.",

  "common.questions_one": "{count} Frage",
  "common.questions_other": "{count} Fragen",
} as const;

export type TranslationKey = keyof typeof de;
