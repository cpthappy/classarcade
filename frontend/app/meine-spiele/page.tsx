"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { PageHead } from "@/components/page-head";
import buttonStyles from "@/components/ui/button.module.css";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useI18n } from "@/lib/i18n/context";
import {
  formatGameDate,
  isExpired,
  readMyGames,
  removeMyGame,
  type MyGame,
} from "@/lib/my-games";

import styles from "./page.module.css";

export default function MeineSpielePage() {
  const { locale, t } = useI18n();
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
            <span>{t("nav.library")}</span>
            <span aria-hidden="true">›</span>
            <span>{t("nav.myGames")}</span>
          </>
        }
        title={t("nav.myGames")}
        lead={t("myGames.lead")}
      />

      {games === null ? (
        <p className={styles.loading} role="status">
          {t("myGames.loading")}
        </p>
      ) : games.length === 0 ? (
        <Card className={styles.empty}>
          <h2 className={styles.emptyTitle}>{t("myGames.emptyTitle")}</h2>
          <p className={styles.emptyText}>{t("myGames.emptyText")}</p>
          <Link
            href="/create"
            className={`${buttonStyles.btn} ${buttonStyles.primary}`}
          >
            {t("notFound.create")}
          </Link>
        </Card>
      ) : (
        <ul className={styles.list}>
          {games.map((game) => {
            const expired = isExpired(game.createdAt);
            const date = formatGameDate(game.createdAt, locale);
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
                    {expired ? (
                      <span className={styles.expiredBadge}>
                        {t("myGames.expired")}
                      </span>
                    ) : null}
                  </div>

                  {expired ? (
                    <p className={styles.expiredNote}>{t("myGames.expiredNote")}</p>
                  ) : null}

                  <div className={styles.actions}>
                    {expired ? null : (
                      <>
                        <Link
                          href={`/game/${game.gameId}`}
                          className={`${buttonStyles.btn} ${buttonStyles.primary}`}
                          aria-label={t("myGames.shareAria", { title: game.title })}
                        >
                          {t("myGames.share")}
                        </Link>
                        {game.resultToken ? (
                          <Link
                            href={`/results/${game.resultToken}`}
                            className={`${buttonStyles.btn} ${buttonStyles.ghost}`}
                            aria-label={t("myGames.reportAria", { title: game.title })}
                          >
                            {t("myGames.report")}
                          </Link>
                        ) : null}
                      </>
                    )}
                    {busy ? (
                      <div
                        className={styles.confirm}
                        role="group"
                        aria-label={t("myGames.removeGroupAria", {
                          title: game.title,
                        })}
                      >
                        <span className={styles.confirmText}>
                          {t("myGames.confirmRemove")}
                        </span>
                        <Button variant="danger" onClick={() => handleRemove(game.gameId)}>
                          {t("myGames.remove")}
                        </Button>
                        <Button variant="ghost" onClick={() => setConfirming(null)}>
                          {t("myGames.cancel")}
                        </Button>
                      </div>
                    ) : (
                      <Button
                        variant="ghost"
                        onClick={() => setConfirming(game.gameId)}
                        aria-label={t("myGames.removeAria", { title: game.title })}
                      >
                        {t("myGames.remove")}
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
