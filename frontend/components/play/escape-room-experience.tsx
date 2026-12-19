"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { QrCode } from "@/components/share/qr-code";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import type {
  AnswerFeedback,
  AnswerGiven,
  ApiErrorBody,
  EscapeState,
  PlaySnapshot,
  PublicEscapeRoom,
  PublicGame,
  PublicQuestion,
  TeamView,
} from "@/lib/play-types";

import styles from "./escape-room-experience.module.css";
import { QuizRaceRenderer } from "./quiz-race-renderer";

type VisibleQuestion = {
  ref: string;
  question: PublicQuestion;
};

type OpenFeedback = {
  ref: string;
  given: AnswerGiven;
  feedback: AnswerFeedback;
};

type PuzzleDone = {
  explanation: string;
  itemName: string | null;
};

type PostResult<T> =
  | { ok: true; data: T }
  | { ok: false; status: number; code?: string; message: string };

function visibleQuestions(room: PublicEscapeRoom): VisibleQuestion[] {
  return room.questions.map((question) => ({
    ref: `r${room.ordinal}_q${question.ordinal}`,
    question,
  }));
}

async function postJson<T>(url: string, body: unknown): Promise<PostResult<T>> {
  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = (await response.json().catch(() => null)) as
      | T
      | ApiErrorBody
      | null;
    if (!response.ok) {
      const error = data as ApiErrorBody | null;
      return {
        ok: false,
        status: response.status,
        code: error?.error?.code,
        message:
          error?.error?.message ??
          "Das hat nicht geklappt. Bitte versuche es nochmal.",
      };
    }
    return { ok: true, data: data as T };
  } catch {
    return {
      ok: false,
      status: 0,
      message: "Die Verbindung war kurz weg. Bitte versuche es nochmal.",
    };
  }
}

type EscapeRoomExperienceProps = {
  gameId: string;
  snapshot: PlaySnapshot;
  playerId: string;
  playerName: string;
};

