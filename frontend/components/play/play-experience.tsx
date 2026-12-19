"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { ThemeToggle } from "@/components/theme-toggle";
import { IconChevronLeft, IconChevronRight } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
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

type LoadError = {
  message: string;
  terminal: boolean;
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
  const [snapshot, setSnapshot] = useState<PlaySnapshot | null>(null);
  const [loadError, setLoadError] = useState<LoadError | null>(null);
  const [playerId, setPlayerId] = useState<string | null>(null);
  const [playerName, setPlayerName] = useState("");
  const [nameDraft, setNameDraft] = useState("");
  const [answers, setAnswers] = useState<Record<number, StoredAnswer>>({});
  const [endAnswers, setEndAnswers] = useState<Record<number, AnswerGiven>>({});
  const [result, setResult] = useState<FinishResult | null>(null);
  const [resultCheck, setResultCheck] = useState<
    "idle" | "checking" | "done" | "error"
  >("idle");
  const [examOrdinal, setExamOrdinal] = useState<number | null>(null);
  const [confirmingFinish, setConfirmingFinish] = useState(false);
  const [finishing, setFinishing] = useState(false);
  const [finishError, setFinishError] = useState<string | null>(null);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [serverAnswered, setServerAnswered] = useState(0);
  const [skipped, setSkipped] = useState<number[]>([]);
  const [viewOrdinal, setViewOrdinal] = useState<number | null>(null);
  const [pending, setPending] = useState(false);
  const [answerError, setAnswerError] = useState<string | null>(null);
  const [generationError, setGenerationError] = useState<string | null>(null);
  const [stalled, setStalled] = useState(false);
  const [streamNonce, setStreamNonce] = useState(0);

  const snapshotRef = useRef<PlaySnapshot | null>(null);
  const lastActivity = useRef(0);
  const signature = useRef("");
  const finishActionRef = useRef<HTMLDivElement>(null);
  const returnFocusToFinish = useRef(false);

  snapshotRef.current = snapshot;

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
      const response = await fetch(`/api/games/${gameId}/play`, {
        cache: "no-store",
      });

      if (!response.ok) {
        const body = (await response.json().catch(() => null)) as ApiErrorBody | null;
        const terminal = response.status === 404 || response.status === 410;

        // Ein kurzer Aussetzer beim Nachladen darf die laufende Frage nicht
        // wegnehmen. Der nächste Abgleich versucht es erneut.
        if (!terminal && snapshotRef.current) {
          return;
        }

        setLoadError({
          message:
            body?.error?.message ??
            (terminal
              ? "Dieses Spiel ist nicht mehr verfügbar."
              : "Wir konnten das Spiel nicht laden."),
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
        message: "Wir konnten das Spiel nicht laden. Prüfe deine Verbindung.",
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
        setGenerationError(event.message);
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
      const response = await fetch(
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
          message:
            body?.error?.message ?? "Dieses Spiel ist nicht mehr verfügbar.",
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
      setError: (message: string) => void,
      fallbackMessage: string,
      genericHint: string,
      lockedHint: string,
    ) => {
      const code = errorBody?.error?.code;
      if (
        (response.status === 409 && code === "answers_locked") ||
        (response.status === 410 && code === "game_closed")
      ) {
        const status = await loadResult();
        if (status !== "finished") {
          const message = errorBody?.error?.message ?? fallbackMessage;
          setError(`${message} ${lockedHint}`);
        }
        return;
      }
      if (response.status === 404 || response.status === 410) {
        setLoadError({
          message:
            errorBody?.error?.message ??
            "Dieses Spiel ist nicht mehr verfügbar.",
          terminal: true,
        });
        return;
      }
      const message = errorBody?.error?.message;
      setError(message ? `${message} ${genericHint}` : fallbackMessage);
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
        const response = await fetch("/api/answers", {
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
              "Die Antwort kam nicht an. Bitte tippe nochmal.",
              "Bitte tippe nochmal.",
              "Bitte lade die Seite neu, um dein Ergebnis zu sehen.",
            );
            return;
          }

          const ack = body as AnswerAck | null;
          if (!ack?.accepted) {
            setAnswerError("Die Antwort kam nicht an. Bitte tippe nochmal.");
            return;
          }

          const ordinal = currentQuestion.ordinal;
          const existed = endAnswers[ordinal] !== undefined;
          const next = { ...endAnswers, [ordinal]: given };
          setEndAnswers(next);
          setServerAnswered(ack.answered);
          writeExamAnswers(gameId, playerId, next);
          setSavedNotice(
            existed ? "Änderung gespeichert." : "Antwort gespeichert.",
          );
          return;
        }

        const body = (await response.json().catch(() => null)) as
          | AnswerFeedback
          | ApiErrorBody
          | null;

        if (!response.ok) {
          setAnswerError(
            (body as ApiErrorBody | null)?.error?.message ??
              "Die Antwort kam nicht an. Bitte tippe nochmal.",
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
        setAnswerError("Die Verbindung war kurz weg. Bitte tippe nochmal.");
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
      const response = await fetch(`/api/games/${gameId}/finish`, {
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
          "Die Abgabe hat nicht geklappt. Bitte versuche es nochmal.",
          "Bitte versuche es nochmal.",
          "Bitte versuche es nochmal.",
        );
        return;
      }

      setResult(body as FinishResult);
      setResultCheck("done");
      setConfirmingFinish(false);
      setFinishError(null);
    } catch {
      setFinishError("Die Verbindung war kurz weg. Bitte versuche es nochmal.");
    } finally {
      setFinishing(false);
    }
  }, [finishing, gameId, handleEndFailure, playerId, playerName]);

  function join(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const clean = nameDraft.trim().slice(0, 40);
    if (!clean) {
      return;
    }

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

  return (
    <div className={styles.shell}>
      <header className={styles.bar}>
        <span className={styles.brand}>
          <span className={styles.mark} aria-hidden="true">
            CA
          </span>
          Class Arcade
        </span>
        <span className={styles.spacer} />
        {joined && snapshot && !loadError && displayScore !== null ? (
          <span className={styles.score} aria-live="polite">
            {formatPoints(displayScore)}
          </span>
        ) : null}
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
              {loadError.terminal ? "Nicht mehr verfügbar" : "Das hat nicht geklappt"}
            </h1>
            <p className={styles.lead}>{loadError.message}</p>
            {loadError.terminal ? null : (
              <Button
                variant="primary"
                className={styles.wide}
                onClick={() => {
                  setLoadError(null);
                  void loadSnapshot();
                }}
              >
                Nochmal versuchen
              </Button>
            )}
          </Card>
        ) : !playerId || !snapshot ? (
          <Card className={styles.card}>
            <p className={styles.lead} role="status">
              Spiel wird geladen …
            </p>
          </Card>
        ) : isEnd && result ? (
          snapshot.game ? (
            <ResultView game={snapshot.game} result={result} />
          ) : (
            <Card className={styles.card}>
              <h1 className={styles.title}>Ergebnis</h1>
              <p className={styles.bigScore}>
                {formatPoints(result.total_score)}
              </p>
            </Card>
          )
        ) : !joined ? (
          <Card className={styles.card}>
            <span className={styles.kicker}>
              {snapshot.game?.title ?? "Class Arcade"}
            </span>
            <h1 className={styles.title}>Wie heißt du?</h1>
            <p className={styles.lead}>
              Dein Name erscheint später in der Auswertung. Sonst brauchst du nichts.
            </p>
            <form className={styles.form} onSubmit={join}>
              <Input
                id="player-name"
                label="Dein Name"
                value={nameDraft}
                onChange={(event) => setNameDraft(event.target.value)}
                placeholder="z. B. Anna"
                maxLength={40}
                autoComplete="given-name"
                autoFocus
              />
              <Button variant="primary" type="submit" className={styles.wide}>
                Los geht es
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
            <h1 className={styles.title}>Das hat nicht geklappt</h1>
            <p className={styles.lead}>
              Wir konnten dein Ergebnis nicht laden. Prüfe deine Verbindung und
              versuche es nochmal.
            </p>
            <Button
              variant="primary"
              className={styles.wide}
              onClick={() => {
                setResultCheck("idle");
                setLoadError(null);
              }}
            >
              Nochmal versuchen
            </Button>
          </Card>
        ) : isEnd && resultCheck !== "done" ? (
          <Card className={styles.card}>
            <p className={styles.lead} role="status">
              Ergebnis wird geladen …
            </p>
          </Card>
        ) : snapshot.status === "failed" ? (
          <Card className={styles.card}>
            <h1 className={styles.title}>Das Spiel konnte nicht entstehen</h1>
            <p className={styles.lead}>
              Es sind keine Fragen vorhanden. Bitte deine Lehrkraft, ein neues Spiel
              anzulegen.
            </p>
          </Card>
        ) : snapshot.game && !Renderer ? (
          <Card className={styles.card}>
            <h1 className={styles.title}>Dieser Spieltyp geht hier noch nicht</h1>
            <p className={styles.lead}>
              Bitte deine Lehrkraft, ein Quiz zu wählen.
            </p>
          </Card>
        ) : currentQuestion && snapshot.game && Renderer ? (
          <Card className={styles.card}>
            {snapshot.status === "generating" ? (
              <p className={styles.notice} role="status">
                Die nächsten Fragen entstehen gerade. Du kannst mit dieser schon
                anfangen.
              </p>
            ) : null}

            {snapshot.status === "partial" ? (
              <p className={styles.noticeWarm} role="status">
                Nicht alle Fragen konnten erzeugt werden. Du kannst die vorhandenen
                spielen.
              </p>
            ) : null}

            {generationError ? (
              <p className={styles.error} role="alert">
                {generationError} Bitte spiele die Fragen, die schon da sind.
              </p>
            ) : null}

            <div className={styles.meta}>
              <div>
                <span className={styles.kicker}>{snapshot.game.title}</span>
                <p className={styles.metaLine}>
                  {snapshot.game.grade_level} · Frage {currentQuestion.ordinal} von{" "}
                  {expected}
                </p>
              </div>
              {isEnd ? null : <b className={styles.points}>{score}</b>}
            </div>

            <Progress
              value={answeredCount}
              max={Math.max(expected, 1)}
              label={`${answeredCount} von ${expected} beantwortet`}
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
                {savedNotice}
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
                error={answerError}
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
                    Zurück
                  </Button>
                  <Button
                    variant="ghost"
                    className={styles.navButton}
                    disabled={!nextInExam || pending}
                    onClick={() =>
                      nextInExam && goToOrdinal(nextInExam.ordinal)
                    }
                  >
                    Weiter
                    <IconChevronRight />
                  </Button>
                </div>

                <div ref={finishActionRef}>
                  {confirmingFinish ? (
                    <FinishConfirmation
                      openCount={openCount}
                      pending={finishing || pending}
                      error={finishError}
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
                      Abgeben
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
                <h1 className={styles.title}>Geschafft!</h1>
                <p className={styles.bigScore}>{formatPoints(score)}</p>
                <p className={styles.lead}>
                  Du hast {answeredCount} von {expected} Fragen beantwortet.
                  {snapshot.status === "partial"
                    ? " Ein paar Fragen konnten nicht erzeugt werden."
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
            <span className={styles.kicker}>{snapshot.game?.title ?? "Class Arcade"}</span>
            <h1 className={styles.title}>
              {answeredCount === 0
                ? "Das Spiel entsteht gerade"
                : "Die nächsten Inhalte entstehen gerade"}
            </h1>
            <p className={styles.lead}>
              {answeredCount === 0
                ? "Dein Spiel ist angelegt. Der Inhalt erscheint hier, sobald die Generierung fertig ist."
                : "Du bist mit dem bisherigen Teil durch. Sobald der nächste da ist, geht es hier weiter."}
            </p>
            <Progress
              value={answeredCount}
              max={Math.max(expected, 1)}
              label={`${answeredCount} von ${expected} beantwortet`}
            />

            {generationError ? (
              <p className={styles.error} role="alert">
                {generationError}
              </p>
            ) : null}

            {stalled ? (
              <p className={styles.noticeWarm} role="status">
                Das dauert länger als sonst. Bitte sag deiner Lehrkraft Bescheid.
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
              Nochmal verbinden
            </Button>
          </Card>
        )}
      </main>
    </div>
  );
}
