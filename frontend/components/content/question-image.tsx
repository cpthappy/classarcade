import styles from "./question-image.module.css";

type QuestionImageProps = {
  src?: string | null;
  alt?: string | null;
};

export function QuestionImage({ src, alt }: QuestionImageProps) {
  if (!src) {
    return null;
  }

  const label = alt?.trim() ? alt.trim() : "Bild zur Frage";

  return (
    <figure className={styles.frame}>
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
