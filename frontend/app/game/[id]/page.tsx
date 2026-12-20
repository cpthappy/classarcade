import { GameSharePageView } from "@/components/game/game-share-page-view";
import { DEFAULT_LOCALE, type Locale } from "@/lib/i18n/locale";
import { getServerLocale } from "@/lib/i18n/server";
import { isGameId } from "@/lib/share";

type GameSharePageProps = {
  params: Promise<{ id: string }>;
};

// Bei frischer Generierung sind die Fragen offen, damit man den Fortschritt
// sieht. Bei fertigen Spielen bleibt die Vorschau zu, damit der QR Code im
// Blick bleibt. Fehler hier dürfen die Seite nicht verhindern.
async function serverLocale(): Promise<Locale> {
  try {
    return await getServerLocale();
  } catch {
    return DEFAULT_LOCALE;
  }
}

async function isGenerating(id: string): Promise<boolean> {
  try {
    const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";
    const response = await fetch(`${backendUrl}/games/${id}/play`, {
      cache: "no-store",
      signal: AbortSignal.timeout(2500),
      headers: { "Accept-Language": await serverLocale() },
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
    return <GameSharePageView gameId={id} generating={false} notFound />;
  }

  const generating = await isGenerating(id);

  return <GameSharePageView gameId={id} generating={generating} notFound={false} />;
}
