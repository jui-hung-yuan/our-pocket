import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, XAxis, YAxis } from "recharts";

import type { MonthEnd } from "../../api/client";
import { type StackPart, partValue, tint } from "./monthEnds";

const HEIGHT = 220;
const AXIS_WIDTH = 44;
const BAR_STEP = 30; // px per month when the months don't fit the card
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

type MonthBarsProps = {
  monthEnds: MonthEnd[];
  parts: StackPart[];
  selected: number | null;
  onSelect: (index: number | null) => void;
};

/** Rounds up to a round number not far above: 21,842 → 25,000, 35,694 → 40,000. */
function roundUp(value: number): number {
  if (value <= 0) return 0;
  const power = 10 ** Math.floor(Math.log10(value));
  return [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].map((step) => step * power).find((nice) => nice >= value) ?? value;
}

function compactEuros(value: number): string {
  const sign = value < 0 ? "−" : "";
  const amount = Math.abs(value);
  return sign + (amount >= 1000 ? `€${amount / 1000}k` : `€${amount}`);
}

/** Every month's end, stacked by part, on one scale. Opens at the latest month; older ones
 * scroll in from the left while the axis stays put. Tapping a bar picks its month.
 * Mount one per account (`key`), so a new account opens at its latest month again. */
export function MonthBars({ monthEnds, parts, selected, onSelect }: MonthBarsProps) {
  const scroller = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);

  const pinned = useRef(true); // at the latest month until someone scrolls the bars

  // The card's width: it settles after mount and changes with the window.
  useEffect(() => {
    const element = scroller.current;
    if (!element) return;
    const unpin = () => (pinned.current = false);
    const observer = new ResizeObserver(() => setWidth(element.clientWidth));
    observer.observe(element);
    element.addEventListener("pointerdown", unpin);
    element.addEventListener("wheel", unpin);
    return () => {
      observer.disconnect();
      element.removeEventListener("pointerdown", unpin);
      element.removeEventListener("wheel", unpin);
    };
  }, []);

  const chartWidth = Math.max(width, monthEnds.length * BAR_STEP);
  useLayoutEffect(() => {
    const element = scroller.current;
    if (element && pinned.current) element.scrollLeft = element.scrollWidth;
  }, [chartWidth, width]); // the chart first renders once `width` is known

  const sums = monthEnds.map((end) => parts.map((part) => partValue(end, part.key)));
  const top = roundUp(Math.max(0, ...sums.map((values) => values.filter((v) => v > 0).reduce((a, b) => a + b, 0))));
  const bottom = -roundUp(-Math.min(0, ...sums.map((values) => values.filter((v) => v < 0).reduce((a, b) => a + b, 0))));
  const domain: [number, number] = [bottom, top || 1];
  const ticks = bottom < 0 ? [bottom, 0, top] : [0, top / 2, top];

  const overflows = width > 0 && chartWidth > width;
  // Few months: every third month's name; many: the year at each January.
  const labelled = monthEnds
    .map((end, index) => ({ month: end.month, index }))
    .filter(({ month, index }) =>
      overflows || monthEnds.length > 13
        ? month.endsWith("-01")
        : index % 3 === 0 || index === monthEnds.length - 1,
    )
    .map(({ month }) => month);
  const tickLabel = (month: string) =>
    overflows || monthEnds.length > 13 ? month.slice(0, 4) : MONTHS[Number(month.slice(5)) - 1];

  const xAxis = (shown: boolean) => (
    <XAxis
      dataKey="month"
      ticks={shown ? labelled : []}
      interval={0}
      tickFormatter={tickLabel}
      tick={shown ? { fill: "var(--muted-foreground)", fontSize: 11 } : false}
      axisLine={false}
      tickLine={false}
      height={24}
    />
  );
  const yAxis = (shown: boolean) => (
    <YAxis
      domain={domain}
      ticks={ticks}
      hide={!shown}
      width={AXIS_WIDTH}
      tickFormatter={compactEuros}
      tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
      axisLine={false}
      tickLine={false}
    />
  );

  return (
    <div>
      <div className="flex">
        <BarChart width={AXIS_WIDTH} height={HEIGHT} data={monthEnds} margin={{ top: 8, right: 0, bottom: 0, left: 0 }}>
          {xAxis(false)}
          {yAxis(true)}
          {/* Recharts draws no axis for a chart without data: an invisible bar gives it some. */}
          <Bar dataKey="total" fill="none" isAnimationActive={false} />
        </BarChart>
        <div ref={scroller} className="no-scrollbar min-w-0 flex-1 overflow-x-auto">
          {width > 0 && (
            <BarChart
              width={chartWidth}
              height={HEIGHT}
              data={monthEnds}
              stackOffset="sign"
              barSize={Math.min(28, (chartWidth / monthEnds.length) * 0.62)}
              margin={{ top: 8, right: 0, bottom: 0, left: 0 }}
              accessibilityLayer
              role="img"
              aria-label="Net worth at the end of each month"
            >
              <CartesianGrid vertical={false} stroke="var(--secondary)" />
              {xAxis(true)}
              {yAxis(false)}
              {parts.map((part, partIndex) => (
                <Bar
                  key={part.key}
                  dataKey={(end: MonthEnd) => partValue(end, part.key)}
                  name={part.label}
                  stackId="month"
                  fill={tint(part.tint)}
                  radius={partIndex === parts.length - 1 ? [4, 4, 0, 0] : 0}
                  className="cursor-pointer"
                  onClick={(_, index) => onSelect(index === selected ? null : index)}
                >
                  {monthEnds.map((end, index) => (
                    <Cell key={end.month} fillOpacity={selected !== null && selected !== index ? 0.35 : 1} />
                  ))}
                </Bar>
              ))}
            </BarChart>
          )}
        </div>
      </div>
      {overflows && <p className="mt-1 text-[13px] text-muted-foreground">Swipe the bars for earlier months.</p>}
    </div>
  );
}
