import { describe, expect, it } from "vitest";

import { translate } from "@/lib/i18n/translate";
import { MAX_UPLOAD_BYTES, parseSourceLink } from "@/lib/source-input";

describe("parseSourceLink", () => {
  it("liefert bei leerer Eingabe kein Quelle Objekt", () => {
    expect(parseSourceLink("")).toEqual({ ok: true, value: null });
    expect(parseSourceLink("   ")).toEqual({ ok: true, value: null });
  });

  it("erkennt eine Website und ergänzt https", () => {
    const result = parseSourceLink("de.wikipedia.org/wiki/Photosynthese");

    expect(result).toEqual({
      ok: true,
      value: {
        type: "url",
        url: "https://de.wikipedia.org/wiki/Photosynthese",
      },
    });
  });

  it("erkennt YouTube Links", () => {
    for (const input of [
      "https://www.youtube.com/watch?v=abc123def45",
      "https://youtube.com/watch?v=abc123def45",
      "https://m.youtube.com/watch?v=abc123def45",
      "https://youtu.be/abc123def45",
    ]) {
      const result = parseSourceLink(input);
      expect(result.ok).toBe(true);
      if (result.ok) {
        expect(result.value?.type).toBe("youtube");
      }
    }
  });

  it("lehnt unvollständige Hosts ohne Punkt ab", () => {
    for (const input of ["abc", "localhost", "http://localhost:8000"]) {
      const result = parseSourceLink(input);
      expect(result.ok).toBe(false);
      if (!result.ok) {
        expect(translate("de", result.messageKey)).toContain("vollständigen Link");
        expect(translate("en", result.messageKey)).toContain("full link");
      }
    }
  });

  it("akzeptiert IPv4 und IPv6 Adressen", () => {
    const ipv4 = parseSourceLink("https://8.8.8.8/seite");
    expect(ipv4.ok).toBe(true);
    if (ipv4.ok) {
      expect(ipv4.value?.type).toBe("url");
    }

    const ipv6 = parseSourceLink("https://[2001:4860:4860::8888]/seite");
    expect(ipv6.ok).toBe(true);
  });

  it("lehnt ungültige IPv4 Adressen ab", () => {
    const result = parseSourceLink("https://999.1.1.1/seite");
    expect(result.ok).toBe(false);
  });

  it("lehnt andere Protokolle ab", () => {
    for (const input of ["ftp://example.org/datei", "file:///etc/passwd"]) {
      const result = parseSourceLink(input);
      expect(result.ok).toBe(false);
      if (!result.ok) {
        expect(translate("de", result.messageKey)).toContain("http oder https");
      }
    }
  });

  it("lehnt kaputte Links ab", () => {
    const result = parseSourceLink("http://");
    expect(result.ok).toBe(false);
  });

  it("hat eine Upload Grenze von 5 MB", () => {
    expect(MAX_UPLOAD_BYTES).toBe(5 * 1024 * 1024);
  });
});
