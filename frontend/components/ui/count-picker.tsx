"use client";

import styles from "./count-picker.module.css";

type CountPickerProps = {
  label: string;
  value: number;
  min?: number;
  max?: number;
  onChange: (value: number) => void;
};

export function CountPicker({ label, value, min = 1, max = 10, onChange }: CountPickerProps) {
  return (
    <fieldset className={styles.fieldset}>
      <legend className={styles.label}>{label}</legend>
      <div className={styles.control}>
        <button
          type="button"
          className={styles.step}
          onClick={() => onChange(Math.max(min, value - 1))}
          disabled={value <= min}
          aria-label="Eine Frage weniger"
        >
          −
        </button>
        <span className={styles.value} aria-live="polite">
          {value} {value === 1 ? "Frage" : "Fragen"}
        </span>
        <button
          type="button"
          className={styles.step}
          onClick={() => onChange(Math.min(max, value + 1))}
          disabled={value >= max}
          aria-label="Eine Frage mehr"
        >
          +
        </button>
      </div>
    </fieldset>
  );
}
