"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import type {
  AnswerFeedback,
  AnswerGiven,
  ApiErrorBody,
  GameStatus,
  PlaySnapshot,
} from "@/lib/play-types";
import { getRenderer } from "@/lib/renderers";
import { useGameStream, type GameStreamEvent } from "@/lib/use-game-stream";

import styles from "./play-experience.module.css";

const PLAYER_ID_KEY = "classarcade.player.id";
const PLAYER_NAME_KEY = "classarcade.player.name";

type StoredAnswer = {
  given: AnswerGiven;
  feedback: AnswerFeedback;
};

type LoadError = {
  message: string;
  terminal: boolean;
};

function answersKey(gameId: string, playerId: string) {
  return `classarcade.play.${gameId}.${playerId}`;
}

function readStoredAnswers(
  gameId: string,
  playerId: string,
): Record<number, StoredAnswer> {
  try {
    const raw = localStorage.getItem(answersKey(gameId, playerId));
    if (!raw) {
      return {};
    }

    const parsed = JSON.parse(raw) as Record<string, StoredAnswer>;
    const clean: Record<number, StoredAnswer> = {};

    for (const [key, value] of Object.entries(parsed)) {
      const ordinal = Number(key);
      if (!Number.isInteger(ordinal) || ordinal < 1) {
        continue;
      }
      if (
        typeof value?.given !== "object" ||
        value.given === null ||
        typeof value?.feedback?.points !== "number"
      ) {
        continue;
      }
      clean[ordinal] = value;
    }

    return clean;
  } catch {
    return {};
  }
}

function writeStoredAnswers(
  gameId: string,
  playerId: string,
  answers: Record<number, StoredAnswer>,
) {
  try {
    localStorage.setItem(answersKey(gameId, playerId), JSON.stringify(answers));
  } catch {
    // Speicher voll oder gesperrt: das Spiel läuft ohne Wiederaufnahme weiter.
  }
}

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
      const nextSignature = `${data.status}:${data.game?.questions.length ?? 0}`;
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
          event.snapshot.game?.questions.length ?? 0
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

  const questions = useMemo(
    () =>
      [...(snapshot?.game?.questions ?? [])].sort(
        (a, b) => a.ordinal - b.ordinal,
      ),
    [snapshot],
  );

  const answeredCount = Object.keys(answers).length;
  const score = Object.values(answers).reduce(
    (sum, answer) => sum + answer.feedback.points,
    0,
  );
  const expected = snapshot?.expected_question_count ?? questions.length;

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
  const currentQuestion = viewingQuestion ?? nextQuestion;

  const Renderer = snapshot?.game ? getRenderer(snapshot.game.type) : null;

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
    [answers, currentQuestion, gameId, pending, playerId, playerName],
  );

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

  const joined = playerName.trim().length > 0;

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
        {joined && snapshot && !loadError ? (
          <span className={styles.score} aria-live="polite">
            {score} {score === 1 ? "Punkt" : "Punkte"}
          </span>
        ) : null}
        <ThemeToggle />
      </header>

      <main className={styles.main}>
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
        ) : snapshot.status === "failed" ? (
          <Card className={styles.card}>
            <h1 className={styles.title}>Das Spiel konnte nicht entstehen</h1>
            <p className={styles.lead}>
              Es sind keine Fragen vorhanden. Bitte deine Lehrkraft, ein neues Spiel
              anzulegen.
            </p>
          </Card>
        ) : !Renderer ? (
          <Card className={styles.card}>
            <h1 className={styles.title}>Dieser Spieltyp geht hier noch nicht</h1>
            <p className={styles.lead}>
              Bitte deine Lehrkraft, ein Quiz zu wählen.
            </p>
          </Card>
        ) : currentQuestion && snapshot.game ? (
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
              <b className={styles.points}>{score}</b>
            </div>

            <Progress
              value={answeredCount}
              max={Math.max(expected, 1)}
              label={`${answeredCount} von ${expected} beantwortet`}
            />

            <div ref={questionFocusRef}>
              <Renderer
                key={currentQuestion.ordinal}
                game={snapshot.game}
                question={currentQuestion}
                given={answers[currentQuestion.ordinal]?.given ?? null}
                feedback={answers[currentQuestion.ordinal]?.feedback ?? null}
                pending={pending}
                error={answerError}
                onSubmit={submitAnswer}
                onContinue={continuePlaying}
                onSkip={skipQuestion}
              />
            </div>
          </Card>
        ) : snapshot.status === "ready" || snapshot.status === "partial" ? (
          <Card className={styles.card}>
            <span className={styles.kicker}>{snapshot.game?.title ?? "Class Arcade"}</span>
            <h1 className={styles.title}>Geschafft!</h1>
            <p className={styles.bigScore}>
              {score} {score === 1 ? "Punkt" : "Punkte"}
            </p>
            <p className={styles.lead}>
              Du hast {answeredCount} von {expected} Fragen beantwortet.
              {snapshot.status === "partial"
                ? " Ein paar Fragen konnten nicht erzeugt werden."
                : ""}
            </p>
          </Card>
        ) : (
          <Card className={styles.card}>
            <span className={styles.kicker}>{snapshot.game?.title ?? "Class Arcade"}</span>
            <h1 className={styles.title}>
              {answeredCount === 0
                ? "Die erste Frage entsteht gerade"
                : "Die nächsten Fragen entstehen gerade"}
            </h1>
            <p className={styles.lead}>
              {answeredCount === 0
                ? "Dein Spiel ist angelegt. Die erste Frage erscheint hier, sobald sie fertig ist."
                : "Du bist mit den bisherigen Fragen durch. Sobald die nächste da ist, geht es hier weiter."}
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
