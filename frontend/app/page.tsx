// M1-Skelett: die Seite zeigt nur, dass Frontend und Backend sich sehen.
// Der Generator und die Spielrouten kommen mit M2 und M3.

import { ThemeSwitch } from "@/components/theme-switch";

import styles from "./page.module.css";

export const dynamic = "force-dynamic";

const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";

async function apiStatus(): Promise<{ ok: boolean; text: string }> {
  try {
    const response = await fetch(`${backendUrl}/health/live`, {
      cache: "no-store",
      // Ein hängendes Backend darf die Startseite nicht mitnehmen.
      signal: AbortSignal.timeout(2500),
    });
    if (!response.ok) {
      return { ok: false, text: `API antwortet mit HTTP ${response.status}` };
    }
    const body = (await response.json()) as { status?: string; version?: string };
    return {
      ok: body.status === "ok",
      text: body.version ? `API bereit · v${body.version}` : "API bereit",
    };
  } catch {
    return { ok: false, text: "Backend nicht erreichbar" };
  }
}

export default async function Home() {
  const status = await apiStatus();

  return (
    <main className={styles.page}>
      <div className={styles.wrap}>
        <div className={styles.top}>
          <div className={styles.mark}>CA</div>
          <ThemeSwitch />
        </div>
        <h1 className={styles.title}>
          Ein Thema rein,
          <br />
          ein Spiel raus.
        </h1>
        <p className={styles.lead}>
          Das Grundgerüst steht: Next.js spricht mit FastAPI, FastAPI mit Postgres.
          Der Generator und die Spielrouten kommen als Nächstes.
        </p>

        <p className={styles.status} role="status">
          <span className={status.ok ? styles.dot : `${styles.dot} ${styles.offline}`} />
          {status.text}
        </p>

        <div className={styles.next}>
          <h2>Als Nächstes</h2>
          <ol>
            <li>Spiel generieren (M2)</li>
            <li>Spiel spielen (M3)</li>
            <li>Teilen und auswerten (M4)</li>
          </ol>
        </div>
      </div>
    </main>
  );
}
