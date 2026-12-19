"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";

import { GradePicker } from "@/components/ui/grade-picker";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Chip } from "@/components/ui/chip";
import { CountPicker } from "@/components/ui/count-picker";
import { FileDrop } from "@/components/ui/file-drop";
import { Input } from "@/components/ui/input";
import { formatBytes } from "@/lib/format-bytes";
import { MODES, type Mode } from "@/lib/modes";
import { saveResultToken } from "@/lib/share";
import { MAX_UPLOAD_BYTES, parseSourceLink } from "@/lib/source-input";

import styles from "./create-form.module.css";

const GRADES = ["5", "6", "7", "8", "9", "10", "11", "12", "13"];

const ACCEPTED_FILES = ".pdf,.docx,.txt,.md";

type Difficulty = "easy" | "medium" | "hard";

type QuestionType =
  | "single_choice"
  | "multi_select"
  | "ordering"
  | "anagram"
  | "true_false"
  | "cloze";

const DIFFICULTIES: { value: Difficulty; label: string }[] = [
  { value: "easy", label: "Leicht" },
  { value: "medium", label: "Mittel" },
  { value: "hard", label: "Schwer" },
];

const QUESTION_TYPES: { value: QuestionType; label: string }[] = [
  { value: "single_choice", label: "Eine Antwort" },
  { value: "multi_select", label: "Mehrfachauswahl" },
  { value: "ordering", label: "Sortieren" },
  { value: "anagram", label: "Anagramm" },
  { value: "true_false", label: "Richtig oder falsch" },
  { value: "cloze", label: "Lückentext" },
];

const DEFAULT_DIFFICULTY: Difficulty = "medium";
const DEFAULT_QUESTION_TYPES: QuestionType[] = ["single_choice"];

type EscapeOption = "solo" | "team2" | "team3";

const ESCAPE_OPTIONS: { value: EscapeOption; label: string }[] = [
  { value: "solo", label: "Allein" },
  { value: "team2", label: "Team zu 2" },
  { value: "team3", label: "Team zu 3" },
];

const ROOM_COUNTS = [3, 4, 5, 6];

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

