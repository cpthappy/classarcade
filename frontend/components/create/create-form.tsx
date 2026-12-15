"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { GradePicker } from "@/components/ui/grade-picker";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Chip } from "@/components/ui/chip";
import { CountPicker } from "@/components/ui/count-picker";
import { Input } from "@/components/ui/input";
import type { Mode } from "@/lib/modes";
import { saveResultToken } from "@/lib/share";

import styles from "./create-form.module.css";

const GRADES = ["5", "6", "7", "8", "9", "10", "11", "12", "13"];

type CreateFormProps = {
  mode: Mode;
};

type Status = { tone: "error" | "info"; text: string };

export function CreateForm({ mode }: CreateFormProps) {
  const router = useRouter();
  const [topic, setTopic] = useState("");
  const [grade, setGrade] = useState("7");
  const [count, setCount] = useState(mode.questionCount);
  const [files, setFiles] = useState<File[]>([]);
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
          question_count: count,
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
            "Die Generierung ist gerade nicht erreichbar. Bitte später nochmal.",
        });
        return;
      }

      const created = (await response.json()) as {
        game_id: string;
        result_token: string;
      };
      saveResultToken(created.game_id, created.result_token);
      router.push(`/game/${created.game_id}`);
    } catch {
      setStatus({
        tone: "error",
        text: "Die Generierung ist gerade nicht erreichbar. Bitte später nochmal.",
      });
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className={styles.layout}>
      <Card>
        <form className={styles.form} onSubmit={submit}>
          <Input
            id="topic"
            label="1 · Thema"
            value={topic}
            onChange={(event) => setTopic(event.target.value)}
            placeholder="z. B. Photosynthese"
            maxLength={200}
            autoComplete="off"
          />

          <GradePicker
            id="grade"
            label="2 · Klassenstufe"
            options={GRADES}
            value={grade}
            onChange={setGrade}
          />

          {mode.id === "quiz" ? (
            <>
              <CountPicker
                label="3 · Anzahl Fragen"
                value={count}
                onChange={setCount}
              />

              <div className={styles.field}>
                <span className={styles.label}>4 · Modus</span>
                <div className={styles.types}>
                  <Chip selected>Quiz</Chip>
                  <Chip disabled title="Kommt nach dem MVP">
                    Zuordnung
                  </Chip>
                  <Chip disabled title="Kommt nach dem MVP">
                    Lückentext
                  </Chip>
                </div>
              </div>
            </>
          ) : (
            <div className={styles.upload}>
              <span className={styles.label}>3 · Materialien (optional)</span>
              <label className={styles.drop}>
                <input
                  className={styles.fileInput}
                  type="file"
                  multiple
                  accept=".pdf,.doc,.docx,.txt,.png,.jpg,.jpeg"
                  onChange={(event) => setFiles(Array.from(event.target.files ?? []))}
                />
                <span className={styles.dropTitle}>Dateien auswählen</span>
                <span className={styles.dropHint}>PDF, Bilder oder Text.</span>
              </label>
              {files.length > 0 ? (
                <ul className={styles.fileList}>
                  {files.map((file) => (
                    <li key={`${file.name}-${file.size}`}>{file.name}</li>
                  ))}
                </ul>
              ) : null}
              <p className={styles.hint}>
                Der Upload ist noch nicht angeschlossen. Dateien bleiben nur in diesem Fenster.
              </p>
            </div>
          )}

          <div className={styles.actions}>
            <Button variant="primary" type="submit" disabled={loading} className={styles.submit}>
              {loading ? "Wird angelegt …" : "Spiel erzeugen"}
            </Button>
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

      <Card className={styles.aside}>
        <span className={styles.label}>Vorschau</span>
        <p className={styles.previewTitle}>
          {mode.name} · Klasse {grade}
        </p>
        <p className={styles.previewTopic}>{topic.trim() || "Noch kein Thema"}</p>
        <p className={styles.asideText}>{mode.detail}</p>
      </Card>
    </div>
  );
}
