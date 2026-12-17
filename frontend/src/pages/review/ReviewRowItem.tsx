import type { ReviewRow } from "../../api/client";
import { Dot } from "../../components/Dot";
import { formatAmount, formatDay } from "../../format";
import { type Decisions, entryName, toneOf } from "./reviewRows";
import { SubcategoryChip } from "./SubcategoryChip";
import type { SubcategoryName } from "./subcategoryNames";

type RowProps = {
  row: ReviewRow;
  decisions: Decisions;
  names: Map<number, SubcategoryName>;
  onOpen: () => void;
  onPick: () => void;
  onAccept: (accepted: boolean) => void;
};

export function ReviewRowItem({ row, decisions, names, onOpen, onPick, onAccept }: RowProps) {
  const tone = toneOf(row, decisions);
  const picked = decisions.picked.get(row.staged_row_id);
  const shownId = picked ?? row.suggestion?.subcategory_id;
  const shown = shownId === undefined ? undefined : names.get(shownId);
  const accepted = decisions.accepted.has(row.staged_row_id);
  const warnings = row.flags.filter((flag) => flag.severity === "warning");
  const errors = row.flags.filter((flag) => flag.severity === "error");
  // The suggestion's reason says why to check it; not on a picked or blind row.
  const why = tone === "yellow" && picked === undefined && warnings.length === 0 ? row.suggestion?.reason : undefined;

  return (
    <li className="flex cursor-pointer gap-3 px-4 py-3 hover:bg-[#f8f9fb]" onClick={onOpen}>
      <Dot tone={tone} />
      <div className="min-w-0 flex-1">
        <div className="flex items-baseline justify-between gap-3">
          <span className="truncate font-medium">{entryName(row)}</span>
          <span
            className={
              "num shrink-0 text-[18px] font-semibold " +
              (row.cash_effect === null ? "text-destructive" : row.cash_effect > 0 ? "text-positive" : "")
            }
          >
            {row.cash_effect === null ? "—" : formatAmount(row.cash_effect)}
          </span>
        </div>
        <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1">
          {row.booking_date && <span className="num text-[13px] text-muted-foreground">{formatDay(row.booking_date)}</span>}
          {row.confirmable ? (
            <SubcategoryChip subcategory={shown} onClick={onPick} />
          ) : (
            shown && (
              <span className="text-[13px] text-muted-foreground">
                {shown.category} › {shown.name}
              </span>
            )
          )}
          {why && <span className="text-[13px] text-muted-foreground">{why}</span>}
        </div>
        {errors.map((flag, index) => (
          <p key={`${flag.code}-${index}`} className="mt-1.5 text-[13px] text-destructive">
            {flag.message}
          </p>
        ))}
        {warnings.length > 0 &&
          (accepted ? (
            <div className="mt-1.5 flex items-center gap-2 text-[13px] text-muted-foreground">
              Warning accepted
              <button
                onClick={(event) => {
                  event.stopPropagation();
                  onAccept(false);
                }}
                className="font-semibold text-primary"
              >
                Undo
              </button>
            </div>
          ) : (
            <div className="mt-1.5 flex flex-wrap items-center gap-2">
              <span className="text-[13px] text-warning">{warnings.map((flag) => flag.message).join(" · ")}</span>
              <button
                onClick={(event) => {
                  event.stopPropagation();
                  onAccept(true);
                }}
                className="rounded-full bg-secondary px-2.5 py-0.5 text-[13px] font-semibold"
              >
                Accept
              </button>
            </div>
          ))}
      </div>
    </li>
  );
}
