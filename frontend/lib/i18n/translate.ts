import { intlLocale, type Locale } from "./locale";
import { de, type TranslationKey } from "./messages/de";
import { en } from "./messages/en";

export type TranslationParams = Record<string, string | number>;

type PluralSuffix = "zero" | "one" | "other";
type PluralBase<T extends string> = T extends `${infer Base}_${PluralSuffix}`
  ? Base
  : never;

export type PluralKey = PluralBase<keyof typeof de & string>;
export type MessageKey = TranslationKey | PluralKey;

const PLURAL_SUFFIXES: readonly PluralSuffix[] = ["zero", "one", "other"];

function resolveKey(
  locale: Locale,
  key: MessageKey,
  params: TranslationParams | undefined,
): string {
  const candidate = String(key);
  if (typeof params?.count !== "number") {
    return candidate;
  }

  const count = params.count;
  const rules = new Intl.PluralRules(intlLocale(locale));
  const rule = rules.select(count);
  const choices = [
    count === 0 ? `${candidate}_zero` : null,
    `${candidate}_${rule}`,
    `${candidate}_other`,
  ].filter((value): value is string => value !== null);

  for (const choice of choices) {
    if (choice in de || choice in en) {
      return choice;
    }
  }
  return candidate;
}

export function translate(
  locale: Locale,
  key: MessageKey,
  params?: TranslationParams,
): string {
  const resolved = resolveKey(locale, key, params);
  const messages = locale === "en" ? en : de;
  const value =
    (messages as Record<string, string | undefined>)[resolved] ??
    (de as Record<string, string | undefined>)[resolved];

  if (value === undefined) {
    if (process.env.NODE_ENV !== "production") {
      console.warn(`[i18n] Missing translation key: ${resolved}`);
      return `[[${resolved}]]`;
    }
    return resolved;
  }

  if (!params) {
    return value;
  }

  return value.replace(/\{(\w+)\}/g, (whole, name: string) => {
    const replacement = params[name];
    return replacement === undefined ? whole : String(replacement);
  });
}
