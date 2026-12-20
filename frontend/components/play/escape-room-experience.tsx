"use client";

import { useCallback, useEffect, useRef, useState, type MutableRefObject } from "react";

import { QrCode } from "@/components/share/qr-code";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n/context";
import {
  resolveLocalText,
  type LocalText,
} from "@/lib/i18n/local-text";
import type {
  AnswerFeedback,
  AnswerGiven,
  ApiErrorBody,
  EscapeState,
  PlaySnapshot,
  PublicEscapeDoor,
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

type OpenedDoor = {
  label: string;
  openText: string;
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

async function postJson<T>(
  url: string,
  body: unknown,
  messages: { generic: string; connection: string },
): Promise<PostResult<T>> {
  try {
    const response = await apiFetch(url, {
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
        message: error?.error?.message ?? messages.generic,
      };
    }
    return { ok: true, data: data as T };
  } catch {
    return { ok: false, status: 0, message: messages.connection };
  }
}

function tokenKey(gameId: string): string {
  return `classarcade.escape.token:${gameId}`;
}

function readStateToken(gameId: string): string | null {
  try {
    return localStorage.getItem(tokenKey(gameId));
  } catch {
    return null;
  }
}

function saveStateToken(gameId: string, token: string | null | undefined): void {
  if (!token) {
    return;
  }
  try {
    localStorage.setItem(tokenKey(gameId), token);
  } catch {
    // Ohne Speicher funktioniert der Einstieg weiter, nur der Reload braucht ein neues Token.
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
  const { t } = useI18n();
  const [state, setState] = useState<EscapeState | null>(null);
  const [loadError, setLoadError] = useState<LocalText | null>(null);
  const [pending, setPending] = useState(false);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [inviteOverride, setInviteOverride] = useState<boolean | null>(null);
  const [showRelease, setShowRelease] = useState(false);
  const [feedback, setFeedback] = useState<OpenFeedback | null>(null);
  const [answerError, setAnswerError] = useState<string | null>(null);
  const [openedDoor, setOpenedDoor] = useState<OpenedDoor | null>(null);
  const [puzzleAnswer, setPuzzleAnswer] = useState("");
  const [puzzleError, setPuzzleError] = useState<string | null>(null);
  const [selectedItem, setSelectedItem] = useState<string | null>(null);
  const [announcement, setAnnouncement] = useState("");
  const [attempt, setAttempt] = useState(0);

  const roomHeadingRef = useRef<HTMLHeadingElement>(null);
  const previousRoom = useRef<string | null>(null);
  const itemButtons = useRef<Record<string, HTMLButtonElement | null>>({});

  const applyState = useCallback(
    (next: EscapeState) => {
      saveStateToken(gameId, next.state_token);
      setState((current) =>
        current ? { ...next, game: next.game ?? current.game } : next,
      );
    },
    [gameId],
  );

  const loadState = useCallback(async () => {
    if (!playerId) {
      return;
    }
    const params = new URLSearchParams({
      player_id: playerId,
      player_name: playerName,
    });
    const token = readStateToken(gameId);
    if (token) {
      params.set("state_token", token);
    }
    try {
      const response = await apiFetch(
        `/api/games/${gameId}/state?${params.toString()}`,
        { cache: "no-store" },
      );
      if (!response.ok) {
        const body = (await response.json().catch(() => null)) as
          | ApiErrorBody
          | null;
        setLoadError(
          body?.error?.message
            ? { text: body.error.message }
            : { key: "escape.loadError" },
        );
        return;
      }
      const next = (await response.json()) as EscapeState;
      applyState(next);
      setLoadError(null);
    } catch {
      setLoadError({ key: "escape.loadErrorConnection" });
    }
  }, [applyState, gameId, playerId, playerName]);

  useEffect(() => {
    void loadState();
  }, [loadState]);

  const game: PublicGame | undefined = state?.game ?? snapshot.game ?? undefined;
  const mode = state?.mode ?? game?.mode ?? "solo";
  const title = game?.title ?? t("escape.titleFallback");
  const room =
    game?.rooms?.find((item) => item.id === state?.current_room) ?? null;
  const totalRooms = game?.rooms?.length ?? 0;

  // Beim Raumwechsel alte Eingaben und Fehler zurücksetzen und den Fokus setzen.
  useEffect(() => {
    if (!state) {
      return;
    }
    const current = state.current_room;
    if (previousRoom.current && previousRoom.current !== current) {
      setPuzzleAnswer("");
      setPuzzleError(null);
      setAnswerError(null);
      setActionError(null);
      setFeedback(null);
      if (current !== "exit" && room) {
        setAnnouncement(
          t("escape.announceRoom", {
            current: room.ordinal,
            total: totalRooms,
            name: room.name,
          }),
        );
      }
      window.requestAnimationFrame(() => roomHeadingRef.current?.focus());
    }
    previousRoom.current = current;
  }, [room, state, t, totalRooms]);

  useEffect(() => {
    if (!selectedItem) {
      return;
    }
    const id = selectedItem;
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        setSelectedItem(null);
        itemButtons.current[id]?.focus();
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [selectedItem]);

  const messages = {
    generic: t("escape.errorGeneric"),
    connection: t("escape.connectionLost"),
  };

  async function createTeam() {
    if (busy) {
      return;
    }
    setBusy(true);
    setActionError(null);
    const result = await postJson<TeamView>(
      `/api/games/${gameId}/teams`,
      {
        player_id: playerId,
        player_name: playerName,
        state_token: readStateToken(gameId) ?? undefined,
      },
      messages,
    );
    if (result.ok) {
      applyState(result.data.state);
    } else {
      setActionError(result.message);
    }
    setBusy(false);
  }

  const joinWithCode = useCallback(
    async (rawCode: string) => {
      const code = rawCode.trim().toUpperCase();
      if (!code) {
        return;
      }
      setBusy(true);
      setActionError(null);
      const result = await postJson<TeamView>(
        `/api/games/${gameId}/teams/join`,
        {
          player_id: playerId,
          player_name: playerName,
          state_token: readStateToken(gameId) ?? undefined,
          code,
        },
        messages,
      );
      if (result.ok) {
        applyState(result.data.state);
        window.history.replaceState(null, "", window.location.pathname);
      } else {
        setActionError(result.message);
      }
      setBusy(false);
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [applyState, gameId, playerId, playerName, t],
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
      {
        player_id: playerId,
        state_token: readStateToken(gameId) ?? undefined,
        seat,
      },
      messages,
    );
    if (result.ok) {
      applyState(result.data);
      setShowRelease(false);
    } else {
      setActionError(result.message);
    }
    setBusy(false);
  }

  function itemNameFor(id: string | null | undefined): string | null {
    if (!id) {
      return null;
    }
    const item = game?.rooms
      ?.flatMap((entry) => [entry.item])
      .find((entry) => entry.id === id);
    return item?.name ?? null;
  }

  function rememberDoor(door: PublicEscapeDoor, feedback: AnswerFeedback) {
    setOpenedDoor({
      label: door.label,
      openText: door.open_text,
      explanation: feedback.explanation,
      itemName: itemNameFor(feedback.item_gained),
    });
    setAnnouncement(
      t("escape.announceDoor", { label: door.label }) +
        (feedback.item_gained
          ? ` ${t("escape.announceItem", {
              name: itemNameFor(feedback.item_gained) ?? feedback.item_gained,
            })}`
          : ""),
    );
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
    const result = await postJson<AnswerFeedback>(
      "/api/answers",
      {
        game_id: gameId,
        player_id: playerId,
        player_name: playerName,
        state_token: readStateToken(gameId) ?? undefined,
        item_ref: active.ref,
        given,
      },
      messages,
    );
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
    if (next.door_opened) {
      rememberDoor(room.door, next);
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
      setPuzzleError(t("escape.answerRequired"));
      return;
    }
    setPending(true);
    setPuzzleError(null);
    const result = await postJson<AnswerFeedback>(
      "/api/answers",
      {
        game_id: gameId,
        player_id: playerId,
        player_name: playerName,
        state_token: readStateToken(gameId) ?? undefined,
        item_ref: `r${room.ordinal}_puzzle`,
        given: { text: answer },
      },
      messages,
    );
    if (!result.ok) {
      if (
        result.status === 409 &&
        (result.code === "room_locked" || result.code === "game_finished")
      ) {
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
    if (next.correct) {
      setPuzzleAnswer("");
      setPuzzleError(null);
      rememberDoor(room.door, next);
    } else {
      setPuzzleError(next.explanation);
    }
    setPending(false);
  }

  if (loadError) {
    return (
      <Card className={styles.card}>
        <h1 className={styles.title}>{t("escape.loadFailedTitle")}</h1>
        <p className={styles.lead}>{resolveLocalText(loadError, t)}</p>
        <Button
          variant="primary"
          className={styles.wide}
          onClick={() => {
            setLoadError(null);
            void loadState();
          }}
        >
          {t("error.retry")}
        </Button>
      </Card>
    );
  }

  if (!state) {
    return (
      <Card className={styles.card}>
        <p className={styles.lead} role="status">
          {t("escape.loading")}
        </p>
      </Card>
    );
  }

  if (mode === "team" && !state.team_id) {
    return (
      <Card className={styles.card}>
        <span className={styles.kicker}>{title}</span>
        <h1 className={styles.title}>{t("escape.teamTitle")}</h1>
        <p className={styles.lead}>
          {t("escape.teamLead", { size: game?.team_size ?? 2 })}
        </p>
        <Button
          variant="primary"
          className={styles.wide}
          disabled={busy}
          onClick={() => void createTeam()}
        >
          {t("escape.createTeam")}
        </Button>
        <p className={styles.hint}>{t("escape.teamJoinHint")}</p>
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
        <h1 className={styles.title} tabIndex={-1} ref={roomHeadingRef}>
          {game?.exit?.label ?? t("escape.exitFallback")}
        </h1>
        <p className={styles.lead}>
          {game?.exit?.finish_text ?? t("escape.finishedFallback")}
        </p>
        {openedDoor ? (
          <section className={styles.doorNotice} role="status">
            <div>
              <b>{openedDoor.label}</b>
              <p>{openedDoor.openText}</p>
              <p>{openedDoor.explanation}</p>
              {openedDoor.itemName ? (
                <p>{t("escape.itemFound", { name: openedDoor.itemName })}</p>
              ) : null}
            </div>
          </section>
        ) : null}
        <p className={styles.bigScore}>
          {t("common.points", { count: state.score ?? 0 })}
        </p>
        <Inventory
          inventory={state.inventory}
          game={game}
          selectedItem={selectedItem}
          onSelect={setSelectedItem}
          itemButtons={itemButtons}
          t={t}
        />
        <RoomOverview rooms={game?.rooms ?? []} solved={state.solved_items} t={t} />
      </Card>
    );
  }

  if (!game || !room) {
    return (
      <Card className={styles.card}>
        <h1 className={styles.title}>{t("escape.roomMissingTitle")}</h1>
        <p className={styles.lead}>{t("escape.roomMissingText")}</p>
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
      <p className={styles.srOnly} aria-live="polite">
        {announcement}
      </p>
      <Card className={styles.card}>
        <div className={styles.top}>
          <div>
            <span className={styles.kicker}>{title}</span>
            <h1
              className={styles.title}
              tabIndex={-1}
              ref={roomHeadingRef}
            >
              {room.name}
            </h1>
          </div>
          <b className={styles.points} aria-live="polite">
            {t("common.points", { count: state.score ?? 0 })}
          </b>
        </div>
        <p className={styles.roomMeta} role="status">
          {t("escape.roomProgress", {
            current: room.ordinal,
            total: totalRooms,
          })}
        </p>
        <p className={styles.intro}>{room.intro}</p>

        {state.mode === "team" ? (
          <section className={styles.team} aria-label={t("escape.team")}>
            <div className={styles.teamHead}>
              <span>{t("escape.team")}</span>
              <div className={styles.teamActions}>
                <Button
                  variant="ghost"
                  className={styles.small}
                  onClick={() => setInviteOverride(!showInvite)}
                >
                  {showInvite ? t("escape.inviteClose") : t("escape.inviteOpen")}
                </Button>
                <Button
                  variant="ghost"
                  className={styles.small}
                  disabled={busy}
                  onClick={() => void loadState()}
                >
                  {t("escape.refresh")}
                </Button>
                <Button
                  variant="ghost"
                  className={styles.small}
                  disabled={busy}
                  onClick={() => setShowRelease((value) => !value)}
                >
                  {t("escape.releaseSeat")}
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
                    {member.occupied ? member.player_name : t("escape.seatFree")}
                    {member.seat === state.seat ? ` ${t("escape.you")}` : ""}
                  </span>
                  {state.released_seats.includes(member.seat) ? (
                    <span className={styles.memberMeta}>
                      {t("escape.released")}
                    </span>
                  ) : null}
                </li>
              ))}
            </ul>
            {joinUrl && showInvite ? (
              <div className={styles.invite}>
                <p className={styles.hint}>{t("escape.inviteHint")}</p>
                <div className={styles.inviteBody}>
                  <div className={styles.inviteQr}>
                    <QrCode value={joinUrl} label={t("escape.qrLabel")} />
                  </div>
                  <a className={styles.inviteLink} href={joinUrl}>
                    {joinUrl}
                  </a>
                </div>
              </div>
            ) : null}
            {showRelease ? (
              <div className={styles.release}>
                <p className={styles.hint}>{t("escape.releaseHint")}</p>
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
                            ? t("escape.seatReleased", { seat: member.seat })
                            : t("escape.seatRelease", { seat: member.seat })}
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

        <Inventory
          inventory={state.inventory}
          game={game}
          selectedItem={selectedItem}
          onSelect={setSelectedItem}
          itemButtons={itemButtons}
          t={t}
        />

        {openedDoor ? (
          <section className={styles.doorNotice} role="status">
            <div>
              <b>{openedDoor.label}</b>
              <p>{openedDoor.openText}</p>
              <p>{openedDoor.explanation}</p>
              {openedDoor.itemName ? (
                <p>{t("escape.itemFound", { name: openedDoor.itemName })}</p>
              ) : null}
            </div>
            <Button variant="soft" onClick={() => setOpenedDoor(null)}>
              {t("escape.continue")}
            </Button>
          </section>
        ) : null}

        {state.mode === "team" ? (
          room.puzzle ? (
            <section className={styles.puzzle} aria-label={t("escape.sharedPuzzle")}>
              <p className={styles.questionLabel}>
                {room.puzzle.kind === "cipher"
                  ? t("escape.cipher")
                  : t("escape.sharedPuzzle")}
              </p>
              <h2 className={styles.subtitle}>{room.puzzle.prompt}</h2>
              <div className={styles.clueList}>
                {room.puzzle.clues.map((clue) => (
                  <div key={clue.seat} className={styles.clueCard}>
                    <span className={styles.clueLabel}>
                      {clue.seat === state.seat
                        ? t("escape.yourClues", { seat: clue.seat })
                        : t("escape.releasedClues", { seat: clue.seat })}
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
                <p className={styles.hint}>{t("escape.cluePrivateHint")}</p>
              ) : null}
              <form className={styles.form} onSubmit={submitPuzzle}>
                <Input
                  id="puzzle-answer"
                  label={t("escape.answerLabel")}
                  value={puzzleAnswer}
                  onChange={(event) => setPuzzleAnswer(event.target.value)}
                  placeholder={t("escape.answerPlaceholder")}
                  maxLength={24}
                  autoComplete="off"
                  autoCapitalize="characters"
                />
                <Button
                  variant="primary"
                  type="submit"
                  className={styles.wide}
                  disabled={pending || !puzzleAnswer.trim()}
                >
                  {pending ? t("escape.checking") : t("escape.checkAnswer")}
                </Button>
              </form>
              {puzzleError ? (
                <p className={styles.error} role="alert">
                  {puzzleError}
                </p>
              ) : null}
              {state.door_attempts > 0 ? (
                <p className={styles.hint}>
                  {t("escape.attempts", { count: state.door_attempts })}
                </p>
              ) : null}
            </section>
          ) : null
        ) : (
          activeQuestion ? (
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
          ) : null
        )}

        <section className={styles.door} aria-label={t("escape.doorLabel")}>
          <span className={styles.questionLabel}>{t("escape.doorLabel")}</span>
          <p>
            <b>{room.door.label}</b>
          </p>
          <p>{room.door.locked_text}</p>
        </section>
      </Card>
    </div>
  );
}

type Translate = ReturnType<typeof useI18n>["t"];

function Inventory({
  inventory,
  game,
  selectedItem,
  onSelect,
  itemButtons,
  t,
}: {
  inventory: string[];
  game: PublicGame | undefined;
  selectedItem: string | null;
  onSelect: (id: string | null) => void;
  itemButtons: MutableRefObject<Record<string, HTMLButtonElement | null>>;
  t: Translate;
}) {
  const items = new Map(
    (game?.rooms ?? []).map((room) => [room.item.id, room.item]),
  );
  const slots = Math.max(game?.rooms?.length ?? 0, 3);
  const selected = selectedItem ? items.get(selectedItem) : undefined;
  return (
    <section className={styles.inventory} aria-label={t("escape.inventory")}>
      <span className={styles.label}>{t("escape.inventory")}</span>
      <ul>
        {Array.from({ length: slots }, (_, index) => {
          const id = inventory[index];
          const item = id ? items.get(id) : undefined;
          if (!id) {
            return (
              <li key={`empty-${index}`} className={styles.inventoryEmpty}>
                {t("escape.inventoryEmpty")}
              </li>
            );
          }
          return (
            <li key={id}>
              <button
                type="button"
                className={styles.inventoryItem}
                ref={(node) => {
                  itemButtons.current[id] = node;
                }}
                aria-expanded={selectedItem === id}
                onClick={() => onSelect(id)}
              >
                {item?.name ?? id}
              </button>
            </li>
          );
        })}
      </ul>
      {selected ? (
        <div className={styles.inventoryPanel} role="region" aria-label={selected.name}>
          <p>
            <b>{selected.name}</b> {selected.description}
          </p>
          <Button variant="soft" onClick={() => onSelect(null)}>
            {t("escape.close")}
          </Button>
        </div>
      ) : null}
    </section>
  );
}

function RoomOverview({
  rooms,
  solved,
  t,
}: {
  rooms: PublicEscapeRoom[];
  solved: string[];
  t: Translate;
}) {
  if (rooms.length === 0) {
    return null;
  }
  return (
    <section className={styles.overview} aria-label={t("escape.overviewTitle")}>
      <span className={styles.label}>{t("escape.overviewTitle")}</span>
      <ul>
        {rooms.map((room) => {
          const done =
            room.puzzle !== null && room.puzzle !== undefined
              ? solved.includes(`r${room.ordinal}_puzzle`)
              : room.questions.every((question) =>
                  solved.includes(`r${room.ordinal}_q${question.ordinal}`),
                );
          return (
            <li key={room.id}>
              <b>{room.name}</b>{" "}
              <span>
                {done ? t("escape.overviewSolved") : t("escape.overviewOpen")}
              </span>
              {done ? <span> · {room.item.name}</span> : null}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
