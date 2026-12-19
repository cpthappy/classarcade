"use client";

import { useEffect, useState, type ReactNode } from "react";

import { QuestionImage } from "@/components/content/question-image";
import { RichText } from "@/components/content/rich-text";
import { PageHead } from "@/components/page-head";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Tile } from "@/components/ui/tile";
import type { QuestionType, Skill } from "@/lib/play-types";
import {
  fillCloze,
  formatDecimal,
  formatPercent,
  normalizeQuestionType,
  questionTypeLabel,
} from "@/lib/question-display";

import styles from "./page.module.css";

type ResultGame = {
  game_id: string;
  type?: string;
  title: string;
  topic: string;
  grade_level: string;
  content_language: string;
  ui_language: string;
  mode?: "solo" | "team" | null;
  team_size?: number | null;
  status: string;
  created_at: string;
  expires_at: string;
};

type PlayerAnswer = {
  ordinal: number;
  given_index: number | null;
  given_indices: number[] | null;
  given_order: number[] | null;
  given_text: string | null;
  given_value: boolean | null;
  given_number?: number | null;
  given_blanks: number[] | null;
  given_x?: number | null;
  given_y?: number | null;
  correct: boolean;
  points: number;
};

type ResultPlayer = {
  player_id: string;
  player_name: string;
  answered: number;
  correct: number;
  score: number;
  answers: PlayerAnswer[];
  seat?: string | null;
  team_code?: string | null;
  current_room?: string | null;
  inventory?: string[];
};

type ResultQuestion = {
  ordinal: number;
  type: QuestionType;
  skill: Skill;
  prompt: string;
  options: string[];
  correct_index: number | null;
  correct_indices: number[] | null;
  correct_order: number[] | null;
  solution: string | null;
  text: string | null;
  blanks: string[][] | null;
  correct_value: boolean | number | null;
  accepted_answers?: string[] | null;
  tolerance?: number | null;
  hotspot?: { x: number; y: number; radius: number } | null;
  image_url?: string | null;
  image_alt?: string | null;
  correct_blanks: number[] | null;
  blank_counts: number[][] | null;
  explanation: string;
  format?: "markdown" | "plain";
  answered: number;
  correct: number;
  correct_rate: number | null;
  given_counts: number[];
};

type ResultEscapeQuestion = {
  item_ref: string;
  seat: string | null;
  clue_value: string | null;
  clue_text: string | null;
  question: ResultQuestion;
};

type ResultEscapeClueSet = {
  seat: string;
  lines: string[];
};

type ResultEscapePuzzle = {
  kind: string;
  prompt: string;
  answer: string;
  explanation: string;
  clues: ResultEscapeClueSet[];
  solved: number;
};

type ResultEscapeRoom = {
  id: string;
  ordinal: number;
  name: string;
  intro: string;
  door_label: string;
  item_id: string;
  item_name: string;
  item_description: string;
  questions: ResultEscapeQuestion[];
  puzzle?: ResultEscapePuzzle | null;
};

type ResultEscapeMember = {
  seat: string;
  player_id: string | null;
  player_name: string | null;
  occupied: boolean;
  solved: number;
  score: number;
};

type ResultEscapeTeam = {
  team_id: string;
  code: string;
  current_room: string;
  unlocked_rooms: string[];
  solved_items: string[];
  released_seats: string[];
  inventory: string[];
  door_attempts: number;
  finished: boolean;
  members: ResultEscapeMember[];
};

type ResultsView = {
  game: ResultGame;
  players: ResultPlayer[];
  questions: ResultQuestion[];
  escape_rooms?: ResultEscapeRoom[];
  escape_teams?: ResultEscapeTeam[];
};

type ErrorKind = "not_found" | "expired" | "unavailable";

type ViewState =
  | { phase: "loading" }
  | { phase: "ready"; results: ResultsView }
  | { phase: "error"; kind: ErrorKind };

class ResultsError extends Error {
  kind: ErrorKind;

  constructor(kind: ErrorKind) {
    super(kind);
    this.kind = kind;
  }
}

const STATUS_LABELS: Record<string, string> = {
  ready: "Abgeschlossen",
  partial: "Unvollständig",
  generating: "Läuft noch",
  failed: "Fehlgeschlagen",
};

const ERROR_COPY: Record<
  ErrorKind,
  { title: string; text: string; hint?: string }
> = {
  not_found: {
    title: "Diese Auswertung gibt es nicht.",
    text: "Der Link enthält einen geheimen Schlüssel. Vielleicht ist er beim Kopieren unvollständig geworden.",
    hint: "Frage die Person, die das Spiel angelegt hat, nach dem vollständigen Link.",
  },
  expired: {
    title: "Dieses Spiel ist nicht mehr verfügbar.",
    text: "Auswertungen bleiben sieben Tage nach dem Anlegen abrufbar. Danach werden die Antworten gelöscht.",
  },
  unavailable: {
    title: "Die Auswertung lässt sich gerade nicht laden.",
    text: "Das kann am Netz oder am Server liegen. Versuche es gleich noch einmal.",
  },
};

