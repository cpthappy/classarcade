"use client";

import { useI18n } from "@/lib/i18n/context";

import styles from "./count-picker.module.css";

type CountPickerProps = {
  label: string;
  value: number;
  min?: number;
  max?: number;
  onChange: (value: number) => void;
};

export function CountPicker({ label, value, min = 1, max = 10, onChange }: CountPickerProps) {
  const { t } = useI18n();

  return (
    <fieldset className={styles.fieldset}>
      <legend className={styles.label}>{label}</legend>
      <div className={styles.control}>
        <button
          type="button"
          className={styles.step}
          onClick={() => onChange(Math.max(min, value - 1))}
          disabled={value <= min}
          aria-label={t("countPicker.fewer")}
        >
          −
        </button>
        <span className={styles.value} aria-live="polite">
          {t("common.questions", { count: value })}
        </span>
        <button
          type="button"
          className={styles.step}
          onClick={() => onChange(Math.min(max, value + 1))}
          disabled={value >= max}
          aria-label={t("countPicker.more")}
        >
          +
        </button>
      </div>
    </fieldset>
  );
}
