import type { ButtonHTMLAttributes } from "react";

import styles from "./button.module.css";

type Variant = "primary" | "ghost" | "soft" | "danger";

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant;
};

export function Button({ variant = "ghost", className, type = "button", ...props }: ButtonProps) {
  const classes = [styles.btn, styles[variant], className].filter(Boolean).join(" ");

  return <button type={type} className={classes} {...props} />;
}
