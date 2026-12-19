"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { QuestionImage } from "@/components/content/question-image";
import { RichText } from "@/components/content/rich-text";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import type {
  FullGameView,
  PreviewEscapeRoom,
  PreviewQuestion,
} from "@/lib/game-preview-types";
import { addMyGame } from "@/lib/my-games";
import type { ApiErrorBody, GameStatus } from "@/lib/play-types";
import {
  clozeSegments,
  formatDecimal,
  formatPercent,
  normalizeQuestionType,
  questionTypeLabel,
} from "@/lib/question-display";
import { readResultToken } from "@/lib/share";
import { useGameStream, type GameStreamEvent } from "@/lib/use-game-stream";

import styles from "./game-preview.module.css";
import { QuestionImageUpload } from "./question-image-upload";

const LETTERS = ["A", "B", "C", "D", "E", "F"];
const POLL_MS = 4000;
const STALL_SECONDS = 60;

const STATUS_LABEL: Record<GameStatus, string> = {
  generating: "Entsteht gerade",
  ready: "Fertig",
  partial: "Fast fertig",
  failed: "Nicht geklappt",
};

type LoadError = {
  message: string;
  terminal: boolean;
};

type GamePreviewProps = {
  gameId: string;
};

function withUploadedImage(
  view: FullGameView,
  ordinal: number,
  image: { image_url: string; alt_text: string | null },
): FullGameView {
  if (!view.game) {
    return view;
  }
  return {
    ...view,
    game: {
      ...view.game,
      questions: view.game.questions.map((question) =>
        question.ordinal === ordinal
          ? { ...question, image_url: image.image_url, image_alt: image.alt_text }
          : question,
      ),
    },
  };
}

function isCorrect(question: PreviewQuestion, index: number): boolean {
  const type = normalizeQuestionType(question.type);
  if (type === "multi_select") {
    return (question.correct_indices ?? []).includes(index);
  }
  if (type === "single_choice") {
    return question.correct_index === index;
  }
  return false;
}

