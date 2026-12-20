"use client";

import Link from "next/link";

import { CollapsiblePreview } from "@/components/game/collapsible-preview";
import { GamePreview } from "@/components/game/game-preview";
import { PageHead } from "@/components/page-head";
import { ShareView } from "@/components/share/share-view";
import { Card } from "@/components/ui/card";
import { useI18n } from "@/lib/i18n/context";

import styles from "@/app/game/[id]/page.module.css";

type GameSharePageViewProps = {
  gameId: string;
  generating: boolean;
  notFound: boolean;
};

export function GameSharePageView({
  gameId,
  generating,
  notFound,
}: GameSharePageViewProps) {
  const { t } = useI18n();

  if (notFound) {
    return (
      <div className={styles.page}>
        <PageHead title={t("gameShare.notFoundTitle")} />
        <Card className={styles.errorCard}>
          <p>{t("gameShare.notFoundText")}</p>
          <Link className={styles.errorLink} href="/create">
            {t("notFound.create")}
          </Link>
        </Card>
      </div>
    );
  }

  return (
    <div className={styles.page}>
      <PageHead
        breadcrumb={
          <>
            <span>{t("gameShare.breadcrumbGame")}</span>
            <span aria-hidden="true">›</span>
            <span>{t("gameShare.breadcrumbShare")}</span>
          </>
        }
        title={t("gameShare.title")}
        lead={t("gameShare.lead")}
      />
      <ShareView gameId={gameId} />
      <CollapsiblePreview defaultOpen={generating}>
        <GamePreview gameId={gameId} />
      </CollapsiblePreview>
    </div>
  );
}
