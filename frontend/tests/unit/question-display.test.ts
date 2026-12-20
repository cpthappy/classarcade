import { describe, expect, it } from "vitest";

import {
  clozeSegments,
  fillCloze,
  formatDecimal,
  formatPercent,
  normalizeQuestionType,
  questionTypeLabel,
} from "@/lib/question-display";

describe("question-display", () => {
  it("nennt alle Fragetypen auf Deutsch", () => {
    expect(questionTypeLabel("single_choice")).toBe("Eine Antwort");
    expect(questionTypeLabel("multi_select")).toBe("Mehrfachauswahl");
    expect(questionTypeLabel("ordering")).toBe("Sortieren");
    expect(questionTypeLabel("anagram")).toBe("Anagramm");
    expect(questionTypeLabel("true_false")).toBe("Richtig oder falsch");
    expect(questionTypeLabel("cloze")).toBe("Lückentext");
    expect(questionTypeLabel("short_answer")).toBe("Kurzantwort");
    expect(questionTypeLabel("numeric")).toBe("Zahl");
    expect(questionTypeLabel("hotspot")).toBe("Hotspot");
  });

  it("nennt die Fragetypen auf Englisch", () => {
    expect(questionTypeLabel("single_choice", "en")).toBe("Single choice");
    expect(questionTypeLabel("multi_select", "en")).toBe("Multiple select");
    expect(questionTypeLabel("true_false", "en")).toBe("True or false");
    expect(questionTypeLabel("cloze", "en")).toBe("Fill in the blanks");
    expect(questionTypeLabel("numeric", "en")).toBe("Number");
  });

  it("formatiert Zahlen und Prozente je Sprache", () => {
    expect(formatDecimal(3.5, 1, "de")).toBe("3,5");
    expect(formatDecimal(3.5, 1, "en")).toBe("3.5");
    expect(formatPercent(0.5, 0, "de")).toBe("50 %");
    expect(formatPercent(0.5, 0, "en")).toBe("50%");
  });

  it("fällt bei unbekanntem Typ auf eine Antwort zurück", () => {
    expect(normalizeQuestionType(null)).toBe("single_choice");
    expect(normalizeQuestionType("unbekannt")).toBe("single_choice");
  });

  it("zerlegt Lückentext in Text und Lücken", () => {
    expect(clozeSegments("Pflanzen nehmen {{1}} auf und geben {{2}} ab.")).toEqual([
      { kind: "text", text: "Pflanzen nehmen " },
      { kind: "blank", number: 1 },
      { kind: "text", text: " auf und geben " },
      { kind: "blank", number: 2 },
      { kind: "text", text: " ab." },
    ]);
  });

  it("füllt Lücken mit den gewählten Optionen", () => {
    expect(
      fillCloze("Pflanzen nehmen {{1}} auf und geben {{2}} ab.", [
        "Wasser",
        "Sauerstoff",
      ]),
    ).toBe("Pflanzen nehmen Wasser auf und geben Sauerstoff ab.");
  });

  it("lässt den Platzhalter stehen, wenn eine Auswahl fehlt", () => {
    expect(fillCloze("Pflanzen nehmen {{1}} auf.", [])).toBe(
      "Pflanzen nehmen {{1}} auf.",
    );
  });
});
