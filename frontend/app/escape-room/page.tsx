import { CreateForm } from "@/components/create/create-form";
import { PageHead } from "@/components/page-head";
import { getMode } from "@/lib/modes";

import styles from "./page.module.css";

export default function EscapeRoomPage() {
  return (
    <div className={styles.page}>
      <PageHead
        breadcrumb={
          <>
            <span>Neues Spiel</span>
            <span aria-hidden="true">›</span>
            <span>Escape Room</span>
          </>
        }
        title="Escape Room"
        lead="Drei Räume mit gemeinsamen Rätseln, allein oder im Team. Im Team kennt jede Person nur ihre eigenen Hinweise."
      />
      <CreateForm mode={getMode("escape_room")} />
    </div>
  );
}
