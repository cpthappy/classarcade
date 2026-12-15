import type { Metadata } from "next";

import { ResultsReport } from "./results-report";

export const metadata: Metadata = {
  title: "Auswertung · Class Arcade",
};

type ResultsPageProps = {
  params: Promise<{ token: string }>;
};

export default async function ResultsPage({ params }: ResultsPageProps) {
  const { token } = await params;

  return <ResultsReport token={token} />;
}