function QuestionAnswers({ question }: { question: PreviewQuestion }) {
  const type = normalizeQuestionType(question.type);
  const options = question.options ?? [];

  if (type === "single_choice" || type === "multi_select") {
    return (
      <>
        {type === "multi_select" ? (
          <p className={styles.hint}>Mehr als eine Antwort ist richtig.</p>
        ) : null}
        <ul className={styles.options}>
          {options.map((option, index) => {
            const correct = isCorrect(question, index);
            return (
              <li
                key={index}
                className={correct ? `${styles.option} ${styles.correct}` : styles.option}
              >
                <span className={styles.letter}>{LETTERS[index] ?? index + 1}</span>
                <RichText
                  text={option}
                  format={question.format}
                  inline
                  className={styles.optionText}
                />
                {correct ? <span className={styles.correctBadge}>Richtig</span> : null}
              </li>
            );
          })}
        </ul>
      </>
    );
  }

  if (type === "ordering") {
    return (
      <div className={styles.answerBlock}>
        <span className={styles.answerLabel}>Richtige Reihenfolge</span>
        <ol className={`${styles.options} ${styles.sequence}`}>
          {options.map((option, index) => (
            <li key={index} className={`${styles.option} ${styles.correct}`}>
              <span className={styles.letter}>{index + 1}</span>
              <RichText
                text={option}
                format={question.format}
                inline
                className={styles.optionText}
              />
            </li>
          ))}
        </ol>
      </div>
    );
  }

  if (type === "anagram") {
    return (
      <div className={styles.answerBlock}>
        <span className={styles.answerLabel}>Lösungswort</span>
        <p className={`${styles.option} ${styles.correct}`}>
          <RichText
            text={question.solution ?? "Keine Lösung"}
            format={question.format}
            inline
            className={styles.optionText}
          />
          <span className={styles.correctBadge}>Richtig</span>
        </p>
      </div>
    );
  }

  if (type === "true_false") {
    return (
      <div className={styles.answerBlock}>
        <span className={styles.answerLabel}>Richtige Antwort</span>
        <ul className={styles.options}>
          {["Richtig", "Falsch"].map((label, index) => {
            const correct = question.correct_value === (index === 0);
            return (
              <li
                key={label}
                className={correct ? `${styles.option} ${styles.correct}` : styles.option}
              >
                <span className={styles.optionText}>{label}</span>
              </li>
            );
          })}
        </ul>
      </div>
    );
  }

  if (type === "short_answer") {
    const accepted = question.accepted_answers ?? [];
    return (
      <div className={styles.answerBlock}>
        <span className={styles.answerLabel}>Akzeptierte Antworten</span>
        <p className={`${styles.option} ${styles.correct}`}>
          <RichText
            text={accepted.length > 0 ? accepted.join(" oder ") : "Keine Lösung"}
            format={question.format}
            inline
            className={styles.optionText}
          />
          <span className={styles.correctBadge}>Richtig</span>
        </p>
      </div>
    );
  }

  if (type === "numeric") {
    const value =
      typeof question.correct_value === "number" ? question.correct_value : null;
    const tolerance = question.tolerance ?? null;
    const solution =
      value === null
        ? "Keine Lösung"
        : `${formatDecimal(value)}${
            tolerance !== null && tolerance > 0 ? ` ± ${formatDecimal(tolerance)}` : ""
          }`;
    return (
      <div className={styles.answerBlock}>
        <span className={styles.answerLabel}>Lösung</span>
        <p className={`${styles.option} ${styles.correct}`}>
          <RichText
            text={solution}
            format={question.format}
            inline
            className={styles.optionText}
          />
          <span className={styles.correctBadge}>Richtig</span>
        </p>
      </div>
    );
  }

  if (type === "hotspot") {
    const target = question.hotspot ?? null;
    const solution = target
      ? `x ${formatPercent(target.x)}, y ${formatPercent(target.y)}, Radius ${formatPercent(target.radius)}`
      : "Keine Lösung";
    return (
      <div className={styles.answerBlock}>
        <span className={styles.answerLabel}>Zielbereich</span>
        <p className={`${styles.option} ${styles.correct}`}>
          <RichText
            text={solution}
            format={question.format}
            inline
            className={styles.optionText}
          />
          <span className={styles.correctBadge}>Richtig</span>
        </p>
      </div>
    );
  }

  // cloze: Satz mit eingesetzten Lösungen und die Optionen je Lücke.
  const blanks = question.blanks ?? [];
  const segments = clozeSegments(question.text ?? "");

  return (
    <div className={styles.answerBlock}>
      <span className={styles.answerLabel}>Lückentext mit Lösung</span>
      <p className={styles.clozeText}>
        {segments.map((segment, index) => {
          if (segment.kind === "text") {
            return <span key={index}>{segment.text}</span>;
          }
          const blank = blanks[segment.number - 1];
          const answer = blank?.options[blank.correct_index] ?? `Lücke ${segment.number}`;
          return (
            <span key={index} className={styles.clozeBlank}>
              {answer}
            </span>
          );
        })}
      </p>
      {blanks.length > 0 ? (
        <ul className={styles.blankList}>
          {blanks.map((blank, blankIndex) => (
            <li key={blankIndex} className={styles.blankRow}>
              <span className={styles.blankLabel}>Lücke {blankIndex + 1}</span>
              <span className={styles.blankOptions}>
                {blank.options.map((option, optionIndex) => (
                  <span
                    key={optionIndex}
                    className={
                      optionIndex === blank.correct_index
                        ? `${styles.blankOption} ${styles.blankOptionCorrect}`
                        : styles.blankOption
                    }
                  >
                    <RichText text={option} format={question.format} inline />
                  </span>
                ))}
              </span>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

function EscapeRooms({
  rooms,
  mode,
}: {
  rooms: PreviewEscapeRoom[];
  mode: "solo" | "team" | null | undefined;
}) {
  return (
    <ol className={styles.questions}>
      {rooms.map((room) => (
        <li key={room.id} className={styles.questionItem}>
          <div className={styles.question}>
            <div className={styles.questionHead}>
              <div className={styles.questionMeta}>
                <span className={styles.number}>Raum {room.ordinal}</span>
                <span className={styles.typeChip}>{room.name}</span>
              </div>
              <span className={styles.typeChip}>
                Gegenstand: {room.item.name}
              </span>
            </div>

            <p className={styles.prompt}>{room.intro}</p>
            <p className={styles.meta}>{room.item.description}</p>

            <div className={styles.explanation}>
              <span className={styles.explanationLabel}>Tür</span>
              <p>
                {room.door.label} · {room.door.locked_text}
              </p>
              {mode === "team" && room.door.code ? (
                <p>
                  Türcode: <b>{room.door.code}</b>
                </p>
              ) : null}
            </div>

            {mode === "team"
              ? (room.seats ?? []).map((entry) => (
                  <div key={entry.seat} className={styles.explanation}>
                    <span className={styles.explanationLabel}>
                      Sitz {entry.seat} · Fragment {entry.clue.value}
                    </span>
                    <p className={styles.prompt}>
                      <RichText
                        text={entry.question.prompt}
                        format={entry.question.format}
                        inline
                      />
                    </p>
                    <QuestionAnswers question={entry.question} />
                    <p className={styles.meta}>{entry.clue.text}</p>
                    <RichText
                      text={entry.question.explanation}
                      format={entry.question.format}
                    />
                  </div>
                ))
              : (room.questions ?? []).map((question) => (
                  <div key={question.ordinal} className={styles.explanation}>
                    <span className={styles.explanationLabel}>
                      Frage {question.ordinal}
                    </span>
                    <p className={styles.prompt}>
                      <RichText
                        text={question.prompt}
                        format={question.format}
                        inline
                      />
                    </p>
                    <QuestionAnswers question={question} />
                    <RichText
                      text={question.explanation}
                      format={question.format}
                    />
                  </div>
                ))}
          </div>
        </li>
      ))}
    </ol>
  );
}

export function GamePreview({ gameId }: GamePreviewProps) {
  // undefined: noch nicht aus dem Speicher gelesen, null: nicht vorhanden.
  const [token, setToken] = useState<string | null | undefined>(undefined);
  const [view, setView] = useState<FullGameView | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<LoadError | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [streamError, setStreamError] = useState<string | null>(null);
  const [regenerating, setRegenerating] = useState<number[]>([]);
  const [stalled, setStalled] = useState(false);
  const [streamNonce, setStreamNonce] = useState(0);

  const viewRef = useRef<FullGameView | null>(null);
  const lastActivity = useRef(0);
  const signature = useRef("");
  const recorded = useRef("");

  viewRef.current = view;

  useEffect(() => {
    setToken(undefined);
    setView(null);
    setLoadError(null);
    setActionError(null);
    setStreamError(null);
    setRegenerating([]);
    setStalled(false);
    setLoading(true);
    signature.current = "";
    recorded.current = "";
    setToken(readResultToken(gameId));
  }, [gameId]);

  const loadView = useCallback(async () => {
    if (!token) {
      return;
    }

    setLoading(true);

    try {
      const response = await fetch(`/api/games/${gameId}`, {
        cache: "no-store",
        headers: { authorization: `Bearer ${token}` },
      });

      if (!response.ok) {
        const body = (await response.json().catch(() => null)) as ApiErrorBody | null;
        const terminal =
          response.status === 401 || response.status === 404 || response.status === 410;

        setLoadError({
          message:
            body?.error?.message ??
            (terminal
              ? "Der Zugang zu diesem Spiel ist nicht mehr gültig."
              : "Die Vorschau konnte nicht geladen werden."),
          terminal,
        });

        // Bei einem terminalen Fehler ist die alte Vorschau ungültig. Sie wird
        // verworfen, damit Polling und Stream keine weiteren Anfragen schicken.
        if (terminal) {
          setView(null);
          setRegenerating([]);
          setStreamError(null);
          setStalled(false);
        }
        return;
      }

      const data = (await response.json()) as FullGameView;
      const nextSignature = `${data.status}:${data.game?.questions.length ?? 0}`;
      if (nextSignature !== signature.current) {
        signature.current = nextSignature;
        lastActivity.current = Date.now();
      }

      setView(data);
      setLoadError(null);

      // Nach erfolgreichem Laden erscheint das Spiel unter "Meine Spiele".
      // Der Merker verhindert, dass Polling und Stream denselben Eintrag bei
      // jedem Abgleich erneut schreiben.
      if (data.game) {
        const recordKey = `${data.game.game_id}:${data.game.title}:${data.created_at}`;
        if (recordKey !== recorded.current) {
          recorded.current = recordKey;
          addMyGame({
            gameId: data.game.game_id,
            resultToken: readResultToken(gameId),
            title: data.game.title,
            topic: data.game.topic ?? data.game.title,
            gradeLevel: data.game.grade_level,
            createdAt: data.created_at,
          });
        }
      }

      if (data.status !== "generating") {
        setRegenerating([]);
        setStreamError(null);
      }
    } catch {
      // Ein kurzer Aussetzer beim Nachladen darf die sichtbare Vorschau nicht
      // wegnehmen. Der nächste Abgleich versucht es erneut.
      if (!viewRef.current) {
        setLoadError({
          message: "Die Vorschau konnte nicht geladen werden. Prüfe deine Verbindung.",
          terminal: false,
        });
      }
    } finally {
      setLoading(false);
    }
  }, [gameId, token]);

  useEffect(() => {
    if (typeof token === "string") {
      void loadView();
    }
  }, [loadView, token]);

  const handleStream = useCallback(
    (event: GameStreamEvent) => {
      lastActivity.current = Date.now();
      setStalled(false);

      if (event.kind === "error") {
        setStreamError(event.message);
      }

      // Der Stream liefert die Spieler-Sicht ohne Lösungen. Jede Änderung holt
      // deshalb die Vollansicht frisch.
      void loadView();
    },
    [loadView],
  );

  useGameStream(
    gameId,
    typeof token === "string" && view?.status === "generating",
    handleStream,
    streamNonce,
  );

  // Sicherheitsnetz, falls der Stream hängt oder der Mobilfunk ihn kappt.
  useEffect(() => {
    if (typeof token !== "string" || view?.status !== "generating") {
      return;
    }

    const timer = window.setInterval(() => {
      void loadView();
    }, POLL_MS);

    return () => window.clearInterval(timer);
  }, [loadView, token, view?.status]);

  useEffect(() => {
    if (view?.status !== "generating") {
      setStalled(false);
      return;
    }

    const timer = window.setInterval(() => {
      setStalled(
        lastActivity.current > 0 &&
          Date.now() - lastActivity.current > STALL_SECONDS * 1000,
      );
    }, 5000);

    return () => window.clearInterval(timer);
  }, [view?.status]);

  async function regenerate(ordinal: number) {
    if (!token || regenerating.includes(ordinal)) {
      return;
    }

    setActionError(null);
    setRegenerating((current) => [...current, ordinal]);

    try {
      const response = await fetch(
        `/api/games/${gameId}/questions/${ordinal}/regenerate`,
        {
          method: "POST",
          headers: { authorization: `Bearer ${token}` },
        },
      );

      if (!response.ok) {
        const body = (await response.json().catch(() => null)) as ApiErrorBody | null;
        setActionError(
          body?.error?.message ??
            "Die Frage konnte nicht neu erzeugt werden. Bitte versuch es nochmal.",
        );
        setRegenerating((current) => current.filter((value) => value !== ordinal));
        if (response.status === 409) {
          void loadView();
        }
        return;
      }

      lastActivity.current = Date.now();
      setView((current) => (current ? { ...current, status: "generating" } : current));
      void loadView();
    } catch {
      setActionError("Die Verbindung war kurz weg. Bitte versuch es nochmal.");
      setRegenerating((current) => current.filter((value) => value !== ordinal));
    }
  }

  const questionsByOrdinal = useMemo(() => {
    const map = new Map<number, PreviewQuestion>();
    for (const question of view?.game?.questions ?? []) {
      map.set(question.ordinal, question);
    }
    return map;
  }, [view]);

  if (token === null) {
    return (
      <Card className={styles.stateCard}>
        <span className={styles.eyebrow}>Vorschau</span>
        <h2 className={styles.stateTitle}>Vorschau nur auf dem Erstellgerät</h2>
        <p className={styles.lead}>
          Der Zugang zum Spiel ist auf diesem Gerät nicht gespeichert. Öffne diese Seite
          auf dem Gerät, auf dem du das Spiel erzeugt hast.
        </p>
      </Card>
    );
  }

  if (loadError) {
    return (
      <Card className={styles.stateCard}>
        <span className={styles.eyebrow}>Vorschau</span>
        <h2 className={styles.stateTitle}>
          {loadError.terminal ? "Nicht mehr verfügbar" : "Das hat nicht geklappt"}
        </h2>
        <p className={styles.lead}>{loadError.message}</p>
        {loadError.terminal ? (
          <Link className={styles.linkButton} href="/create">
            Neues Spiel anlegen
          </Link>
        ) : (
          <Button variant="primary" onClick={() => void loadView()}>
            Nochmal versuchen
          </Button>
        )}
      </Card>
    );
  }

  if (!view || (loading && !view)) {
    return (
      <Card className={styles.stateCard}>
        <p className={styles.lead} role="status">
          Vorschau wird geladen …
        </p>
      </Card>
    );
  }

  const isEscape = view.game?.type === "escape_room";
  const escapeRooms = view.game?.rooms ?? [];
  const expected = view.expected_question_count;
  const readyCount = isEscape ? escapeRooms.length : questionsByOrdinal.size;
  const progressMax = Math.max(isEscape ? 3 : expected, 1);
  const progressLabel = isEscape
    ? `${escapeRooms.length} von 3 Räumen fertig`
    : `${readyCount} von ${expected} Fragen fertig`;
  const status = view.status;
  const title = view.game?.title ?? "Dein Spiel";

  return (
    <section className={styles.preview} aria-labelledby="preview-title">
      <div className={styles.summary}>
        <div className={styles.summaryHead}>
          <div>
            <span className={styles.eyebrow}>Vorschau</span>
            <h2 id="preview-title" className={styles.summaryTitle}>
              {title}
            </h2>
            <p className={styles.meta}>
              {view.game?.grade_level ?? "Klassenstufe offen"} ·{" "}
              {isEscape
                ? progressLabel
                : `${readyCount} von ${expected} ${
                    expected === 1 ? "Frage" : "Fragen"
                  } fertig`}
            </p>
          </div>
          <span className={`${styles.status} ${styles[status]}`} role="status">
            {STATUS_LABEL[status]}
          </span>
        </div>

        <Progress
          value={readyCount}
          max={progressMax}
          label={progressLabel}
        />

        {status === "generating" ? (
          <p className={styles.notice} role="status">
            Die Fragen entstehen gerade. Diese Seite aktualisiert sich von selbst.
          </p>
        ) : null}

        {status === "partial" ? (
          <p className={styles.noticeWarm} role="status">
            Nicht alle Fragen konnten erzeugt werden. Du kannst die fehlenden Fragen neu
            erzeugen.
          </p>
        ) : null}

        {status === "failed" ? (
          <p className={styles.error} role="alert">
            Es sind keine Fragen entstanden. Erzeuge die Fragen neu oder lege ein neues
            Spiel an.
          </p>
        ) : null}

        {streamError ? (
          <p className={styles.noticeWarm} role="status">
            {streamError}
          </p>
        ) : null}

        {stalled ? (
          <p className={styles.noticeWarm} role="status">
            Das dauert länger als sonst.
          </p>
        ) : null}

        {status === "generating" ? (
          <Button
            variant="ghost"
            onClick={() => {
              setStreamNonce((value) => value + 1);
              void loadView();
            }}
          >
            Nochmal verbinden
          </Button>
        ) : null}

        {actionError ? (
          <p className={styles.error} role="alert">
            {actionError}
          </p>
        ) : null}
      </div>

      {isEscape ? (
        <EscapeRooms rooms={escapeRooms} mode={view.game?.mode} />
      ) : (
      <ol className={styles.questions}>
        {Array.from({ length: expected }, (_, index) => index + 1).map((ordinal) => {
          const question = questionsByOrdinal.get(ordinal);
          const busy = regenerating.includes(ordinal);

          if (!question) {
            return (
              <li key={ordinal} className={styles.questionItem}>
                <div className={`${styles.question} ${styles.missing}`}>
                  <div className={styles.questionHead}>
                    <span className={styles.number}>Frage {ordinal}</span>
                    {busy || status === "generating" ? (
                      <span className={styles.busy} role="status">
                        Entsteht gerade …
                      </span>
                    ) : (
                      <Button
                        variant="soft"
                        onClick={() => void regenerate(ordinal)}
                        disabled={busy}
                      >
                        Neu erzeugen
                      </Button>
                    )}
                  </div>
                  <p className={styles.missingText}>
                    {status === "generating"
                      ? "Diese Frage wird gerade erzeugt."
                      : "Diese Frage fehlt noch."}
                  </p>
                </div>
              </li>
            );
          }

          return (
            <li key={ordinal} className={styles.questionItem}>
              <div className={styles.question}>
                <div className={styles.questionHead}>
                  <div className={styles.questionMeta}>
                    <span className={styles.number}>Frage {ordinal}</span>
                    <span className={styles.typeChip}>
                      {questionTypeLabel(question.type)}
                    </span>
                  </div>
                  <div className={styles.questionActions}>
                    {busy ? (
                      <span className={styles.busy} role="status">
                        Wird neu erzeugt …
                      </span>
                    ) : null}
                    <Button
                      variant="ghost"
                      onClick={() => void regenerate(ordinal)}
                      disabled={busy}
                    >
                      Neu erzeugen
                    </Button>
                  </div>
                </div>

                <p className={styles.prompt}>
                  <RichText text={question.prompt} format={question.format} inline />
                </p>

                <QuestionImage src={question.image_url} alt={question.image_alt} />

                {question.diagram_svg ? (
                  <div
                    className={styles.diagram}
                    role="img"
                    aria-label={question.alt_text ?? "Diagramm zur Frage"}
                    dangerouslySetInnerHTML={{ __html: question.diagram_svg }}
                  />
                ) : null}

                <QuestionAnswers question={question} />

                <div className={styles.explanation}>
                  <span className={styles.explanationLabel}>Erklärung</span>
                  <RichText text={question.explanation} format={question.format} />
                </div>

                {typeof token === "string" && view.game?.type === "quiz_race" ? (
                  <QuestionImageUpload
                    gameId={gameId}
                    ordinal={ordinal}
                    token={token}
                    currentImageUrl={question.image_url}
                    currentImageAlt={question.image_alt}
                    isHotspot={normalizeQuestionType(question.type) === "hotspot"}
                    disabled={busy}
                    onUploaded={(image) =>
                      setView((current) =>
                        current ? withUploadedImage(current, ordinal, image) : current,
                      )
                    }
                    onStale={() => void loadView()}
                  />
                ) : null}
              </div>
            </li>
          );
        })}
      </ol>
      )}
    </section>
  );
}
