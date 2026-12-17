import { useState } from "react";

import type { BatchSummary, ReviewRow } from "../../api/client";
import { useCommitBatch, useRejectBatch, useReview } from "../../api/queries";
import { Failed } from "../../components/Feedback";
import { Icon } from "../../components/Icon";
import { Menu } from "../../components/Menu";
import { Pills } from "../../components/Pills";
import { formatCount } from "../../format";
import { goTo } from "../../route";
import { BATCH_STATUS } from "../imports/batchStatus";
import { EntrySheet } from "./EntrySheet";
import { RejectSheet } from "./RejectSheet";
import { ReviewRowItem } from "./ReviewRowItem";
import {
  type Decisions,
  NO_DECISIONS,
  commitBlockers,
  entryName,
  lookRightPicks,
  picksOf,
  sortForReview,
  toneOf,
  unreviewedCount,
} from "./reviewRows";
import { SubcategoryPicker } from "./SubcategoryPicker";
import { useSubcategoryNames } from "./subcategoryNames";

const CHEVRON = "M9 6l6 6-6 6";

const plural = (count: number, word: string) => `${formatCount(count)} ${word}${count === 1 ? "" : "s"}`;

type BatchReviewProps = { batchId: number; staged: BatchSummary[]; onDone: (message: string) => void };

