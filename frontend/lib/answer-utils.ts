import type { MessageKey } from "./i18n/translate";

export function sameNumberOrder(
  left: readonly (number | null)[] | null | undefined,
  right: readonly (number | null)[] | null | undefined,
): boolean {
  if (!left || !right || left.length !== right.length) {
    return false;
  }
  return left.every((value, index) => value === right[index]);
}

export function saveAnswerLabel(
  isSaved: boolean,
  hasSaved: boolean,
  t: (key: MessageKey) => string,
): string {
  if (isSaved) {
    return t("answer.saved");
  }
  return hasSaved ? t("answer.saveChanges") : t("answer.save");
}

export function pendingAnswerLabel(
  isEnd: boolean,
  t: (key: MessageKey) => string,
): string {
  return t(isEnd ? "feedback.savingAnswer" : "feedback.checkingAnswer");
}
