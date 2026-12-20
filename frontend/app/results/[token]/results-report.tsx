"use client";

import { useEffect, useState, type ReactNode } from "react";

import { QuestionImage } from "@/components/content/question-image";
import { RichText } from "@/components/content/rich-text";
import { PageHead } from "@/components/page-head";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Tile } from "@/components/ui/tile";
import { apiFetch } from "@/lib/api";
import { formatPoints, formatTolerance } from "@/lib/format";
import { useDocumentTitle, useI18n } from "@/lib/i18n/context";
import { intlLocale, type Locale } from "@/lib/i18n/locale";
import { translate, type MessageKey } from "@/lib/i18n/translate";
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
  | { phase: "error"; kind: ErrorKind; message?: string };

class ResultsError extends Error {
  kind: ErrorKind;
  apiMessage?: string;

  constructor(kind: ErrorKind, apiMessage?: string) {
    super(apiMessage ?? kind);
    this.kind = kind;
    this.apiMessage = apiMessage;
  }
}

const STATUS_KEYS: Record<string, MessageKey> = {
  ready: "results.statusReady",
  partial: "results.statusPartial",
  generating: "results.statusGenerating",
  failed: "results.statusFailed",
};

const ERROR_KEYS: Record<
  ErrorKind,
  { title: MessageKey; text: MessageKey; hint?: MessageKey }
> = {
  not_found: {
    title: "results.errorNotFoundTitle",
    text: "results.errorNotFoundText",
    hint: "results.errorNotFoundHint",
  },
  expired: {
    title: "results.errorExpiredTitle",
    text: "results.errorExpiredText",
  },
  unavailable: {
    title: "results.errorUnavailableTitle",
    text: "results.errorUnavailableText",
  },
};

async function loadResults(token: string): Promise<ResultsView> {
  const response = await apiFetch(`/api/results/${encodeURIComponent(token)}`, {
    cache: "no-store",
  });

  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as {
      error?: { code?: string; message?: string };
    } | null;
    const code = body?.error?.code;
    const message = body?.error?.message;

    if (response.status === 404 || code === "game_not_found") {
      throw new ResultsError("not_found", message);
    }
    if (response.status === 410 || code === "game_expired") {
      throw new ResultsError("expired", message);
    }
    throw new ResultsError("unavailable", message);
  }

  return (await response.json()) as ResultsView;
}

