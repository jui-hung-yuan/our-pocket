// What the backlog decides, kept out of the components so it can be tested: which section an
// entry is in, its groups there, what "Confirm" confirms, and the names an entry is shown by.
import type { BacklogEntry, CounterpartyGroup, EntryPick, MonthBacklog } from "../../api/client";
import type { Tone } from "../../components/Dot";

/** To check: no suggestion, or one to check. Looks right: a high suggestion. Done: confirmed. */
export type Section = "check" | "green" | "done";

export function entrySection(entry: BacklogEntry): Section {
  if (entry.confirmed_subcategory_id !== null) return "done";
  return entry.suggestion?.confidence === "high" ? "green" : "check";
}

export function entryTone(entry: BacklogEntry): Tone {
  return entrySection(entry) === "check" ? "yellow" : "green";
}

/** The month's groups cut down to the entries in one section; groups left empty are dropped. */
export function sectionGroups(backlog: MonthBacklog, section: Section): CounterpartyGroup[] {
  return backlog.groups
    .map((group) => ({
      ...group,
      entries: group.entries.filter((entry) => entrySection(entry) === section),
    }))
    .filter((group) => group.entries.length > 0);
}

/** The subcategory an entry shows: confirmed, else suggested. */
export function shownSubcategory(entry: BacklogEntry): number | undefined {
  return entry.confirmed_subcategory_id ?? entry.suggestion?.subcategory_id;
}

/** The subcategory every entry of the group shows, if they agree; a group pick shows it. */
export function sharedSubcategory(group: CounterpartyGroup): number | undefined {
  const [first, ...rest] = group.entries.map(shownSubcategory);
  return first !== undefined && rest.every((id) => id === first) ? first : undefined;
}

/** What "Confirm" under Looks right sends: each of those entries as its suggestion. */
export function greenPicks(backlog: MonthBacklog): EntryPick[] {
  return sectionGroups(backlog, "green").flatMap((group) =>
    group.entries.map((entry) => ({
      entry_id: entry.entry_id,
      subcategory_id: entry.suggestion!.subcategory_id,
    })),
  );
}

/** What a Confirm button on entries sends: each as its suggestion. Empty, so no button, when
 * any is already confirmed or has no suggestion. */
export function acceptPicks(entries: BacklogEntry[]): EntryPick[] {
  if (entries.some((entry) => entry.confirmed_subcategory_id !== null || !entry.suggestion)) return [];
  return entries.map((entry) => ({ entry_id: entry.entry_id, subcategory_id: entry.suggestion!.subcategory_id }));
}

/** Who or what an entry is about, as the export says it. */
export function backlogEntryName(entry: BacklogEntry): string {
  return entry.counterparty_name || entry.description || "No counterparty";
}

/** The payment reference, when it says more than the name; inside a group it is the title. */
export function entryNote(entry: BacklogEntry): string | null {
  return entry.description && entry.description !== backlogEntryName(entry) ? entry.description : null;
}
