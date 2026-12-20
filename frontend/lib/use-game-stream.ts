"use client";

import { useEffect, useRef } from "react";

import { useI18n } from "./i18n/context";
import type { Locale } from "./i18n/locale";
import { translate } from "./i18n/translate";
import type { PlaySnapshot, PublicQuestion } from "./play-types";

export type GameStreamEvent =
  | { kind: "snapshot"; snapshot: PlaySnapshot }
  | { kind: "question"; question: PublicQuestion }
  | { kind: "status"; status: string }
  | { kind: "done"; status: string }
  | { kind: "error"; message: string };

export function gameEventsUrl(gameId: string, locale: Locale): string {
  return `/api/games/${encodeURIComponent(gameId)}/events?locale=${locale}`;
}

// Verbindet den Event-Stream aus docs/api.md §4.3. Der Stream ist immer die
// Spieler-Sicht. Ein Transportfehler beendet nur die Verbindung; den Abgleich
// übernimmt das wiederholte GET /play im Aufrufer.
export function useGameStream(
  gameId: string,
  active: boolean,
  onEvent: (event: GameStreamEvent) => void,
  nonce = 0,
) {
  const { locale } = useI18n();
  const handler = useRef(onEvent);
  handler.current = onEvent;

  useEffect(() => {
    if (!active) {
      return;
    }

    let source: EventSource;
    try {
      source = new EventSource(gameEventsUrl(gameId, locale));
    } catch {
      return;
    }

    function parse<T>(event: MessageEvent): T | null {
      try {
        return JSON.parse(event.data) as T;
      } catch {
        return null;
      }
    }

    function listen(name: string, handle: (event: MessageEvent) => void) {
      source.addEventListener(name, (event) => handle(event as MessageEvent));
    }

    listen("snapshot", (event) => {
      const snapshot = parse<PlaySnapshot>(event);
      if (snapshot) {
        handler.current({ kind: "snapshot", snapshot });
      }
    });

    listen("question", (event) => {
      const question = parse<PublicQuestion>(event);
      if (question) {
        handler.current({ kind: "question", question });
      }
    });

    listen("status", (event) => {
      const status = parse<{ status?: string }>(event);
      if (status?.status) {
        handler.current({ kind: "status", status: status.status });
      }
    });

    listen("done", (event) => {
      const done = parse<{ status?: string }>(event);
      handler.current({ kind: "done", status: done?.status ?? "ready" });
    });

    listen("error", (event) => {
      // EventSource meldet auch Transportfehler als "error". Ein Server-Event
      // aus docs/api.md §4.3 trägt data, ein Transportfehler nicht.
      if (!event.data) {
        return;
      }

      const body = parse<{ error?: { message?: string } }>(event);
      handler.current({
        kind: "error",
        message:
          body?.error?.message ?? translate(locale, "stream.interrupted"),
      });
    });

    source.onerror = () => {
      source.close();
    };

    return () => source.close();
  }, [active, gameId, locale, nonce]);
}
