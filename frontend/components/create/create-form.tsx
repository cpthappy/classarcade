"use client";

import { useRouter } from "next/navigation";
import { useRef, useState } from "react";

import { GradePicker } from "@/components/ui/grade-picker";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Chip } from "@/components/ui/chip";
import { CountPicker } from "@/components/ui/count-picker";
import { Input } from "@/components/ui/input";
import type { Mode } from "@/lib/modes";
import { saveResultToken } from "@/lib/share";
import { MAX_UPLOAD_BYTES, parseSourceLink } from "@/lib/source-input";

import styles from "./create-form.module.css";

const GRADES = ["5", "6", "7", "8", "9", "10", "11", "12", "13"];

const ACCEPTED_FILES = ".pdf,.docx,.txt,.md";

type CreateFormProps = {
  mode: Mode;
};

type Status = { tone: "error" | "info"; text: string };

type ApiErrorBody = {
  error?: {
    code?: string;
    message?: string;
  };
};

const FALLBACK_ERROR =
  "Die Generierung ist gerade nicht erreichbar. Bitte später nochmal.";

function errorMessage(response: Response, body: ApiErrorBody | null): string {
  if (body?.error?.message) {
    return body.error.message;
  }
  if (response.status === 413) {
    return "Die Datei ist zu groß (maximal 5 MB).";
  }
  if (response.status === 422) {
    return "Die Quelle konnte nicht gelesen werden. Prüfe Link oder Datei.";
  }
  if (response.status === 429) {
    return "Zu viele Spiele in kurzer Zeit. Bitte später erneut versuchen.";
  }
  return FALLBACK_ERROR;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }
  if (bytes < 1024 * 1024) {
    return `${Math.round(bytes / 1024)} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(1).replace(".", ",")} MB`;
}

export function CreateForm({ mode }: CreateFormProps) {
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [topic, setTopic] = useState("");
  const [grade, setGrade] = useState("7");
  const [count, setCount] = useState(mode.questionCount);
  const [sourceUrl, setSourceUrl] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [status, setStatus] = useState<Status | null>(null);
  const [loading, setLoading] = useState(false);

  const isQuiz = mode.id === "quiz";
  const parsedPreview = parseSourceLink(sourceUrl);
  const previewSource = file
    ? file.name
    : parsedPreview.ok && parsedPreview.value
      ? parsedPreview.value.type === "youtube"
        ? "YouTube Video"
        : "Website"
      : null;

  function clearFile() {
    setFile(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  }

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleanTopic = topic.trim();

    if (cleanTopic.length < 3) {
      setStatus({ tone: "error", text: "Bitte ein Thema mit mindestens drei Zeichen." });
      return;
    }

    // Eine gewählte Datei hat Vorrang vor dem Link.
    const link = file ? null : parseSourceLink(sourceUrl);
    if (link && !link.ok) {
      setStatus({ tone: "error", text: link.message });
      return;
    }

    if (file && file.size > MAX_UPLOAD_BYTES) {
      setStatus({ tone: "error", text: "Die Datei ist zu groß (maximal 5 MB)." });
      return;
    }

    setLoading(true);
    setStatus(null);

    try {
      let response: Response;

      if (file) {
        const form = new FormData();
        form.append("file", file);
        form.append("topic", cleanTopic);
        form.append("grade_level", `Klasse ${grade}`);
        form.append("question_count", String(count));
        form.append("content_language", "de");
        form.append("ui_language", "de");

        response = await fetch("/api/games/upload", {
          method: "POST",
          body: form,
        });
      } else {
        response = await fetch("/api/games", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({
            topic: cleanTopic,
            grade_level: `Klasse ${grade}`,
            question_count: count,
            content_language: "de",
            ui_language: "de",
            ...(link?.value ? { source: link.value } : {}),
          }),
        });
      }

      if (!response.ok) {
        const body = (await response.json().catch(() => null)) as ApiErrorBody | null;
        setStatus({ tone: "error", text: errorMessage(response, body) });
        return;
      }

      const created = (await response.json()) as {
        game_id: string;
        result_token: string;
      };
      saveResultToken(created.game_id, created.result_token);
      router.push(`/game/${created.game_id}`);
    } catch {
      setStatus({ tone: "error", text: FALLBACK_ERROR });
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

          {isQuiz ? (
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

              <Input
                id="source-url"
                label="5 · Quelle (optional)"
                value={sourceUrl}
                onChange={(event) => setSourceUrl(event.target.value)}
                placeholder="https://… oder YouTube Link"
                hint="Website oder YouTube Video als Grundlage. Ohne Quelle wird nur aus dem Thema erzeugt."
                maxLength={2048}
                autoComplete="off"
                inputMode="url"
              />
            </>
          ) : (
            <div className={styles.upload}>
              <span className={styles.label}>3 · Materialien (optional)</span>

              <Input
                id="source-url"
                label="Link zu Website oder YouTube"
                value={sourceUrl}
                onChange={(event) => setSourceUrl(event.target.value)}
                placeholder="https://… oder YouTube Link"
                maxLength={2048}
                autoComplete="off"
                inputMode="url"
              />

              <label className={styles.drop}>
                <input
                  ref={fileInputRef}
                  className={styles.fileInput}
                  type="file"
                  accept={ACCEPTED_FILES}
                  onChange={(event) => setFile(event.target.files?.[0] ?? null)}
                />
                <span className={styles.dropTitle}>
                  {file ? "Andere Datei wählen" : "Datei auswählen"}
                </span>
                <span className={styles.dropHint}>PDF, DOCX, TXT oder MD, maximal 5 MB.</span>
              </label>

              {file ? (
                <div className={styles.selectedFile}>
                  <span className={styles.fileName}>{file.name}</span>
                  <span className={styles.fileSize}>{formatBytes(file.size)}</span>
                  <Button onClick={clearFile} disabled={loading}>
                    Entfernen
                  </Button>
                </div>
              ) : null}

              <p className={styles.hint}>
                {file && sourceUrl.trim()
                  ? "Eine Datei hat Vorrang. Der Link wird ignoriert."
                  : "Ohne Material wird das Spiel nur aus dem Thema erzeugt."}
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
        {previewSource ? (
          <p className={styles.previewSource}>Quelle: {previewSource}</p>
        ) : null}
        <p className={styles.asideText}>{mode.detail}</p>
      </Card>
    </div>
  );
}
