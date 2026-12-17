import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { RichText, safeUrl } from "@/components/content/rich-text";

describe("safeUrl", () => {
  it("blockt javascript und Mischformen mit Steuerzeichen", () => {
    expect(safeUrl("javascript:alert(1)")).toBe("");
    expect(safeUrl("java\tscript:alert(1)")).toBe("");
    expect(safeUrl("java\nscript:alert(1)")).toBe("");
    expect(safeUrl(" \u0001javascript:alert(1)")).toBe("");
    expect(safeUrl("data:text/html,<script>alert(1)</script>")).toBe("");
    expect(safeUrl("vbscript:msgbox(1)")).toBe("");
  });

  it("blockt Protokoll relative Ziele und Backslash Umwege", () => {
    expect(safeUrl("//evil.example/pfad")).toBe("");
    expect(safeUrl("\\\\evil.example/pfad")).toBe("");
    expect(safeUrl("\\\\evil.example")).toBe("");
  });

  it("erlaubt http, https, mailto, tel und relative Pfade", () => {
    expect(safeUrl("https://example.org/a?b=1")).toBe("https://example.org/a?b=1");
    expect(safeUrl("http://example.org")).toBe("http://example.org");
    expect(safeUrl("mailto:test@example.org")).toBe("mailto:test@example.org");
    expect(safeUrl("tel:+4912345")).toBe("tel:+4912345");
    expect(safeUrl("/pfad#anker")).toBe("/pfad#anker");
    expect(safeUrl("#anker")).toBe("#anker");
    expect(safeUrl("./pfad")).toBe("./pfad");
    expect(safeUrl("../pfad")).toBe("../pfad");
  });
});

describe("RichText", () => {
  it("rendert plain als Text ohne Markdown", () => {
    render(<RichText text={"**fett** $x^2$"} format="plain" />);

    expect(screen.getByText("**fett** $x^2$")).toBeInTheDocument();
  });

  it("setzt nur erlaubte Ziele als href", () => {
    render(<RichText text={"[a](javascript:alert(1)) [b](https://example.org)"} />);

    const blocked = Array.from(document.querySelectorAll("a")).find(
      (link) => link.textContent === "a",
    );
    expect(blocked?.getAttribute("href") || "").toBe("");
    expect(screen.getByRole("link", { name: "b" })).toHaveAttribute(
      "href",
      "https://example.org",
    );
  });

  it("laedt keine Bilder und zeigt nur den Alternativtext", () => {
    render(<RichText text={"![Ein Diagramm](https://example.org/bild.png)"} />);

    expect(screen.getByText("Ein Diagramm")).toBeInTheDocument();
    expect(document.querySelector("img")).toBeNull();
  });
});
