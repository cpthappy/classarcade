import type { Metadata } from "next";
import { Inter, Manrope } from "next/font/google";

import { AppShell } from "@/components/app-shell";
import { I18nProvider } from "@/lib/i18n/context";
import { LOCALE_STORAGE_KEY } from "@/lib/i18n/locale";
import { getServerLocale } from "@/lib/i18n/server";
import { translate } from "@/lib/i18n/translate";
import { THEME_STORAGE_KEY } from "@/lib/theme";

import "katex/dist/katex.min.css";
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
const bootScript = `(function(){try{var t=localStorage.getItem(${JSON.stringify(
  THEME_STORAGE_KEY,
)});if(t==="light"||t==="dark"){document.documentElement.dataset.theme=t}var l=localStorage.getItem(${JSON.stringify(
  LOCALE_STORAGE_KEY,
)});if(l==="de"||l==="en"){document.documentElement.lang=l}}catch(e){}})();`;

export async function generateMetadata(): Promise<Metadata> {
  const locale = await getServerLocale();
  return {
    title: "Class Arcade",
    description: translate(locale, "meta.description"),
  };
}

export default async function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const locale = await getServerLocale();

  return (
    <html
      lang={locale}
      className={`${manrope.variable} ${inter.variable}`}
      // Das Vorabskript setzt data-theme und lang vor der Hydration, das ist gewollt.
      suppressHydrationWarning
    >
      <body>
        <script dangerouslySetInnerHTML={{ __html: bootScript }} />
        <I18nProvider initialLocale={locale}>
          <AppShell>{children}</AppShell>
        </I18nProvider>
      </body>
    </html>
  );
}
