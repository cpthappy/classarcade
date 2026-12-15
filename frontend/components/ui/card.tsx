import type { ReactNode } from "react";

import styles from "./card.module.css";

type CardProps = {
  children: ReactNode;
  className?: string;
};

export function Card({ children, className }: CardProps) {
  const classes = [styles.card, className].filter(Boolean).join(" ");

  return <div className={classes}>{children}</div>;
}
