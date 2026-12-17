import { useState } from "react";

import { Sheet } from "../../components/ui/sheet";

type RejectSheetProps = { batchId: number; error: string | null; onReject: (reason: string) => void; onClose: () => void };

export function RejectSheet({ batchId, error, onReject, onClose }: RejectSheetProps) {
  const [reason, setReason] = useState("");
  return (
    <Sheet
      title={`Reject batch #${batchId}`}
      open
      onClose={onClose}
      footer={
        <button
          disabled={!reason.trim()}
          onClick={() => onReject(reason.trim())}
          className="w-full rounded-full bg-destructive py-2.5 font-semibold text-white disabled:opacity-40"
        >
          Reject
        </button>
      }
    >
      <input
        autoFocus
        value={reason}
        onChange={(event) => setReason(event.target.value)}
        placeholder="Reason, e.g. wrong account"
        aria-label="Reason"
        className="w-full rounded-xl bg-secondary px-3 py-2 outline-none focus:ring-2 focus:ring-primary"
      />
      {error && <p className="mt-2 text-[14px] text-destructive">{error}</p>}
    </Sheet>
  );
}
