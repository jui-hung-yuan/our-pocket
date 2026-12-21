import { type ReactNode, useState } from "react";

import type { BacklogEntry, BacklogMonth, CounterpartyGroup, EntryPick } from "../../api/client";
import { useBacklogMonth, useConfirmEntries, useMarkMixed } from "../../api/queries";
import { Dot } from "../../components/Dot";
import { Failed } from "../../components/Feedback";
import { Icon } from "../../components/Icon";
import { Pills } from "../../components/Pills";
import { Sheet } from "../../components/ui/sheet";
import { formatAmount, formatCount, formatDay, formatMonth } from "../../format";
import { goTo } from "../../route";
import {
  acceptPicks,
  backlogEntryName,
  entryNote,
  entryTone,
  greenPicks,
  type Section,
  sectionGroups,
  sharedSubcategory,
  shownSubcategory,
} from "./backlogRows";
import { SubcategoryChip } from "./SubcategoryChip";
import { SubcategoryPicker } from "./SubcategoryPicker";
import { type SubcategoryName, useSubcategoryNames } from "./subcategoryNames";

const CHEVRON = "M9 6l6 6-6 6";

/** What the picker is open for: one entry, or every entry of a counterparty in a section; the
 * counterparty, when it has a name, can be marked mixed from there. */
type Picking = {
  title: string;
  detail?: ReactNode;
  entryIds: number[];
  current: number | undefined;
  counterpartyName: string | null;
  mixed: boolean;
};

/** Marks the counterparty as paying for different things, so each entry is picked (D-056). */
function MixedSwitch({ mixed, onChange }: { mixed: boolean; onChange: (mixed: boolean) => void }) {
  return (
    <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl bg-secondary px-3 py-2">
      <span>
        <span className="font-medium">Mixed</span>
        <span className="block text-[13px] text-muted-foreground">Pays for different things: pick each entry</span>
      </span>
      <input
        type="checkbox"
        role="switch"
        checked={mixed}
        onChange={(event) => onChange(event.target.checked)}
        className="size-5 shrink-0 accent-[var(--primary)]"
      />
    </label>
  );
}

/** The whole payment reference and where the entry was booked, above the picker's list. */
function EntryDetail({ entry }: { entry: BacklogEntry }) {
  return (
    <div className="mb-3 rounded-xl bg-secondary px-3 py-2">
      {entryNote(entry) && <p className="break-words">{entryNote(entry)}</p>}
      <p className="num mt-1 text-[13px] text-muted-foreground">
        {formatDay(entry.booking_date)} · {entry.account} · {formatAmount(entry.amount)}
      </p>
    </div>
  );
}

/** Confirms what is shown as suggested, without opening the picker. */
function AcceptButton({ onClick }: { onClick: () => void }) {
  return (
    <button
      onClick={(event) => {
        event.stopPropagation();
        onClick();
      }}
      className="rounded-full bg-primary px-2.5 py-1 text-[13px] font-semibold text-white"
    >
      Confirm
    </button>
  );
}

type EntryRowProps = {
  entry: BacklogEntry;
  inGroup: boolean;
  names: Map<number, SubcategoryName>;
  onPick: () => void;
  onConfirm: (picks: EntryPick[]) => void;
};

