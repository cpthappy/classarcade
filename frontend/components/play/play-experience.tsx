"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import type {
  AnswerFeedback,
  AnswerGiven,
  ApiErrorBody,
  PlaySnapshot,
} from "@/lib/play-types";
import { getRenderer } from "@/lib/renderers";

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
        typeof value?.given?.index !== "number" ||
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
  const [viewOrdinal, setViewOrdinal] = useState<number | null>(null);
  const [pending, setPending] = useState(false);
  const [answerError, setAnswerError] = useState<string | null>(null);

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
  }, [gameId]);

  const loadSnapshot = useCallback(async () => {
    try {
      const response = await fetch(`/api/games/${gameId}/play`, {
        cache: "no-store",
      });

      if (!response.ok) {
        const body = (await response.json().catch(() => null)) as ApiErrorBody | null;
        const terminal = response.status === 404 || response.status === 410;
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

      setSnapshot((await response.json()) as PlaySnapshot);
      setLoadError(null);
    } catch {
      setLoadError({
        message: "Wir konnten das Spiel nicht laden. Prüfe deine Verbindung.",
        terminal: false,
      });
    }
  }, [gameId]);

  useEffect(() => {
    void loadSnapshot();
  }, [loadSnapshot]);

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
    questions.find((question) => answers[question.ordinal] === undefined) ?? null;
  const currentQuestion = viewingQuestion ?? nextQuestion;

  const Renderer = snapshot?.game ? getRenderer(snapshot.game.type) : null;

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
        {joined ? (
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
            />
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
            <h1 className={styles.title}>Die Fragen entstehen gerade</h1>
            <p className={styles.lead}>
              Dein Spiel ist angelegt. Sobald die nächste Frage da ist, geht es hier
              weiter.
            </p>
            <Progress
              value={answeredCount}
              max={Math.max(expected, 1)}
              label={`${answeredCount} von ${expected} beantwortet`}
            />
            <Button
              variant="ghost"
              className={styles.wide}
              onClick={() => void loadSnapshot()}
            >
              Nochmal prüfen
            </Button>
          </Card>
        )}
      </main>
    </div>
  );
}
