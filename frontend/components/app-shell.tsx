"use client";

import { useEffect, useState, type ReactNode } from "react";

import { AppSidebar } from "./app-sidebar";
import { AppTopbar } from "./app-topbar";

import styles from "./app-shell.module.css";

const SIDEBAR_KEY = "classarcade.sidebar";

type AppShellProps = {
  children: ReactNode;
};

export function AppShell({ children }: AppShellProps) {
  const [collapsed, setCollapsed] = useState(false);

  useEffect(() => {
    setCollapsed(localStorage.getItem(SIDEBAR_KEY) === "collapsed");
  }, []);

  function toggle() {
    const next = !collapsed;
    setCollapsed(next);
    localStorage.setItem(SIDEBAR_KEY, next ? "collapsed" : "open");
  }

  return (
    <div className={styles.shell}>
      <div className={styles.frame}>
        <AppTopbar collapsed={collapsed} onToggle={toggle} />
        <div className={styles.body}>
          <AppSidebar collapsed={collapsed} />
          <main className={styles.main}>{children}</main>
        </div>
      </div>
    </div>
  );
}
