import { CreateForm } from "@/components/create/create-form";
import { PageHead } from "@/components/page-head";
import { getMode } from "@/lib/modes";

import styles from "./page.module.css";

export default function ProbeklausurenPage() {
  return (
    <div className={styles.page}>
      <PageHead
        breadcrumb={
          <>
            <span>Neues Spiel</span>
            <span aria-hidden="true">›</span>
            <span>Probeklausuren</span>
          </>
        }
        title="Probeklausuren"
        lead="Für die Vorbereitung auf eine Arbeit, mit Rückmeldung am Ende."
      />
      <CreateForm mode={getMode("probeklausuren")} />
    </div>
  );
}
