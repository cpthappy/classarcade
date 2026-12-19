export function sameNumberOrder(
  left: readonly (number | null)[] | null | undefined,
  right: readonly (number | null)[] | null | undefined,
): boolean {
  if (!left || !right || left.length !== right.length) {
    return false;
  }
  return left.every((value, index) => value === right[index]);
}

export function saveAnswerLabel(isSaved: boolean, hasSaved: boolean): string {
  if (isSaved) {
    return "Gespeichert";
  }
  return hasSaved ? "Änderung speichern" : "Antwort speichern";
}