function formatDate(iso: string, locale: Locale): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return "";
  }
  return new Intl.DateTimeFormat(intlLocale(locale), {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function percent(value: number | null, locale: Locale): string {
  return value === null ? "—" : formatPercent(value, 0, locale);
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

function correctAnswerText(question: ResultQuestion, locale: Locale): string {
  const type = normalizeQuestionType(question.type);
  const options = question.options ?? [];
  const noSolution = translate(locale, "results.noSolution");

  if (type === "single_choice") {
    const index = question.correct_index;
    if (index === null) {
      return noSolution;
    }
    return (
      options[index] ??
      translate(locale, "results.answerNumber", { number: index + 1 })
    );
  }

  if (type === "multi_select") {
    const indices = correctOptionIndices(question);
    if (indices.length === 0) {
      return noSolution;
    }
    return indices
      .map(
        (index) =>
          options[index] ??
          translate(locale, "results.answerNumber", { number: index + 1 }),
      )
      .join(" · ");
  }

  if (type === "ordering") {
    return options.length > 0 ? options.join(" → ") : noSolution;
  }

  if (type === "anagram") {
    return question.solution ?? noSolution;
  }

  if (type === "true_false") {
    if (question.correct_value === true) {
      return translate(locale, "question.trueFalse.true");
    }
    if (question.correct_value === false) {
      return translate(locale, "question.trueFalse.false");
    }
    return noSolution;
  }

  if (type === "short_answer") {
    const accepted = question.accepted_answers ?? [];
    return accepted.length > 0
      ? accepted.join(translate(locale, "question.or"))
      : noSolution;
  }

  if (type === "numeric") {
    if (typeof question.correct_value !== "number") {
      return noSolution;
    }
    const tolerance = question.tolerance ?? null;
    return formatTolerance(question.correct_value, tolerance, locale);
  }

  if (type === "hotspot") {
    const target = question.hotspot;
    if (!target) {
      return noSolution;
    }
    return translate(locale, "common.hotspotSolution", {
      x: formatPercent(target.x, 2, locale),
      y: formatPercent(target.y, 2, locale),
      radius: formatPercent(target.radius, 2, locale),
    });
  }

  // cloze: den Lückentext mit den richtigen Optionen füllen.
  const blanks = question.blanks ?? [];
  const choices = (question.correct_blanks ?? []).map(
    (index, position) => blanks[position]?.[index],
  );
  return fillCloze(question.text ?? "", choices);
}

function givenAnswerText(
  question: ResultQuestion,
  answer: PlayerAnswer,
  locale: Locale,
): string {
  const type = normalizeQuestionType(question.type);
  const options = question.options ?? [];
  const noAnswer = translate(locale, "results.noAnswer");

  if (type === "single_choice") {
    if (answer.given_index === null) {
      return noAnswer;
    }
    const option = options[answer.given_index];
    return option
      ? `${optionLetter(answer.given_index)} · ${option}`
      : optionLetter(answer.given_index);
  }

  if (type === "multi_select") {
    const indices = answer.given_indices ?? [];
    if (indices.length === 0) {
      return noAnswer;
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
      return noAnswer;
    }
    return order
      .map(
        (index) =>
          options[index] ??
          translate(locale, "results.elementNumber", { number: index + 1 }),
      )
      .join(" → ");
  }

  if (type === "anagram") {
    return answer.given_text ?? noAnswer;
  }

  if (type === "true_false") {
    if (answer.given_value === true) {
      return translate(locale, "question.trueFalse.true");
    }
    if (answer.given_value === false) {
      return translate(locale, "question.trueFalse.false");
    }
    return noAnswer;
  }

  if (type === "short_answer") {
    return answer.given_text ?? noAnswer;
  }

  if (type === "numeric") {
    return typeof answer.given_number === "number"
      ? formatDecimal(answer.given_number, 10, locale)
      : noAnswer;
  }

  if (type === "hotspot") {
    return typeof answer.given_x === "number" && typeof answer.given_y === "number"
      ? translate(locale, "results.hotspotCoords", {
          x: formatPercent(answer.given_x, 2, locale),
          y: formatPercent(answer.given_y, 2, locale),
        })
      : noAnswer;
  }

  // cloze: den Lückentext mit den gewählten Optionen füllen.
  const blanks = question.blanks ?? [];
  const chosen = answer.given_blanks ?? [];
  if (chosen.length === 0) {
    return noAnswer;
  }
  const choices = chosen.map(
    (index, position) =>
      blanks[position]?.[index] ??
      translate(locale, "question.cloze.blank", { number: position + 1 }),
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
  const { locale, t } = useI18n();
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
          {showCorrectTag ? (
            <span className={styles.correctTag}>{t("results.correctTag")}</span>
          ) : null}
        </span>
        <span className={styles.optionCount}>
          {formatDecimal(count, 10, locale)}×
        </span>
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
  const { locale, t } = useI18n();

  if (question.answered === 0) {
    return <p className={styles.noAnswer}>{t("results.nobodyAnswered")}</p>;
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
            ? t("results.optionCountMulti")
            : t("results.optionCountSingle")}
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
        <p className={styles.optionsLabel}>{t("results.optionCountOrdering")}</p>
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
      { label: t("question.trueFalse.false"), value: false, position: 0 },
      { label: t("question.trueFalse.true"), value: true, position: 1 },
    ];
    body = (
      <div className={styles.options}>
        <p className={styles.optionsLabel}>{t("results.trueFalseCounts")}</p>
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
                showCorrectTag={isCorrect}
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
        <p className={styles.optionsLabel}>{t("results.clozeCounts")}</p>
        <div className={styles.blankGroups}>
          {blanks.map((blankOptions, blankIndex) => {
            const counts = question.blank_counts?.[blankIndex] ?? [];
            const correctIndex = question.correct_blanks?.[blankIndex];
            return (
              <div key={blankIndex} className={styles.blankGroup}>
                <p className={styles.blankTitle}>
                  {t("question.cloze.blank", { number: blankIndex + 1 })}
                </p>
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
        aria-label={t("results.barAria", {
          correct: question.correct,
          wrong,
        })}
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
          <b className={styles.good}>{question.correct}</b>{" "}
          {t("results.correctLabel")}
        </span>
        <span>
          <b className={styles.bad}>{wrong}</b> {t("results.incorrectLabel")}
        </span>
        {open > 0 ? (
          <span>
            {open} {t("results.withoutAnswer")}
          </span>
        ) : null}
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

function roomLabel(
  currentRoom: string | null | undefined,
  t: ReturnType<typeof useI18n>["t"],
): string {
  if (!currentRoom) {
    return "—";
  }
  if (currentRoom === "exit") {
    return t("results.escape.exit");
  }
  const match = /^r(\d+)$/.exec(currentRoom);
  return match
    ? t("results.escape.roomNumber", { number: match[1] })
    : currentRoom;
}

function EscapeReport({
  results,
  onReload,
}: {
  results: ResultsView;
  onReload: () => void;
}) {
  const { locale, t } = useI18n();
  const { game, players } = results;
  const rooms = results.escape_rooms ?? [];
  const teams = results.escape_teams ?? [];
  const isTeam = game.mode === "team";
  const itemNames = new Map(rooms.map((room) => [room.item_id, room.item_name]));
  const totalRooms = rooms.length;
  const totalQuestions = rooms.reduce(
    (sum, room) => sum + (room.puzzle ? 1 : room.questions.length),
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
  const statusKey = STATUS_KEYS[game.status];

  return (
    <div className={styles.page}>
      <PageHead
        breadcrumb={
          <>
            <span>{t("results.breadcrumb")}</span>
            <span aria-hidden="true">›</span>
            <span>{game.title}</span>
          </>
        }
        title={game.title}
        lead={`${game.topic} · ${game.grade_level} · ${t(
          "results.escape.roomsCount",
          { count: rooms.length },
        )} · ${
          isTeam
            ? t("results.escape.teamOf", { size: game.team_size ?? 2 })
            : t("results.escape.solo")
        }`}
        aside={
          <div className={styles.headAside}>
            <span className={`${styles.status} ${statusTone(game.status)}`}>
              {statusKey ? t(statusKey) : game.status}
            </span>
            <span className={styles.created}>
              {t("results.created", { date: formatDate(game.created_at, locale) })}
            </span>
          </div>
        }
      />

      {game.status !== "ready" ? (
        <div className={styles.liveNote} role="status">
          <span>{t("results.liveNote")}</span>
          <Button onClick={onReload}>{t("results.escape.reload")}</Button>
        </div>
      ) : null}

      <section className={styles.tiles} aria-label={t("results.overview")}>
        <Tile
          label={t("results.participants")}
          value={formatDecimal(players.length, 10, locale)}
          note={
            isTeam
              ? t("results.escape.teamsCount", { count: teams.length })
              : t("results.escape.solo")
          }
        />
        <Tile
          label={t("results.averagePoints")}
          value={
            averageScore === null
              ? "—"
              : formatDecimal(averageScore, 1, locale)
          }
          note={
            averageScore === null
              ? t("results.noAnswersYet")
              : t("results.averageNote")
          }
        />
        <Tile
          label={t("results.escape.doorsOpened")}
          value={formatDecimal(openedTotal, 10, locale)}
          unit={t("results.escape.ofTotal", {
            total: groups * Math.max(totalRooms, 1),
          })}
          note={
            isTeam
              ? t("results.escape.overTeams")
              : t("results.escape.overPlayers")
          }
        />
        <Tile
          label={t("results.escape.puzzles")}
          value={formatDecimal(totalQuestions, 10, locale)}
          note={t("results.escape.onRooms", { count: totalRooms })}
        />
      </section>

      {isTeam ? (
        <section className={styles.section} aria-labelledby="teams-title">
          <div className={styles.sectionHead}>
            <h2 id="teams-title" className={styles.sectionTitle}>
              {t("results.escape.teamsTitle")}
            </h2>
            <p className={styles.sectionLead}>
              {t("results.escape.teamsLead")}
            </p>
          </div>

          {teams.length === 0 ? (
            <Card className={styles.empty}>
              <p className={styles.emptyTitle}>
                {t("results.escape.noTeamsTitle")}
              </p>
              <p className={styles.emptyText}>
                {t("results.escape.noTeamsText")}
              </p>
            </Card>
          ) : (
            <div className={styles.questions}>
              {teams.map((team) => (
                <Card key={team.team_id} className={styles.question}>
                  <div className={styles.questionTop}>
                    <div className={styles.questionMeta}>
                      <span className={styles.questionNum}>
                        {t("results.escape.teamCode", { code: team.code })}
                      </span>
                      <span className={styles.typeChip}>
                        {team.finished
                          ? t("results.escape.reachedExit")
                          : roomLabel(team.current_room, t)}
                      </span>
                    </div>
                    <span className={styles.rate}>
                      {t("results.escape.doorsProgress", {
                        opened: formatDecimal(
                          roomsOpened(team.current_room, totalRooms),
                          10,
                          locale,
                        ),
                        total: totalRooms,
                      })}
                    </span>
                  </div>

                  <ul className={styles.answerList}>
                    {team.members.map((member) => (
                      <li key={member.seat} className={styles.answerItem}>
                        <span className={styles.answerQ}>
                          {t("results.escape.seat", { seat: member.seat })}
                        </span>
                        <span className={styles.answerGiven}>
                          {member.occupied
                            ? member.player_name
                            : t("results.escape.unoccupied")}
                          {team.released_seats.includes(member.seat)
                            ? ` · ${t("results.escape.released")}`
                            : ""}
                          {" · "}
                          {t("common.points", { count: member.score })}
                        </span>
                      </li>
                    ))}
                  </ul>

                  <p className={styles.distribution}>
                    <span>
                      {t("results.escape.inventory")}:{" "}
                      {team.inventory.length > 0
                        ? team.inventory
                            .map((id) => itemNames.get(id) ?? id)
                            .join(", ")
                        : "—"}
                    </span>
                    <span>
                      {t("results.escape.doorAttempts", {
                        count: formatDecimal(team.door_attempts, 10, locale),
                      })}
                    </span>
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
            {t("results.participationTitle")}
          </h2>
          <p className={styles.sectionLead}>
            {t("results.escape.participationLead")}
          </p>
        </div>

        {players.length === 0 ? (
          <Card className={styles.empty}>
            <p className={styles.emptyTitle}>
              {t("results.noAnswersTitle")}
            </p>
            <p className={styles.emptyText}>
              {t("results.escape.noAnswersText")}
            </p>
          </Card>
        ) : (
          <Card className={styles.tableCard}>
            <table className={styles.table}>
              <thead>
                <tr>
                  <th scope="col" className={styles.rank}>
                    {t("results.rank")}
                  </th>
                  <th scope="col">{t("results.escape.name")}</th>
                  {isTeam ? (
                    <>
                      <th scope="col">{t("results.escape.teamColumn")}</th>
                      <th scope="col">{t("results.escape.seatColumn")}</th>
                    </>
                  ) : null}
                  <th scope="col">{t("results.escape.pointsColumn")}</th>
                  <th scope="col">{t("results.escape.doorsColumn")}</th>
                  <th scope="col">{t("results.escape.inventoryColumn")}</th>
                </tr>
              </thead>
              <tbody>
                {players.map((player, index) => (
                  <tr key={player.player_id}>
                    <td className={styles.rank}>{index + 1}</td>
                    <td className={styles.name}>{player.player_name}</td>
                    {isTeam ? (
                      <>
                        <td data-label={t("results.escape.teamColumn")}>
                          {player.team_code ?? "—"}
                        </td>
                        <td data-label={t("results.escape.seatColumn")}>
                          {player.seat ?? "—"}
                        </td>
                      </>
                    ) : null}
                    <td data-label={t("results.escape.pointsColumn")}>
                      <b>{formatDecimal(player.score, 10, locale)}</b>
                    </td>
                    <td data-label={t("results.escape.doorsColumn")}>
                      {t("results.escape.doorsProgress", {
                        opened: formatDecimal(
                          roomsOpened(player.current_room, totalRooms),
                          10,
                          locale,
                        ),
                        total: totalRooms,
                      })}
                    </td>
                    <td data-label={t("results.escape.inventoryColumn")}>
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
            {t("results.escape.roomsTitle")}
          </h2>
          <p className={styles.sectionLead}>
            {t("results.escape.roomsLead")}
          </p>
        </div>

        {rooms.length === 0 ? (
          <Card className={styles.empty}>
            <p className={styles.emptyTitle}>
              {t("results.escape.noRoomsTitle")}
            </p>
            <p className={styles.emptyText}>
              {t("results.escape.noRoomsText")}
            </p>
          </Card>
        ) : (
          <div className={styles.questions}>
            {rooms.map((room) => (
              <Card key={room.id} className={styles.question}>
                <div className={styles.questionTop}>
                  <div className={styles.questionMeta}>
                    <span className={styles.questionNum}>
                      {t("results.escape.roomNumber", { number: room.ordinal })}
                    </span>
                    <span className={styles.typeChip}>{room.name}</span>
                  </div>
                </div>

                <p className={styles.prompt}>{room.intro}</p>
                <p className={styles.distribution}>
                  <span>
                    {t("results.escape.door")}: <b>{room.door_label}</b>
                  </span>
                  <span>
                    {t("results.escape.item")}: <b>{room.item_name}</b> ·{" "}
                    {room.item_description}
                  </span>
                </p>

                {room.puzzle ? (
                  <div className={styles.explanation}>
                    <span className={styles.explanationLabel}>
                      {t("results.escape.sharedPuzzle", {
                        kind:
                          room.puzzle.kind === "cipher"
                            ? t("results.escape.kindCipher")
                            : t("results.escape.kindCode"),
                      })}
                    </span>
                    <h3 className={styles.prompt}>{room.puzzle.prompt}</h3>
                    <ul className={styles.answerList}>
                      {room.puzzle.clues.map((clue) => (
                        <li key={clue.seat} className={styles.answerItem}>
                          <span className={styles.answerQ}>
                            {t("results.escape.seat", { seat: clue.seat })}
                          </span>
                          <span className={styles.answerGiven}>
                            {clue.lines.join(" · ")}
                          </span>
                        </li>
                      ))}
                    </ul>
                    <p className={styles.correct}>
                      <span className={styles.correctLabel}>
                        {t("results.escape.solution")}
                      </span>
                      <span>
                        <b>{room.puzzle.answer}</b>
                      </span>
                    </p>
                    <p className={styles.distribution}>
                      <span>{room.puzzle.explanation}</span>
                      <span>
                        {t("results.escape.solvedBy", {
                          count: room.puzzle.solved,
                        })}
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
                        {t("results.escape.questionNumber", {
                          number: question.ordinal,
                        })}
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
                          {t("results.escape.correctAnswer")}
                        </span>
                        <span>
                          <RichText
                            text={correctAnswerText(question, locale)}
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
                      {question.explanation ? (
                        <div className={styles.explanation}>
                          <b>{t("results.explanationLabel")}</b>{" "}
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
  const { locale, t } = useI18n();
  useDocumentTitle(t("meta.resultsTitle"));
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
          message:
            error instanceof ResultsError ? error.apiMessage : undefined,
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
          <h1 className={styles.stateTitle}>{t("results.loadingTitle")}</h1>
          <p className={styles.stateText} role="status">
            {t("results.loadingText")}
          </p>
          <div className={styles.loadTrack} aria-hidden="true">
            <span className={styles.loadFill} />
          </div>
        </Card>
      </div>
    );
  }

  if (state.phase === "error") {
    const keys = ERROR_KEYS[state.kind];

    return (
      <div className={styles.stateWrap} role="alert">
        <Card className={styles.stateCard}>
          <span className={styles.stateMark} aria-hidden="true">
            CA
          </span>
          <h1 className={styles.stateTitle}>{t(keys.title)}</h1>
          <p className={styles.stateText}>{t(keys.text)}</p>
          {state.message ? (
            <p className={styles.stateMessage}>{state.message}</p>
          ) : null}
          {keys.hint ? (
            <p className={styles.stateHint}>{t(keys.hint)}</p>
          ) : null}
          {state.kind === "unavailable" ? (
            <Button variant="primary" onClick={reload}>
              {t("results.retry")}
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
  const statusKey = STATUS_KEYS[game.status];

  return (
    <div className={styles.page}>
      <PageHead
        breadcrumb={
          <>
            <span>{t("results.breadcrumb")}</span>
            <span aria-hidden="true">›</span>
            <span>{game.title}</span>
          </>
        }
        title={game.title}
        lead={`${game.topic} · ${game.grade_level} · ${t("common.questions", {
          count: questions.length,
        })}`}
        aside={
          <div className={styles.headAside}>
            <span className={`${styles.status} ${statusTone(game.status)}`}>
              {statusKey ? t(statusKey) : game.status}
            </span>
            <span className={styles.created}>
              {t("results.created", { date: formatDate(game.created_at, locale) })}
            </span>
          </div>
        }
      />

      {game.status !== "ready" ? (
        <div className={styles.liveNote} role="status">
          <span>{t("results.liveNote")}</span>
          <Button onClick={reload}>{t("leaderboard.refresh")}</Button>
        </div>
      ) : null}

      <section className={styles.tiles} aria-label={t("results.overview")}>
        <Tile
          label={t("results.participants")}
          value={formatDecimal(players.length, 10, locale)}
          note={t("results.answers", { count: totalAnswered })}
        />
        <Tile
          label={t("results.averagePoints")}
          value={averageScore === null ? "—" : formatDecimal(averageScore, 1, locale)}
          unit={t("results.of", { count: questions.length })}
          note={
            averageScore === null
              ? t("results.noAnswersYet")
              : t("results.averageNote")
          }
        />
        <Tile
          label={t("results.correctTotal")}
          value={formatDecimal(totalCorrect, 10, locale)}
          unit={t("results.of", { count: totalAnswered })}
          note={
            totalAnswered > 0
              ? t("results.percentCorrect", {
                  percent: percent(totalCorrect / totalAnswered, locale),
                })
              : t("results.noAnswersYet")
          }
        />
        <Tile
          label={t("results.hardestQuestion")}
          value={
            hardest
              ? t("gamePreview.questionNumber", { number: hardest.ordinal })
              : "—"
          }
          note={
            hardest
              ? t("results.percentCorrect", {
                  percent: percent(hardest.correct_rate, locale),
                })
              : t("results.noAnswersYet")
          }
        />
      </section>

      <section className={styles.section} aria-labelledby="players-title">
        <div className={styles.sectionHead}>
          <h2 id="players-title" className={styles.sectionTitle}>
            {t("results.participationTitle")}
          </h2>
          <p className={styles.sectionLead}>
            {t("results.participationLead")}
          </p>
        </div>

        {players.length === 0 ? (
          <Card className={styles.empty}>
            <p className={styles.emptyTitle}>{t("results.noAnswersTitle")}</p>
            <p className={styles.emptyText}>{t("results.noAnswersText")}</p>
            {game.status !== "ready" ? (
              <Button onClick={reload}>{t("leaderboard.refresh")}</Button>
            ) : null}
          </Card>
        ) : (
          <Card className={styles.tableCard}>
            <table className={styles.table}>
              <caption className={styles.caption}>
                {t("results.tableCaption")}
              </caption>
              <thead>
                <tr>
                  <th scope="col" className={styles.rank}>
                    {t("results.rank")}
                  </th>
                  <th scope="col">{t("leaderboard.name")}</th>
                  <th scope="col">{t("leaderboard.points")}</th>
                  <th scope="col">{t("results.correctColumn")}</th>
                  <th scope="col">{t("results.incorrectColumn")}</th>
                  <th scope="col">{t("results.withoutAnswerColumn")}</th>
                  <th scope="col">{t("results.rateColumn")}</th>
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
                      <td data-label={t("leaderboard.points")}>
                        <b>{formatDecimal(player.score, 10, locale)}</b>
                      </td>
                      <td
                        data-label={t("results.correctColumn")}
                        className={styles.good}
                      >
                        {formatDecimal(player.correct, 10, locale)}
                      </td>
                      <td
                        data-label={t("results.incorrectColumn")}
                        className={wrong > 0 ? styles.bad : undefined}
                      >
                        {formatDecimal(wrong, 10, locale)}
                      </td>
                      <td data-label={t("results.withoutAnswerColumn")}>
                        {formatDecimal(open, 10, locale)}
                      </td>
                      <td data-label={t("results.rateColumn")}>
                        {percent(rate, locale)}
                      </td>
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
              {t("results.perPlayerTitle")}
            </h2>
            <p className={styles.sectionLead}>{t("results.perPlayerLead")}</p>
          </div>
          <Card className={styles.perPlayerCard}>
            <ul className={styles.perPlayer}>
              {players.map((player) => (
                <li key={player.player_id} className={styles.perPlayerRow}>
                  <div className={styles.perPlayerName}>
                    <span>{player.player_name}</span>
                    <span className={styles.perPlayerScore}>
                      {formatPoints(player.score, locale)}
                    </span>
                  </div>
                  <div className={styles.perPlayerBody}>
                    <div className={styles.badges}>
                      {questions.map((question) => {
                        const answer = player.answers.find(
                          (entry) => entry.ordinal === question.ordinal,
                        );
                        const stateKey: MessageKey = answer
                          ? answer.correct
                            ? "results.stateCorrect"
                            : "results.stateIncorrect"
                          : "results.stateNoAnswer";
                        const tone = answer
                          ? answer.correct
                            ? styles.badgeGood
                            : styles.badgeBad
                          : styles.badgeOpen;

                        return (
                          <span
                            key={question.ordinal}
                            className={`${styles.badge} ${tone}`}
                            title={t("results.badgeTitle", {
                              ordinal: question.ordinal,
                              state: t(stateKey),
                            })}
                          >
                            <span className={styles.badgeQ}>
                              {t("results.badgeQuestion", {
                                ordinal: question.ordinal,
                              })}
                            </span>
                            <span className={styles.badgeState}>
                              {answer
                                ? answer.correct
                                  ? t("results.badgeCorrectShort")
                                  : t("results.badgeWrongShort")
                                : t("results.badgeNoAnswerShort")}
                            </span>
                            <span className={styles.srOnly}>{t(stateKey)}</span>
                          </span>
                        );
                      })}
                    </div>
                    {player.answers.length > 0 ? (
                      <details className={styles.answerDetails}>
                        <summary className={styles.answerSummary}>
                          {t("results.givenAnswers")}
                        </summary>
                        <ul className={styles.answerList}>
                          {player.answers.map((answer) => {
                            const question = questionByOrdinal.get(answer.ordinal);
                            const text = question
                              ? givenAnswerText(question, answer, locale)
                              : t("results.noAnswer");
                            return (
                              <li key={answer.ordinal} className={styles.answerItem}>
                                <span className={styles.answerQ}>
                                  {t("gamePreview.questionNumber", {
                                    number: answer.ordinal,
                                  })}
                                </span>
                                <span
                                  className={
                                    answer.correct ? styles.answerGood : styles.answerBad
                                  }
                                >
                                  {t(
                                    answer.correct
                                      ? "results.stateCorrect"
                                      : "results.stateIncorrect",
                                  )}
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
            {t("results.questionsTitle")}
          </h2>
          <p className={styles.sectionLead}>{t("results.questionsLead")}</p>
        </div>

        {questions.length === 0 ? (
          <Card className={styles.empty}>
            <p className={styles.emptyTitle}>{t("results.noQuestionsTitle")}</p>
            <p className={styles.emptyText}>{t("results.noQuestionsText")}</p>
            {game.status !== "ready" ? (
              <Button onClick={reload}>{t("leaderboard.refresh")}</Button>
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
                      <span className={styles.questionNum}>
                        {t("gamePreview.questionNumber", {
                          number: question.ordinal,
                        })}
                      </span>
                      <span className={styles.typeChip}>
                        {questionTypeLabel(question.type, locale)}
                      </span>
                    </div>
                    <span className={styles.rate}>
                      {question.answered > 0
                        ? t("results.percentCorrect", {
                            percent: percent(question.correct_rate, locale),
                          })
                        : t("results.noAnswerYet")}
                    </span>
                  </div>

                  <h3 className={styles.prompt}>
                    <RichText text={question.prompt} format={question.format} inline />
                  </h3>

                  <QuestionImage src={question.image_url} alt={question.image_alt} />

                  <p className={styles.correct}>
                    <span className={styles.correctLabel}>
                      {t("result.correctAnswer")}
                    </span>
                    <span>
                      <RichText
                        text={correctAnswerText(question, locale)}
                        format={question.format}
                        inline
                      />
                    </span>
                  </p>

                  <QuestionDistribution question={question} wrong={wrong} open={open} />

                  {question.explanation ? (
                    <div className={styles.explanation}>
                      <b>{t("results.explanationLabel")}</b>{" "}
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
