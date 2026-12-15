import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: "Class Arcade",
  description: "Ein Thema rein, ein Spiel raus.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="de">
      <body>{children}</body>
    </html>
  );
}
