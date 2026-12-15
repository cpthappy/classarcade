import type { Metadata } from "next";

import { PlayExperience } from "@/components/play/play-experience";

import styles from "./page.module.css";

export const metadata: Metadata = {
  title: "Spiel · Class Arcade",
};

type PlayPageProps = {
  params: Promise<{ id: string }>;
};

export default async function PlayPage({ params }: PlayPageProps) {
  const { id } = await params;

  return (
    <div className={styles.page}>
      <PlayExperience gameId={id} />
    </div>
  );
}
