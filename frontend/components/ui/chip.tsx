import type { ButtonHTMLAttributes } from "react";

import styles from "./chip.module.css";

type ChipProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  selected?: boolean;
};

export function Chip({ selected = false, className, type = "button", ...props }: ChipProps) {
  const classes = [styles.chip, className].filter(Boolean).join(" ");

  return <button type={type} className={classes} aria-pressed={selected} {...props} />;
}
