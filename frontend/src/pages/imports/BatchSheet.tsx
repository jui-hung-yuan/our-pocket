import type { ReactNode } from "react";

import type { BatchSummary } from "../../api/client";
import { Sheet } from "../../components/ui/sheet";
import { formatCount, formatDay } from "../../format";
import { BATCH_STATUS } from "./batchStatus";

type BatchSheetProps = { batch: BatchSummary | null; onClose: () => void };

function Line({ label, children, className = "" }: { label: string; children: ReactNode; className?: string }) {
  return (
    <div className="flex items-baseline justify-between gap-3 py-1.5">
      <span className="text-muted-foreground">{label}</span>
      <span className={`num min-w-0 truncate text-right ${className}`}>{children}</span>
    </div>
  );
}

/** One batch in full. A staged one is reviewed with the CLI until the Review screen (U11). */
export function BatchSheet({ batch, onClose }: BatchSheetProps) {
  if (batch === null) return null;
  const status = BATCH_STATUS[batch.status];
  const rejected = batch.status === "rejected";
  return (
    <Sheet
      title={`Batch #${batch.batch_id}`}
      open
      onClose={onClose}
      footer={
        batch.status === "staged" && (
          <p className="text-center text-[13px] text-muted-foreground">
            Review with <code>our-pocket batch show {batch.batch_id}</code>
          </p>
        )
      }
    >
      <Line label="Status" className={status.className}>
        {status.text}
      </Line>
      {batch.decision_note && <Line label="Reason">{batch.decision_note}</Line>}
      <Line label="Account">{batch.account}</Line>
      <Line label="Export">{batch.file_name}</Line>
      <Line label="Imported">{formatDay(batch.imported_on)}</Line>
      {batch.data_through && <Line label="Data through">{formatDay(batch.data_through)}</Line>}
      <Line label="Rows">{formatCount(batch.row_count)}</Line>
      {!rejected && <Line label="New">{formatCount(batch.new_count)}</Line>}
      {!rejected && <Line label="Already in ledger">{formatCount(batch.duplicate_count)}</Line>}
    </Sheet>
  );
}
