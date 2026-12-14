import type { Position } from "../../api/client";
import { formatAssetClass, formatEuros } from "../../format";

const shares = new Intl.NumberFormat("en-US", { maximumFractionDigits: 6 });

/** Shares held today, at what they cost (D-031); market value needs daily prices (U19). */
export function PositionList({ positions }: { positions: Position[] }) {
  const total = positions.reduce((sum, position) => sum + position.cost, 0);
  return (
    <section className="overflow-hidden rounded-card bg-card">
      <div className="flex items-baseline justify-between px-4 pt-4 pb-1">
        <span className="label">Positions · at cost · today</span>
        <span className="num text-[13px] text-muted-foreground">{formatEuros(total)}</span>
      </div>
      <ul>
        {positions.map((position) => (
          <li key={`${position.isin} ${position.asset_class}`} className="flex items-center justify-between gap-3 px-4 py-3">
            <span className="min-w-0">
              <span className="block truncate font-medium">{position.instrument_name ?? position.isin}</span>
              <span className="num block truncate text-[13px] text-muted-foreground">
                {formatAssetClass(position.asset_class, false)} · {shares.format(position.quantity)} shares
              </span>
            </span>
            <span className="num shrink-0 text-[18px] font-semibold">{formatEuros(position.cost)}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
