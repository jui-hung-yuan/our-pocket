import { useState } from "react";

import type { BatchStatus, BatchSummary } from "../../api/client";
import { useBatchHistory, useFreshness } from "../../api/queries";
import { Pills } from "../../components/Pills";
import { BatchList } from "./BatchList";
import { BatchSheet } from "./BatchSheet";
import { FreshnessList } from "./FreshnessList";

type Shown = BatchStatus | "all";

const SHOWN: [Shown, string][] = [
  ["all", "All"],
  ["staged", "To review"],
  ["committed", "Committed"],
  ["rejected", "Rejected"],
];

function Failed() {
  return <p className="px-1 text-destructive">Can't reach the API</p>;
}

/** Stale accounts first, then every batch (U8, U9). */
export function ImportsPage() {
  const freshness = useFreshness();
  const [shown, setShown] = useState<Shown>("all");
  const batches = useBatchHistory(shown === "all" ? undefined : shown);
  const [opened, setOpened] = useState<BatchSummary | null>(null);

  if (freshness.isError) return <Failed />;
  const accounts = freshness.data ?? [];
  const stale = accounts.filter((account) => account.is_stale).length;

  return (
    <div className="grid gap-4">
      <div className="px-1 pt-2">
        <div
          className={
            "num text-[40px] leading-none font-bold tracking-tight " + (stale ? "text-destructive" : "")
          }
        >
          {freshness.isPending ? "–" : stale}
        </div>
        <div className="mt-2 text-muted-foreground">{stale === 1 ? "stale account" : "stale accounts"}</div>
      </div>

      {freshness.data && <FreshnessList accounts={accounts} />}

      <div className="grid gap-3 pt-3">
        <span className="label px-1">Batches</span>
        <Pills label="Status" options={SHOWN} value={shown} onChange={setShown} />
      </div>
      {batches.isError && <Failed />}
      {batches.data && <BatchList batches={batches.data} onOpen={setOpened} />}

      <BatchSheet batch={opened} onClose={() => setOpened(null)} />
    </div>
  );
}