export function CreateForm({ mode }: CreateFormProps) {
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [topic, setTopic] = useState("");
  const [grade, setGrade] = useState("7");
  const [count, setCount] = useState(mode.questionCount);
  const [difficulty, setDifficulty] = useState<Difficulty>(DEFAULT_DIFFICULTY);
  const [questionTypes, setQuestionTypes] =
    useState<QuestionType[]>(DEFAULT_QUESTION_TYPES);
  const [compact, setCompact] = useState(false);
  const [escapeOption, setEscapeOption] = useState<EscapeOption>("team2");
  const [roomCount, setRoomCount] = useState(3);
  const [sourceUrl, setSourceUrl] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [status, setStatus] = useState<Status | null>(null);
  const [loading, setLoading] = useState(false);

  const isQuiz = mode.id === "quiz";
  const isEscape = mode.id === "escape_room";
  const escapeMode = escapeOption === "solo" ? "solo" : "team";
  const teamSize = escapeOption === "team3" ? 3 : 2;
  const effectiveCount = isEscape
    ? escapeMode === "team"
      ? roomCount * teamSize
      : roomCount * 2
    : count;
  const usesSourceLink = isQuiz || isEscape;
  const parsedPreview = parseSourceLink(sourceUrl);
  const previewSource = file
    ? file.name
    : parsedPreview.ok && parsedPreview.value
      ? parsedPreview.value.type === "youtube"
        ? "YouTube Video"
        : "Website"
      : null;

  function toggleQuestionType(type: QuestionType) {
    setQuestionTypes((current) =>
      current.includes(type)
        ? current.filter((entry) => entry !== type)
        : [...current, type],
    );
  }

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

    if (questionTypes.length === 0) {
      setStatus({ tone: "error", text: "Bitte mindestens einen Fragetyp wählen." });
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

    // Reihum wie im Backend: Reihenfolge der Chips, nicht die Klickreihenfolge.
    const orderedTypes = QUESTION_TYPES.map((entry) => entry.value).filter((value) =>
      questionTypes.includes(value),
    );

    setLoading(true);
    setStatus(null);

    try {
      let response: Response;

      if (file) {
        const form = new FormData();
        form.append("file", file);
        form.append("topic", cleanTopic);
        form.append("grade_level", `Klasse ${grade}`);
        form.append("question_count", String(effectiveCount));
        form.append("content_language", "de");
        form.append("ui_language", "de");
        form.append("difficulty", difficulty);
        form.append("compact", String(compact));
        form.append("question_types", orderedTypes.join(","));

        response = await fetch("/api/games/upload", {
          method: "POST",
          body: form,
        });
      } else {
        response = await fetch("/api/games", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({
            ...(isEscape
              ? {
                  type: "escape_room",
                  mode: escapeMode,
                  room_count: roomCount,
                  ...(escapeMode === "team" ? { team_size: teamSize } : {}),
                }
              : {}),
            topic: cleanTopic,
            grade_level: `Klasse ${grade}`,
            question_count: effectiveCount,
            content_language: "de",
            ui_language: "de",
            difficulty,
            compact: isEscape ? false : compact,
            question_types: orderedTypes,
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

  const difficultyLabel =
    DIFFICULTIES.find((entry) => entry.value === difficulty)?.label ?? "Mittel";
  const selectedTypeLabels = QUESTION_TYPES.filter((entry) =>
    questionTypes.includes(entry.value),
  ).map((entry) => entry.label);

  return (
    <>
      <nav className={styles.modeTabs} aria-label="Spielart wählen">
        {MODES.filter((entry) => entry.available).map((entry) => (
          <Link
            key={entry.id}
            href={entry.href}
            className={styles.modeTab}
            aria-current={entry.id === mode.id ? "page" : undefined}
          >
            {entry.name}
          </Link>
        ))}
      </nav>
      <div className={styles.layout}>
      <Card className={styles.panel}>
        <form id="create-form" className={styles.form} onSubmit={submit}>
          <div className={styles.fieldWrap}>
            <Input
              id="topic"
              label="Thema"
              value={topic}
              onChange={(event) => setTopic(event.target.value)}
              placeholder="z. B. Photosynthese"
              maxLength={200}
              autoComplete="off"
            />
          </div>

          <div className={styles.grades}>
            <GradePicker
              id="grade"
              label="Klassenstufe"
              options={GRADES}
              value={grade}
              onChange={setGrade}
            />
          </div>

          <hr className={styles.divider} />

          {isEscape ? (
            <fieldset className={styles.fieldset}>
              <legend className={styles.label}>Spielform</legend>
              <div className={styles.types}>
                {ESCAPE_OPTIONS.map((entry) => (
                  <Chip
                    key={entry.value}
                    selected={escapeOption === entry.value}
                    onClick={() => setEscapeOption(entry.value)}
                  >
                    {entry.label}
                  </Chip>
                ))}
              </div>
              <p className={styles.hint}>
                {escapeMode === "team"
                  ? "Im Team: jedes Rätsel sehen alle, aber jede Person kennt nur ihre eigenen Hinweise. Erst zusammen ergibt sich die Lösung."
                  : "Allein: zwei Fragen je Raum, die Tür öffnet sich nach allen Fragen eines Raums."}
              </p>
            </fieldset>
          ) : null}

          {isEscape ? (
            <fieldset className={styles.fieldset}>
              <legend className={styles.label}>Anzahl Räume</legend>
              <div className={styles.types}>
                {ROOM_COUNTS.map((value) => (
                  <Chip
                    key={value}
                    selected={roomCount === value}
                    onClick={() => setRoomCount(value)}
                  >
                    {value} Räume
                  </Chip>
                ))}
              </div>
              <p className={styles.hint}>
                Jeder Raum hat ein eigenes Rätsel. Mehr Räume heißt länger
                spielen.
              </p>
            </fieldset>
          ) : null}

          <div className={`${styles.row} ${isQuiz ? "" : styles.rowSingle}`}>
            {isQuiz ? (
              <div className={styles.count}>
                <CountPicker
                  label="Anzahl Fragen"
                  value={count}
                  onChange={setCount}
                />
              </div>
            ) : null}

            <fieldset className={styles.fieldset}>
              <legend className={styles.label}>Schwierigkeit</legend>
              <div className={styles.segmentTrack}>
                {DIFFICULTIES.map((entry) => (
                  <Chip
                    key={entry.value}
                    selected={difficulty === entry.value}
                    onClick={() => setDifficulty(entry.value)}
                  >
                    {entry.label}
                  </Chip>
                ))}
              </div>
            </fieldset>
          </div>

          {isEscape && escapeMode === "team" ? null : (
          <fieldset className={styles.fieldset}>
            <legend className={styles.label}>Fragetypen</legend>
            <div className={styles.types}>
              {QUESTION_TYPES.map((entry) => {
                const selected = questionTypes.includes(entry.value);
                return (
                  <Chip
                    key={entry.value}
                    selected={selected}
                    onClick={() => toggleQuestionType(entry.value)}
                  >
                    {selected ? (
                      <span className={styles.check} aria-hidden="true">
                        ✓
                      </span>
                    ) : null}
                    {entry.label}
                  </Chip>
                );
              })}
            </div>
            <p className={styles.hint}>
              Mehrere möglich, sie wechseln sich auf die Fragen ab.
            </p>
          </fieldset>
          )}

          {isEscape ? null : (
            <div className={styles.switchRow}>
              <div className={styles.switchText}>
                <span id="compact-label" className={styles.switchLabel}>
                  Kurzmodus
                </span>
                <p className={styles.hint}>
                  Kurze Fragen und Antworten, 10 bis 15 Sekunden pro Frage.
                </p>
              </div>
              <button
                type="button"
                role="switch"
                aria-checked={compact}
                aria-labelledby="compact-label"
                className={styles.switch}
                onClick={() => setCompact((value) => !value)}
              >
                <span className={styles.knob} aria-hidden="true" />
              </button>
            </div>
          )}

          <hr className={styles.divider} />

          {usesSourceLink ? (
            <div className={styles.fieldWrap}>
              <Input
                id="source-url"
                label="Quelle (optional)"
                value={sourceUrl}
                onChange={(event) => setSourceUrl(event.target.value)}
                placeholder="https://… oder YouTube Link"
                maxLength={2048}
                autoComplete="off"
                inputMode="url"
              />
            </div>
          ) : (
            <div className={styles.upload}>
              <span className={styles.label}>Materialien (optional)</span>

              <div className={styles.fieldWrap}>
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
              </div>

              <FileDrop
                inputRef={fileInputRef}
                accept={ACCEPTED_FILES}
                title={file ? "Andere Datei wählen" : "Datei auswählen"}
                hint="PDF, DOCX, TXT oder MD, maximal 5 MB."
                onChange={(event) => setFile(event.target.files?.[0] ?? null)}
                file={
                  file
                    ? {
                        name: file.name,
                        sizeLabel: formatBytes(file.size),
                        action: (
                          <Button onClick={clearFile} disabled={loading}>
                            Entfernen
                          </Button>
                        ),
                      }
                    : null
                }
              />

              <p className={styles.hint}>
                {file && sourceUrl.trim()
                  ? "Eine Datei hat Vorrang. Der Link wird ignoriert."
                  : "Ohne Material wird das Spiel nur aus dem Thema erzeugt."}
              </p>
            </div>
          )}
        </form>
      </Card>

      <Card className={styles.aside}>
        <span className={styles.eyebrow}>Dein Spiel</span>
        <p className={styles.previewTitle}>
          {mode.name} · Klasse {grade}
        </p>
        <p className={styles.previewTopic}>{topic.trim() || "Noch kein Thema"}</p>

        <dl className={styles.summaryList}>
          {isEscape ? (
            <div className={styles.summaryRow}>
              <dt>Spielform</dt>
              <dd>
                {escapeOption === "solo"
                  ? "Einzelspieler"
                  : `Team von ${teamSize}`}
              </dd>
            </div>
          ) : null}
          {isEscape ? (
            <div className={styles.summaryRow}>
              <dt>Räume</dt>
              <dd>{roomCount}</dd>
            </div>
          ) : null}
          {isEscape && escapeMode === "team" ? null : (
            <div className={styles.summaryRow}>
              <dt>Fragen</dt>
              <dd>{effectiveCount}</dd>
            </div>
          )}
          <div className={styles.summaryRow}>
            <dt>Schwierigkeit</dt>
            <dd>{difficultyLabel}</dd>
          </div>
          {isEscape && escapeMode === "team" ? null : (
            <div className={styles.summaryRow}>
              <dt>Fragetyp</dt>
              <dd>
                {selectedTypeLabels.length > 0
                  ? selectedTypeLabels.join(", ")
                  : "Keiner"}
              </dd>
            </div>
          )}
          {isEscape ? null : (
            <div className={styles.summaryRow}>
              <dt>Kurzmodus</dt>
              <dd>{compact ? "An" : "Aus"}</dd>
            </div>
          )}
          <div className={styles.summaryRow}>
            <dt>Quelle</dt>
            <dd>{previewSource ?? "Nur Thema"}</dd>
          </div>
        </dl>

        {status ? (
          <p
            className={status.tone === "error" ? styles.error : styles.info}
            role={status.tone === "error" ? "alert" : "status"}
          >
            {status.text}
          </p>
        ) : null}

        <Button
          variant="primary"
          type="submit"
          form="create-form"
          disabled={loading}
          className={styles.submit}
        >
          {loading ? "Wird angelegt …" : "Spiel erzeugen"}
        </Button>
      </Card>
      </div>
    </>
  );
}
