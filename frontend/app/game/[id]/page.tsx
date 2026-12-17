import Link from "next/link";

import { CollapsiblePreview } from "@/components/game/collapsible-preview";
import { GamePreview } from "@/components/game/game-preview";
import { PageHead } from "@/components/page-head";
import { ShareView } from "@/components/share/share-view";
import { Card } from "@/components/ui/card";
import { isGameId } from "@/lib/share";

import styles from "./page.module.css";

type GameSharePageProps = {
  params: Promise<{ id: string }>;
};

export default async function GameSharePage({ params }: GameSharePageProps) {
  const { id } = await params;

  if (!isGameId(id)) {
    return <GameNotFound />;
  }

  return (
    <div className={styles.page}>
      <PageHead
        breadcrumb={
          <>
            <span>Spiel</span>
            <span aria-hidden="true">›</span>
            <span>Teilen</span>
          </>
        }
        title="Teilen"
        lead="Link und QR Code für die Klasse, Fragen aufklappbar."
      />
      <ShareView gameId={id} />
      <CollapsiblePreview>
        <GamePreview gameId={id} />
      </CollapsiblePreview>
    </div>
  );
}

function GameNotFound() {
  return (
    <div className={styles.page}>
      <PageHead title="Dieses Spiel gibt es nicht" />
      <Card className={styles.errorCard}>
        <p>
          Die Kennung in der Adresse passt zu keinem Spiel. Prüfe den Link oder lege ein neues
          Spiel an.
        </p>
        <Link className={styles.errorLink} href="/create">
          Neues Spiel anlegen
        </Link>
      </Card>
    </div>
  );
}
