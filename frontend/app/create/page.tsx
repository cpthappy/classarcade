import { CreateForm } from "@/components/create/create-form";
import { PageHead } from "@/components/page-head";

import styles from "./page.module.css";

export default function CreatePage() {
  return (
    <div className={styles.page}>
      <PageHead
        title="Was soll deine Klasse heute spielen?"
        lead="Ein Thema, eine Klassenstufe, ein Modus."
      />
      <CreateForm />
    </div>
  );
}
