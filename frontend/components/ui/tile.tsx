import type { ReactNode } from "react";

import styles from "./tile.module.css";

type TileProps = {
  label: string;
  value: ReactNode;
  unit?: string;
  note?: string;
};

export function Tile({ label, value, unit, note }: TileProps) {
  return (
    <div className={styles.tile}>
      <div className={styles.label}>{label}</div>
      <div className={styles.value}>
        {value}
        {unit ? <small> {unit}</small> : null}
      </div>
      {note ? <div className={styles.note}>{note}</div> : null}
    </div>
  );
}
