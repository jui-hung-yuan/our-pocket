import type { ReactNode } from "react";

import type { ReviewRow } from "../../api/client";
import { Sheet } from "../../components/ui/sheet";
import { formatAmount, formatDay } from "../../format";
import { entryName } from "./reviewRows";

function Line({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-3 py-1.5">
      <span className="text-muted-foreground">{label}</span>
      <span className="num min-w-0 truncate text-right">{children}</span>
    </div>
  );
}

/** An entry as read, beside its line of the export. Corrections come with U13. */
export function EntrySheet({ row, onClose }: { row: ReviewRow | null; onClose: () => void }) {
  if (row === null) return null;
  return (
    <Sheet title={entryName(row)} open onClose={onClose}>
      {row.flags.map((flag, index) => (
        <p
          key={`${flag.code}-${index}`}
          className={
            "mb-2 rounded-xl px-3 py-2 text-[14px] " +
            (flag.severity === "error"
              ? "bg-[color-mix(in_srgb,var(--destructive)_10%,transparent)] text-destructive"
              : "bg-[color-mix(in_srgb,var(--warning)_12%,transparent)] text-warning")
          }
        >
          {flag.message}
        </p>
      ))}
      <Line label="Date">{row.booking_date ? formatDay(row.booking_date) : "—"}</Line>
      <Line label="Amount">{row.cash_effect === null ? "—" : formatAmount(row.cash_effect)}</Line>
      <Line label="Type">{row.entry_type ?? "—"}</Line>
      {row.description && <Line label="Reference">{row.description}</Line>}
      <div className="mt-3 rounded-xl bg-secondary px-3 py-2">
        <div className="label pb-1">Line {row.line_number} of the export</div>
        <dl className="grid grid-cols-[minmax(0,auto)_minmax(0,1fr)] gap-x-3 text-[13px]">
          {Object.entries(row.raw).map(([column, value]) => (
            <div key={column} className="contents">
              <dt className="truncate text-muted-foreground">{column}</dt>
              <dd className="font-mono break-all">{value}</dd>
            </div>
          ))}
        </dl>
      </div>
    </Sheet>
  );
}
