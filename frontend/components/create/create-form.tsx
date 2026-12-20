"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { GradePicker } from "@/components/ui/grade-picker";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Chip } from "@/components/ui/chip";
import { CountPicker } from "@/components/ui/count-picker";
import { FileDrop } from "@/components/ui/file-drop";
import { Input } from "@/components/ui/input";
import { apiFetch } from "@/lib/api";
import { formatBytes } from "@/lib/format-bytes";
import { useI18n } from "@/lib/i18n/context";
import {
  resolveLocalText,
  type LocalText,
} from "@/lib/i18n/local-text";
import { SUPPORTED_LOCALES, type Locale } from "@/lib/i18n/locale";
import { translate, type MessageKey } from "@/lib/i18n/translate";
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

const DIFFICULTIES: { value: Difficulty; labelKey: MessageKey }[] = [
  { value: "easy", labelKey: "create.difficulty.easy" },
  { value: "medium", labelKey: "create.difficulty.medium" },
  { value: "hard", labelKey: "create.difficulty.hard" },
];

const QUESTION_TYPES: { value: QuestionType; labelKey: MessageKey }[] = [
  { value: "single_choice", labelKey: "questionType.single_choice" },
  { value: "multi_select", labelKey: "questionType.multi_select" },
  { value: "ordering", labelKey: "questionType.ordering" },
  { value: "anagram", labelKey: "questionType.anagram" },
  { value: "true_false", labelKey: "questionType.true_false" },
  { value: "cloze", labelKey: "questionType.cloze" },
];

const DEFAULT_DIFFICULTY: Difficulty = "medium";
const DEFAULT_QUESTION_TYPES: QuestionType[] = ["single_choice"];

type EscapeOption = "solo" | "team2" | "team3";

const ESCAPE_OPTIONS: { value: EscapeOption; labelKey: MessageKey }[] = [
  { value: "solo", labelKey: "create.escape.solo" },
  { value: "team2", labelKey: "create.escape.team2" },
  { value: "team3", labelKey: "create.escape.team3" },
];

const ROOM_COUNTS = [3, 4, 5, 6];

type CreateFormProps = {
  mode: Mode;
};

type Status = { tone: "error" | "info" } & LocalText;

type ApiErrorBody = {
  error?: {
    code?: string;
    message?: string;
  };
};

function errorMessage(body: ApiErrorBody | null): Status {
  if (body?.error?.message) {
    return { tone: "error", text: body.error.message };
  }
  return { tone: "error", key: "create.errors.fallback" };
}

