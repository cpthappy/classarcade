"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { LanguageToggle } from "@/components/language-toggle";
import { ThemeToggle } from "@/components/theme-toggle";
import { IconChevronLeft, IconChevronRight } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { apiFetch } from "@/lib/api";
import { useDocumentTitle, useI18n } from "@/lib/i18n/context";
import {
  resolveLocalText,
  type LocalText,
} from "@/lib/i18n/local-text";
import { resolveLocaleTag } from "@/lib/i18n/locale";
import type { MessageKey } from "@/lib/i18n/translate";
import type {
  AnswerAck,
  AnswerFeedback,
  AnswerGiven,
  ApiErrorBody,
  FeedbackMode,
  FinishResult,
  GameStatus,
  PlaySnapshot,
} from "@/lib/play-types";
import { formatPoints } from "@/lib/format";
import {
  readExamAnswers,
  readStoredAnswers,
  writeExamAnswers,
  writeStoredAnswers,
  type StoredAnswer,
} from "@/lib/play-storage";
import { getRenderer } from "@/lib/renderers";
import { useGameStream, type GameStreamEvent } from "@/lib/use-game-stream";

import { EscapeRoomExperience } from "./escape-room-experience";
import { ExamOverview } from "./exam-overview";
import { FinishConfirmation } from "./finish-confirmation";
import { Leaderboard } from "./leaderboard";
import styles from "./play-experience.module.css";
import { ResultLayout } from "./result-layout";
import { ResultView } from "./result-view";

const PLAYER_ID_KEY = "classarcade.player.id";
const PLAYER_NAME_KEY = "classarcade.player.name";

type LoadError = LocalText & {
  terminal: boolean;
  titleKey?: MessageKey;
};

// Snapshot und SSE liefern dasselbe Format. Beim Zusammenführen gewinnt die
// neuere Frage; eine leere Snapshot-Sicht darf bereits geladene Fragen nicht
// wieder wegnehmen.
function mergeSnapshot(
  current: PlaySnapshot | null,
  incoming: PlaySnapshot,
): PlaySnapshot {
  if (!current?.game) {
    return incoming;
  }
  if (!incoming.game) {
    return { ...incoming, game: current.game };
  }
  // Der Escape Room hat keine Fragenliste auf oberster Ebene und keinen Stream.
  if (current.game.type === "escape_room" || incoming.game.type === "escape_room") {
    return incoming;
  }

  const byOrdinal = new Map(
    current.game.questions.map((question) => [question.ordinal, question]),
  );
  for (const question of incoming.game.questions) {
    byOrdinal.set(question.ordinal, question);
  }

  return {
    ...incoming,
    game: {
      ...incoming.game,
      questions: [...byOrdinal.values()].sort((a, b) => a.ordinal - b.ordinal),
    },
  };
}

const STALL_SECONDS = 60;

type PlayExperienceProps = {
  gameId: string;
};

