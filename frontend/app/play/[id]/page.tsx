import type { Metadata, Viewport } from "next";

import { PlayExperience } from "@/components/play/play-experience";
import { getServerLocale } from "@/lib/i18n/server";
import { translate } from "@/lib/i18n/translate";

import styles from "./page.module.css";

export async function generateMetadata(): Promise<Metadata> {
  const locale = await getServerLocale();
  return {
    title: translate(locale, "meta.playTitle"),
  };
}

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
