import type { ChangeEventHandler, ReactNode, RefObject } from "react";

import styles from "./file-drop.module.css";

type FileDropProps = {
  inputRef?: RefObject<HTMLInputElement | null>;
  accept: string;
  title: string;
  hint: string;
  disabled?: boolean;
  onChange: ChangeEventHandler<HTMLInputElement>;
  file?: { name: string; sizeLabel: string; action?: ReactNode } | null;
};

export function FileDrop({
  inputRef,
  accept,
  title,
  hint,
  disabled = false,
  onChange,
  file = null,
}: FileDropProps) {
  return (
    <>
      <label className={styles.drop}>
        <input
          ref={inputRef}
          className={styles.fileInput}
          type="file"
          accept={accept}
          onChange={onChange}
          disabled={disabled}
        />
        <span className={styles.dropTitle}>{title}</span>
        <span className={styles.dropHint}>{hint}</span>
      </label>

      {file ? (
        <div className={styles.selectedFile}>
          <span className={styles.fileName}>{file.name}</span>
          <span className={styles.fileSize}>{file.sizeLabel}</span>
          {file.action}
        </div>
      ) : null}
    </>
  );
}
