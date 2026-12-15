import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Der Docker-Runner startet nur server.js, nicht die ganze Node-Umgebung.
  output: "standalone",
  // In Staging entfernt Caddy das /api Praefix. Lokal ohne Caddy uebernimmt
  // Next diese Rolle, damit der Browser ueberall /api/... aufrufen kann.
  async rewrites() {
    const backend = process.env.BACKEND_URL ?? "http://localhost:8000";
    return [{ source: "/api/:path*", destination: `${backend}/:path*` }];
  },
};

export default nextConfig;