/** One entry; inside a group its payment reference is the title, since the name is the group's. */
function EntryRow({ entry, inGroup, names, onPick, onConfirm }: EntryRowProps) {
  const note = entryNote(entry);
  const shown = shownSubcategory(entry);
  return (
    <li
      role="button"
      tabIndex={0}
      onClick={onPick}
      onKeyDown={(event) => (event.key === "Enter" || event.key === " ") && onPick()}
      className="flex cursor-pointer gap-3 px-4 py-3 hover:bg-[#f1f3f6]"
    >
      <Dot tone={entryTone(entry)} />
      <div className="min-w-0 flex-1">
        <div className="flex items-baseline justify-between gap-3">
          <span className="line-clamp-2 font-medium break-words">
            {inGroup ? (note ?? backlogEntryName(entry)) : backlogEntryName(entry)}
          </span>
          <span className={`num shrink-0 text-[18px] font-semibold ${entry.amount > 0 ? "text-positive" : ""}`}>
            {formatAmount(entry.amount)}
          </span>
        </div>
        {!inGroup && note && (
          <p className="mt-0.5 line-clamp-2 text-[13px] break-words text-muted-foreground">{note}</p>
        )}
        <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1">
          <span className="num text-[13px] text-muted-foreground">
            {formatDay(entry.booking_date)} · {entry.account}
          </span>
          <SubcategoryChip subcategory={shown === undefined ? undefined : names.get(shown)} onClick={onPick} />
          {acceptPicks([entry]).length > 0 && <AcceptButton onClick={() => onConfirm(acceptPicks([entry]))} />}
          {entryTone(entry) === "yellow" && entry.suggestion && (
            <span className="text-[13px] text-muted-foreground">{entry.suggestion.reason}</span>
          )}
        </div>
      </div>
    </li>
  );
}

type GroupRowProps = {
  group: CounterpartyGroup;
  names: Map<number, SubcategoryName>;
  onPickAll: () => void;
  onPick: (entry: BacklogEntry) => void;
  onConfirm: (picks: EntryPick[]) => void;
  onEditMixed: () => void;
};

/** A counterparty's entries in a section under one line; a pick on the line sets them all. A
 * mixed counterparty has no pick for all, and starts open; its label opens the Mixed switch. */
function GroupRow({ group, names, onPickAll, onPick, onConfirm, onEditMixed }: GroupRowProps) {
  const [open, setOpen] = useState(group.mixed);
  const shared = sharedSubcategory(group);
  const total = group.entries.reduce((sum, entry) => sum + entry.amount, 0);
  return (
    <li>
      <div
        role="button"
        tabIndex={0}
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        onKeyDown={(event) => (event.key === "Enter" || event.key === " ") && setOpen(!open)}
        className="flex cursor-pointer gap-3 px-4 py-3 hover:bg-[#f8f9fb]"
      >
        <Dot tone={group.entries.every((entry) => entryTone(entry) === "green") ? "green" : "yellow"} />
        <div className="min-w-0 flex-1">
          <div className="flex items-baseline justify-between gap-3">
            <span className="truncate font-medium">{group.name}</span>
            <span className="num shrink-0 text-[18px] font-semibold">{formatAmount(total)}</span>
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1">
            <span className="num text-[13px] text-muted-foreground">{formatCount(group.entries.length)} entries</span>
            {group.mixed ? (
              <button
                onClick={(event) => {
                  event.stopPropagation();
                  onEditMixed();
                }}
                className="rounded-full bg-secondary px-2.5 py-1 text-[13px] font-medium"
              >
                Mixed · pick each
              </button>
            ) : (
              <>
                <SubcategoryChip
                  subcategory={shared === undefined ? undefined : names.get(shared)}
                  prompt="Pick for all"
                  onClick={onPickAll}
                />
                {shared !== undefined && acceptPicks(group.entries).length > 0 && (
                  <AcceptButton onClick={() => onConfirm(acceptPicks(group.entries))} />
                )}
              </>
            )}
          </div>
        </div>
        <Icon
          path={CHEVRON}
          className={`mt-1 size-4 shrink-0 text-muted-foreground transition-transform ${open ? "rotate-90" : ""}`}
        />
      </div>
      {open && (
        <ul className="divide-y divide-secondary bg-[#f8f9fb] pl-4">
          {group.entries.map((entry) => (
            <EntryRow
              key={entry.entry_id}
              entry={entry}
              inGroup
              names={names}
              onPick={() => onPick(entry)}
              onConfirm={onConfirm}
            />
          ))}
        </ul>
      )}
    </li>
  );
}

