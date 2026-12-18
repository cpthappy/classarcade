"use client";

import { useEffect, useId, useState } from "react";

import { QuestionImage } from "@/components/content/question-image";
import { RichText } from "@/components/content/rich-text";
import { Button } from "@/components/ui/button";
import { formatPercent } from "@/lib/question-display";
import type { RendererProps } from "@/lib/renderers";

import { QuestionFeedback } from "./question-feedback";
import styles from "./hotspot-question.module.css";

type Point = {
  x: number;
  y: number;
};

function clamp01(value: number): number {
  return Math.min(1, Math.max(0, value));
}

function roundPoint(value: number): number {
  return Math.round(value * 100) / 100;
}

function percent(value: number): number {
  return Math.round(value * 100);
}

export function HotspotQuestion({
  question,
  given,
  feedback,
  pending,
  error,
  onSubmit,
  onContinue,
  onSkip,
}: RendererProps) {
  const headingId = useId();
  const sliderId = useId();
  const [point, setPoint] = useState<Point | null>(null);

  useEffect(() => {
    setPoint(null);
  }, [question.ordinal]);

  const shownPoint: Point | null =
    feedback && given && "x" in given && "y" in given
      ? { x: given.x, y: given.y }
      : point;
  const target = feedback?.correct_hotspot ?? null;
  const horizontal = shownPoint ? shownPoint.x : 0.5;
  const vertical = shownPoint ? shownPoint.y : 0.5;
  const disabled = pending || feedback !== null;

  function setCoordinate(axis: "x" | "y", value: number) {
    if (disabled) {
      return;
    }
    setPoint((current) => {
      const base = current ?? { x: 0.5, y: 0.5 };
      return axis === "x"
        ? { x: roundPoint(clamp01(value)), y: base.y }
        : { x: base.x, y: roundPoint(clamp01(value)) };
    });
  }

  function handleDiagramClick(event: React.MouseEvent<HTMLDivElement>) {
    if (disabled) {
      return;
    }
    const rect = event.currentTarget.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) {
      return;
    }
    setPoint({
      x: roundPoint(clamp01((event.clientX - rect.left) / rect.width)),
      y: roundPoint(clamp01((event.clientY - rect.top) / rect.height)),
    });
  }

  function submit() {
    if (disabled || !shownPoint) {
      return;
    }
    onSubmit({ x: shownPoint.x, y: shownPoint.y });
  }

  if (!question.diagram_svg) {
    return (
      <section className={styles.quiz} aria-labelledby={headingId}>
        <h2 id={headingId} tabIndex={-1} className={styles.prompt}>
          <RichText text={question.prompt} format={question.format} inline />
        </h2>
        {question.image_url ? (
          <QuestionImage src={question.image_url} alt={question.image_alt} />
        ) : null}
        <p className={styles.fallback}>
          Dieses Diagramm konnte nicht dargestellt werden.
        </p>
        <Button variant="primary" className={styles.submit} onClick={onSkip}>
          Weiter
        </Button>
      </section>
    );
  }

  return (
    <section className={styles.quiz} aria-labelledby={headingId}>
      <h2 id={headingId} tabIndex={-1} className={styles.prompt}>
        <RichText text={question.prompt} format={question.format} inline />
      </h2>
      {question.image_url ? (
        <QuestionImage src={question.image_url} alt={question.image_alt} />
      ) : null}
      <p className={styles.instruction}>
        Tippe auf die Stelle im Diagramm. Mit den Reglern geht es auch per Tastatur.
      </p>

      <div className={styles.diagramFrame}>
        <div
          className={styles.diagram}
          role="img"
          aria-label={question.alt_text ?? "Diagramm zur Frage"}
          data-disabled={disabled}
          onClick={handleDiagramClick}
        >
          <div
            className={styles.svg}
            dangerouslySetInnerHTML={{ __html: question.diagram_svg }}
          />
          {target ? (
            <span
              className={styles.target}
              style={{
                left: `${target.x * 100}%`,
                top: `${target.y * 100}%`,
                width: `${target.radius * 200}%`,
                height: `${target.radius * 200}%`,
              }}
              aria-hidden="true"
            />
          ) : null}
          {shownPoint ? (
            <span
              className={styles.marker}
              data-state={
                feedback ? (feedback.correct ? "correct" : "wrong") : "selected"
              }
              style={{
                left: `${shownPoint.x * 100}%`,
                top: `${shownPoint.y * 100}%`,
              }}
              aria-hidden="true"
            />
          ) : null}
        </div>
      </div>

      <div className={styles.sliders}>
        <div className={styles.sliderField}>
          <label className={styles.sliderLabel} htmlFor={`${sliderId}-x`}>
            <span>Waagerecht</span>
            <span className={styles.sliderValue}>
              {shownPoint ? `${percent(horizontal)} %` : "—"}
            </span>
          </label>
          <input
            id={`${sliderId}-x`}
            className={styles.range}
            type="range"
            min={0}
            max={100}
            step={1}
            value={percent(horizontal)}
            disabled={disabled}
            onChange={(event) => setCoordinate("x", Number(event.target.value) / 100)}
          />
        </div>
        <div className={styles.sliderField}>
          <label className={styles.sliderLabel} htmlFor={`${sliderId}-y`}>
            <span>Senkrecht</span>
            <span className={styles.sliderValue}>
              {shownPoint ? `${percent(vertical)} %` : "—"}
            </span>
          </label>
          <input
            id={`${sliderId}-y`}
            className={styles.range}
            type="range"
            min={0}
            max={100}
            step={1}
            value={percent(vertical)}
            disabled={disabled}
            onChange={(event) => setCoordinate("y", Number(event.target.value) / 100)}
          />
        </div>
      </div>

      {feedback ? null : (
        <Button
          variant="primary"
          className={styles.submit}
          disabled={pending || !shownPoint}
          onClick={submit}
        >
          Absenden
        </Button>
      )}

      {target ? (
        <p className={styles.solution}>
          <span className={styles.solutionLabel}>Lösung:</span> Zielbereich bei{" "}
          {formatPercent(target.x)} waagerecht und {formatPercent(target.y)} senkrecht,
          Radius {formatPercent(target.radius)}.
        </p>
      ) : null}

      <QuestionFeedback
        feedback={feedback}
        pending={pending}
        error={error}
        hint="Wähle eine Stelle im Diagramm und tippe dann auf Absenden."
        format={question.format}
        onContinue={onContinue}
      />
    </section>
  );
}
