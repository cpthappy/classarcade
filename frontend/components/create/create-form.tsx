"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Chip } from "@/components/ui/chip";
import { Input } from "@/components/ui/input";

import styles from "./create-form.module.css";

const GRADES = ["5", "6", "7", "8", "9"];

type Mode = {
  id: string;
  name: string;
  description: string;
  available: boolean;
};

const MODES: Mode[] = [
  {
    id: "quiz",
    name: "Quiz",
    description: "Fünf Fragen, Mehrfachauswahl.",
    available: true,
  },
  {
    id: "klausur",
    name: "Klausurtrainer",
    description: "Mehr Fragen, Rückmeldung am Ende.",
    available: false,
  },
  {
    id: "hausaufgaben",
    name: "Hausaufgaben",
    description: "Kurze Einheit, sofortige Rückmeldung.",
    available: false,
  },
];

type Status = { tone: "error" | "info"; text: string };

export function CreateForm() {
  const [topic, setTopic] = useState("");
  const [grade, setGrade] = useState("7");
  const [mode, setMode] = useState("quiz");
  const [status, setStatus] = useState<Status | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleanTopic = topic.trim();

    if (cleanTopic.length < 3) {
      setStatus({ tone: "error", text: "Bitte ein Thema mit mindestens drei Zeichen." });
      return;
    }

    setLoading(true);
    setStatus(null);

    try {
      const response = await fetch("/api/games", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          topic: cleanTopic,
          grade_level: `Klasse ${grade}`,
          question_count: 5,
          content_language: "de",
          ui_language: "de",
        }),
      });

      if (!response.ok) {
        const body = await response.json().catch(() => null);
        setStatus({
          tone: "error",
          text:
            body?.error?.message ??
            `Der Generator antwortet mit HTTP ${response.status}. Bitte gleich nochmal.`,
        });
        return;
      }

      const game = (await response.json()) as { game_id: string };
      setStatus({
        tone: "info",
        text: `Spiel ${game.game_id} angelegt. Vorschau und Teilen kommen mit dem nächsten Schritt.`,
      });
    } catch {
      setStatus({
        tone: "error",
        text: "Der Generator ist gerade nicht erreichbar. Bitte gleich nochmal.",
      });
    } finally {
      setLoading(false);
    }
  }

  return (
    <Card>
      <form className={styles.form} onSubmit={submit}>
        <div className={styles.field}>
          <span className={styles.label}>Modus</span>
          <div className={styles.modes}>
            {MODES.map((option) => (
              <button
                key={option.id}
                type="button"
                className={styles.mode}
                aria-pressed={mode === option.id}
                disabled={!option.available}
                onClick={() => setMode(option.id)}
              >
                {option.available ? null : <span className={styles.soon}>Später</span>}
                <span className={styles.modeName}>{option.name}</span>
                <span className={styles.modeDescription}>{option.description}</span>
              </button>
            ))}
          </div>
        </div>

        <Input
          id="topic"
          label="Thema"
          value={topic}
          onChange={(event) => setTopic(event.target.value)}
          placeholder="z. B. Photosynthese, Klasse 7"
          maxLength={200}
          autoComplete="off"
        />

        <div className={styles.field}>
          <span className={styles.label} id="grade-label">
            Klassenstufe
          </span>
          <div className={styles.grades} role="group" aria-labelledby="grade-label">
            {GRADES.map((value) => (
              <Chip key={value} selected={grade === value} onClick={() => setGrade(value)}>
                {value}
              </Chip>
            ))}
          </div>
        </div>

        <div className={styles.actions}>
          <Button variant="primary" type="submit" disabled={loading}>
            {loading ? "Wird angelegt …" : "Spiel erzeugen"}
          </Button>
          <span className={styles.hint}>Erste Frage in unter 3 Sekunden.</span>
        </div>

        {status ? (
          <p
            className={status.tone === "error" ? styles.error : styles.info}
            role={status.tone === "error" ? "alert" : "status"}
          >
            {status.text}
          </p>
        ) : null}
      </form>
    </Card>
  );
}
