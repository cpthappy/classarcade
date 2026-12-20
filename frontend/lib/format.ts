import type { Locale } from "./i18n/locale";
import { translate } from "./i18n/translate";
import { formatDecimal } from "./question-display";

export function formatPoints(points: number, locale: Locale = "de"): string {
  return translate(locale, "common.points", { count: points });
}

export function formatTolerance(
  value: number,
  tolerance: number | null,
  locale: Locale = "de",
): string {
  const base = formatDecimal(value, 10, locale);
  return tolerance !== null && tolerance > 0
    ? `${base} ± ${formatDecimal(tolerance, 10, locale)}`
    : base;
}