/** One staged batch, worst rows first; committed with the subcategories picked (U11). */
export function BatchReview({ batchId, staged, onDone }: BatchReviewProps) {
  const review = useReview(batchId);
  const names = useSubcategoryNames();
  const commit = useCommitBatch();
  const reject = useRejectBatch();
  const [decisions, setDecisions] = useState<Decisions>(NO_DECISIONS);
  const [lookRightOpen, setLookRightOpen] = useState(false);
  const [opened, setOpened] = useState<ReviewRow | null>(null);
  const [picking, setPicking] = useState<ReviewRow | null>(null);
  const [rejecting, setRejecting] = useState(false);

  if (review.isError) return <Failed message={review.error.message} />;
  if (review.isPending) return null;
  const batch = review.data;

  if (batch.status !== "staged") {
    const status = BATCH_STATUS[batch.status];
    return (
      <div className="grid gap-3 px-1 pt-2">
        <div className={`text-[18px] font-semibold ${status.className}`}>
          Batch #{batch.batch_id} · {status.text}
        </div>
        {batch.batch_flags.map((flag, index) => (
          <p key={`${flag.code}-${index}`} className="text-[14px] text-muted-foreground">
            {flag.message}
          </p>
        ))}
        <button onClick={() => goTo("#/review")} className="justify-self-start font-semibold text-primary">
          Next batch to review
        </button>
      </div>
    );
  }

  const rows = batch.rows;
  const sorted = sortForReview(rows, decisions);
  const toCheck = sorted.filter((row) => toneOf(row, decisions) !== "green");
  const lookRight = sorted.filter((row) => toneOf(row, decisions) === "green");
  const { errors, warnings } = commitBlockers(rows, decisions);
  const unreviewed = unreviewedCount(rows, decisions);
  const confirmable = lookRightPicks(rows, decisions);

  const pick = (row: ReviewRow, subcategoryId: number) => {
    setDecisions({ ...decisions, picked: new Map(decisions.picked).set(row.staged_row_id, subcategoryId) });
    setPicking(null);
  };
  // Picks are kept on screen and sent with the commit (D-053), so these are too.
  const confirmLookRight = () => setDecisions({ ...decisions, picked: new Map([...decisions.picked, ...confirmable]) });
  const accept = (row: ReviewRow, accepted: boolean) => {
    const next = new Set(decisions.accepted);
    if (accepted) next.add(row.staged_row_id);
    else next.delete(row.staged_row_id);
    setDecisions({ ...decisions, accepted: next });
  };
  const commitNow = () =>
    commit.mutate(
      { batchId, acceptWarnings: warnings === 0, picks: picksOf(decisions) },
      {
        onSuccess: (outcome) =>
          onDone(
            `Batch #${batchId} committed · ${formatCount(outcome.confirmed)} confirmed · ` +
              `${formatCount(outcome.unreviewed)} unreviewed`,
          ),
      },
    );
  const rejectNow = (reason: string) =>
    reject.mutate({ batchId, reason }, { onSuccess: () => onDone(`Batch #${batchId} rejected`) });

  const item = (row: ReviewRow) => (
    <ReviewRowItem
      key={row.staged_row_id}
      row={row}
      decisions={decisions}
      names={names}
      onOpen={() => setOpened(row)}
      onPick={() => setPicking(row)}
      onAccept={(accepted) => accept(row, accepted)}
    />
  );

  return (
    <div className="grid gap-4 pb-24">
      <div className="flex items-start justify-between gap-3 px-1 pt-2">
        <div>
          <div className="num text-[40px] leading-none font-bold tracking-tight">{formatCount(toCheck.length)}</div>
          <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1">
            <span className="text-muted-foreground">
              to check · {formatCount(rows.length)} new in {batch.account}
            </span>
            {errors > 0 && (
              <span className="num rounded-full bg-[color-mix(in_srgb,var(--destructive)_12%,transparent)] px-2.5 py-0.5 text-[13px] font-semibold text-destructive">
                {plural(errors, "error")} {errors === 1 ? "blocks" : "block"} the commit
              </span>
            )}
          </div>
        </div>
        <Menu
          label="Batch actions"
          items={[
            { text: `Batch #${batch.batch_id} · ${batch.file_name}` },
            { text: `${formatCount(batch.duplicate_count)} already in ledger` },
            { text: "Reject batch…", onSelect: () => setRejecting(true), danger: true },
          ]}
        />
      </div>

      {staged.length > 1 && (
        <Pills
          label="Batch"
          value={String(batchId)}
          onChange={(id) => goTo(`#/review/${id}`)}
          options={staged.map((b): [string, string] => [String(b.batch_id), `${b.account} · #${b.batch_id}`])}
        />
      )}

      <section className="overflow-hidden rounded-card bg-card">
        {toCheck.length > 0 ? (
          <ul className="divide-y divide-secondary">{toCheck.map(item)}</ul>
        ) : (
          <p className="px-4 py-5 text-muted-foreground">Nothing left to check.</p>
        )}
        <div className="flex items-center gap-3 border-t-[6px] border-background pr-4 hover:bg-[#f8f9fb]">
          <button
            onClick={() => setLookRightOpen(!lookRightOpen)}
            aria-expanded={lookRightOpen}
            className="flex flex-1 items-center gap-3 py-3 pl-4 text-left"
          >
            <span className="inline-block size-2.5 rounded-full bg-positive" />
            <span className="flex-1">
              <span className="num font-semibold">{formatCount(lookRight.length)}</span>{" "}
              <span className="text-muted-foreground">look right</span>
            </span>
            <Icon
              path={CHEVRON}
              className={`size-4 text-muted-foreground transition-transform ${lookRightOpen ? "rotate-90" : ""}`}
            />
          </button>
          {confirmable.length > 0 && (
            <button
              onClick={confirmLookRight}
              className="shrink-0 rounded-full bg-primary px-4 py-1.5 font-semibold text-white"
            >
              Confirm {formatCount(confirmable.length)}
            </button>
          )}
        </div>
        {lookRightOpen && <ul className="divide-y divide-secondary">{lookRight.map(item)}</ul>}
      </section>

      <div className="fixed inset-x-0 bottom-[84px] z-10 px-4 lg:bottom-6">
        <div className="mx-auto flex max-w-[760px] items-center justify-between gap-3 rounded-full bg-card py-2 pr-2 pl-5 shadow-[0_6px_24px_rgba(18,22,28,.12)]">
          <span className={`num min-w-0 truncate text-[14px] ${commit.isError ? "text-destructive" : "text-muted-foreground"}`}>
            {commit.isError
              ? commit.error.message
              : errors > 0
                ? `${plural(errors, "error")}: fix the export, or reject`
                : warnings > 0
                  ? `${plural(warnings, "warning")} to accept`
                  : `${formatCount(unreviewed)} stay unreviewed`}
          </span>
          <button
            disabled={errors > 0 || warnings > 0 || commit.isPending}
            onClick={commitNow}
            className="shrink-0 rounded-full bg-primary px-5 py-2 font-semibold text-white disabled:opacity-40"
          >
            Commit {formatCount(rows.length)}
          </button>
        </div>
      </div>

      <EntrySheet row={opened} onClose={() => setOpened(null)} />
      {picking && (
        <SubcategoryPicker
          title={entryName(picking)}
          current={decisions.picked.get(picking.staged_row_id)}
          onPick={(subcategoryId) => pick(picking, subcategoryId)}
          onClose={() => setPicking(null)}
        />
      )}
      {rejecting && (
        <RejectSheet
          batchId={batchId}
          error={reject.isError ? reject.error.message : null}
          onReject={rejectNow}
          onClose={() => setRejecting(false)}
        />
      )}
    </div>
  );
}
