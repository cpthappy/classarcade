"use client";

import { useEffect, useId, useState } from "react";

import { IconRefresh } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n/context";
import type { ApiErrorBody, LeaderboardView } from "@/lib/play-types";

import styles from "./leaderboard.module.css";

type LeaderboardProps = {
  gameId: string;
  playerId: string;
};

type LeaderboardState =
  | { kind: "loading" }
  | { kind: "ready"; leaderboard: LeaderboardView }
  | { kind: "unavailable"; message?: string }
  | { kind: "gone"; message?: string }
  | { kind: "error"; message?: string };

export function Leaderboard({ gameId, playerId }: LeaderboardProps) {
  const { t } = useI18n();
  const headingId = useId();
  const [state, setState] = useState<LeaderboardState>({ kind: "loading" });
  const [reloadRequest, setReloadRequest] = useState(0);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const response = await apiFetch(
          `/api/games/${gameId}/leaderboard?player_id=${encodeURIComponent(playerId)}`,
          { cache: "no-store" },
        );
        const body = (await response.json().catch(() => null)) as
          | LeaderboardView
          | ApiErrorBody
          | null;
        if (cancelled) {
          return;
        }

        const apiMessage =
          body && "error" in body ? body.error?.message : undefined;
        const unavailable =
          response.status === 409 &&
          body &&
          "error" in body &&
          body.error?.code === "leaderboard_not_available";
        if (unavailable) {
          setState({ kind: "unavailable", message: apiMessage });
          return;
        }
        if (response.status === 404 || response.status === 410) {
          setState({ kind: "gone", message: apiMessage });
          return;
        }
        if (!response.ok) {
          setState({ kind: "error", message: apiMessage });
          return;
        }
        if (!body || !("players" in body) || !Array.isArray(body.players)) {
          setState({ kind: "error" });
          return;
        }
        setState({ kind: "ready", leaderboard: body });
      } catch {
        if (!cancelled) {
          setState({ kind: "error" });
        }
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [gameId, playerId, reloadRequest]);

  function reload() {
    if (state.kind === "loading") {
      return;
    }
    setState({ kind: "loading" });
    setReloadRequest((value) => value + 1);
  }

  return (
    <Card className={styles.card}>
      <h2 id={headingId} className={styles.title}>
        {t("leaderboard.title")}
      </h2>

      {state.kind === "loading" ? (
        <p className={styles.status} role="status">
          {t("leaderboard.loading")}
        </p>
      ) : state.kind === "unavailable" ? (
        <p className={styles.notice} role="status">
          {state.message ?? t("leaderboard.unavailable")}
        </p>
      ) : state.kind === "gone" ? (
        <p className={styles.notice} role="status">
          {state.message ?? t("leaderboard.gone")}
        </p>
      ) : state.kind === "error" ? (
        <p className={styles.error} role="alert">
          {state.message ?? t("leaderboard.error")}
        </p>
      ) : state.leaderboard.players.length === 0 ? (
        <p className={styles.status} role="status">
          {t("leaderboard.empty")}
        </p>
      ) : (
        <table className={styles.table} aria-labelledby={headingId}>
          <thead>
            <tr>
              <th scope="col" className={`${styles.rank} ${styles.number}`}>
                {t("leaderboard.rank")}
              </th>
              <th scope="col" className={styles.name}>
                {t("leaderboard.name")}
              </th>
              <th scope="col" className={`${styles.score} ${styles.number}`}>
                {t("leaderboard.points")}
              </th>
            </tr>
          </thead>
          <tbody>
            {state.leaderboard.players.map((player) => {
              const own = player.player_id === playerId;
              return (
                <tr
                  key={player.player_id}
                  data-own={own ? "true" : undefined}
                >
                  <td className={`${styles.rank} ${styles.number}`}>
                    {player.rank}
                  </td>
                  <th scope="row" className={styles.name}>
                    {player.player_name}
                    {own ? <span className={styles.you}>{t("leaderboard.you")}</span> : null}
                  </th>
                  <td className={`${styles.score} ${styles.number}`}>
                    {player.score}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}

      {state.kind === "gone" ? null : (
        <Button
          variant="ghost"
          className={styles.refresh}
          onClick={reload}
        >
          <IconRefresh />
          {t("leaderboard.refresh")}
        </Button>
      )}
    </Card>
  );
}
