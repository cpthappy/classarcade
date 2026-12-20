"use client";

import type { ComponentPropsWithoutRef, ReactNode } from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import rehypeKatex from "rehype-katex";
import remarkBreaks from "remark-breaks";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";

import { useI18n } from "@/lib/i18n/context";

import styles from "./rich-text.module.css";

export type RichTextFormat = "markdown" | "plain";

type RichTextProps = {
  text: string;
  format?: RichTextFormat;
  inline?: boolean;
  className?: string;
};

// Steuerzeichen und Leerzeichen entfernen, bevor das Schema geprüft wird.
// Browser normalisieren solche Zeichen in URLs, z. B. "java\tscript:".
const CONTROL_OR_SPACE = /[\u0000- \u007f-\u009f]+/g;
const SCHEME = /^[a-zA-Z][a-zA-Z0-9+.-]*:/;

// Links nur mit harmlosen Zielen zulassen. javascript:, data:, vbscript: und
// Mischformen mit Steuerzeichen werden zu einem leeren Ziel. Protokoll relative
// Ziele und Backslash Umwege werden abgelehnt, relative Pfade bleiben erlaubt.
// Kein rohes HTML aus dem Modell.
export function safeUrl(url: string): string {
  const cleaned = url.replace(CONTROL_OR_SPACE, "");
  if (!cleaned) {
    return "";
  }
  if (cleaned.startsWith("//") || cleaned.includes("\\")) {
    return "";
  }
  if (!SCHEME.test(cleaned)) {
    // Bewusst erlaubte relative Pfade: /pfad, #anker, ./pfad, ../pfad, name.
    return cleaned;
  }
  try {
    const parsed = new URL(cleaned);
    if (["http:", "https:", "mailto:", "tel:"].includes(parsed.protocol)) {
      return cleaned;
    }
  } catch {
    return "";
  }
  return "";
}

function buildComponents(inline: boolean, imageFallback: string): Components {
  const paragraph = inline
    ? ({ children }: ComponentPropsWithoutRef<"span">) => (
        <span className={styles.paragraphInline}>{children}</span>
      )
    : ({ children }: ComponentPropsWithoutRef<"p">) => (
        <p className={styles.paragraph}>{children}</p>
      );

  const unorderedList = inline
    ? ({ children }: { children?: ReactNode }) => (
        <span className={styles.listInline} role="list">
          {children}
        </span>
      )
    : ({ children }: { children?: ReactNode }) => (
        <ul className={styles.list}>{children}</ul>
      );

  const orderedList = inline
    ? ({ children }: { children?: ReactNode }) => (
        <span className={`${styles.listInline} ${styles.orderedInline}`} role="list">
          {children}
        </span>
      )
    : ({ children }: { children?: ReactNode }) => (
        <ol className={`${styles.list} ${styles.orderedList}`}>{children}</ol>
      );

  const listItem = inline
    ? ({ children }: { children?: ReactNode }) => (
        <span className={styles.listItemInline}>{children}</span>
      )
    : ({ children }: { children?: ReactNode }) => (
        <li className={styles.listItem}>{children}</li>
      );

  const heading = inline
    ? ({ children }: { children?: ReactNode }) => (
        <span className={styles.heading}>{children}</span>
      )
    : ({ children }: { children?: ReactNode }) => (
        <p className={styles.heading}>{children}</p>
    );

  return {
    p: paragraph,
    ul: unorderedList,
    ol: orderedList,
    li: listItem,
    h1: heading,
    h2: heading,
    h3: heading,
    h4: heading,
    h5: heading,
    h6: heading,
    a: ({ href, children }) => (
      <a
        href={href}
        className={styles.link}
        target="_blank"
        rel="noopener noreferrer nofollow"
      >
        {children}
      </a>
    ),
    code: ({ className, children }) => (
      <code className={[styles.code, className].filter(Boolean).join(" ")}>{children}</code>
    ),
    pre: ({ children }) => <pre className={styles.pre}>{children}</pre>,
    blockquote: ({ children }) => <blockquote className={styles.blockquote}>{children}</blockquote>,
    table: ({ children }) => (
      <div className={styles.tableWrap}>
        <table className={styles.table}>{children}</table>
      </div>
    ),
    hr: () => <hr className={styles.hr} />,
    // Keine externen Bild Anfragen: statt img nur der Alternativtext.
    img: ({ alt }) => (
      <span className={styles.imageFallback}>{alt || imageFallback}</span>
    ),
  };
}

export function RichText({
  text,
  format = "markdown",
  inline = false,
  className,
}: RichTextProps) {
  const { t } = useI18n();

  if (format === "plain") {
    const classes = [styles.plain, inline ? styles.plainInline : "", className]
      .filter(Boolean)
      .join(" ");
    return <span className={classes}>{text}</span>;
  }

  const classes = [styles.rich, inline ? styles.inline : "", className]
    .filter(Boolean)
    .join(" ");

  const content = (
    <ReactMarkdown
      remarkPlugins={[remarkMath, remarkGfm, remarkBreaks]}
      rehypePlugins={[[rehypeKatex, { throwOnError: false, strict: "ignore" }]]}
      components={buildComponents(inline, t("common.imageFallback"))}
      urlTransform={safeUrl}
    >
      {text}
    </ReactMarkdown>
  );

  return inline ? <span className={classes}>{content}</span> : <div className={classes}>{content}</div>;
}
