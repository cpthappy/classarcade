import styles from "./question-image.module.css";

type QuestionImageProps = {
  src: string;
  alt?: string | null;
  className?: string;
};

export function QuestionImage({ src, alt, className }: QuestionImageProps) {
  const classes = [styles.frame, className].filter(Boolean).join(" ");
  const label = alt?.trim() ? alt.trim() : "Bild zur Frage";

  return (
    <figure className={classes}>
      <img
        className={styles.image}
        src={src}
        alt={label}
        loading="lazy"
        decoding="async"
      />
    </figure>
  );
}
