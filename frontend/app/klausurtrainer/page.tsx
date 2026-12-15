import { CreateForm } from "@/components/create/create-form";
import { PageHead } from "@/components/page-head";
import { getMode } from "@/lib/modes";

import styles from "./page.module.css";

export default function KlausurtrainerPage() {
  return (
    <div className={styles.page}>
      <PageHead
        title="Klausurtrainer"
        lead="Für die Vorbereitung auf eine Arbeit, mit Rückmeldung am Ende."
      />
      <CreateForm mode={getMode("klausurtrainer")} />
    </div>
  );
}
