import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Der Docker-Runner startet nur server.js, nicht die ganze Node-Umgebung.
  output: "standalone",
};

export default nextConfig;
