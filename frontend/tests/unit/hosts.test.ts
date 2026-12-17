import { afterEach, describe, expect, it, vi } from "vitest";

import {
  DEFAULT_JOIN_URL,
  isJoinHost,
  isPlayHost,
  joinBaseUrl,
  PLAY_URL,
  teacherBaseUrl,
} from "@/lib/hosts";

describe("hosts", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("erkennt die beiden Hosts", () => {
    expect(isPlayHost("playclassarcade.com")).toBe(true);
    expect(isPlayHost("PLAYCLASSARCADE.COM")).toBe(true);
    expect(isPlayHost("joinclassarcade.com")).toBe(false);

    expect(isJoinHost("joinclassarcade.com")).toBe(true);
    expect(isJoinHost("playclassarcade.com")).toBe(false);
  });

  it("joinBaseUrl zeigt auf die Join Domain", () => {
    expect(joinBaseUrl("https://playclassarcade.com")).toBe(DEFAULT_JOIN_URL);
    expect(joinBaseUrl("https://joinclassarcade.com")).toBe(
      "https://joinclassarcade.com",
    );
    expect(joinBaseUrl("http://localhost:3000")).toBe("http://localhost:3000");
    expect(joinBaseUrl("http://localhost:3000/")).toBe("http://localhost:3000");
  });

  it("teacherBaseUrl bleibt auf der Lehrkraft Domain", () => {
    expect(teacherBaseUrl("https://joinclassarcade.com")).toBe(PLAY_URL);
    expect(teacherBaseUrl("https://playclassarcade.com")).toBe(
      "https://playclassarcade.com",
    );
    expect(teacherBaseUrl("http://localhost:3000")).toBe("http://localhost:3000");
  });

  it("nutzt NEXT_PUBLIC_JOIN_URL wenn gesetzt", () => {
    vi.stubEnv("NEXT_PUBLIC_JOIN_URL", "https://join.example.org/");

    expect(joinBaseUrl("https://playclassarcade.com")).toBe(
      "https://join.example.org",
    );
    expect(joinBaseUrl("http://localhost:3000")).toBe("https://join.example.org");
    expect(isJoinHost("join.example.org")).toBe(true);
    expect(teacherBaseUrl("https://join.example.org")).toBe(PLAY_URL);
  });
});
