"use client";

import { useEffect, useId, useState } from "react";

import { IconRefresh } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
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
  const [reloadCount, setReloadCount] = useState(0);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const response = await fetch(
          `/api/games/${gameId}/leaderboard?player_id=${encodeURIComponent(playerId)}`,
          { cache: "no-store" },
        );
        const body = (await response.json().catch(() => null)) as
          | LeaderboardView
          | ApiErrorBody
          | null;

        if (response.status === 409 && body && "error" in body) {
          if (body.error?.code === "leaderboard_not_available") {
            if (!cancelled) {
              setState({ kind: "unavailable" });
            }
            return;
          }
        }

        if (response.status === 404 || response.status === 410) {
          if (!cancelled) {
            setState({ kind: "gone" });
          }
          return;
        }

        if (!response.ok) {
          if (!cancelled) {
            setState({ kind: "error" });
          }
          return;
        }
        if (!cancelled) {
          setState({ kind: "ready", leaderboard: body as LeaderboardView });
        }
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
  }, [gameId, playerId, reloadCount]);

  function reload() {
    setState({ kind: "loading" });
    setReloadCount((value) => value + 1);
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
          Die Rangliste ist nicht mehr verfügbar.
        </p>
      ) : state.kind === "error" ? (
        <p className={styles.error} role="alert">
          Die Rangliste konnte nicht geladen werden.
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
                    <span className={styles.playerName}>
                      {player.player_name}
                    </span>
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
          disabled={state.kind === "loading"}
          onClick={reload}
        >
          <IconRefresh />
          Aktualisieren
        </Button>
      )}
    </Card>
  );
}
