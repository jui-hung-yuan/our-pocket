import type { AccountFreshness } from "../../api/client";
import { Dot } from "../../components/Dot";
import { formatDay, formatDaysSince, formatInstitution } from "../../format";

/** Per account: how long since a commit and how far its data goes; stale ones first, red (U8). */
export function FreshnessList({ accounts }: { accounts: AccountFreshness[] }) {
  return (
    <section className="overflow-hidden rounded-card bg-card">
      <div className="label px-4 pt-4 pb-1">Accounts · today</div>
      {accounts.length === 0 && <p className="px-4 py-3 text-muted-foreground">No accounts.</p>}
      <ul>
        {accounts.map((freshness) => (
          <li key={freshness.account} className="flex gap-3 px-4 py-3">
            <Dot tone={freshness.is_stale ? "red" : "green"} />
            <span className="min-w-0 flex-1">
              <span className="block truncate font-medium">{freshness.account}</span>
              <span className="block truncate text-[13px] text-muted-foreground">
                {freshness.data_through
                  ? `Data through ${formatDay(freshness.data_through)}`
                  : formatInstitution(freshness.institution)}
                {freshness.staged_count > 0 && (
                  <>
                    {" · "}
                    <span className="text-warning">{freshness.staged_count} to review</span>
                  </>
                )}
              </span>
            </span>
            <span className="shrink-0 text-right">
              <span
                className={
                  "num block text-[18px] font-semibold " + (freshness.is_stale ? "text-destructive" : "")
                }
              >
                {formatDaysSince(freshness.days_since_commit)}
              </span>
              <span className="block text-[13px] text-muted-foreground">
                {freshness.days_since_commit === null ? "no commit yet" : "since a commit"}
              </span>
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
