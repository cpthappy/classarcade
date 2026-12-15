"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import styles from "./app-nav.module.css";

const LINKS = [{ href: "/create", label: "Erstellen" }];

export function AppNav() {
  const pathname = usePathname();

  return (
    <nav className={styles.nav} aria-label="Hauptnavigation">
      {LINKS.map((link) => {
        const active = pathname === link.href || pathname.startsWith(`${link.href}/`);

        return (
          <Link
            key={link.href}
            href={link.href}
            className={styles.link}
            aria-current={active ? "page" : undefined}
          >
            {link.label}
          </Link>
        );
      })}
    </nav>
  );
}
