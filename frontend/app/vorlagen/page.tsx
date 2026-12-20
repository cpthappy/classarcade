"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { PageHead } from "@/components/page-head";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { apiFetch } from "@/lib/api";
import { saveResultToken } from "@/lib/share";

import styles from "./page.module.css";

type TemplateSummary = {
  id: string;
  title: string;
  topic: string;
  grade_level: string;
  content_language: string;
  question_count: number;
  description: string;
};

type TemplateList = {
  templates: TemplateSummary[];
};

type GameCreated = {
  game_id: string;
  status: string;
  result_token: string;
  expected_question_count: number;
};

type LoadState =
  | { phase: "loading" }
  | { phase: "empty" }
  | { phase: "ready"; templates: TemplateSummary[] }
  | { phase: "error"; message: string };

const LOAD_ERROR =
  "Die Vorlagen lassen sich gerade nicht laden. Das kann am Netz oder am Server liegen. Versuche es gleich noch einmal.";
const COPY_ERROR =
  "Das Spiel konnte nicht angelegt werden. Bitte versuche es gleich noch einmal.";

export default function VorlagenPage() {
  const router = useRouter();
  const [state, setState] = useState<LoadState>({ phase: "loading" });
  const [reloadKey, setReloadKey] = useState(0);
  const [copyingId, setCopyingId] = useState<string | null>(null);
  const [copyError, setCopyError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const response = await apiFetch("/api/templates", { cache: "no-store" });
        if (!response.ok) {
          throw new Error(LOAD_ERROR);
        }
        const body = (await response.json()) as TemplateList;
        const templates = Array.isArray(body.templates) ? body.templates : [];
        if (cancelled) {
          return;
        }
        setState(
          templates.length === 0
            ? { phase: "empty" }
            : { phase: "ready", templates },
        );
      } catch {
        if (!cancelled) {
          setState({ phase: "error", message: LOAD_ERROR });
        }
      }
    }

    setState({ phase: "loading" });
    void load();
    return () => {
      cancelled = true;
    };
  }, [reloadKey]);

  const reload = useCallback(() => {
    setReloadKey((value) => value + 1);
  }, []);

  async function copyTemplate(template: TemplateSummary) {
    if (copyingId !== null) {
      return;
    }
    setCopyingId(template.id);
    setCopyError(null);
    let message = COPY_ERROR;
    try {
      const response = await apiFetch(
        `/api/templates/${encodeURIComponent(template.id)}/copy`,
        { method: "POST" },
      );
      if (!response.ok) {
        const body = (await response.json().catch(() => null)) as {
          error?: { message?: string };
        } | null;
        if (body?.error?.message) {
          message = body.error.message;
        }
        throw new Error(message);
      }
      const created = (await response.json()) as GameCreated;
      saveResultToken(created.game_id, created.result_token);
      router.push(`/game/${created.game_id}`);
    } catch {
      setCopyError(message);
    } finally {
      setCopyingId(null);
    }
  }

  return (
    <div className={styles.page}>
      <PageHead
        breadcrumb={
          <>
            <span>Bibliothek</span>
            <span aria-hidden="true">›</span>
            <span>Vorlagen</span>
          </>
        }
        title="Vorlagen"
        lead="Fertige Quiz, die ohne Warten sofort startklar sind. Nutze eine Vorlage und teile sie mit deiner Klasse."
      />

      {copyError ? (
        <p className={styles.error} role="alert">
          {copyError}
        </p>
      ) : null}

      {state.phase === "loading" ? (
        <Card className={styles.state}>
          <p role="status">Vorlagen werden geladen…</p>
        </Card>
      ) : null}

      {state.phase === "error" ? (
        <Card className={styles.state}>
          <p role="alert">{state.message}</p>
          <Button variant="ghost" onClick={reload}>
            Erneut versuchen
          </Button>
        </Card>
      ) : null}

      {state.phase === "empty" ? (
        <Card className={styles.state}>
          <p>Es gibt gerade keine Vorlagen.</p>
        </Card>
      ) : null}

      {state.phase === "ready" ? (
        <ul className={styles.grid}>
          {state.templates.map((template) => (
            <li key={template.id} className={styles.gridItem}>
              <Card className={styles.card}>
                <div className={styles.meta}>
                  <span className={styles.topic}>{template.topic}</span>
                  <span className={styles.grade}>{template.grade_level}</span>
                </div>
                <h2 className={styles.title}>{template.title}</h2>
                <p className={styles.description}>{template.description}</p>
                <div className={styles.footer}>
                  <span className={styles.count}>
                    {template.question_count} Fragen
                  </span>
                  <Button
                    variant="primary"
                    onClick={() => void copyTemplate(template)}
                    disabled={copyingId !== null}
                  >
                    {copyingId === template.id ? "Quiz wird vorbereitet…" : "Quiz nutzen"}
                  </Button>
                </div>
              </Card>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
