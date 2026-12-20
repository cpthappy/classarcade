"use client";

import { useEffect, useId, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { FileDrop } from "@/components/ui/file-drop";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { acceptLanguageHeader } from "@/lib/api";
import { formatBytes } from "@/lib/format-bytes";
import { useI18n } from "@/lib/i18n/context";
import {
  resolveLocalText,
  type LocalText,
} from "@/lib/i18n/local-text";
import type { MessageKey } from "@/lib/i18n/translate";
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

function fileError(file: File): MessageKey | null {
  if (!ACCEPTED_TYPES.includes(file.type)) {
    return "imageUpload.invalidType";
  }
  if (file.size > MAX_IMAGE_BYTES) {
    return "imageUpload.tooLarge";
  }
  return null;
}

function errorMessageKey(code: string | undefined): MessageKey {
  switch (code) {
    case "image_too_large":
      return "imageUpload.tooLarge";
    case "image_invalid":
      return "imageUpload.invalidType";
    case "invalid_token":
      return "imageUpload.invalidToken";
    case "game_not_ready":
      return "imageUpload.notReady";
    case "question_not_found":
      return "imageUpload.questionNotFound";
    case "game_expired":
      return "imageUpload.gameExpired";
    case "game_closed":
      return "imageUpload.gameClosed";
    default:
      return "imageUpload.generic";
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
  const { locale, t } = useI18n();
  const altInputId = useId();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [alt, setAlt] = useState(currentImageAlt ?? "");
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<LocalText | null>(null);
  const [successKey, setSuccessKey] = useState<MessageKey | null>(null);

  useEffect(() => {
    setFile(null);
    setAlt(currentImageAlt ?? "");
    setUploading(false);
    setProgress(0);
    setError(null);
    setSuccessKey(null);
    // Nur beim Wechsel der Frage zurücksetzen, nicht bei jedem Tippen.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [gameId, ordinal]);

  useEffect(() => {
    if (!uploading) {
      setAlt(currentImageAlt ?? "");
    }
    // Nur übernehmen, wenn sich der gespeicherte Alternativtext ändert.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentImageAlt]);

  function handleFileChange(event: React.ChangeEvent<HTMLInputElement>) {
    const selected = event.target.files?.[0] ?? null;
    setSuccessKey(null);
    setError(null);

    if (!selected) {
      setFile(null);
      return;
    }

    const problem = fileError(selected);
    if (problem) {
      setFile(null);
      setError({ key: problem });
      event.target.value = "";
      return;
    }

    setFile(selected);
  }

  function submit() {
    if (disabled || uploading) {
      return;
    }

    setSuccessKey(null);
    setError(null);

    if (!file) {
      setError({ key: "imageUpload.chooseFirst" });
      return;
    }

    const problem = fileError(file);
    if (problem) {
      setError({ key: problem });
      return;
    }

    const cleanAlt = alt.trim();
    if (!cleanAlt) {
      setError({ key: "imageUpload.altRequired" });
      return;
    }
    if (cleanAlt.length > MAX_ALT_LENGTH) {
      setError({ key: "imageUpload.altTooLong" });
      return;
    }

    setUploading(true);
    setProgress(0);

    const xhr = new XMLHttpRequest();
    xhr.open("POST", `/api/games/${gameId}/questions/${ordinal}/image`);
    xhr.setRequestHeader("authorization", `Bearer ${token}`);
    xhr.setRequestHeader("Accept-Language", acceptLanguageHeader());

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
          setError({ key: "imageUpload.generic" });
          return;
        }

        setProgress(100);
        setSuccessKey("imageUpload.saved");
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
      let message: string | undefined;
      try {
        const body = JSON.parse(xhr.responseText) as ApiErrorBody;
        code = body.error?.code;
        message = body.error?.message;
      } catch {
        code = undefined;
        message = undefined;
      }

      setError(
        message
          ? { text: message }
          : { key: errorMessageKey(code) },
      );
      if (xhr.status === 404 || xhr.status === 410) {
        onStale?.();
      }
    };

    xhr.onerror = () => {
      setUploading(false);
      setError({ key: "imageUpload.connection" });
    };

    xhr.onabort = () => {
      setUploading(false);
      setError({ key: "imageUpload.aborted" });
    };

    const form = new FormData();
    form.append("file", file);
    form.append("alt_text", cleanAlt);
    xhr.send(form);
  }

  return (
    <div className={styles.upload}>
      <span className={styles.label}>
        {currentImageUrl
          ? t("imageUpload.replaceLabel")
          : t("imageUpload.customLabel")}
      </span>

      {isHotspot ? (
        <p className={styles.hint}>{t("imageUpload.hotspotHint")}</p>
      ) : null}

      <FileDrop
        inputRef={fileInputRef}
        accept={ACCEPTED_ATTRIBUTE}
        title={
          file
            ? t("imageUpload.chooseAnother")
            : currentImageUrl
              ? t("imageUpload.chooseNew")
              : t("imageUpload.choose")
        }
        hint={t("imageUpload.hint")}
        disabled={disabled || uploading}
        onChange={handleFileChange}
        file={
          file
            ? { name: file.name, sizeLabel: formatBytes(file.size, locale) }
            : null
        }
      />

      <Input
        id={altInputId}
        label={t("imageUpload.altLabel")}
        value={alt}
        onChange={(event) => {
          setAlt(event.target.value);
          setError(null);
          setSuccessKey(null);
        }}
        maxLength={MAX_ALT_LENGTH}
        placeholder={t("imageUpload.altPlaceholder")}
        hint={t("imageUpload.altHint")}
        disabled={disabled || uploading}
      />

      {uploading ? (
        <Progress
          value={progress}
          label={t("imageUpload.uploadingProgress")}
        />
      ) : null}

      <Button
        variant="soft"
        className={styles.submit}
        onClick={submit}
        disabled={disabled || uploading}
      >
        {uploading
          ? t("imageUpload.uploadingButton")
          : currentImageUrl
            ? t("imageUpload.replaceButton")
            : t("imageUpload.uploadButton")}
      </Button>

      {error ? (
        <p className={styles.error} role="alert">
          {resolveLocalText(error, t)}
        </p>
      ) : null}
      {successKey ? (
        <p className={styles.success} role="status">
          {t(successKey)}
        </p>
      ) : null}
    </div>
  );
}