export function PlayExperience({ gameId }: PlayExperienceProps) {
  const { locale, t, setPlayOverride } = useI18n();
  useDocumentTitle(t("meta.playTitle"));

  const [snapshot, setSnapshot] = useState<PlaySnapshot | null>(null);
  const [loadError, setLoadError] = useState<LoadError | null>(null);
  const [playerId, setPlayerId] = useState<string | null>(null);
  const [playerName, setPlayerName] = useState("");
  const [nameDraft, setNameDraft] = useState("");
  const [nameError, setNameError] = useState<MessageKey | null>(null);
  const [answers, setAnswers] = useState<Record<number, StoredAnswer>>({});
  const [endAnswers, setEndAnswers] = useState<Record<number, AnswerGiven>>({});
  const [result, setResult] = useState<FinishResult | null>(null);
  const [resultCheck, setResultCheck] = useState<
    "idle" | "checking" | "done" | "error"
  >("idle");
  const [examOrdinal, setExamOrdinal] = useState<number | null>(null);
  const [confirmingFinish, setConfirmingFinish] = useState(false);
  const [finishing, setFinishing] = useState(false);
  const [finishError, setFinishError] = useState<LocalText | null>(null);
  const [savedNotice, setSavedNotice] = useState<MessageKey | null>(null);
  const [serverAnswered, setServerAnswered] = useState(0);
  const [skipped, setSkipped] = useState<number[]>([]);
  const [viewOrdinal, setViewOrdinal] = useState<number | null>(null);
  const [pending, setPending] = useState(false);
  const [answerError, setAnswerError] = useState<LocalText | null>(null);
  const [generationError, setGenerationError] = useState<LocalText | null>(
    null,
  );
  const [stalled, setStalled] = useState(false);
  const [streamNonce, setStreamNonce] = useState(0);

  const snapshotRef = useRef<PlaySnapshot | null>(null);
  const lastActivity = useRef(0);
  const signature = useRef("");
  const finishActionRef = useRef<HTMLDivElement>(null);
  const returnFocusToFinish = useRef(false);

  snapshotRef.current = snapshot;

  const gameUiLocale = resolveLocaleTag(snapshot?.game?.ui_language ?? null);

  useEffect(() => {
    setPlayOverride(gameUiLocale);
    return () => setPlayOverride(null);
  }, [gameUiLocale, setPlayOverride]);

  useEffect(() => {
    let id = localStorage.getItem(PLAYER_ID_KEY);
    if (!id) {
      id = crypto.randomUUID();
      localStorage.setItem(PLAYER_ID_KEY, id);
    }

    const storedName = localStorage.getItem(PLAYER_NAME_KEY) ?? "";
    setPlayerId(id);
    setPlayerName(storedName);
    setNameDraft(storedName);
    setAnswers(readStoredAnswers(gameId, id));
    setEndAnswers(readExamAnswers(gameId, id));
    setSkipped([]);
  }, [gameId]);

  const loadSnapshot = useCallback(async () => {
    try {
      const response = await apiFetch(`/api/games/${gameId}/play`, {
        cache: "no-store",
      });

      if (!response.ok) {
        if (response.status === 422) {
          setLoadError({
            key: "play.invalidLinkText",
            titleKey: "play.invalidLinkTitle",
            terminal: true,
          });
          return;
        }

        const body = (await response.json().catch(() => null)) as ApiErrorBody | null;
        const terminal = response.status === 404 || response.status === 410;

        // Ein kurzer Aussetzer beim Nachladen darf die laufende Frage nicht
        // wegnehmen. Der nächste Abgleich versucht es erneut.
        if (!terminal && snapshotRef.current) {
          return;
        }

        setLoadError({
          ...(body?.error?.message
            ? { text: body.error.message }
            : { key: "play.loadFailed" }),
          terminal,
        });
        return;
      }

      const data = (await response.json()) as PlaySnapshot;
      const nextSignature = `${data.status}:${
        data.game?.type === "escape_room"
          ? "escape"
          : (data.game?.questions?.length ?? 0)
      }`;
      if (nextSignature !== signature.current) {
        signature.current = nextSignature;
        lastActivity.current = Date.now();
      }
      setSnapshot((current) => mergeSnapshot(current, data));
      setLoadError(null);
    } catch {
      if (snapshotRef.current) {
        return;
      }

      setLoadError({
        key: "play.loadFailedConnection",
        terminal: false,
      });
    }
  }, [gameId]);

  useEffect(() => {
    void loadSnapshot();
  }, [loadSnapshot]);

  const handleStream = useCallback(
    (event: GameStreamEvent) => {
      lastActivity.current = Date.now();
      setStalled(false);

      if (event.kind === "snapshot") {
        signature.current = `${event.snapshot.status}:${
          event.snapshot.game?.type === "escape_room"
            ? "escape"
            : (event.snapshot.game?.questions?.length ?? 0)
        }`;
        setSnapshot((current) => mergeSnapshot(current, event.snapshot));
        setLoadError(null);
        return;
      }

      if (event.kind === "question") {
        if (!snapshotRef.current?.game) {
          // Ohne Hülle (Titel, Typ) fehlt die Zuordnung zum Renderer. Der
          // Snapshot ist die Wahrheit, also frisch holen.
          void loadSnapshot();
          return;
        }

        setSnapshot((current) => {
          if (!current?.game) {
            return current;
          }
          const exists = current.game.questions.some(
            (question) => question.ordinal === event.question.ordinal,
          );
          const questions = exists
            ? current.game.questions.map((question) =>
                question.ordinal === event.question.ordinal
                  ? event.question
                  : question,
              )
            : [...current.game.questions, event.question];

          return {
            ...current,
            game: {
              ...current.game,
              questions: questions.sort((a, b) => a.ordinal - b.ordinal),
            },
          };
        });
        return;
      }

      if (event.kind === "status") {
        const status = event.status as GameStatus;
        setSnapshot((current) => (current ? { ...current, status } : current));
        if (status !== "generating") {
          void loadSnapshot();
        }
        return;
      }

      if (event.kind === "done") {
        void loadSnapshot();
        return;
      }

      if (event.kind === "error") {
        setGenerationError(
          event.message
            ? { text: event.message }
            : { key: "stream.interrupted" },
        );
      }
    },
    [loadSnapshot],
  );

  useGameStream(
    gameId,
    snapshot?.status === "generating",
    handleStream,
    streamNonce,
  );

  // Sicherheitsnetz: auch wenn der Stream hängt oder der Mobilfunk ihn kappt,
  // holt der Snapshot den Zustand nach.
  useEffect(() => {
    if (snapshot?.status !== "generating") {
      return;
    }

    const timer = window.setInterval(() => {
      void loadSnapshot();
    }, 5000);

    return () => window.clearInterval(timer);
  }, [loadSnapshot, snapshot?.status]);

  // Nach einer Minute ohne neue Frage bekommt die Klasse einen ehrlichen Hinweis.
  useEffect(() => {
    if (snapshot?.status !== "generating") {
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
  }, [snapshot?.status]);

  const rawFeedbackMode: FeedbackMode =
    snapshot?.feedback ?? snapshot?.game?.feedback ?? "immediate";
  // match_pairs liefert laut Vertrag immer sofortiges Feedback.
  const feedbackMode: FeedbackMode =
    rawFeedbackMode === "end" && snapshot?.game?.type !== "match_pairs"
      ? "end"
      : "immediate";
  const isEnd = feedbackMode === "end";
  const joined = playerName.trim().length > 0;

  const loadResult = useCallback(async (): Promise<
    "finished" | "not_finished" | "error"
  > => {
    if (!playerId) {
      return "error";
    }

    try {
      const response = await apiFetch(
        `/api/games/${gameId}/result?player_id=${encodeURIComponent(playerId)}`,
        { cache: "no-store" },
      );

      if (response.ok) {
        const data = (await response.json()) as FinishResult;
        setResult(data);
        setResultCheck("done");
        setConfirmingFinish(false);
        setFinishError(null);
        return "finished";
      }

      const body = (await response.json().catch(() => null)) as
        | ApiErrorBody
        | null;
      if (response.status === 409 && body?.error?.code === "not_finished") {
        return "not_finished";
      }
      if (response.status === 404 || response.status === 410) {
        setLoadError({
          ...(body?.error?.message
            ? { text: body.error.message }
            : { key: "play.loadFailed" }),
          terminal: true,
        });
      }
      return "error";
    } catch {
      return "error";
    }
  }, [gameId, playerId]);

  // Nach dem Neuladen zeigt der Modus end das bereits abgegebene Ergebnis.
  useEffect(() => {
    if (!playerId || !snapshot || !isEnd || resultCheck !== "idle") {
      return;
    }
    setResultCheck("checking");
    void loadResult().then((status) => {
      setResultCheck(status === "error" ? "error" : "done");
    });
  }, [isEnd, loadResult, playerId, resultCheck, snapshot]);

  const handleEndFailure = useCallback(
    async (
      response: Response,
      errorBody: ApiErrorBody | null,
      setError: (message: LocalText) => void,
      fallbackKey: MessageKey,
    ) => {
      const code = errorBody?.error?.code;
      const message = errorBody?.error?.message;
      if (
        (response.status === 409 && code === "answers_locked") ||
        (response.status === 410 && code === "game_closed")
      ) {
        const status = await loadResult();
        if (status !== "finished") {
          setError(message ? { text: message } : { key: fallbackKey });
        }
        return;
      }
      if (response.status === 404 || response.status === 410) {
        setLoadError({
          ...(message ? { text: message } : { key: "play.loadFailed" }),
          terminal: true,
        });
        return;
      }
      setError(message ? { text: message } : { key: fallbackKey });
    },
    [loadResult],
  );

  const questions = useMemo(
    () =>
      [...(snapshot?.game?.questions ?? [])].sort(
        (a, b) => a.ordinal - b.ordinal,
      ),
    [snapshot],
  );

  const answeredCount = isEnd
    ? Math.max(Object.keys(endAnswers).length, serverAnswered)
    : Object.keys(answers).length;
  const score = Object.values(answers).reduce(
    (sum, answer) => sum + answer.feedback.points,
    0,
  );
  const expected = snapshot?.expected_question_count ?? questions.length;
  const openCount = Math.max(expected - answeredCount, 0);
  const answeredOrdinals = new Set(
    Object.keys(endAnswers).map((key) => Number(key)),
  );
  const displayScore = isEnd ? (result ? result.total_score : null) : score;

  const viewingQuestion =
    viewOrdinal !== null
      ? (questions.find((question) => question.ordinal === viewOrdinal) ?? null)
      : null;
  const nextQuestion =
    questions.find(
      (question) =>
        answers[question.ordinal] === undefined &&
        !skipped.includes(question.ordinal),
    ) ?? null;
  const endQuestion =
    questions.find((question) => question.ordinal === examOrdinal) ??
    questions[0] ??
    null;
  const currentQuestion = isEnd
    ? endQuestion
    : viewingQuestion ?? nextQuestion;
  const currentIndex = currentQuestion
    ? questions.findIndex((question) => question.ordinal === currentQuestion.ordinal)
    : -1;
  const previousQuestion = currentIndex > 0 ? questions[currentIndex - 1] : null;
  const nextInExam =
    currentIndex >= 0 && currentIndex < questions.length - 1
      ? questions[currentIndex + 1]
      : null;

  const Renderer = snapshot?.game ? getRenderer(snapshot.game.type) : null;
  const isReadyOrPartial =
    snapshot?.status === "ready" || snapshot?.status === "partial";
  const finishedImmediate =
    !isEnd &&
    joined &&
    !loadError &&
    Renderer !== null &&
    currentQuestion === null &&
    isReadyOrPartial;

  const questionFocusRef = useRef<HTMLDivElement>(null);
  const previousOrdinal = useRef<number | null>(null);

  // Nach "Weiter" landet der Fokus auf der ersten Antwort der neuen Frage,
  // damit die Tastatur nicht im Nichts steht. Die erste Frage bleibt unberührt.
  useEffect(() => {
    const ordinal = currentQuestion?.ordinal ?? null;
    if (ordinal === null) {
      return;
    }
    if (previousOrdinal.current === null) {
      previousOrdinal.current = ordinal;
      return;
    }
    if (previousOrdinal.current === ordinal) {
      return;
    }
    previousOrdinal.current = ordinal;

    const target = questionFocusRef.current?.querySelector<HTMLElement>(
      'button:not(:disabled), input:not(:disabled), textarea:not(:disabled), select:not(:disabled), [tabindex]:not([tabindex="-1"])',
    );
    target?.focus();
  }, [currentQuestion]);

  const submitAnswer = useCallback(
    async (given: AnswerGiven) => {
      if (!currentQuestion || !playerId || !playerName || pending) {
        return;
      }

      setPending(true);
      setAnswerError(null);
      if (isEnd) {
        setSavedNotice(null);
      }

      try {
        const response = await apiFetch("/api/answers", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({
            game_id: gameId,
            player_id: playerId,
            player_name: playerName,
            item_ref: `q${currentQuestion.ordinal}`,
            given,
          }),
        });

        if (isEnd) {
          const body = (await response.json().catch(() => null)) as
            | AnswerAck
            | ApiErrorBody
            | null;

          if (!response.ok) {
            await handleEndFailure(
              response,
              body as ApiErrorBody | null,
              setAnswerError,
              "play.answerNotReceived",
            );
            return;
          }

          const ack = body as AnswerAck | null;
          if (!ack?.accepted) {
            setAnswerError({ key: "play.answerNotReceived" });
            return;
          }

          const ordinal = currentQuestion.ordinal;
          const existed = endAnswers[ordinal] !== undefined;
          const next = { ...endAnswers, [ordinal]: given };
          setEndAnswers(next);
          setServerAnswered(ack.answered);
          writeExamAnswers(gameId, playerId, next);
          setSavedNotice(
            existed ? "play.changeSaved" : "play.answerSaved",
          );
          return;
        }

        const body = (await response.json().catch(() => null)) as
          | AnswerFeedback
          | ApiErrorBody
          | null;

        if (!response.ok) {
          const message = (body as ApiErrorBody | null)?.error?.message;
          setAnswerError(
            message ? { text: message } : { key: "play.answerNotReceived" },
          );
          return;
        }

        const feedback = body as AnswerFeedback;
        const next = {
          ...answers,
          [currentQuestion.ordinal]: { given, feedback },
        };

        setAnswers(next);
        writeStoredAnswers(gameId, playerId, next);
        setViewOrdinal(currentQuestion.ordinal);
      } catch {
        setAnswerError({ key: "play.connectionTypeAgain" });
      } finally {
        setPending(false);
      }
    },
    [
      answers,
      currentQuestion,
      endAnswers,
      gameId,
      handleEndFailure,
      isEnd,
      pending,
      playerId,
      playerName,
    ],
  );

  useEffect(() => {
    if (!confirmingFinish) {
      if (returnFocusToFinish.current) {
        returnFocusToFinish.current = false;
        finishActionRef.current?.querySelector<HTMLButtonElement>("button")?.focus();
      }
      return;
    }

    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape" && !finishing && !pending) {
        event.preventDefault();
        setConfirmingFinish(false);
        setFinishError(null);
      }
    }

    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [confirmingFinish, finishing, pending]);

  const finishExam = useCallback(async () => {
    if (!playerId || !playerName || finishing) {
      return;
    }

    setFinishing(true);
    setFinishError(null);
    try {
      const response = await apiFetch(`/api/games/${gameId}/finish`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          player_id: playerId,
          player_name: playerName,
        }),
      });
      const body = (await response.json().catch(() => null)) as
        | FinishResult
        | ApiErrorBody
        | null;

      if (!response.ok) {
        await handleEndFailure(
          response,
          body as ApiErrorBody | null,
          setFinishError,
          "play.finishFailed",
        );
        return;
      }

      setResult(body as FinishResult);
      setResultCheck("done");
      setConfirmingFinish(false);
      setFinishError(null);
    } catch {
      setFinishError({ key: "play.connectionTryAgain" });
    } finally {
      setFinishing(false);
    }
  }, [finishing, gameId, handleEndFailure, playerId, playerName]);

  function join(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const clean = nameDraft.trim().slice(0, 40);
    if (!clean) {
      setNameError("play.nameRequired");
      return;
    }

    setNameError(null);
    localStorage.setItem(PLAYER_NAME_KEY, clean);
    setPlayerName(clean);
  }

  function continuePlaying() {
    setViewOrdinal(null);
    setAnswerError(null);
  }

  function goToOrdinal(ordinal: number) {
    setExamOrdinal(ordinal);
    setAnswerError(null);
    setSavedNotice(null);
  }

  const skipQuestion = useCallback(() => {
    if (!currentQuestion) {
      return;
    }
    setSkipped((current) =>
      current.includes(currentQuestion.ordinal)
        ? current
        : [...current, currentQuestion.ordinal],
    );
    setViewOrdinal(null);
    setAnswerError(null);
  }, [currentQuestion]);

  const progressLabel = t("play.progress", {
    answered: answeredCount,
    expected,
  });

  return (
    <div className={styles.shell}>
      <header className={styles.bar}>
        <span className={styles.brand}>
          <span className={styles.mark} aria-hidden="true">
            CA
          </span>
          <span className={styles.wordmark}>Class Arcade</span>
        </span>
        <span className={styles.spacer} />
        {joined &&
        snapshot &&
        !loadError &&
        displayScore !== null &&
        snapshot.game?.type !== "escape_room" ? (
          <span className={styles.score} aria-live="polite">
            {formatPoints(displayScore, locale)}
          </span>
        ) : null}
        <LanguageToggle />
        <ThemeToggle />
      </header>

      <main
        className={
          result || finishedImmediate
            ? `${styles.main} ${styles.mainWide}`
            : styles.main
        }
      >
        {loadError ? (
          <Card className={styles.card}>
            <h1 className={styles.title}>
              {loadError.titleKey
                ? t(loadError.titleKey)
                : loadError.terminal
                  ? t("gamePreview.notAvailable")
                  : t("common.failedTitle")}
            </h1>
            <p className={styles.lead}>{resolveLocalText(loadError, t)}</p>
            {loadError.terminal ? null : (
              <Button
                variant="primary"
                className={styles.wide}
                onClick={() => {
                  setLoadError(null);
                  void loadSnapshot();
                }}
              >
                {t("error.retry")}
              </Button>
            )}
          </Card>
        ) : !playerId || !snapshot ? (
          <Card className={styles.card}>
            <p className={styles.lead} role="status">
              {t("play.loadingGame")}
            </p>
          </Card>
        ) : isEnd && result ? (
          snapshot.game ? (
            <ResultView game={snapshot.game} result={result} />
          ) : (
            <Card className={styles.card}>
              <h1 className={styles.title}>{t("play.result")}</h1>
              <p className={styles.bigScore}>
                {formatPoints(result.total_score, locale)}
              </p>
            </Card>
          )
        ) : !joined ? (
          <Card className={styles.card}>
            <span className={styles.kicker}>
              {snapshot.game?.title ?? "Class Arcade"}
            </span>
            <h1 className={styles.title}>{t("play.nameTitle")}</h1>
            <p className={styles.lead}>{t("play.nameLead")}</p>
            <form className={styles.form} onSubmit={join}>
              <Input
                id="player-name"
                label={t("play.nameLabel")}
                value={nameDraft}
                onChange={(event) => {
                  setNameDraft(event.target.value);
                  if (nameError) {
                    setNameError(null);
                  }
                }}
                placeholder={t("play.namePlaceholder")}
                maxLength={40}
                autoComplete="given-name"
                autoFocus
                aria-invalid={nameError ? true : undefined}
              />
              {nameError ? (
                <p className={styles.error} role="alert">
                  {t(nameError)}
                </p>
              ) : null}
              <Button variant="primary" type="submit" className={styles.wide}>
                {t("play.start")}
              </Button>
            </form>
          </Card>
        ) : snapshot.game?.type === "escape_room" ? (
          <EscapeRoomExperience
            gameId={gameId}
            snapshot={snapshot}
            playerId={playerId}
            playerName={playerName}
          />
        ) : isEnd && resultCheck === "error" ? (
          <Card className={styles.card}>
            <h1 className={styles.title}>{t("common.failedTitle")}</h1>
            <p className={styles.lead}>{t("play.resultLoadFailed")}</p>
            <Button
              variant="primary"
              className={styles.wide}
              onClick={() => {
                setResultCheck("idle");
                setLoadError(null);
              }}
            >
              {t("error.retry")}
            </Button>
          </Card>
        ) : isEnd && resultCheck !== "done" ? (
          <Card className={styles.card}>
            <p className={styles.lead} role="status">
              {t("play.resultLoading")}
            </p>
          </Card>
        ) : snapshot.status === "failed" ? (
          <Card className={styles.card}>
            <h1 className={styles.title}>{t("play.generationFailedTitle")}</h1>
            <p className={styles.lead}>{t("play.generationFailedLead")}</p>
          </Card>
        ) : snapshot.game && !Renderer ? (
          <Card className={styles.card}>
            <h1 className={styles.title}>{t("play.unsupportedTypeTitle")}</h1>
            <p className={styles.lead}>{t("play.unsupportedTypeLead")}</p>
          </Card>
        ) : currentQuestion && snapshot.game && Renderer ? (
          <Card className={styles.card}>
            {snapshot.status === "generating" ? (
              <p className={styles.notice} role="status">
                {t("play.generatingNotice")}
              </p>
            ) : null}

            {snapshot.status === "partial" ? (
              <p className={styles.noticeWarm} role="status">
                {t("play.partialNotice")}
              </p>
            ) : null}

            {generationError ? (
              <p className={styles.error} role="alert">
                {resolveLocalText(generationError, t)}{" "}
                {t("play.playAvailable")}
              </p>
            ) : null}

            <div className={styles.meta}>
              <div>
                <span className={styles.kicker}>{snapshot.game.title}</span>
                <p className={styles.metaLine}>
                  {t("play.metaLine", {
                    grade: snapshot.game.grade_level,
                    ordinal: currentQuestion.ordinal,
                    expected,
                  })}
                </p>
              </div>
            </div>

            <Progress
              value={answeredCount}
              max={Math.max(expected, 1)}
              label={progressLabel}
            />

            {isEnd ? (
              <ExamOverview
                expected={expected}
                questions={questions}
                answeredOrdinals={answeredOrdinals}
                currentOrdinal={currentQuestion.ordinal}
                onSelect={goToOrdinal}
              />
            ) : null}

            {isEnd && savedNotice ? (
              <p className={styles.saved} role="status">
                {t(savedNotice)}
              </p>
            ) : null}

            <div ref={questionFocusRef}>
              <Renderer
                key={currentQuestion.ordinal}
                game={snapshot.game}
                question={currentQuestion}
                given={
                  isEnd
                    ? (endAnswers[currentQuestion.ordinal] ?? null)
                    : (answers[currentQuestion.ordinal]?.given ?? null)
                }
                feedback={
                  isEnd
                    ? null
                    : (answers[currentQuestion.ordinal]?.feedback ?? null)
                }
                feedbackMode={feedbackMode}
                pending={pending}
                error={resolveLocalText(answerError, t)}
                onSubmit={submitAnswer}
                onContinue={continuePlaying}
                onDraftChange={() => setSavedNotice(null)}
                onSkip={skipQuestion}
              />
            </div>

            {isEnd ? (
              <div className={styles.examFooter}>
                <div className={styles.navRow}>
                  <Button
                    variant="ghost"
                    className={styles.navButton}
                    disabled={!previousQuestion || pending}
                    onClick={() =>
                      previousQuestion && goToOrdinal(previousQuestion.ordinal)
                    }
                  >
                    <IconChevronLeft />
                    {t("play.back")}
                  </Button>
                  <Button
                    variant="ghost"
                    className={styles.navButton}
                    disabled={!nextInExam || pending}
                    onClick={() =>
                      nextInExam && goToOrdinal(nextInExam.ordinal)
                    }
                  >
                    {t("common.next")}
                    <IconChevronRight />
                  </Button>
                </div>

                <div ref={finishActionRef}>
                  {confirmingFinish ? (
                    <FinishConfirmation
                      openCount={openCount}
                      pending={finishing || pending}
                      error={resolveLocalText(finishError, t)}
                      onConfirm={() => void finishExam()}
                      onCancel={() => {
                        setConfirmingFinish(false);
                        setFinishError(null);
                      }}
                    />
                  ) : (
                    <Button
                      variant="primary"
                      className={styles.wide}
                      disabled={pending}
                      onClick={() => {
                        returnFocusToFinish.current = true;
                        setConfirmingFinish(true);
                        setFinishError(null);
                        setAnswerError(null);
                      }}
                    >
                      {t("play.submitExam")}
                    </Button>
                  )}
                </div>
              </div>
            ) : null}
          </Card>
        ) : isReadyOrPartial ? (
          <ResultLayout
            summary={
              <Card className={styles.card}>
                <span className={styles.kicker}>
                  {snapshot.game?.title ?? "Class Arcade"}
                </span>
                <h1 className={styles.title}>{t("play.doneTitle")}</h1>
                <p className={styles.bigScore}>
                  {formatPoints(score, locale)}
                </p>
                <p className={styles.lead}>
                  {t("play.doneLead", { answered: answeredCount, expected })}
                  {snapshot.status === "partial"
                    ? t("play.doneLeadPartial")
                    : ""}
                </p>
              </Card>
            }
            leaderboard={
              <Leaderboard gameId={gameId} playerId={playerId} />
            }
          />
        ) : (
          <Card className={styles.card}>
            <span className={styles.kicker}>
              {snapshot.game?.title ?? "Class Arcade"}
            </span>
            <h1 className={styles.title}>
              {answeredCount === 0
                ? t("play.waitingFirstTitle")
                : t("play.waitingNextTitle")}
            </h1>
            <p className={styles.lead}>
              {answeredCount === 0
                ? t("play.waitingFirstLead")
                : t("play.waitingNextLead")}
            </p>
            <Progress
              value={answeredCount}
              max={Math.max(expected, 1)}
              label={progressLabel}
            />

            {generationError ? (
              <p className={styles.error} role="alert">
                {resolveLocalText(generationError, t)}
              </p>
            ) : null}

            {stalled ? (
              <p className={styles.noticeWarm} role="status">
                {t("play.stalled")}
              </p>
            ) : null}

            <Button
              variant="ghost"
              className={styles.wide}
              onClick={() => {
                setStreamNonce((value) => value + 1);
                void loadSnapshot();
              }}
            >
              {t("gamePreview.reconnect")}
            </Button>
          </Card>
        )}
      </main>
    </div>
  );
}