export function CreateForm({ mode }: CreateFormProps) {
  const router = useRouter();
  const { locale, t } = useI18n();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [topic, setTopic] = useState("");
  const [grade, setGrade] = useState("7");
  const [contentLanguage, setContentLanguage] = useState<Locale>(locale);
  const [contentLanguageTouched, setContentLanguageTouched] = useState(false);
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

  useEffect(() => {
    if (!contentLanguageTouched) {
      setContentLanguage(locale);
    }
  }, [contentLanguageTouched, locale]);

  const isQuiz = mode.id === "quiz";
  const isEscape = mode.id === "escape_room";
  const escapeMode = escapeOption === "solo" ? "solo" : "team";
  const teamSize = escapeOption === "team3" ? 3 : 2;
  const effectiveCount = isEscape
    ? escapeMode === "team"
      ? roomCount * teamSize
      : roomCount * 2
    : count;
  const feedback = mode.id === "probeklausuren" ? "end" : "immediate";
  const usesSourceLink = isQuiz || isEscape;
  const parsedPreview = parseSourceLink(sourceUrl);
  const previewSource = file
    ? file.name
    : parsedPreview.ok && parsedPreview.value
      ? parsedPreview.value.type === "youtube"
        ? t("create.preview.youtube")
        : t("create.preview.website")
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
      setStatus({ tone: "error", key: "create.errors.topicTooShort" });
      return;
    }

    if (questionTypes.length === 0) {
      setStatus({ tone: "error", key: "create.errors.noQuestionType" });
      return;
    }

    // Eine gewählte Datei hat Vorrang vor dem Link.
    const link = file ? null : parseSourceLink(sourceUrl);
    if (link && !link.ok) {
      setStatus({ tone: "error", key: link.messageKey });
      return;
    }

    if (file && file.size > MAX_UPLOAD_BYTES) {
      setStatus({ tone: "error", key: "create.errors.fileTooLarge" });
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
        form.append("grade_level", gradeLevel);
        form.append("question_count", String(effectiveCount));
        form.append("content_language", contentLanguage);
        form.append("ui_language", locale);
        form.append("difficulty", difficulty);
        form.append("compact", String(compact));
        form.append("feedback", feedback);
        form.append("question_types", orderedTypes.join(","));

        response = await apiFetch("/api/games/upload", {
          method: "POST",
          body: form,
        });
      } else {
        response = await apiFetch("/api/games", {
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
            grade_level: gradeLevel,
            question_count: effectiveCount,
            content_language: contentLanguage,
            ui_language: locale,
            difficulty,
            compact: isEscape ? false : compact,
            feedback,
            question_types: orderedTypes,
            ...(link?.value ? { source: link.value } : {}),
          }),
        });
      }

      if (!response.ok) {
        const body = (await response.json().catch(() => null)) as ApiErrorBody | null;
        setStatus(errorMessage(body));
        return;
      }

      const created = (await response.json()) as {
        game_id: string;
        result_token: string;
      };
      saveResultToken(created.game_id, created.result_token);
      router.push(`/game/${created.game_id}`);
    } catch {
      setStatus({ tone: "error", key: "create.errors.fallback" });
    } finally {
      setLoading(false);
    }
  }

  const difficultyLabel = t(
    DIFFICULTIES.find((entry) => entry.value === difficulty)?.labelKey ??
      "create.difficulty.medium",
  );
  const selectedTypeLabels = QUESTION_TYPES.filter((entry) =>
    questionTypes.includes(entry.value),
  ).map((entry) => t(entry.labelKey));
  const gradeLevel = translate(contentLanguage, "common.grade", { grade });
  const hideQuestionTypes = isEscape && escapeMode === "team";

  return (
    <>
      <nav className={styles.modeTabs} aria-label={t("create.modeTabs.label")}>
        {MODES.filter((entry) => entry.available).map((entry) => (
          <Link
            key={entry.id}
            href={entry.href}
            className={styles.modeTab}
            aria-current={entry.id === mode.id ? "page" : undefined}
          >
            {t(entry.nameKey)}
          </Link>
        ))}
      </nav>
      <div className={styles.layout}>
        <Card className={styles.panel}>
          <form id="create-form" className={styles.form} onSubmit={submit}>
            <div className={styles.fieldWrap}>
              <Input
                id="topic"
                label={t("create.topic.label")}
                value={topic}
                onChange={(event) => setTopic(event.target.value)}
                placeholder={t("create.topic.placeholder")}
                maxLength={200}
                autoComplete="off"
              />
            </div>

            <div className={styles.grades}>
              <GradePicker
                id="grade"
                label={t("create.grade.label")}
                options={GRADES}
                value={grade}
                onChange={setGrade}
              />
            </div>

            <fieldset className={styles.fieldset}>
              <legend className={styles.label}>
                {t("create.gameLanguage.label")}
              </legend>
              <div className={styles.segmentTrack}>
                {SUPPORTED_LOCALES.map((value) => (
                  <Chip
                    key={value}
                    selected={contentLanguage === value}
                    onClick={() => {
                      setContentLanguageTouched(true);
                      setContentLanguage(value);
                    }}
                  >
                    {t(value === "de" ? "language.deNative" : "language.enNative")}
                  </Chip>
                ))}
              </div>
            </fieldset>

            {isEscape ? (
              <fieldset className={styles.fieldset}>
                <legend className={styles.label}>
                  {t("create.escape.gameType.label")}
                </legend>
                <div className={styles.types}>
                  {ESCAPE_OPTIONS.map((entry) => (
                    <Chip
                      key={entry.value}
                      selected={escapeOption === entry.value}
                      onClick={() => setEscapeOption(entry.value)}
                    >
                      {t(entry.labelKey)}
                    </Chip>
                  ))}
                </div>
                <p className={styles.hint}>
                  {escapeMode === "team"
                    ? t("create.escape.teamHint")
                    : t("create.escape.soloHint")}
                </p>
              </fieldset>
            ) : null}

            {isEscape ? (
              <fieldset className={styles.fieldset}>
                <legend className={styles.label}>
                  {t("create.escape.rooms.label")}
                </legend>
                <div className={styles.types}>
                  {ROOM_COUNTS.map((value) => (
                    <Chip
                      key={value}
                      selected={roomCount === value}
                      onClick={() => setRoomCount(value)}
                    >
                      {t("create.escape.roomOption", { count: value })}
                    </Chip>
                  ))}
                </div>
                <p className={styles.hint}>{t("create.escape.rooms.hint")}</p>
              </fieldset>
            ) : null}

            <hr className={styles.divider} />

            <div className={`${styles.row} ${isQuiz ? "" : styles.rowSingle}`}>
              {isQuiz ? (
                <div className={styles.count}>
                  <CountPicker
                    label={t("create.count.label")}
                    value={count}
                    onChange={setCount}
                  />
                </div>
              ) : null}

              <fieldset className={styles.fieldset}>
                <legend className={styles.label}>
                  {t("create.difficulty.label")}
                </legend>
                <div className={styles.segmentTrack}>
                  {DIFFICULTIES.map((entry) => (
                    <Chip
                      key={entry.value}
                      selected={difficulty === entry.value}
                      onClick={() => setDifficulty(entry.value)}
                    >
                      {t(entry.labelKey)}
                    </Chip>
                  ))}
                </div>
              </fieldset>
            </div>

            {hideQuestionTypes ? null : (
              <fieldset className={styles.fieldset}>
                <legend className={styles.label}>
                  {t("create.questionTypes.label")}
                </legend>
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
                        {t(entry.labelKey)}
                      </Chip>
                    );
                  })}
                </div>
                <p className={styles.hint}>{t("create.questionTypes.hint")}</p>
              </fieldset>
            )}

            {isEscape ? null : (
              <div className={styles.switchRow}>
                <div className={styles.switchText}>
                  <span id="compact-label" className={styles.switchLabel}>
                    {t("create.compact.label")}
                  </span>
                  <p className={styles.hint}>{t("create.compact.hint")}</p>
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
                  label={t("create.source.label")}
                  value={sourceUrl}
                  onChange={(event) => setSourceUrl(event.target.value)}
                  placeholder={t("create.source.placeholder")}
                  maxLength={2048}
                  autoComplete="off"
                  inputMode="url"
                />
              </div>
            ) : (
              <div className={styles.upload}>
                <span className={styles.label}>{t("create.materials.label")}</span>

                <div className={styles.fieldWrap}>
                  <Input
                    id="source-url"
                    label={t("create.materials.linkLabel")}
                    value={sourceUrl}
                    onChange={(event) => setSourceUrl(event.target.value)}
                    placeholder={t("create.source.placeholder")}
                    maxLength={2048}
                    autoComplete="off"
                    inputMode="url"
                  />
                </div>

                <FileDrop
                  inputRef={fileInputRef}
                  accept={ACCEPTED_FILES}
                  title={
                    file
                      ? t("create.materials.fileChange")
                      : t("create.materials.fileChoose")
                  }
                  hint={t("create.materials.fileHint")}
                  onChange={(event) => setFile(event.target.files?.[0] ?? null)}
                  file={
                    file
                      ? {
                          name: file.name,
                          sizeLabel: formatBytes(file.size, locale),
                          action: (
                            <Button onClick={clearFile} disabled={loading}>
                              {t("create.materials.remove")}
                            </Button>
                          ),
                        }
                      : null
                  }
                />

                <p className={styles.hint}>
                  {file && sourceUrl.trim()
                    ? t("create.materials.filePriority")
                    : t("create.materials.noMaterial")}
                </p>
              </div>
            )}
          </form>
        </Card>

        <Card className={styles.aside}>
          <span className={styles.eyebrow}>{t("create.preview.eyebrow")}</span>
          <p className={styles.previewTitle}>
            {t(mode.nameKey)} · {gradeLevel}
          </p>
          <p className={styles.previewTopic}>
            {topic.trim() || t("create.preview.noTopic")}
          </p>

          <dl className={styles.summaryList}>
            {isEscape ? (
              <div className={styles.summaryRow}>
                <dt>{t("create.escape.gameType.label")}</dt>
                <dd>
                  {escapeOption === "solo"
                    ? t("create.escape.solo")
                    : t("create.escape.teamSize", { size: teamSize })}
                </dd>
              </div>
            ) : null}
            {isEscape ? (
              <div className={styles.summaryRow}>
                <dt>{t("create.escape.rooms.label")}</dt>
                <dd>{roomCount}</dd>
              </div>
            ) : null}
            {hideQuestionTypes ? null : (
              <div className={styles.summaryRow}>
                <dt>{t("create.preview.questions")}</dt>
                <dd>{effectiveCount}</dd>
              </div>
            )}
            <div className={styles.summaryRow}>
              <dt>{t("create.preview.difficulty")}</dt>
              <dd>{difficultyLabel}</dd>
            </div>
            {hideQuestionTypes ? null : (
              <div className={styles.summaryRow}>
                <dt>{t("create.preview.questionType")}</dt>
                <dd>
                  {selectedTypeLabels.length > 0
                    ? selectedTypeLabels.join(", ")
                    : t("create.preview.none")}
                </dd>
              </div>
            )}
            {isEscape ? null : (
              <div className={styles.summaryRow}>
                <dt>{t("create.preview.compact")}</dt>
                <dd>
                  {compact ? t("create.preview.on") : t("create.preview.off")}
                </dd>
              </div>
            )}
            <div className={styles.summaryRow}>
              <dt>{t("create.preview.source")}</dt>
              <dd>{previewSource ?? t("create.preview.topicOnly")}</dd>
            </div>
            <div className={styles.summaryRow}>
              <dt>{t("create.preview.language")}</dt>
              <dd>
                {t(
                  contentLanguage === "de"
                    ? "language.deNative"
                    : "language.enNative",
                )}
              </dd>
            </div>
          </dl>

          {status ? (
            <p
              className={status.tone === "error" ? styles.error : styles.info}
              role={status.tone === "error" ? "alert" : "status"}
            >
              {resolveLocalText(status, t)}
            </p>
          ) : null}

          <Button
            variant="primary"
            type="submit"
            form="create-form"
            disabled={loading}
            className={styles.submit}
          >
            {loading ? t("create.submitting") : t("create.submit")}
          </Button>
        </Card>
      </div>
    </>
  );
}