async function loadResults(token: string): Promise<ResultsView> {
  const response = await fetch(`/api/results/${encodeURIComponent(token)}`, {
    cache: "no-store",
  });

  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as {
      error?: { code?: string };
    } | null;
    const code = body?.error?.code;

    if (response.status === 404 || code === "game_not_found") {
      throw new ResultsError("not_found");
    }
    if (response.status === 410 || code === "game_expired") {
      throw new ResultsError("expired");
    }
    throw new ResultsError("unavailable");
  }

  return (await response.json()) as ResultsView;
}

function formatDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return "";
  }
  return new Intl.DateTimeFormat("de-DE", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function percent(value: number | null): string {
  return value === null ? "—" : `${Math.round(value * 100)} %`;
}

function optionLetter(index: number): string {
  return String.fromCharCode(65 + index);
}

function correctOptionIndices(question: ResultQuestion): number[] {
  const type = normalizeQuestionType(question.type);
  if (type === "multi_select") {
    return [...(question.correct_indices ?? [])].sort((a, b) => a - b);
  }
  if (type === "single_choice" && question.correct_index !== null) {
    return [question.correct_index];
  }
  return [];
}

function correctAnswerText(question: ResultQuestion): string {
  const type = normalizeQuestionType(question.type);
  const options = question.options ?? [];

  if (type === "single_choice") {
    const index = question.correct_index;
    if (index === null) {
      return "Keine Lösung";
    }
    return options[index] ?? `Antwort ${index + 1}`;
  }

  if (type === "multi_select") {
    const indices = correctOptionIndices(question);
    if (indices.length === 0) {
      return "Keine Lösung";
    }
    return indices
      .map((index) => options[index] ?? `Antwort ${index + 1}`)
      .join(" · ");
  }

  if (type === "ordering") {
    return options.length > 0 ? options.join(" → ") : "Keine Lösung";
  }

  if (type === "anagram") {
    return question.solution ?? "Keine Lösung";
  }

  if (type === "true_false") {
    if (question.correct_value === true) {
      return "Richtig";
    }
    if (question.correct_value === false) {
      return "Falsch";
    }
    return "Keine Lösung";
  }

  if (type === "short_answer") {
    const accepted = question.accepted_answers ?? [];
    return accepted.length > 0 ? accepted.join(" oder ") : "Keine Lösung";
  }

  if (type === "numeric") {
    if (typeof question.correct_value !== "number") {
      return "Keine Lösung";
    }
    const tolerance = question.tolerance ?? null;
    return `${formatDecimal(question.correct_value)}${
      tolerance !== null && tolerance > 0
        ? ` ± ${formatDecimal(tolerance)}`
        : ""
    }`;
  }

  if (type === "hotspot") {
    const target = question.hotspot;
    if (!target) {
      return "Keine Lösung";
    }
    return `x ${formatPercent(target.x)}, y ${formatPercent(target.y)}, Radius ${formatPercent(target.radius)}`;
  }

  // cloze: den Lückentext mit den richtigen Optionen füllen.
  const blanks = question.blanks ?? [];
  const choices = (question.correct_blanks ?? []).map(
    (index, position) => blanks[position]?.[index],
  );
  return fillCloze(question.text ?? "", choices);
}

function givenAnswerText(question: ResultQuestion, answer: PlayerAnswer): string {
  const type = normalizeQuestionType(question.type);
  const options = question.options ?? [];

  if (type === "single_choice") {
    if (answer.given_index === null) {
      return "Keine Antwort";
    }
    const option = options[answer.given_index];
    return option
      ? `${optionLetter(answer.given_index)} · ${option}`
      : optionLetter(answer.given_index);
  }

  if (type === "multi_select") {
    const indices = answer.given_indices ?? [];
    if (indices.length === 0) {
      return "Keine Antwort";
    }
    return indices
      .map((index) => {
        const option = options[index];
        return option ? `${optionLetter(index)} · ${option}` : optionLetter(index);
      })
      .join(", ");
  }

  if (type === "ordering") {
    const order = answer.given_order ?? [];
    if (order.length === 0) {
      return "Keine Antwort";
    }
    return order
      .map((index) => options[index] ?? `Element ${index + 1}`)
      .join(" → ");
  }

  if (type === "anagram") {
    return answer.given_text ?? "Keine Antwort";
  }

  if (type === "true_false") {
    if (answer.given_value === true) {
      return "Richtig";
    }
    if (answer.given_value === false) {
      return "Falsch";
    }
    return "Keine Antwort";
  }

  if (type === "short_answer") {
    return answer.given_text ?? "Keine Antwort";
  }

  if (type === "numeric") {
    return typeof answer.given_number === "number"
      ? formatDecimal(answer.given_number)
      : "Keine Antwort";
  }

  if (type === "hotspot") {
    return typeof answer.given_x === "number" && typeof answer.given_y === "number"
      ? `x ${formatPercent(answer.given_x)}, y ${formatPercent(answer.given_y)}`
      : "Keine Antwort";
  }

  // cloze: den Lückentext mit den gewählten Optionen füllen.
  const blanks = question.blanks ?? [];
  const chosen = answer.given_blanks ?? [];
  if (chosen.length === 0) {
    return "Keine Antwort";
  }
  const choices = chosen.map(
    (index, position) => blanks[position]?.[index] ?? `Lücke ${position + 1}`,
  );
  return fillCloze(question.text ?? "", choices);
}

function OptionRow({
  letter,
  label,
  format,
  count,
  share,
  tone,
  correct = false,
  showCorrectTag = false,
}: {
  letter?: string;
  label: string;
  format?: "markdown" | "plain";
  count: number;
  share: number;
  tone: "good" | "bad" | "neutral";
  correct?: boolean;
  showCorrectTag?: boolean;
}) {
  const barClass =
    tone === "good"
      ? styles.optionBarGood
      : tone === "bad"
        ? styles.optionBarBad
        : styles.optionBarNeutral;

  return (
    <li className={`${styles.option} ${correct ? styles.optionCorrect : ""}`}>
      <div className={styles.optionHead}>
        <span className={styles.optionText}>
          {letter ? <span className={styles.optionLetter}>{letter}</span> : null}
          <RichText text={label} format={format} inline />
          {showCorrectTag ? <span className={styles.correctTag}>richtig</span> : null}
        </span>
        <span className={styles.optionCount}>{formatDecimal(count)}×</span>
      </div>
      <div className={styles.optionBar} aria-hidden="true">
        <span
          className={barClass}
          style={{ width: `${Math.min(Math.max(share, 0), 100)}%` }}
        />
      </div>
    </li>
  );
}

function QuestionDistribution({
  question,
  wrong,
  open,
}: {
  question: ResultQuestion;
  wrong: number;
  open: number;
}) {
  if (question.answered === 0) {
    return <p className={styles.noAnswer}>Niemand hat diese Frage beantwortet.</p>;
  }

  const type = normalizeQuestionType(question.type);
  const options = question.options ?? [];
  const answered = question.answered;
  const share = (question.correct / answered) * 100;
  let body: ReactNode;

  if ((type === "single_choice" || type === "multi_select") && options.length > 0) {
    const correctIndices = new Set(correctOptionIndices(question));
    body = (
      <div className={styles.options}>
        <p className={styles.optionsLabel}>
          {type === "multi_select"
            ? "So oft wurde jede Option gewählt (Mehrfachauswahl)"
            : "So oft wurde jede Antwort gewählt"}
        </p>
        <ul className={styles.optionList}>
          {options.map((option, index) => {
            const count = question.given_counts[index] ?? 0;
            const isCorrect = correctIndices.has(index);
            return (
              <OptionRow
                key={`${question.ordinal}-${index}`}
                letter={optionLetter(index)}
                label={option}
                format={question.format}
                count={count}
                share={(count / answered) * 100}
                tone={isCorrect ? "good" : "bad"}
                correct={isCorrect}
                showCorrectTag={isCorrect}
              />
            );
          })}
        </ul>
      </div>
    );
  } else if (type === "ordering" && options.length > 0) {
    body = (
      <div className={styles.options}>
        <p className={styles.optionsLabel}>
          So oft stand die Option an der richtigen Stelle
        </p>
        <ul className={styles.optionList}>
          {options.map((option, index) => {
            const count = question.given_counts[index] ?? 0;
            return (
              <OptionRow
                key={`${question.ordinal}-${index}`}
                letter={String(index + 1)}
                label={option}
                format={question.format}
                count={count}
                share={(count / answered) * 100}
                tone="neutral"
              />
            );
          })}
        </ul>
      </div>
    );
  } else if (type === "true_false") {
    const rows = [
      { label: "Falsch", value: false, position: 0 },
      { label: "Richtig", value: true, position: 1 },
    ];
    body = (
      <div className={styles.options}>
        <p className={styles.optionsLabel}>So oft wurde geantwortet</p>
        <ul className={styles.optionList}>
          {rows.map((row) => {
            const count = question.given_counts[row.position] ?? 0;
            const isCorrect = question.correct_value === row.value;
            return (
              <OptionRow
                key={row.label}
                label={row.label}
                format={question.format}
                count={count}
                share={(count / answered) * 100}
                tone={isCorrect ? "good" : "bad"}
                correct={isCorrect}
              />
            );
          })}
        </ul>
      </div>
    );
  } else if (type === "cloze") {
    const blanks = question.blanks ?? [];
    body = (
      <div className={styles.options}>
        <p className={styles.optionsLabel}>So oft wurde je Lücke gewählt</p>
        <div className={styles.blankGroups}>
          {blanks.map((blankOptions, blankIndex) => {
            const counts = question.blank_counts?.[blankIndex] ?? [];
            const correctIndex = question.correct_blanks?.[blankIndex];
            return (
              <div key={blankIndex} className={styles.blankGroup}>
                <p className={styles.blankTitle}>Lücke {blankIndex + 1}</p>
                <ul className={styles.optionList}>
                  {blankOptions.map((option, optionIndex) => {
                    const count = counts[optionIndex] ?? 0;
                    const isCorrect = optionIndex === correctIndex;
                    return (
                      <OptionRow
                        key={`${blankIndex}-${optionIndex}`}
                        letter={optionLetter(optionIndex)}
                        label={option}
                format={question.format}
                        count={count}
                        share={(count / answered) * 100}
                        tone={isCorrect ? "good" : "bad"}
                        correct={isCorrect}
                        showCorrectTag={isCorrect}
                      />
                    );
                  })}
                </ul>
              </div>
            );
          })}
        </div>
      </div>
    );
  } else {
    // anagram, short_answer, numeric, hotspot und Rückfall: nur richtig und falsch.
    body = (
      <div
        className={styles.bar}
        role="img"
        aria-label={`${question.correct} richtig, ${wrong} falsch beantwortet`}
      >
        <span className={styles.barCorrect} style={{ width: `${share}%` }} />
        <span className={styles.barWrong} style={{ width: `${100 - share}%` }} />
      </div>
    );
  }

  return (
    <>
      {body}
      <p className={styles.distribution}>
        <span>
          <b className={styles.good}>{question.correct}</b> richtig
        </span>
        <span>
          <b className={styles.bad}>{wrong}</b> falsch
        </span>
        {open > 0 ? <span>{open} ohne Antwort</span> : null}
      </p>
    </>
  );
}

function statusTone(status: string): string {
  if (status === "ready") {
    return styles.statusReady;
  }
  if (status === "failed") {
    return styles.statusBad;
  }
  if (status === "partial") {
    return styles.statusWarn;
  }
  return styles.statusLive;
}

function roomsOpened(
  currentRoom: string | null | undefined,
  totalRooms: number,
): number {
  if (!currentRoom) {
    return 0;
  }
  if (currentRoom === "exit") {
    return totalRooms;
  }
  const match = /^r(\d+)$/.exec(currentRoom);
  return match ? Math.min(Number(match[1]) - 1, totalRooms) : 0;
}

function roomLabel(currentRoom: string | null | undefined): string {
  if (!currentRoom) {
    return "—";
  }
  if (currentRoom === "exit") {
    return "Ausgang";
  }
  const match = /^r(\d+)$/.exec(currentRoom);
  return match ? `Raum ${match[1]}` : currentRoom;
}

function EscapeReport({
  results,
  onReload,
}: {
  results: ResultsView;
  onReload: () => void;
}) {
  const { game, players } = results;
  const rooms = results.escape_rooms ?? [];
  const teams = results.escape_teams ?? [];
  const isTeam = game.mode === "team";
  const itemNames = new Map(rooms.map((room) => [room.item_id, room.item_name]));
  const totalRooms = rooms.length;
  const totalQuestions = rooms.reduce(
    (sum, room) =>
      sum + (room.puzzle ? 1 : room.questions.length),
    0,
  );
  const averageScore =
    players.length > 0
      ? players.reduce((sum, player) => sum + player.score, 0) / players.length
      : null;
  const groups = isTeam ? teams.length : players.length;
  const openedTotal = isTeam
    ? teams.reduce(
        (sum, team) => sum + roomsOpened(team.current_room, totalRooms),
        0,
      )
    : players.reduce(
        (sum, player) => sum + roomsOpened(player.current_room, totalRooms),
        0,
      );

  return (
    <div className={styles.page}>
      <PageHead
        breadcrumb={
          <>
            <span>Auswertung</span>
            <span aria-hidden="true">›</span>
            <span>{game.title}</span>
          </>
        }
        title={game.title}
        lead={`${game.topic} · ${game.grade_level} · ${rooms.length} Räume · ${
          isTeam ? `Team von ${game.team_size ?? 2}` : "Einzelspieler"
        }`}
        aside={
          <div className={styles.headAside}>
            <span className={`${styles.status} ${statusTone(game.status)}`}>
              {STATUS_LABELS[game.status] ?? game.status}
            </span>
            <span className={styles.created}>
              Angelegt am {formatDate(game.created_at)}
            </span>
          </div>
        }
      />

      {game.status !== "ready" ? (
        <div className={styles.liveNote} role="status">
          <span>
            Die Runde läuft noch. Werte können sich mit jeder Antwort ändern.
          </span>
          <Button onClick={onReload}>Aktualisieren</Button>
        </div>
      ) : null}

      <section className={styles.tiles} aria-label="Überblick">
        <Tile
          label="Teilgenommen"
          value={formatDecimal(players.length)}
          note={isTeam ? `${teams.length} Teams` : "Einzelspieler"}
        />
        <Tile
          label="Ø Punkte"
          value={averageScore === null ? "—" : formatDecimal(averageScore, 1)}
          note={averageScore === null ? "noch keine Antworten" : "im Schnitt"}
        />
        <Tile
          label="Türen geöffnet"
          value={formatDecimal(openedTotal)}
          unit={`von ${groups * Math.max(totalRooms, 1)}`}
          note={isTeam ? "über alle Teams" : "über alle Spielenden"}
        />
        <Tile
          label="Rätsel"
          value={formatDecimal(totalQuestions)}
          note={`auf ${totalRooms} ${totalRooms === 1 ? "Raum" : "Räumen"}`}
        />
      </section>

      {isTeam ? (
        <section className={styles.section} aria-labelledby="teams-title">
          <div className={styles.sectionHead}>
            <h2 id="teams-title" className={styles.sectionTitle}>
              Teams
            </h2>
            <p className={styles.sectionLead}>
              Fortschritt, Mitglieder, Inventar und Fehlversuche je Team.
            </p>
          </div>

          {teams.length === 0 ? (
            <Card className={styles.empty}>
              <p className={styles.emptyTitle}>Noch keine Teams</p>
              <p className={styles.emptyText}>
                Sobald die Klasse Teams bildet, erscheinen sie hier.
              </p>
            </Card>
          ) : (
            <div className={styles.questions}>
              {teams.map((team) => (
                <Card key={team.team_id} className={styles.question}>
                  <div className={styles.questionTop}>
                    <div className={styles.questionMeta}>
                      <span className={styles.questionNum}>
                        Team {team.code}
                      </span>
                      <span className={styles.typeChip}>
                        {team.finished
                          ? "Ausgang erreicht"
                          : roomLabel(team.current_room)}
                      </span>
                    </div>
                    <span className={styles.rate}>
                      {roomsOpened(team.current_room, totalRooms)} von{" "}
                      {totalRooms} Türen
                    </span>
                  </div>

                  <ul className={styles.answerList}>
                    {team.members.map((member) => (
                      <li key={member.seat} className={styles.answerItem}>
                        <span className={styles.answerQ}>Sitz {member.seat}</span>
                        <span className={styles.answerGiven}>
                          {member.occupied
                            ? member.player_name
                            : "nicht besetzt"}
                          {team.released_seats.includes(member.seat)
                            ? " · freigegeben"
                            : ""}
                          {" · "}
                          {formatDecimal(member.score)} Punkte
                        </span>
                      </li>
                    ))}
                  </ul>

                  <p className={styles.distribution}>
                    <span>
                      Inventar:{" "}
                      {team.inventory.length > 0
                        ? team.inventory
                            .map((id) => itemNames.get(id) ?? id)
                            .join(", ")
                        : "—"}
                    </span>
                    <span>Türversuche: {formatDecimal(team.door_attempts)}</span>
                  </p>
                </Card>
              ))}
            </div>
          )}
        </section>
      ) : null}

      <section className={styles.section} aria-labelledby="players-title">
        <div className={styles.sectionHead}>
          <h2 id="players-title" className={styles.sectionTitle}>
            Teilnahme
          </h2>
          <p className={styles.sectionLead}>
            Punkte und Fortschritt je Person, sortiert nach Punkten.
          </p>
        </div>

        {players.length === 0 ? (
          <Card className={styles.empty}>
            <p className={styles.emptyTitle}>Noch keine Antworten</p>
            <p className={styles.emptyText}>
              Sobald die Klasse mitspielt, erscheinen hier die Namen und Punkte.
            </p>
          </Card>
        ) : (
          <Card className={styles.tableCard}>
            <table className={styles.table}>
              <thead>
                <tr>
                  <th scope="col" className={styles.rank}>
                    Platz
                  </th>
                  <th scope="col">Name</th>
                  {isTeam ? (
                    <>
                      <th scope="col">Team</th>
                      <th scope="col">Sitz</th>
                    </>
                  ) : null}
                  <th scope="col">Punkte</th>
                  <th scope="col">Türen</th>
                  <th scope="col">Inventar</th>
                </tr>
              </thead>
              <tbody>
                {players.map((player, index) => (
                  <tr key={player.player_id}>
                    <td className={styles.rank}>{index + 1}</td>
                    <td className={styles.name}>{player.player_name}</td>
                    {isTeam ? (
                      <>
                        <td data-label="Team">{player.team_code ?? "—"}</td>
                        <td data-label="Sitz">{player.seat ?? "—"}</td>
                      </>
                    ) : null}
                    <td data-label="Punkte">
                      <b>{formatDecimal(player.score)}</b>
                    </td>
                    <td data-label="Türen">
                      {roomsOpened(player.current_room, totalRooms)} von{" "}
                      {totalRooms}
                    </td>
                    <td data-label="Inventar">
                      {(player.inventory ?? []).length > 0
                        ? (player.inventory ?? [])
                            .map((id) => itemNames.get(id) ?? id)
                            .join(", ")
                        : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        )}
      </section>

      <section className={styles.section} aria-labelledby="rooms-title">
        <div className={styles.sectionHead}>
          <h2 id="rooms-title" className={styles.sectionTitle}>
            Räume im Detail
          </h2>
          <p className={styles.sectionLead}>
            Pro Raum: Tür, Türcode, Fragen mit Fragmenten und wie oft richtig
            geantwortet wurde.
          </p>
        </div>

        {rooms.length === 0 ? (
          <Card className={styles.empty}>
            <p className={styles.emptyTitle}>Noch keine Räume</p>
            <p className={styles.emptyText}>
              Sobald die Generierung fertig ist, erscheinen die Räume hier.
            </p>
          </Card>
        ) : (
          <div className={styles.questions}>
            {rooms.map((room) => (
              <Card key={room.id} className={styles.question}>
                <div className={styles.questionTop}>
                  <div className={styles.questionMeta}>
                    <span className={styles.questionNum}>Raum {room.ordinal}</span>
                    <span className={styles.typeChip}>{room.name}</span>
                  </div>
                </div>

                <p className={styles.prompt}>{room.intro}</p>
                <p className={styles.distribution}>
                  <span>
                    Tür: <b>{room.door_label}</b>
                  </span>
                  <span>
                    Gegenstand: <b>{room.item_name}</b> ·{" "}
                    {room.item_description}
                  </span>
                </p>

                {room.puzzle ? (
                  <div className={styles.explanation}>
                    <span className={styles.explanationLabel}>
                      Gemeinsames Rätsel ·{" "}
                      {room.puzzle.kind === "cipher"
                        ? "Geheimbotschaft"
                        : "Code"}
                    </span>
                    <h3 className={styles.prompt}>{room.puzzle.prompt}</h3>
                    <ul className={styles.answerList}>
                      {room.puzzle.clues.map((clue) => (
                        <li key={clue.seat} className={styles.answerItem}>
                          <span className={styles.answerQ}>
                            Sitz {clue.seat}
                          </span>
                          <span className={styles.answerGiven}>
                            {clue.lines.join(" · ")}
                          </span>
                        </li>
                      ))}
                    </ul>
                    <p className={styles.correct}>
                      <span className={styles.correctLabel}>Lösung</span>
                      <span>
                        <b>{room.puzzle.answer}</b>
                      </span>
                    </p>
                    <p className={styles.distribution}>
                      <span>{room.puzzle.explanation}</span>
                      <span>
                        Gelöst von {formatDecimal(room.puzzle.solved)}{" "}
                        {room.puzzle.solved === 1 ? "Team" : "Teams"}
                      </span>
                    </p>
                  </div>
                ) : null}

                {room.questions.map((entry) => {
                  const question = entry.question;
                  const wrong = question.answered - question.correct;
                  const open = Math.max(players.length - question.answered, 0);
                  return (
                    <div key={entry.item_ref} className={styles.explanation}>
                      <span className={styles.explanationLabel}>
                        {entry.seat
                          ? `Sitz ${entry.seat}`
                          : `Frage ${question.ordinal}`}
                        {entry.clue_value
                          ? ` · Fragment ${entry.clue_value}`
                          : ""}
                      </span>
                      <h3 className={styles.prompt}>
                        <RichText
                          text={question.prompt}
                          format={question.format}
                          inline
                        />
                      </h3>
                      <p className={styles.correct}>
                        <span className={styles.correctLabel}>
                          Richtige Antwort
                        </span>
                        <span>
                          <RichText
                            text={correctAnswerText(question)}
                            format={question.format}
                            inline
                          />
                        </span>
                      </p>
                      <QuestionDistribution
                        question={question}
                        wrong={wrong}
                        open={open}
                      />
                      {entry.clue_text ? (
                        <p className={styles.distribution}>
                          <span>{entry.clue_text}</span>
                        </p>
                      ) : null}
                      {question.explanation ? (
                        <div className={styles.explanation}>
                          <b>Erklärung.</b>{" "}
                          <RichText
                            text={question.explanation}
                            format={question.format}
                          />
                        </div>
                      ) : null}
                    </div>
                  );
                })}
              </Card>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

type ResultsReportProps = {
  token: string;
};

export function ResultsReport({ token }: ResultsReportProps) {
  const [state, setState] = useState<ViewState>({ phase: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;

    setState({ phase: "loading" });
    loadResults(token)
      .then((results) => {
        if (active) {
          setState({ phase: "ready", results });
        }
      })
      .catch((error: unknown) => {
        if (!active) {
          return;
        }
        setState({
          phase: "error",
          kind: error instanceof ResultsError ? error.kind : "unavailable",
        });
      });

    return () => {
      active = false;
    };
  }, [token, attempt]);

  function reload() {
    setAttempt((value) => value + 1);
  }

  if (state.phase === "loading") {
    return (
      <div className={styles.stateWrap}>
        <Card className={styles.stateCard}>
          <span className={styles.stateMark} aria-hidden="true">
            CA
          </span>
          <h1 className={styles.stateTitle}>Auswertung wird geladen</h1>
          <p className={styles.stateText} role="status">
            Einen Moment, wir holen die Antworten.
          </p>
          <div className={styles.loadTrack} aria-hidden="true">
            <span className={styles.loadFill} />
          </div>
        </Card>
      </div>
    );
  }

  if (state.phase === "error") {
    const copy = ERROR_COPY[state.kind];

    return (
      <div className={styles.stateWrap}>
        <Card className={styles.stateCard}>
          <span className={styles.stateMark} aria-hidden="true">
            CA
          </span>
          <h1 className={styles.stateTitle}>{copy.title}</h1>
          <p className={styles.stateText} role="alert">
            {copy.text}
          </p>
          {copy.hint ? <p className={styles.stateHint}>{copy.hint}</p> : null}
          {state.kind === "unavailable" ? (
            <Button variant="primary" onClick={reload}>
              Erneut versuchen
            </Button>
          ) : null}
        </Card>
      </div>
    );
  }

  const { results } = state;
  const { game, players, questions } = results;
  if (game.type === "escape_room") {
    return <EscapeReport results={results} onReload={reload} />;
  }
  const totalAnswered = players.reduce((sum, player) => sum + player.answered, 0);
  const totalCorrect = players.reduce((sum, player) => sum + player.correct, 0);
  const averageScore =
    players.length > 0
      ? players.reduce((sum, player) => sum + player.score, 0) / players.length
      : null;
  const hardest = [...questions]
    .filter((question) => question.answered > 0)
    .sort((a, b) => (a.correct_rate ?? 0) - (b.correct_rate ?? 0))[0];
  const questionByOrdinal = new Map(questions.map((question) => [question.ordinal, question]));

  return (
    <div className={styles.page}>
      <PageHead
        breadcrumb={
          <>
            <span>Auswertung</span>
            <span aria-hidden="true">›</span>
            <span>{game.title}</span>
          </>
        }
        title={game.title}
        lead={`${game.topic} · ${game.grade_level} · ${questions.length} ${
          questions.length === 1 ? "Frage" : "Fragen"
        }`}
        aside={
          <div className={styles.headAside}>
            <span className={`${styles.status} ${statusTone(game.status)}`}>
              {STATUS_LABELS[game.status] ?? game.status}
            </span>
            <span className={styles.created}>Angelegt am {formatDate(game.created_at)}</span>
          </div>
        }
      />

      {game.status !== "ready" ? (
        <div className={styles.liveNote} role="status">
          <span>Die Runde läuft noch. Werte können sich mit jeder Antwort ändern.</span>
          <Button onClick={reload}>Aktualisieren</Button>
        </div>
      ) : null}

      <section className={styles.tiles} aria-label="Überblick">
        <Tile
          label="Teilgenommen"
          value={formatDecimal(players.length)}
          note={`${formatDecimal(totalAnswered)} Antworten`}
        />
        <Tile
          label="Ø Punkte"
          value={averageScore === null ? "—" : formatDecimal(averageScore, 1)}
          unit={`von ${questions.length}`}
          note={averageScore === null ? "noch keine Antworten" : "im Schnitt"}
        />
        <Tile
          label="Richtig gesamt"
          value={formatDecimal(totalCorrect)}
          unit={`von ${totalAnswered}`}
          note={
            totalAnswered > 0
              ? `${Math.round((totalCorrect / totalAnswered) * 100)} % richtig`
              : "noch keine Antworten"
          }
        />
        <Tile
          label="Schwierigste Frage"
          value={hardest ? `Frage ${hardest.ordinal}` : "—"}
          note={hardest ? `${percent(hardest.correct_rate)} richtig` : "noch keine Antworten"}
        />
      </section>

      <section className={styles.section} aria-labelledby="players-title">
        <div className={styles.sectionHead}>
          <h2 id="players-title" className={styles.sectionTitle}>
            Teilnahme
          </h2>
          <p className={styles.sectionLead}>
            Punkte und Antworten je Person, sortiert nach Punkten.
          </p>
        </div>

        {players.length === 0 ? (
          <Card className={styles.empty}>
            <p className={styles.emptyTitle}>Noch keine Antworten</p>
            <p className={styles.emptyText}>
              Sobald die Klasse mitspielt, erscheinen hier die Namen und Punkte.
            </p>
            {game.status !== "ready" ? (
              <Button onClick={reload}>Aktualisieren</Button>
            ) : null}
          </Card>
        ) : (
          <Card className={styles.tableCard}>
            <table className={styles.table}>
              <caption className={styles.caption}>
                Falsch sind beantwortete Fragen ohne richtige Antwort. Ohne Antwort
                sind Fragen, die die Person nicht beantwortet hat.
              </caption>
              <thead>
                <tr>
                  <th scope="col" className={styles.rank}>
                    Platz
                  </th>
                  <th scope="col">Name</th>
                  <th scope="col">Punkte</th>
                  <th scope="col">Richtig</th>
                  <th scope="col">Falsch</th>
                  <th scope="col">Ohne Antwort</th>
                  <th scope="col">Quote</th>
                </tr>
              </thead>
              <tbody>
                {players.map((player, index) => {
                  const wrong = player.answered - player.correct;
                  const open = Math.max(questions.length - player.answered, 0);
                  const rate = player.answered > 0 ? player.correct / player.answered : null;

                  return (
                    <tr key={player.player_id}>
                      <td className={styles.rank}>{index + 1}</td>
                      <td className={styles.name}>{player.player_name}</td>
                      <td data-label="Punkte">
                        <b>{formatDecimal(player.score)}</b>
                      </td>
                      <td data-label="Richtig" className={styles.good}>
                        {formatDecimal(player.correct)}
                      </td>
                      <td data-label="Falsch" className={wrong > 0 ? styles.bad : undefined}>
                        {formatDecimal(wrong)}
                      </td>
                      <td data-label="Ohne Antwort">{formatDecimal(open)}</td>
                      <td data-label="Quote">{percent(rate)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </Card>
        )}
      </section>

      {players.length > 0 ? (
        <section className={styles.section} aria-labelledby="per-player-title">
          <div className={styles.sectionHead}>
            <h2 id="per-player-title" className={styles.sectionTitle}>
              Je Person und Frage
            </h2>
            <p className={styles.sectionLead}>
              Richtig oder falsch je Frage. R richtig, F falsch, – ohne Antwort.
            </p>
          </div>
          <Card className={styles.perPlayerCard}>
            <ul className={styles.perPlayer}>
              {players.map((player) => (
                <li key={player.player_id} className={styles.perPlayerRow}>
                  <div className={styles.perPlayerName}>
                    <span>{player.player_name}</span>
                    <span className={styles.perPlayerScore}>
                      {formatDecimal(player.score)} Punkte
                    </span>
                  </div>
                  <div className={styles.perPlayerBody}>
                    <div className={styles.badges}>
                      {questions.map((question) => {
                        const answer = player.answers.find(
                          (entry) => entry.ordinal === question.ordinal,
                        );
                        const state = answer
                          ? answer.correct
                            ? "richtig"
                            : "falsch"
                          : "ohne Antwort";
                        const tone = answer
                          ? answer.correct
                            ? styles.badgeGood
                            : styles.badgeBad
                          : styles.badgeOpen;

                        return (
                          <span
                            key={question.ordinal}
                            className={`${styles.badge} ${tone}`}
                            title={`Frage ${question.ordinal}: ${state}`}
                          >
                            <span className={styles.badgeQ}>F{question.ordinal}</span>
                            <span className={styles.badgeState}>
                              {answer ? (answer.correct ? "R" : "F") : "–"}
                            </span>
                            <span className={styles.srOnly}>{state}</span>
                          </span>
                        );
                      })}
                    </div>
                    {player.answers.length > 0 ? (
                      <details className={styles.answerDetails}>
                        <summary className={styles.answerSummary}>
                          Gegebene Antworten
                        </summary>
                        <ul className={styles.answerList}>
                          {player.answers.map((answer) => {
                            const question = questionByOrdinal.get(answer.ordinal);
                            const text = question
                              ? givenAnswerText(question, answer)
                              : "Keine Antwort";
                            return (
                              <li key={answer.ordinal} className={styles.answerItem}>
                                <span className={styles.answerQ}>
                                  Frage {answer.ordinal}
                                </span>
                                <span
                                  className={
                                    answer.correct ? styles.answerGood : styles.answerBad
                                  }
                                >
                                  {answer.correct ? "richtig" : "falsch"}
                                </span>
                                <span className={styles.answerGiven}>{text}</span>
                              </li>
                            );
                          })}
                        </ul>
                      </details>
                    ) : null}
                  </div>
                </li>
              ))}
            </ul>
          </Card>
        </section>
      ) : null}

      <section className={styles.section} aria-labelledby="questions-title">
        <div className={styles.sectionHead}>
          <h2 id="questions-title" className={styles.sectionTitle}>
            Fragen im Detail
          </h2>
          <p className={styles.sectionLead}>
            Pro Frage: die richtige Antwort und wie oft jede Antwort gewählt wurde.
          </p>
        </div>

        {questions.length === 0 ? (
          <Card className={styles.empty}>
            <p className={styles.emptyTitle}>Noch keine Fragen</p>
            <p className={styles.emptyText}>
              Für dieses Spiel liegen keine Fragen vor. Sobald die Generierung
              fertig ist, erscheinen sie hier.
            </p>
            {game.status !== "ready" ? (
              <Button onClick={reload}>Aktualisieren</Button>
            ) : null}
          </Card>
        ) : (
          <div className={styles.questions}>
            {questions.map((question) => {
              const wrong = question.answered - question.correct;
              const open = Math.max(players.length - question.answered, 0);

              return (
                <Card key={question.ordinal} className={styles.question}>
                  <div className={styles.questionTop}>
                    <div className={styles.questionMeta}>
                      <span className={styles.questionNum}>Frage {question.ordinal}</span>
                      <span className={styles.typeChip}>
                        {questionTypeLabel(question.type)}
                      </span>
                    </div>
                    <span className={styles.rate}>
                      {question.answered > 0
                        ? `${percent(question.correct_rate)} richtig`
                        : "noch keine Antwort"}
                    </span>
                  </div>

                  <h3 className={styles.prompt}>
                    <RichText text={question.prompt} format={question.format} inline />
                  </h3>

                  <QuestionImage src={question.image_url} alt={question.image_alt} />

                  <p className={styles.correct}>
                    <span className={styles.correctLabel}>Richtige Antwort</span>
                    <span>
                      <RichText
                        text={correctAnswerText(question)}
                        format={question.format}
                        inline
                      />
                    </span>
                  </p>

                  <QuestionDistribution question={question} wrong={wrong} open={open} />

                  {question.explanation ? (
                    <div className={styles.explanation}>
                      <b>Erklärung.</b>{" "}
                      <RichText text={question.explanation} format={question.format} />
                    </div>
                  ) : null}
                </Card>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
