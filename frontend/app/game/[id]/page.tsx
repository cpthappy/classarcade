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

// Bei frischer Generierung sind die Fragen offen, damit man den Fortschritt
// sieht. Bei fertigen Spielen bleibt die Vorschau zu, damit der QR Code im
// Blick bleibt. Fehler hier dürfen die Seite nicht verhindern.
async function isGenerating(id: string): Promise<boolean> {
  try {
    const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";
    const response = await fetch(`${backendUrl}/games/${id}/play`, {
      cache: "no-store",
      signal: AbortSignal.timeout(2500),
    });
    if (!response.ok) {
      return false;
    }
    const body = (await response.json()) as { status?: string };
    return body.status === "generating";
  } catch {
    return false;
  }
}

export default async function GameSharePage({ params }: GameSharePageProps) {
  const { id } = await params;

  if (!isGameId(id)) {
    return <GameNotFound />;
  }

  const generating = await isGenerating(id);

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
      <CollapsiblePreview defaultOpen={generating}>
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
