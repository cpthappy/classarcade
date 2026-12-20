import type { ButtonHTMLAttributes } from "react";

import styles from "./button.module.css";

type Variant = "primary" | "ghost" | "soft" | "danger";

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant;
  loading?: boolean;
};

export function Button({
  variant = "ghost",
  loading = false,
  className,
  type = "button",
  children,
  ...props
}: ButtonProps) {
  const classes = [styles.btn, styles[variant], className].filter(Boolean).join(" ");

  return (
    <button type={type} className={classes} {...props} aria-busy={loading || undefined}>
      {loading ? <span className={styles.spinner} aria-hidden="true" /> : null}
      {children}
    </button>
  );
}
