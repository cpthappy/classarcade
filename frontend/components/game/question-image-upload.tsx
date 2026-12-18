"use client";

import { useEffect, useId, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { formatBytes } from "@/lib/format-bytes";
import type { ApiErrorBody } from "@/lib/play-types";

import styles from "./question-image-upload.module.css";

const ACCEPTED_TYPES = ["image/jpeg", "image/png", "image/webp"];
const ACCEPTED_ATTRIBUTE = ACCEPTED_TYPES.join(",");
const MAX_IMAGE_BYTES = 2 * 1024 * 1024;
const MAX_ALT_LENGTH = 300;

type UploadedImage = {
  image_url: string;
  alt_text: string | null;
};

type QuestionImageResponse = UploadedImage & {
  game_id: string;
  ordinal: number;
  content_type: string;
  size_bytes: number;
};

type QuestionImageUploadProps = {
  gameId: string;
  ordinal: number;
  token: string;
  currentImageUrl?: string | null;
  currentImageAlt?: string | null;
  isHotspot?: boolean;
  disabled?: boolean;
  onUploaded: (image: UploadedImage) => void;
  onStale?: () => void;
};

function fileError(file: File): string | null {
  if (!ACCEPTED_TYPES.includes(file.type)) {
    return "Dieses Dateiformat können wir nicht verwenden. Wähle ein Bild als JPEG, PNG oder WebP.";
  }
  if (file.size > MAX_IMAGE_BYTES) {
    return "Das Bild ist zu groß. Erlaubt sind höchstens 2 MB. Wähle ein kleineres Bild.";
  }
  return null;
}

function errorMessage(code: string | undefined, status: number): string {
  const knownCode =
    code ??
    (status === 413
      ? "image_too_large"
      : status === 422
        ? "image_invalid"
        : status === 401
          ? "invalid_token"
          : status === 409
            ? "game_not_ready"
            : status === 404
              ? "question_not_found"
              : status === 410
                ? "game_expired"
                : undefined);

  switch (knownCode) {
    case "image_too_large":
      return "Das Bild ist zu groß. Erlaubt sind höchstens 2 MB. Wähle ein kleineres Bild.";
    case "image_invalid":
      return "Dieses Dateiformat können wir nicht verwenden. Wähle ein Bild als JPEG, PNG oder WebP.";
    case "invalid_token":
      return "Der Zugang zu diesem Spiel passt nicht. Öffne die Seite auf dem Gerät, auf dem du das Spiel angelegt hast.";
    case "game_not_ready":
      return "Diese Frage wird noch erzeugt. Versuch es gleich noch einmal.";
    case "question_not_found":
      return "Diese Frage gibt es nicht mehr. Lade die Vorschau neu.";
    case "game_expired":
      return "Dieses Spiel ist nicht mehr verfügbar.";
    case "game_closed":
      return "Dieses Spiel wurde beendet.";
    case "rate_limited":
      return "Gerade sind zu viele Anfragen unterwegs. Warte einen Moment und versuch es nochmal.";
    default:
      return "Das Bild konnte nicht hochgeladen werden. Versuch es noch einmal.";
  }
}

export function QuestionImageUpload({
  gameId,
  ordinal,
  token,
  currentImageUrl,
  currentImageAlt,
  isHotspot = false,
  disabled = false,
  onUploaded,
  onStale,
}: QuestionImageUploadProps) {
  const altInputId = useId();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [alt, setAlt] = useState(currentImageAlt ?? "");
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  useEffect(() => {
    setFile(null);
    setAlt(currentImageAlt ?? "");
    setUploading(false);
    setProgress(0);
    setError(null);
    setSuccess(null);
    // Nur beim Wechsel der Frage zurücksetzen, nicht bei jedem Tippen.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [gameId, ordinal]);

  function handleFileChange(event: React.ChangeEvent<HTMLInputElement>) {
    const selected = event.target.files?.[0] ?? null;
    setSuccess(null);
    setError(null);

    if (!selected) {
      setFile(null);
      return;
    }

    const problem = fileError(selected);
    if (problem) {
      setFile(null);
      setError(problem);
      event.target.value = "";
      return;
    }

    setFile(selected);
  }

  function submit() {
    if (disabled || uploading) {
      return;
    }

    setSuccess(null);
    setError(null);

    if (!file) {
      setError("Wähle zuerst ein Bild aus.");
      return;
    }

    const problem = fileError(file);
    if (problem) {
      setError(problem);
      return;
    }

    const cleanAlt = alt.trim();
    if (!cleanAlt) {
      setError("Bitte gib einen Alternativtext an, der das Bild beschreibt.");
      return;
    }
    if (cleanAlt.length > MAX_ALT_LENGTH) {
      setError("Der Alternativtext darf höchstens 300 Zeichen lang sein. Kürze ihn bitte.");
      return;
    }

    setUploading(true);
    setProgress(0);

    const xhr = new XMLHttpRequest();
    xhr.open("POST", `/api/games/${gameId}/questions/${ordinal}/image`);
    xhr.setRequestHeader("authorization", `Bearer ${token}`);

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && event.total > 0) {
        setProgress(Math.min(100, Math.round((event.loaded / event.total) * 100)));
      }
    };

    xhr.onload = () => {
      setUploading(false);

      if (xhr.status >= 200 && xhr.status < 300) {
        let response: QuestionImageResponse;
        try {
          response = JSON.parse(xhr.responseText) as QuestionImageResponse;
        } catch {
          setError("Das Bild konnte nicht hochgeladen werden. Versuch es noch einmal.");
          return;
        }

        setProgress(100);
        setSuccess("Bild gespeichert.");
        setFile(null);
        if (fileInputRef.current) {
          fileInputRef.current.value = "";
        }
        onUploaded({
          image_url: response.image_url,
          alt_text: response.alt_text ?? null,
        });
        return;
      }

      let code: string | undefined;
      try {
        const body = JSON.parse(xhr.responseText) as ApiErrorBody;
        code = body.error?.code;
      } catch {
        code = undefined;
      }

      setError(errorMessage(code, xhr.status));
      if (xhr.status === 404 || xhr.status === 410) {
        onStale?.();
      }
    };

    xhr.onerror = () => {
      setUploading(false);
      setError(
        "Die Verbindung war kurz weg. Das Bild wurde nicht hochgeladen. Versuch es nochmal.",
      );
    };

    xhr.onabort = () => {
      setUploading(false);
      setError(
        "Der Upload wurde abgebrochen. Das Bild wurde nicht hochgeladen. Versuch es nochmal.",
      );
    };

    const form = new FormData();
    form.append("file", file);
    form.append("alt_text", cleanAlt);
    xhr.send(form);
  }

  return (
    <div className={styles.upload}>
      <span className={styles.label}>
        {currentImageUrl ? "Bild ersetzen" : "Eigenes Bild"}
      </span>

      {isHotspot ? (
        <p className={styles.hint}>
          Das Bild erscheint zusätzlich zum Diagramm. Getippt wird weiter im Diagramm.
        </p>
      ) : null}

      <label className={styles.drop}>
        <input
          ref={fileInputRef}
          className={styles.fileInput}
          type="file"
          accept={ACCEPTED_ATTRIBUTE}
          onChange={handleFileChange}
          disabled={disabled || uploading}
        />
        <span className={styles.dropTitle}>
          {file
            ? "Andere Datei wählen"
            : currentImageUrl
              ? "Neues Bild auswählen"
              : "Bild auswählen"}
        </span>
        <span className={styles.dropHint}>JPEG, PNG oder WebP, maximal 2 MB.</span>
      </label>

      {file ? (
        <div className={styles.selectedFile}>
          <span className={styles.fileName}>{file.name}</span>
          <span className={styles.fileSize}>{formatBytes(file.size)}</span>
        </div>
      ) : null}

      <Input
        id={altInputId}
        label="Alternativtext"
        value={alt}
        onChange={(event) => {
          setAlt(event.target.value);
          setError(null);
          setSuccess(null);
        }}
        maxLength={MAX_ALT_LENGTH}
        placeholder="z. B. Skizze eines Blattes"
        hint="Beschreibt das Bild für Screenreader. Pflichtfeld, höchstens 300 Zeichen."
        disabled={disabled || uploading}
      />

      {uploading ? <Progress value={progress} label="Bild wird hochgeladen …" /> : null}

      <Button
        variant="soft"
        className={styles.submit}
        onClick={submit}
        disabled={disabled || uploading}
      >
        {uploading
          ? "Wird hochgeladen …"
          : currentImageUrl
            ? "Bild ersetzen"
            : "Bild hochladen"}
      </Button>

      {error ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : null}
      {success ? (
        <p className={styles.success} role="status">
          {success}
        </p>
      ) : null}
    </div>
  );
}
