import type { ButtonHTMLAttributes } from "react";

import styles from "./button.module.css";

type Variant = "primary" | "ghost" | "soft" | "danger";

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant;
  loading?: boolean;
  loadingLabel?: string;
};

export function Button({
  variant = "ghost",
  loading = false,
  loadingLabel,
  className,
  type = "button",
  children,
  ...props
}: ButtonProps) {
  const classes = [styles.btn, styles[variant], className].filter(Boolean).join(" ");

  return (
    <button type={type} className={classes} {...props} aria-busy={loading || undefined}>
      {children}
      {loading && loadingLabel ? (
        <span className={styles.loadingLabel}>{loadingLabel}</span>
      ) : null}
    </button>
  );
}
