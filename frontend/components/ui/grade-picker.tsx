"use client";

import styles from "./grade-picker.module.css";

type GradePickerProps = {
  id: string;
  label: string;
  options: string[];
  value: string;
  onChange: (value: string) => void;
};

export function GradePicker({ id, label, options, value, onChange }: GradePickerProps) {
  return (
    <fieldset className={styles.fieldset}>
      <legend className={styles.label}>{label}</legend>
      <div className={styles.track}>
        {options.map((option) => (
          <label key={option} className={styles.option}>
            <input
              className={styles.radio}
              type="radio"
              name={id}
              value={option}
              checked={value === option}
              onChange={() => onChange(option)}
            />
            <span className={styles.box}>{option}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}
