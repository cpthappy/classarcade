import { CreateForm } from "@/components/create/create-form";
import { PageHead } from "@/components/page-head";
import { getMode } from "@/lib/modes";

import styles from "./page.module.css";

export default function CreatePage() {
  return (
    <div className={styles.page}>
      <PageHead
        breadcrumb={
          <>
            <span>Neues Spiel</span>
            <span aria-hidden="true">›</span>
            <span>Quiz</span>
          </>
        }
        title="Was soll deine Klasse heute spielen?"
        lead="Ein Thema, eine Klassenstufe, ein Modus."
      />
      <CreateForm mode={getMode("quiz")} />
    </div>
  );
}
