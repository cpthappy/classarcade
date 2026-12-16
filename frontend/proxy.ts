import { NextResponse, type NextRequest } from "next/server";

import {
  isJoinHost,
  isPlayHost,
  joinBaseUrl,
  teacherBaseUrl,
} from "@/lib/hosts";

// Auf der Join Domain sind nur die Spieleransicht und die gemeinsamen Pfade
// erlaubt. Alles andere gehoert zur Lehrkraftansicht.
function isPlayPath(pathname: string): boolean {
  return pathname === "/play" || pathname.startsWith("/play/");
}

const SHARED_PREFIXES = ["/_next", "/api"];
const SHARED_FILES = new Set(["/icon.svg", "/favicon.ico", "/robots.txt"]);

function isShared(pathname: string): boolean {
  return (
    SHARED_PREFIXES.some(
      (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`),
    ) || SHARED_FILES.has(pathname)
  );
}

// Der Host kommt aus dem Host Header, denn Caddy reicht ihn unverändert
// durch. nextUrl.hostname ist im Standalone Server die interne Adresse.
function requestHostname(request: NextRequest): string {
  const host = request.headers.get("host") ?? request.nextUrl.hostname;
  // Port abschneiden, IPv6 Klammern behalten.
  const withoutPort = host.startsWith("[")
    ? host.slice(0, host.indexOf("]") + 1)
    : host.split(":")[0];
  return withoutPort.toLowerCase();
}

function requestOrigin(request: NextRequest): string {
  const host = request.headers.get("host") ?? request.nextUrl.host;
  const forwarded = request.headers.get("x-forwarded-proto");
  const protocol =
    forwarded?.split(",")[0]?.trim() ||
    request.nextUrl.protocol.replace(/:$/, "");
  return `${protocol}://${host}`;
}

export default function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const hostname = requestHostname(request);
  const origin = requestOrigin(request);

  // Join Domain: nur /play/*, alles andere auf die Lehrkraft Domain.
  if (isJoinHost(hostname)) {
    if (isPlayPath(pathname) || isShared(pathname)) {
      return NextResponse.next();
    }

    const target = new URL(`${pathname}${search}`, teacherBaseUrl(origin));
    return NextResponse.redirect(target);
  }

  // Lehrkraft Domain: /play/* lebt auf der Join Domain.
  if (isPlayHost(hostname) && isPlayPath(pathname)) {
    const target = new URL(`${pathname}${search}`, joinBaseUrl(origin));
    return NextResponse.redirect(target);
  }

  return NextResponse.next();
}