export function EscapeRoomExperience({
  gameId,
  snapshot,
  playerId,
  playerName,
}: EscapeRoomExperienceProps) {
  const [state, setState] = useState<EscapeState | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [inviteOverride, setInviteOverride] = useState<boolean | null>(null);
  const [showRelease, setShowRelease] = useState(false);
  const [feedback, setFeedback] = useState<OpenFeedback | null>(null);
  const [answerError, setAnswerError] = useState<string | null>(null);
  const [doorNotice, setDoorNotice] = useState<string | null>(null);
  const [puzzleAnswer, setPuzzleAnswer] = useState("");
  const [puzzleError, setPuzzleError] = useState<string | null>(null);
  const [puzzleDone, setPuzzleDone] = useState<PuzzleDone | null>(null);
  const [totalScore, setTotalScore] = useState<number | null>(null);
  const [attempt, setAttempt] = useState(0);

  const applyState = useCallback((next: EscapeState) => {
    setState((current) =>
      current ? { ...next, game: next.game ?? current.game } : next,
    );
  }, []);

  const loadState = useCallback(async () => {
    if (!playerId) {
      return;
    }
    const params = new URLSearchParams({
      player_id: playerId,
      player_name: playerName,
    });
    try {
      const response = await fetch(
        `/api/games/${gameId}/state?${params.toString()}`,
        { cache: "no-store" },
      );
      if (!response.ok) {
        const body = (await response.json().catch(() => null)) as
          | ApiErrorBody
          | null;
        setLoadError(
          body?.error?.message ?? "Wir konnten den Raum nicht laden.",
        );
        return;
      }
      setState((await response.json()) as EscapeState);
      setLoadError(null);
    } catch {
      setLoadError(
        "Wir konnten den Raum nicht laden. Prüfe deine Verbindung.",
      );
    }
  }, [gameId, playerId, playerName]);

  useEffect(() => {
    void loadState();
  }, [loadState]);

  const shouldPoll = Boolean(
    state && state.mode === "team" && state.team_id && !state.finished,
  );

  // Teamfortschritt sichtbar halten, ohne den Raum neu zu laden.
  useEffect(() => {
    if (!shouldPoll) {
      return;
    }
    const timer = window.setInterval(() => {
      void loadState();
    }, 4000);
    return () => window.clearInterval(timer);
  }, [loadState, shouldPoll]);

  const game: PublicGame | undefined = state?.game ?? snapshot.game ?? undefined;
  const mode = state?.mode ?? game?.mode ?? "solo";
  const title = game?.title ?? "Escape Room";
  const room =
    game?.rooms?.find((item) => item.id === state?.current_room) ?? null;

  async function createTeam() {
    if (busy) {
      return;
    }
    setBusy(true);
    setActionError(null);
    const result = await postJson<TeamView>(`/api/games/${gameId}/teams`, {
      player_id: playerId,
      player_name: playerName,
    });
    if (result.ok) {
      setState(result.data.state);
    } else {
      setActionError(result.message);
    }
    setBusy(false);
  }

  const joinWithCode = useCallback(
    async (rawCode: string) => {
      const code = rawCode.trim();
      if (!code) {
        return;
      }
      setBusy(true);
      setActionError(null);
      const result = await postJson<TeamView>(
        `/api/games/${gameId}/teams/join`,
        { player_id: playerId, player_name: playerName, code },
      );
      if (result.ok) {
        setState(result.data.state);
        window.history.replaceState(null, "", window.location.pathname);
      } else {
        setActionError(result.message);
      }
      setBusy(false);
    },
    [gameId, playerId, playerName],
  );

  // Beitritt läuft nur über den Team-Link (?team=CODE) oder QR-Code, nicht
  // über ein frei eingetipptes Feld. Der Code steckt im geteilten Link.
  const autoJoinAttempted = useRef(false);
  useEffect(() => {
    if (!state || autoJoinAttempted.current) {
      return;
    }
    const code = new URLSearchParams(window.location.search).get("team")?.trim();
    if (!code) {
      return;
    }
    if (state.mode === "team" && state.team_id) {
      window.history.replaceState(null, "", window.location.pathname);
      return;
    }
    if (state.mode !== "team") {
      return;
    }
    autoJoinAttempted.current = true;
    void joinWithCode(code);
  }, [state, joinWithCode]);

  async function releaseSeat(seat: string) {
    if (busy) {
      return;
    }
    setBusy(true);
    setActionError(null);
    const result = await postJson<EscapeState>(
      `/api/games/${gameId}/teams/release-seat`,
      { player_id: playerId, seat },
    );
    if (result.ok) {
      applyState(result.data);
      setShowRelease(false);
    } else {
      setActionError(result.message);
    }
    setBusy(false);
  }

  async function submitQuestion(given: AnswerGiven) {
    if (!state || !room || pending) {
      return;
    }
    const unsolved = visibleQuestions(room).filter(
      (item) => !state.solved_items.includes(item.ref),
    );
    const active = unsolved[0];
    if (!active) {
      return;
    }

    setPending(true);
    setAnswerError(null);
    const result = await postJson<AnswerFeedback>("/api/answers", {
      game_id: gameId,
      player_id: playerId,
      player_name: playerName,
      item_ref: active.ref,
      given,
    });
    if (!result.ok) {
      if (
        result.status === 409 &&
        (result.code === "room_locked" || result.code === "game_finished")
      ) {
        await loadState();
      }
      setAnswerError(result.message);
      setPending(false);
      return;
    }
    const next = result.data;
    setFeedback({ ref: active.ref, given, feedback: next });
    if (next.state) {
      applyState(next.state);
    }
    setTotalScore(next.total_score);
    if (next.door_opened) {
      setDoorNotice(next.explanation);
    }
    setPending(false);
  }

  function continueQuestion() {
    setFeedback(null);
    setAnswerError(null);
    setAttempt((value) => value + 1);
  }

  async function submitPuzzle(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!state || !room || pending) {
      return;
    }
    const answer = puzzleAnswer.trim();
    if (!answer) {
      setPuzzleError("Tippe die gemeinsame Lösung ein.");
      return;
    }
    setPending(true);
    setPuzzleError(null);
    const result = await postJson<AnswerFeedback>("/api/answers", {
      game_id: gameId,
      player_id: playerId,
      player_name: playerName,
      item_ref: `r${room.ordinal}_puzzle`,
      given: { text: answer },
    });
    if (!result.ok) {
      if (result.status === 409 && result.code === "room_locked") {
        await loadState();
      }
      setPuzzleError(result.message);
      setPending(false);
      return;
    }
    const next = result.data;
    if (next.state) {
      applyState(next.state);
    }
    setTotalScore(next.total_score);
    if (next.correct) {
      const item = game?.rooms
        ?.flatMap((entry) => [entry.item])
        .find((entry) => entry.id === next.item_gained);
      setPuzzleAnswer("");
      setPuzzleError(null);
      setPuzzleDone({
        explanation: next.explanation,
        itemName: item?.name ?? null,
      });
    } else {
      setPuzzleError(next.explanation);
    }
    setPending(false);
  }

  if (loadError) {
    return (
      <Card className={styles.card}>
        <h1 className={styles.title}>Das hat nicht geklappt</h1>
        <p className={styles.lead}>{loadError}</p>
        <Button
          variant="primary"
          className={styles.wide}
          onClick={() => {
            setLoadError(null);
            void loadState();
          }}
        >
          Nochmal versuchen
        </Button>
      </Card>
    );
  }

  if (!state) {
    return (
      <Card className={styles.card}>
        <p className={styles.lead} role="status">
          Raum wird geladen …
        </p>
      </Card>
    );
  }

  if (mode === "team" && !state.team_id) {
    return (
      <Card className={styles.card}>
        <span className={styles.kicker}>{title}</span>
        <h1 className={styles.title}>Spiel im Team</h1>
        <p className={styles.lead}>
          Ihr löst diesen Escape Room zu {game?.team_size ?? 2} Personen. Jedes
          Rätsel seht ihr gemeinsam, aber jede Person kennt nur eigene Hinweise.
          Sprecht euch ab, sonst bleibt die Tür zu.
        </p>
        <Button
          variant="primary"
          className={styles.wide}
          disabled={busy}
          onClick={() => void createTeam()}
        >
          Team erstellen
        </Button>
        <p className={styles.hint}>
          Mitspieler:innen kommen über den Team-Link oder QR-Code dazu. Beides
          erscheint, sobald das Team erstellt ist.
        </p>
        {actionError ? (
          <p className={styles.error} role="alert">
            {actionError}
          </p>
        ) : null}
      </Card>
    );
  }

  if (state.finished || state.current_room === "exit") {
    return (
      <Card className={styles.card}>
        <span className={styles.kicker}>{title}</span>
        <h1 className={styles.title}>{game?.exit?.label ?? "Ausgang"}</h1>
        <p className={styles.lead}>
          {game?.exit?.finish_text ?? "Ihr habt es geschafft!"}
        </p>
        {totalScore !== null ? (
          <p className={styles.bigScore}>{totalScore} Punkte</p>
        ) : null}
        {state.inventory.length > 0 ? (
          <Inventory inventory={state.inventory} game={game} />
        ) : null}
      </Card>
    );
  }

  if (!game || !room) {
    return (
      <Card className={styles.card}>
        <h1 className={styles.title}>Der Raum fehlt gerade</h1>
        <p className={styles.lead}>
          Wir konnten den aktuellen Raum nicht laden. Bitte lade die Seite neu.
        </p>
      </Card>
    );
  }

  const unsolved = visibleQuestions(room).filter(
    (item) => !state.solved_items.includes(item.ref),
  );
  const activeQuestion = feedback
    ? (visibleQuestions(room).find((item) => item.ref === feedback.ref) ??
      unsolved[0] ??
      null)
    : (unsolved[0] ?? null);
  const activeFeedback =
    feedback && activeQuestion && feedback.ref === activeQuestion.ref
      ? feedback
      : null;
  const joinUrl =
    state.mode === "team" && state.team_code
      ? `${typeof window !== "undefined" ? window.location.origin : ""}/play/${gameId}?team=${encodeURIComponent(state.team_code)}`
      : null;
  const hasFreeSeat =
    state.mode === "team" && state.members.some((member) => !member.occupied);
  // Solange ein Sitz frei ist, ist der Einladen Bereich offen; der Button
  // kann ihn zuklappen und im vollen Team wieder aufklappen.
  const showInvite = inviteOverride ?? hasFreeSeat;

  return (
    <div className={styles.stack}>
      <Card className={styles.card}>
        <div className={styles.top}>
          <div>
            <span className={styles.kicker}>{title}</span>
            <h1 className={styles.title}>{room.name}</h1>
          </div>
          {totalScore !== null ? (
            <b className={styles.points} aria-live="polite">
              {totalScore} Punkte
            </b>
          ) : null}
        </div>
        <p className={styles.roomMeta} role="status">
          Raum {room.ordinal} von {game.rooms?.length ?? 3}
        </p>
        <p className={styles.intro}>{room.intro}</p>

        {state.mode === "team" ? (
          <section className={styles.team} aria-label="Team">
            <div className={styles.teamHead}>
              <span>Team</span>
              <div className={styles.teamActions}>
                <Button
                  variant="ghost"
                  className={styles.small}
                  onClick={() => setInviteOverride(!showInvite)}
                >
                  {showInvite ? "Einladen schließen" : "Team einladen"}
                </Button>
                <Button
                  variant="ghost"
                  className={styles.small}
                  disabled={busy}
                  onClick={() => setShowRelease((value) => !value)}
                >
                  Sitz freigeben
                </Button>
              </div>
            </div>
            <ul className={styles.members}>
              {state.members.map((member) => (
                <li
                  key={member.seat}
                  className={
                    member.occupied ? styles.member : styles.memberFree
                  }
                >
                  <span className={styles.seat} aria-hidden="true">
                    {member.seat}
                  </span>
                  <span className={styles.memberName}>
                    {member.occupied ? member.player_name : "frei"}
                    {member.seat === state.seat ? " (du)" : ""}
                  </span>
                  {state.released_seats.includes(member.seat) ? (
                    <span className={styles.memberMeta}>freigegeben</span>
                  ) : null}
                </li>
              ))}
            </ul>
            {joinUrl && showInvite ? (
              <div className={styles.invite}>
                <p className={styles.hint}>
                  Mitspielen: QR-Code scannen oder Link öffnen. Der Beitritt
                  läuft automatisch, ohne Code eintippen.
                </p>
                <div className={styles.inviteBody}>
                  <div className={styles.inviteQr}>
                    <QrCode value={joinUrl} label="QR-Code zum Teambeitritt" />
                  </div>
                  <a className={styles.inviteLink} href={joinUrl}>
                    {joinUrl}
                  </a>
                </div>
              </div>
            ) : null}
            {showRelease ? (
              <div className={styles.release}>
                <p className={styles.hint}>
                  Fehlt jemand, könnt ihr den Sitz freigeben. Seine Hinweise
                  werden dann für euch sichtbar.
                </p>
                <div className={styles.releaseRow}>
                  {state.members
                    .filter((member) => member.seat !== state.seat)
                    .map((member) => {
                      const released = state.released_seats.includes(
                        member.seat,
                      );
                      return (
                        <Button
                          key={member.seat}
                          variant="soft"
                          disabled={busy || released}
                          onClick={() => void releaseSeat(member.seat)}
                        >
                          {released
                            ? `Sitz ${member.seat} ist frei`
                            : `Sitz ${member.seat} freigeben`}
                        </Button>
                      );
                    })}
                </div>
              </div>
            ) : null}
            {actionError ? (
              <p className={styles.error} role="alert">
                {actionError}
              </p>
            ) : null}
          </section>
        ) : null}

        {state.inventory.length > 0 ? (
          <Inventory inventory={state.inventory} game={game} />
        ) : null}

        {state.mode === "team" ? (
          puzzleDone ? (
            <section className={styles.doorNotice} role="status">
              <div>
                <p>{puzzleDone.explanation}</p>
                {puzzleDone.itemName ? (
                  <p>Gegenstand gefunden: {puzzleDone.itemName}</p>
                ) : null}
              </div>
              <Button variant="soft" onClick={() => setPuzzleDone(null)}>
                Weiter
              </Button>
            </section>
          ) : room.puzzle ? (
            <section className={styles.puzzle} aria-label="Rätsel">
              <p className={styles.questionLabel}>
                {room.puzzle.kind === "cipher"
                  ? "Geheimbotschaft"
                  : "Gemeinsames Rätsel"}
              </p>
              <h2 className={styles.subtitle}>{room.puzzle.prompt}</h2>
              <div className={styles.clueList}>
                {room.puzzle.clues.map((clue) => (
                  <div key={clue.seat} className={styles.clueCard}>
                    <span className={styles.clueLabel}>
                      {clue.seat === state.seat
                        ? `Deine Hinweise · Sitz ${clue.seat}`
                        : `Hinweise von Sitz ${clue.seat} (freigegeben)`}
                    </span>
                    <ul>
                      {clue.lines.map((line, index) => (
                        <li key={index}>{line}</li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
              {room.puzzle.clues.length > 0 &&
              room.puzzle.clues.every((clue) => clue.seat === state.seat) ? (
                <p className={styles.hint}>
                  Nur du siehst diese Hinweise. Sag sie deinem Team, bevor ihr
                  antwortet.
                </p>
              ) : null}
              <form className={styles.form} onSubmit={submitPuzzle}>
                <Input
                  id="puzzle-answer"
                  label="Gemeinsame Lösung"
                  value={puzzleAnswer}
                  onChange={(event) => setPuzzleAnswer(event.target.value)}
                  placeholder="Lösung aus allen Hinweisen"
                  maxLength={12}
                  autoComplete="off"
                  autoCapitalize="characters"
                />
                <Button
                  variant="primary"
                  type="submit"
                  className={styles.wide}
                  disabled={pending || !puzzleAnswer.trim()}
                >
                  {pending ? "Wird geprüft …" : "Lösung prüfen"}
                </Button>
              </form>
              {puzzleError ? (
                <p className={styles.error} role="alert">
                  {puzzleError}
                </p>
              ) : null}
              {state.door_attempts > 0 ? (
                <p className={styles.hint}>
                  Fehlversuche an diesem Rätsel: {state.door_attempts}
                </p>
              ) : null}
            </section>
          ) : null
        ) : (
          <>
            {doorNotice ? (
              <div className={styles.doorNotice} role="status">
                <p>{doorNotice}</p>
                <Button variant="soft" onClick={() => setDoorNotice(null)}>
                  Weiter
                </Button>
              </div>
            ) : null}
            {activeQuestion ? (
              <section className={styles.question}>
                <QuizRaceRenderer
                  key={`${activeQuestion.ref}-${activeFeedback ? "fb" : "open"}-${attempt}`}
                  game={game}
                  question={activeQuestion.question}
                  given={activeFeedback?.given ?? null}
                  feedback={activeFeedback?.feedback ?? null}
                  feedbackMode="immediate"
                  pending={pending}
                  error={answerError}
                  onSubmit={(given) => void submitQuestion(given)}
                  onContinue={continueQuestion}
                  onSkip={() => undefined}
                />
              </section>
            ) : null}
          </>
        )}
      </Card>
    </div>
  );
}

function Inventory({
  inventory,
  game,
}: {
  inventory: string[];
  game: PublicGame | undefined;
}) {
  const items = new Map(
    (game?.rooms ?? []).map((room) => [room.item.id, room.item]),
  );
  return (
    <section className={styles.inventory} aria-label="Inventar">
      <span className={styles.label}>Inventar</span>
      <ul>
        {inventory.map((id) => (
          <li key={id}>{items.get(id)?.name ?? id}</li>
        ))}
      </ul>
    </section>
  );
}
