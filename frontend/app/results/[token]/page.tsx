import type { Metadata } from "next";

import { getServerLocale } from "@/lib/i18n/server";
import { translate } from "@/lib/i18n/translate";

import { ResultsReport } from "./results-report";

export async function generateMetadata(): Promise<Metadata> {
  const locale = await getServerLocale();
  return {
    title: translate(locale, "meta.resultsTitle"),
  };
}

type ResultsPageProps = {
  params: Promise<{ token: string }>;
};

export default async function ResultsPage({ params }: ResultsPageProps) {
  const { token } = await params;

  return <ResultsReport token={token} />;
}