type SectionListProps = {
  title: string;
  groups: CounterpartyGroup[];
  openAtFirst: boolean;
  action?: ReactNode;
  names: Map<number, SubcategoryName>;
  onPick: (picking: Picking) => void;
  onConfirm: (picks: EntryPick[]) => void;
  onEditMixed: (counterpartyName: string) => void;
};

/** One section of the month, its groups in a card; folds away on its heading. */
function SectionList({ title, groups, openAtFirst, action, names, onPick, onConfirm, onEditMixed }: SectionListProps) {
  const [open, setOpen] = useState(openAtFirst);
  const count = groups.reduce((sum, group) => sum + group.entries.length, 0);
  if (count === 0) return null;
  const pickEntry = (entry: BacklogEntry, mixed: boolean) =>
    onPick({
      title: backlogEntryName(entry),
      detail: <EntryDetail entry={entry} />,
      entryIds: [entry.entry_id],
      current: entry.confirmed_subcategory_id ?? undefined,
      counterpartyName: entry.counterparty_name,
      mixed,
    });
  return (
    <section className="grid gap-2">
      <div className="flex items-center justify-between gap-3 px-1">
        <button aria-expanded={open} onClick={() => setOpen(!open)} className="flex min-h-11 items-center gap-2 font-semibold">
          <Icon
            path={CHEVRON}
            className={`size-4 text-muted-foreground transition-transform ${open ? "rotate-90" : ""}`}
          />
          {title} · {formatCount(count)}
        </button>
        {action}
      </div>
      {open && (
        <div className="overflow-hidden rounded-card bg-card">
          <ul className="divide-y divide-secondary">
            {groups.map((group) =>
              group.entries.length === 1 ? (
                <EntryRow
                  onConfirm={onConfirm}
                  key={group.entries[0].entry_id}
                  entry={group.entries[0]}
                  inGroup={false}
                  names={names}
                  onPick={() => pickEntry(group.entries[0], group.mixed)}
                />
              ) : (
                <GroupRow
                  onConfirm={onConfirm}
                  key={`${group.entries[0].entry_id}-${group.mixed}`}
                  group={group}
                  names={names}
                  onPickAll={() =>
                    onPick({
                      title: `${group.name} · ${formatCount(group.entries.length)}`,
                      entryIds: group.entries.map((entry) => entry.entry_id),
                      current: undefined,
                      counterpartyName: group.entries[0].counterparty_name,
                      mixed: group.mixed,
                    })
                  }
                  onPick={(entry) => pickEntry(entry, group.mixed)}
                  onEditMixed={() => onEditMixed(group.entries[0].counterparty_name ?? group.name)}
                />
              ),
            )}
          </ul>
        </div>
      )}
    </section>
  );
}

type BacklogProps = {
  months: BacklogMonth[];
  requested: string | null;
  onToast: (text: string) => void;
};

/** Committed entries no member has confirmed, a month at a time, by counterparty (D-054): what to
 * check, what looks right, and what is done, which can still be changed (D-055). Picks are
 * confirmed at once; a counterparty can be marked mixed from the picker (D-056). */
