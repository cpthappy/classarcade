import type { Locale } from "./i18n/locale";
import { translate } from "./i18n/translate";

export function formatPoints(points: number, locale: Locale = "de"): string {
  return translate(locale, "common.points", { count: points });
}
