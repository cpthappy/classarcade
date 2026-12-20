"use client";

import { useEffect, useId, useState } from "react";

import { IconRefresh } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { apiFetch } from "@/lib/api";
import type { ApiErrorBody, LeaderboardView } from "@/lib/play-types";

import styles from "./leaderboard.module.css";

type LeaderboardProps = {
  gameId: string;
  playerId: string;
};

type LeaderboardState =
  | { kind: "loading" }
  | { kind: "ready"; leaderboard: LeaderboardView }
  | { kind: "unavailable" }
  | { kind: "gone" }
  | { kind: "error" };

export function Leaderboard({ gameId, playerId }: LeaderboardProps) {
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

        const unavailable =
          response.status === 409 &&
          body &&
          "error" in body &&
          body.error?.code === "leaderboard_not_available";
        if (unavailable) {
          setState({ kind: "unavailable" });
          return;
        }
        if (response.status === 404 || response.status === 410) {
          setState({ kind: "gone" });
          return;
        }
        if (!response.ok) {
          setState({ kind: "error" });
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
        Rangliste
      </h2>

      {state.kind === "loading" ? (
        <p className={styles.status} role="status">
          Rangliste wird geladen …
        </p>
      ) : state.kind === "unavailable" ? (
        <p className={styles.notice} role="status">
          Die Rangliste erscheint, sobald deine Lehrkraft das Spiel beendet.
        </p>
      ) : state.kind === "gone" ? (
        <p className={styles.notice} role="status">
          Die Rangliste ist nicht mehr verfügbar, weil das Spiel abgelaufen oder
          nicht mehr vorhanden ist.
        </p>
      ) : state.kind === "error" ? (
        <p className={styles.error} role="alert">
          Die Rangliste konnte nicht geladen werden. Prüfe deine Verbindung und
          tippe auf Aktualisieren.
        </p>
      ) : state.leaderboard.players.length === 0 ? (
        <p className={styles.status} role="status">
          Noch keine Einträge.
        </p>
      ) : (
        <table className={styles.table} aria-labelledby={headingId}>
          <thead>
            <tr>
              <th scope="col" className={`${styles.rank} ${styles.number}`}>
                Rang
              </th>
              <th scope="col" className={styles.name}>
                Name
              </th>
              <th scope="col" className={`${styles.score} ${styles.number}`}>
                Punkte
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
                    {own ? <span className={styles.you}>Du</span> : null}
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
          Aktualisieren
        </Button>
      )}
    </Card>
  );
}
