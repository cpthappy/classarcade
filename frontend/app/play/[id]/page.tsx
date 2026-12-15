import type { Metadata, Viewport } from "next";

import { PlayExperience } from "@/components/play/play-experience";

import styles from "./page.module.css";

export const metadata: Metadata = {
  title: "Spiel · Class Arcade",
};

// viewportFit cover macht env(safe-area-inset-*) auf iPhones nutzbar.
export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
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
