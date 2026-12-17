// @vitest-environment node

import { NextRequest } from "next/server";
import { describe, expect, it } from "vitest";

import proxy from "@/proxy";

function request(path: string, host: string): NextRequest {
  return new NextRequest(`http://${host}${path}`, {
    headers: { host },
  });
}

function isNext(response: Response): boolean {
  return response.headers.get("x-middleware-next") === "1";
}

describe("proxy Host Regeln", () => {
  it("leitet auf der Join Domain alles ausser /play auf play um", () => {
    const response = proxy(request("/create", "joinclassarcade.com"));

    expect(response.status).toBe(307);
    expect(response.headers.get("location")).toBe(
      "https://playclassarcade.com/create",
    );
  });

  it("behaelt Pfad und Query bei der Umleitung", () => {
    const response = proxy(
      request("/results/token123?from=share", "joinclassarcade.com"),
    );

    expect(response.status).toBe(307);
    expect(response.headers.get("location")).toBe(
      "https://playclassarcade.com/results/token123?from=share",
    );
  });

  it("erlaubt /play auf der Join Domain", () => {
    const response = proxy(request("/play/abc", "joinclassarcade.com"));
    expect(isNext(response)).toBe(true);
  });

  it("leitet /play auf der Lehrkraft Domain auf join um", () => {
    const response = proxy(request("/play/abc", "playclassarcade.com"));

    expect(response.status).toBe(307);
    expect(response.headers.get("location")).toBe(
      "https://joinclassarcade.com/play/abc",
    );
  });

  it("laesst die Lehrkraft Domain normal durch", () => {
    const response = proxy(request("/create", "playclassarcade.com"));
    expect(isNext(response)).toBe(true);
  });

  it("laesst gemeinsame Pfade auf der Join Domain durch", () => {
    expect(isNext(proxy(request("/api/health/live", "joinclassarcade.com")))).toBe(
      true,
    );
    expect(isNext(proxy(request("/_next/static/app.js", "joinclassarcade.com")))).toBe(
      true,
    );
    expect(isNext(proxy(request("/icon.svg", "joinclassarcade.com")))).toBe(true);
  });

  it("leitet localhost nicht um", () => {
    expect(isNext(proxy(request("/create", "localhost:3000")))).toBe(true);
    expect(isNext(proxy(request("/play/abc", "localhost:3000")))).toBe(true);
  });
});
