import { CreateForm } from "@/components/create/create-form";
import { PageHead } from "@/components/page-head";
import { getMode } from "@/lib/modes";

import styles from "./page.module.css";

export default function HausaufgabenPage() {
  return (
    <div className={styles.page}>
      <PageHead
        breadcrumb={
          <>
            <span>Neues Spiel</span>
            <span aria-hidden="true">›</span>
            <span>Hausaufgaben</span>
          </>
        }
        title="Hausaufgaben"
        lead="Kurz gehalten, mit sofortiger Rückmeldung zu jeder Antwort."
      />
      <CreateForm mode={getMode("hausaufgaben")} />
    </div>
  );
}
