import { useEffect, useState } from "react";

import { useBacklogMonths, useBatchHistory } from "../../api/queries";
import { Failed, Toast } from "../../components/Feedback";
import { Pills } from "../../components/Pills";
import { formatCount } from "../../format";
import { backlogMonth, goTo, reviewedBatchId, useHash } from "../../route";
import { Backlog } from "./Backlog";
import { BatchReview } from "./BatchReview";

type Mode = "batches" | "backlog";

/** Staged batches before commit (U11), and the backlog of committed entries still unconfirmed
 * (D-054). Opens on Batches while any is staged. */
export function ReviewPage() {
  const hash = useHash();
  const staged = useBatchHistory("staged");
  const months = useBacklogMonths();
  const [toast, setToast] = useState<string | null>(null);
  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), 4000);
    return () => clearTimeout(timer);
  }, [toast]);

  if (staged.isError || months.isError) return <Failed />;
  if (staged.isPending || months.isPending) return null;
  const inBacklog = backlogMonth(hash);
  const batchId = reviewedBatchId(hash) ?? staged.data[0]?.batch_id ?? null;
  const mode: Mode = inBacklog || batchId === null ? "backlog" : "batches";
  const unconfirmed = months.data.reduce((sum, month) => sum + month.unconfirmed, 0);
  const committed = (message: string) => {
    setToast(message);
    goTo("#/review");
  };

  return (
    <div className="grid gap-4">
      <div className="pt-2">
        <Pills<Mode>
          label="Review"
          value={mode}
          onChange={(picked) => goTo(picked === "backlog" ? "#/review/backlog" : "#/review")}
          options={[
            ["batches", `Batches · ${formatCount(staged.data.length)}`],
            ["backlog", `Backlog · ${formatCount(unconfirmed)}`],
          ]}
        />
      </div>
      {mode === "backlog" ? (
        <Backlog months={months.data} requested={inBacklog?.month ?? null} onToast={setToast} />
      ) : (
        batchId !== null && <BatchReview key={batchId} batchId={batchId} staged={staged.data} onDone={committed} />
      )}
      {toast && <Toast text={toast} />}
    </div>
  );
}
