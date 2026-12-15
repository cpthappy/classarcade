import type { Metadata } from "next";
import { Inter, Manrope } from "next/font/google";

import { AppSidebar } from "@/components/app-sidebar";
import { THEME_STORAGE_KEY } from "@/lib/theme";

import styles from "./layout.module.css";
import "./globals.css";

const manrope = Manrope({
  subsets: ["latin"],
  weight: ["500", "600", "700", "800"],
  variable: "--font-manrope",
  display: "swap",
});

const inter = Inter({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-inter",
  display: "swap",
});

// Vor dem ersten Zeichnen setzen, sonst blitzt kurz die falsche Fassung auf.
const themeScript = `(function(){try{var t=localStorage.getItem(${JSON.stringify(
  THEME_STORAGE_KEY,
)});if(t==="light"||t==="dark"){document.documentElement.dataset.theme=t}}catch(e){}})();`;

export const metadata: Metadata = {
  title: "Class Arcade",
  description: "Ein Thema rein, ein Spiel raus.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html
      lang="de"
      className={`${manrope.variable} ${inter.variable}`}
      // Das Vorabskript setzt data-theme vor der Hydration, das ist gewollt.
      suppressHydrationWarning
    >
      <body>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
        <div className={styles.shell}>
          <AppSidebar />
          <main className={styles.main}>{children}</main>
        </div>
      </body>
    </html>
  );
}
