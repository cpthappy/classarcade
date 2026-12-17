"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { PageHead } from "@/components/page-head";
import buttonStyles from "@/components/ui/button.module.css";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import {
  formatGameDate,
  isExpired,
  readMyGames,
  removeMyGame,
  type MyGame,
} from "@/lib/my-games";

import styles from "./page.module.css";

export default function MeineSpielePage() {
  // null: noch nicht aus dem Speicher gelesen. Der Speicher gibt es nur im
  // Browser, deshalb wird erst nach dem Mount gelesen.
  const [games, setGames] = useState<MyGame[] | null>(null);
  const [confirming, setConfirming] = useState<string | null>(null);

  useEffect(() => {
    setGames(readMyGames());
  }, []);

  function handleRemove(gameId: string) {
    removeMyGame(gameId);
    setGames(readMyGames());
    setConfirming(null);
  }

  return (
    <div className={styles.page}>
      <PageHead
        breadcrumb={
          <>
            <span>Bibliothek</span>
            <span aria-hidden="true">›</span>
            <span>Meine Spiele</span>
          </>
        }
        title="Meine Spiele"
        lead="Spiele, die du auf diesem Gerät erstellt hast."
      />

      {games === null ? (
        <p className={styles.loading} role="status">
          Spiele werden geladen …
        </p>
      ) : games.length === 0 ? (
        <Card className={styles.empty}>
          <h2 className={styles.emptyTitle}>Noch keine Spiele</h2>
          <p className={styles.emptyText}>
            Sobald du ein Spiel erstellst, findest du es hier wieder. Die Liste bleibt auf
            diesem Gerät gespeichert.
          </p>
          <Link
            href="/create"
            className={`${buttonStyles.btn} ${buttonStyles.primary}`}
          >
            Neues Spiel anlegen
          </Link>
        </Card>
      ) : (
        <ul className={styles.list}>
          {games.map((game) => {
            const expired = isExpired(game.createdAt);
            const date = formatGameDate(game.createdAt);
            const busy = confirming === game.gameId;

            return (
              <li key={game.gameId}>
                <Card className={styles.item}>
                  <div className={styles.itemHead}>
                    <div className={styles.itemText}>
                      <h2 className={styles.title}>{game.title}</h2>
                      <p className={styles.meta}>
                        <span>{game.topic}</span>
                        <span aria-hidden="true">·</span>
                        <span>{game.gradeLevel}</span>
                        {date ? (
                          <>
                            <span aria-hidden="true">·</span>
                            <span>{date}</span>
                          </>
                        ) : null}
                      </p>
                    </div>
                    {expired ? <span className={styles.expiredBadge}>Abgelaufen</span> : null}
                  </div>

                  {expired ? (
                    <p className={styles.expiredNote}>
                      Spiele und Auswertung bleiben sieben Tage nach dem Anlegen abrufbar.
                    </p>
                  ) : null}

                  <div className={styles.actions}>
                    <Link
                      href={`/game/${game.gameId}`}
                      className={`${buttonStyles.btn} ${buttonStyles.primary}`}
                      aria-label={`${game.title} teilen`}
                    >
                      Teilen
                    </Link>
                    {game.resultToken ? (
                      <Link
                        href={`/results/${game.resultToken}`}
                        className={`${buttonStyles.btn} ${buttonStyles.ghost}`}
                        aria-label={`Auswertung von ${game.title}`}
                      >
                        Auswertung
                      </Link>
                    ) : null}
                    {busy ? (
                      <div
                        className={styles.confirm}
                        role="group"
                        aria-label={`Spiel ${game.title} entfernen`}
                      >
                        <span className={styles.confirmText}>Wirklich entfernen?</span>
                        <Button variant="danger" onClick={() => handleRemove(game.gameId)}>
                          Entfernen
                        </Button>
                        <Button variant="ghost" onClick={() => setConfirming(null)}>
                          Abbrechen
                        </Button>
                      </div>
                    ) : (
                      <Button
                        variant="ghost"
                        onClick={() => setConfirming(game.gameId)}
                        aria-label={`${game.title} entfernen`}
                      >
                        Entfernen
                      </Button>
                    )}
                  </div>
                </Card>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
