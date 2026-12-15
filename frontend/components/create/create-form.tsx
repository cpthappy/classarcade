"use client";

import { useState } from "react";

import { GradePicker } from "@/components/ui/grade-picker";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import type { Mode } from "@/lib/modes";

import styles from "./create-form.module.css";

const GRADES = ["5", "6", "7", "8", "9", "10", "11", "12", "13"];

type CreateFormProps = {
  mode: Mode;
};

export function CreateForm({ mode }: CreateFormProps) {
  const [topic, setTopic] = useState("");
  const [grade, setGrade] = useState("7");

  return (
    <div className={styles.layout}>
      <Card>
        <form className={styles.form}>
          <Input
            id="topic"
            label="Thema"
            value={topic}
            onChange={(event) => setTopic(event.target.value)}
            placeholder="z. B. Photosynthese"
            maxLength={200}
            autoComplete="off"
          />

          <GradePicker
            id="grade"
            label="Klassenstufe"
            options={GRADES}
            value={grade}
            onChange={setGrade}
          />

          <div className={styles.actions}>
            <Button variant="primary" type="submit" disabled>
              Spiel erzeugen
            </Button>
            <span className={styles.hint}>Der Generator ist noch nicht angeschlossen.</span>
          </div>

          <p className={styles.info} role="status">
            Die Generierung kommt mit M2. Bis dahin zeigt diese Seite den Ablauf, erzeugt aber
            noch kein Spiel.
          </p>
        </form>
      </Card>

      <Card className={styles.aside}>
        <h2 className={styles.asideTitle}>{mode.name}</h2>
        <p className={styles.asideText}>{mode.detail}</p>
        <div className={styles.example}>
          <span className={styles.label}>Beispielthema</span>
          <p className={styles.exampleTopic}>Photosynthese</p>
        </div>
      </Card>
    </div>
  );
}