export function Backlog({ months, requested, onToast }: BacklogProps) {
  const month = requested ?? months[0]?.month ?? null;
  const backlog = useBacklogMonth(month);
  const names = useSubcategoryNames();
  const confirm = useConfirmEntries();
  const markMixed = useMarkMixed();
  const [picking, setPicking] = useState<Picking | null>(null);
  const [editingMixed, setEditingMixed] = useState<string | null>(null);

  if (month === null) {
    return (
      <div className="grid place-items-center gap-3 py-24 text-center">
        <div className="num text-[40px] leading-none font-bold">0</div>
        <div className="text-muted-foreground">entries to confirm</div>
      </div>
    );
  }
  const count = months.find((m) => m.month === month)?.unconfirmed ?? 0;
  const green = backlog.data ? greenPicks(backlog.data) : [];
  const options = months.map((m): [string, string] => [
    m.month,
    `${formatMonth(m.month)} · ${formatCount(m.unconfirmed)}`,
  ]);
  if (!months.some((m) => m.month === month)) options.unshift([month, `${formatMonth(month)} · 0`]);

  // One pick at a time: until the month is fetched again, what is on screen may be out of date.
  const confirmPicks = (picks: EntryPick[]) => !confirm.isPending && confirm.mutate(picks);
  const pick = (subcategoryId: number) => {
    if (!picking) return;
    confirmPicks(
      picking.entryIds.map((entry_id) => ({
        entry_id,
        subcategory_id: subcategoryId,
      })),
    );
    setPicking(null);
  };
  const mark = (counterpartyName: string, mixed: boolean) => {
    markMixed.mutate(
      { counterpartyName, mixed },
      { onSuccess: () => onToast(mixed ? `${counterpartyName}: mixed` : `${counterpartyName}: not mixed`) },
    );
    setPicking(null);
    setEditingMixed(null);
  };
  const confirmGreen = () =>
    confirm.mutate(green, {
      onSuccess: ({ confirmed }) => onToast(`${formatCount(confirmed)} confirmed`),
    });
  const groups = (section: Section) => (backlog.data ? sectionGroups(backlog.data, section) : []);

  return (
    <div className="grid gap-4 pb-8">
      <div className="px-1 pt-2">
        <div className="num text-[40px] leading-none font-bold tracking-tight">{formatCount(count)}</div>
        <div className="mt-2 text-muted-foreground">to confirm in {formatMonth(month, true)}</div>
      </div>

      <Pills label="Month" value={month} onChange={(picked) => goTo(`#/review/backlog/${picked}`)} options={options} />

      {backlog.isError && <Failed message={backlog.error.message} />}
      {confirm.isError && <Failed message={confirm.error.message} />}
      {markMixed.isError && <Failed message={markMixed.error.message} />}
      {backlog.data && (
        <>
          {count === 0 && <p className="px-1 text-muted-foreground">Nothing left to confirm this month.</p>}
          <SectionList
            key={`check-${month}`}
            title="To check"
            groups={groups("check")}
            openAtFirst
            names={names}
            onPick={setPicking}
            onConfirm={confirmPicks}
            onEditMixed={setEditingMixed}
          />
          <SectionList
            key={`green-${month}`}
            title="Looks right"
            groups={groups("green")}
            openAtFirst={false}
            names={names}
            onPick={setPicking}
            onConfirm={confirmPicks}
            onEditMixed={setEditingMixed}
            action={
              <button
                disabled={confirm.isPending}
                onClick={confirmGreen}
                className="shrink-0 rounded-full bg-primary px-4 py-1.5 font-semibold text-white disabled:opacity-40"
              >
                Confirm {formatCount(green.length)}
              </button>
            }
          />
          <SectionList
            key={`done-${month}`}
            title="Done"
            groups={groups("done")}
            openAtFirst={false}
            names={names}
            onPick={setPicking}
            onConfirm={confirmPicks}
            onEditMixed={setEditingMixed}
          />
        </>
      )}

      {editingMixed && (
        <Sheet title={editingMixed} open onClose={() => setEditingMixed(null)}>
          <MixedSwitch mixed onChange={(mixed) => mark(editingMixed, mixed)} />
        </Sheet>
      )}

      {picking && (
        <SubcategoryPicker
          title={picking.title}
          detail={picking.detail}
          footer={
            picking.counterpartyName && (
              <MixedSwitch mixed={picking.mixed} onChange={(mixed) => mark(picking.counterpartyName!, mixed)} />
            )
          }
          current={picking.current}
          onPick={pick}
          onClose={() => setPicking(null)}
        />
      )}
    </div>
  );
}
