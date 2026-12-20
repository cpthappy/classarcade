"use client";

import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { useI18n } from "@/lib/i18n/context";

import { AppSidebar } from "./app-sidebar";
import { AppTopbar } from "./app-topbar";

import styles from "./app-shell.module.css";

const SIDEBAR_KEY = "classarcade.sidebar";

type AppShellProps = {
  children: ReactNode;
};

export function AppShell({ children }: AppShellProps) {
  const pathname = usePathname();
  const { t } = useI18n();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [isMobile, setIsMobile] = useState(false);

  useEffect(() => {
    setCollapsed(localStorage.getItem(SIDEBAR_KEY) === "collapsed");

    const media = window.matchMedia("(max-width: 860px)");
    setIsMobile(media.matches);

    function onChange(event: MediaQueryListEvent) {
      setIsMobile(event.matches);
      if (!event.matches) {
        setMobileOpen(false);
      }
    }

    media.addEventListener("change", onChange);
    return () => media.removeEventListener("change", onChange);
  }, []);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!mobileOpen) {
      return;
    }

    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setMobileOpen(false);
      }
    }

    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [mobileOpen]);

  function toggleMenu() {
    if (isMobile) {
      setMobileOpen((open) => !open);
      return;
    }

    const next = !collapsed;
    setCollapsed(next);
    localStorage.setItem(SIDEBAR_KEY, next ? "collapsed" : "open");
  }

  // Die Spieleransicht bringt ihre eigene, schmale Hülle mit. Keine Seitenleiste,
  // kein Klassenrahmen: der Link ist das Token, mehr braucht die Klasse nicht.
  if (pathname?.startsWith("/play")) {
    return <>{children}</>;
  }

  return (
    <div className={styles.shell}>
      <div className={styles.frame}>
        <AppTopbar expanded={isMobile ? mobileOpen : !collapsed} onToggle={toggleMenu} />
        {mobileOpen ? (
          <button
            type="button"
            className={styles.backdrop}
            aria-label={t("nav.closeNavigation")}
            onClick={() => setMobileOpen(false)}
          />
        ) : null}
        <div className={styles.body}>
          <AppSidebar collapsed={collapsed} mobileOpen={mobileOpen} />
          <main className={styles.main}>{children}</main>
        </div>
      </div>
    </div>
  );
}
