import type { MessageKey, TranslationParams } from "./translate";

type Suffix = {
  suffixKey?: MessageKey;
  suffixParams?: TranslationParams;
};

export type LocalText =
  | ({ key: MessageKey; params?: TranslationParams } & Suffix)
  | ({ text: string } & Suffix);

export function resolveLocalText(
  value: LocalText | null | undefined,
  t: (key: MessageKey, params?: TranslationParams) => string,
): string {
  if (!value) {
    return "";
  }
  const base = "key" in value ? t(value.key, value.params) : value.text;
  const suffix = value.suffixKey
    ? ` ${t(value.suffixKey, value.suffixParams)}`
    : "";
  return `${base}${suffix}`;
}
