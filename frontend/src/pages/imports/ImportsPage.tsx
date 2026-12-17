import { useState } from "react";

import type { BatchStatus, BatchSummary } from "../../api/client";
import { useBatchHistory, useFreshness } from "../../api/queries";
import { Failed } from "../../components/Feedback";
import { Icon } from "../../components/Icon";
import { Pills } from "../../components/Pills";
import { BatchList } from "./BatchList";
import { BatchSheet } from "./BatchSheet";
import { FreshnessList } from "./FreshnessList";
import { ImportSheet } from "./ImportSheet";

const UPLOAD = "M12 16V4m-5 5 5-5 5 5M4 20h16";

type Shown = BatchStatus | "all";

const SHOWN: [Shown, string][] = [
  ["all", "All"],
  ["staged", "To review"],
  ["committed", "Committed"],
  ["rejected", "Rejected"],
];

/** Stale accounts first, then every batch (U8, U9); an export is imported from here (U10). */
export function ImportsPage() {
  const freshness = useFreshness();
  const [shown, setShown] = useState<Shown>("all");
  const batches = useBatchHistory(shown === "all" ? undefined : shown);
  const [opened, setOpened] = useState<BatchSummary | null>(null);
  const [importing, setImporting] = useState(false);

  if (freshness.isError) return <Failed />;
  const accounts = freshness.data ?? [];
  const stale = accounts.filter((account) => account.is_stale).length;

  return (
    <div className="grid gap-4">
      <div className="flex items-start justify-between gap-3 px-1 pt-2">
        <div>
          <div
            className={
              "num text-[40px] leading-none font-bold tracking-tight " + (stale ? "text-destructive" : "")
            }
          >
            {freshness.isPending ? "–" : stale}
          </div>
          <div className="mt-2 text-muted-foreground">{stale === 1 ? "stale account" : "stale accounts"}</div>
        </div>
        <button
          disabled={!freshness.data}
          onClick={() => setImporting(true)}
          className="flex items-center gap-2 rounded-full bg-primary px-4 py-2 font-semibold text-white disabled:opacity-40"
        >
          <Icon path={UPLOAD} className="size-[18px]" />
          Import
        </button>
      </div>

      {freshness.data && <FreshnessList accounts={accounts} />}

      <div className="grid gap-3 pt-3">
        <span className="label px-1">Batches</span>
        <Pills label="Status" options={SHOWN} value={shown} onChange={setShown} />
      </div>
      {batches.isError && <Failed />}
      {batches.data && <BatchList batches={batches.data} onOpen={setOpened} />}

      <BatchSheet batch={opened} onClose={() => setOpened(null)} />
      {importing && <ImportSheet accounts={accounts} onClose={() => setImporting(false)} />}
    </div>
  );
}
