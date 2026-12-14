import { useState } from "react";

import type { MonthEnd } from "../../api/client";
import { useFreshness, useMonthEnds, useNetWorthByAccount, usePositions } from "../../api/queries";
import { Pills } from "../../components/Pills";
import { formatEuros, formatMonth, formatSignedEuros } from "../../format";
import { AccountList } from "./AccountList";
import { MonthBars } from "./MonthBars";
import { partValue, stackParts, tint } from "./monthEnds";
import { PositionList } from "./PositionList";

const ALL = "";

function Card({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <section className={`rounded-card bg-card p-4 ${className}`}>{children}</section>;
}

function Hero({ monthEnds, shown, account }: { monthEnds: MonthEnd[]; shown: number; account: string | null }) {
  const end = monthEnds[shown];
  const previous = shown > 0 ? monthEnds[shown - 1] : null; // the delta counts from the month before
  const today = shown === monthEnds.length - 1;
  return (
    <div className="px-1 pt-2 pb-3">
      <div className="num text-[40px] leading-none font-bold tracking-tight">{formatEuros(end.total)}</div>
      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1">
        <span className="text-muted-foreground">
          {account ?? "net worth"} · {today ? "today" : `end of ${formatMonth(end.month, true)}`}
        </span>
        {previous && (
          <span
            className={
              "num rounded-full px-2.5 py-0.5 text-[13px] font-semibold " +
              (end.total >= previous.total
                ? "bg-[color-mix(in_srgb,var(--positive)_15%,transparent)] text-positive"
                : "bg-[color-mix(in_srgb,var(--destructive)_15%,transparent)] text-destructive")
            }
          >
            {formatSignedEuros(end.total - previous.total)} since {formatMonth(previous.month)}
          </span>
        )}
      </div>
    </div>
  );
}

/** Net worth at each month's end, at cost, for every account or one (U7). */
export function NetWorthPage() {
  const [accountId, setAccountId] = useState<number | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const accounts = useNetWorthByAccount();
  // The pills come from freshness, which can't fail on a sale with missing buys: one broken
  // account then still leaves the others to look at.
  const freshness = useFreshness();
  const monthEnds = useMonthEnds(accountId);
  const positions = usePositions(accountId);

  const choose = (next: number | null) => {
    setAccountId(next);
    setSelected(null);
  };
  const ends = monthEnds.data ?? [];
  const parts = stackParts(ends);
  const shown = selected ?? ends.length - 1;
  // Ids pick the account; names are only shown.
  const choices = (freshness.data ?? [])
    .map((row): [string, string] => [String(row.account_id), row.account])
    .sort(([, a], [, b]) => a.localeCompare(b));
  const account = choices.find(([id]) => id === String(accountId))?.[1] ?? null;

  return (
    <div className="grid gap-3 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:gap-4">
      <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] content-start gap-3">
        {monthEnds.error ? (
          <p className="px-1 pt-2 pb-3 text-destructive">{monthEnds.error.message}</p>
        ) : ends.length > 0 ? (
          <Hero monthEnds={ends} shown={shown} account={account} />
        ) : (
          <div className="px-1 pt-2 pb-3">
            <div className="num text-[40px] leading-none font-bold tracking-tight">–</div>
            {monthEnds.isSuccess && (
              <div className="mt-2 text-muted-foreground">
                {accountId === null ? (
                  <>
                    No committed entries yet: import an export with <code>our-pocket import</code>, then
                    commit it with <code>our-pocket batch commit</code>.
                  </>
                ) : (
                  "No committed entries in this account yet."
                )}
              </div>
            )}
          </div>
        )}

        <Card>
          {choices.length > 1 && (
            <div className="mb-4">
              <Pills
                inCard
                label="Account"
                value={accountId === null ? ALL : String(accountId)}
                onChange={(key) => choose(key === ALL ? null : Number(key))}
                options={[[ALL, "All accounts"], ...choices]}
              />
            </div>
          )}
          {ends.length > 0 && (
            <MonthBars
              key={accountId ?? ALL}
              monthEnds={ends}
              parts={parts}
              selected={selected}
              onSelect={setSelected}
            />
          )}
        </Card>

        {ends.length > 0 && (
          <div className="grid grid-cols-3 gap-3">
            {parts.map((part) => {
              const value = partValue(ends[shown], part.key);
              const total = ends[shown].total;
              return (
                <Card key={part.key} className="p-3.5!">
                  <div className="label flex items-center gap-1.5">
                    <span
                      className="inline-block size-2 shrink-0 rounded-full"
                      style={{ background: tint(part.tint) }}
                    />
                    <span className="truncate">{part.label}</span>
                  </div>
                  <div className="num mt-1.5 text-[18px] leading-tight font-semibold">{formatEuros(value)}</div>
                  <div className="num text-[13px] text-muted-foreground">
                    {total > 0 ? `${Math.round((value / total) * 100)}%` : "–"}
                  </div>
                </Card>
              );
            })}
          </div>
        )}
      </div>

      <div className="grid content-start gap-3 lg:pt-[92px]">
        {positions.data && positions.data.length > 0 && <PositionList positions={positions.data} />}
        {accounts.data && accounts.data.length > 0 && (
          <AccountList accounts={accounts.data} chosen={accountId} onChoose={choose} />
        )}
        {accounts.error && <p className="px-1 text-[13px] text-destructive">{accounts.error.message}</p>}
        <p className="px-1 text-[13px] text-muted-foreground">
          Positions at cost: what was paid, fees included. Market value comes with daily prices.
        </p>
      </div>
    </div>
  );
}
