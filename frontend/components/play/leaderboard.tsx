"use client";

import { useEffect, useId, useState } from "react";

import { Card } from "@/components/ui/card";
import type { LeaderboardView } from "@/lib/play-types";

import styles from "./leaderboard.module.css";

type LeaderboardProps = {
  gameId: string;
  playerId: string;
};

type LeaderboardState =
  | { kind: "loading" }
  | { kind: "ready"; leaderboard: LeaderboardView };

export function Leaderboard({ gameId, playerId }: LeaderboardProps) {
  const headingId = useId();
  const [state, setState] = useState<LeaderboardState>({ kind: "loading" });

  useEffect(() => {
    let cancelled = false;

    async function load() {
      const response = await fetch(
        `/api/games/${gameId}/leaderboard?player_id=${encodeURIComponent(playerId)}`,
        { cache: "no-store" },
      );
      if (!response.ok) {
        return;
      }
      const leaderboard = (await response.json()) as LeaderboardView;
      if (!cancelled) {
        setState({ kind: "ready", leaderboard });
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [gameId, playerId]);

  return (
    <Card className={styles.card}>
      <h2 id={headingId} className={styles.title}>
        Rangliste
      </h2>

      {state.kind === "loading" ? (
        <p className={styles.status} role="status">
          Rangliste wird geladen …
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
    </Card>
  );
}
