import type { InputHTMLAttributes } from "react";

import styles from "./input.module.css";

type InputProps = InputHTMLAttributes<HTMLInputElement> & {
  id: string;
  label: string;
  hint?: string;
};

export function Input({ id, label, hint, className, ...props }: InputProps) {
  const classes = [styles.input, className].filter(Boolean).join(" ");

  return (
    <div className={styles.field}>
      <label className={styles.label} htmlFor={id}>
        {label}
      </label>
      <input id={id} className={classes} {...props} />
      {hint ? <p className={styles.hint}>{hint}</p> : null}
    </div>
  );
}
