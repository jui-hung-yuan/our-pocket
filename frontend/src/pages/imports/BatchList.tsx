import type { BatchSummary } from "../../api/client";
import { Dot } from "../../components/Dot";
import { formatCount, formatDay } from "../../format";
import { BATCH_STATUS } from "./batchStatus";

type BatchListProps = { batches: BatchSummary[]; onOpen: (batch: BatchSummary) => void };

/** Every batch, newest first: its new rows, or a dash when rejected (U9). */
export function BatchList({ batches, onOpen }: BatchListProps) {
  return (
    <section className="overflow-hidden rounded-card bg-card">
      {batches.length === 0 && <p className="px-4 py-5 text-muted-foreground">No batches.</p>}
      <ul className="divide-y divide-secondary">
        {batches.map((batch) => {
          const status = BATCH_STATUS[batch.status];
          const rejected = batch.status === "rejected";
          return (
            <li key={batch.batch_id}>
              <button
                onClick={() => onOpen(batch)}
                className="flex w-full gap-3 px-4 py-3 text-left hover:bg-[#f8f9fb]"
              >
                <Dot tone={status.tone} />
                <span className="min-w-0 flex-1">
                  <span className="block truncate font-medium">{batch.account}</span>
                  <span className="block truncate text-[13px] text-muted-foreground">
                    #{batch.batch_id} · {formatDay(batch.imported_on)}
                    {batch.decision_note && ` · ${batch.decision_note}`}
                  </span>
                </span>
                <span className="shrink-0 text-right">
                  <span className="num block text-[18px] font-semibold">
                    {rejected ? "—" : formatCount(batch.new_count)}
                  </span>
                  <span className={`block text-[13px] ${status.className}`}>
                    {rejected ? status.text : `new · ${status.text.toLowerCase()}`}
                  </span>
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
