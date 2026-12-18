// One query per API read, so screens sharing data (the tab badge, the Imports page) fetch it once.
import { type QueryClient, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  type BatchStatus,
  type Category,
  type CategoryEdit,
  type EntryPick,
  type Pick,
  commitBatch,
  confirmEntries,
  editCategories,
  fetchBacklogMonth,
  fetchBacklogMonths,
  fetchBatches,
  fetchCategories,
  fetchFreshness,
  fetchReview,
  fetchMonthEnds,
  fetchNetWorthByAccount,
  fetchPositions,
  importFile,
  markMixed,
  rejectBatch,
} from "./client";

export function useFreshness() {
  return useQuery({ queryKey: ["accounts", "freshness"], queryFn: fetchFreshness });
}

export function useBatchHistory(status?: BatchStatus) {
  return useQuery({ queryKey: ["batches", status ?? "all"], queryFn: () => fetchBatches(status) });
}

/** `accountId` null: every account. */
export function useMonthEnds(accountId: number | null) {
  return useQuery({ queryKey: ["ledger", "month-ends", accountId], queryFn: () => fetchMonthEnds(accountId) });
}

export function usePositions(accountId: number | null) {
  return useQuery({ queryKey: ["ledger", "positions", accountId], queryFn: () => fetchPositions(accountId) });
}

export function useNetWorthByAccount() {
  return useQuery({ queryKey: ["accounts", "net-worth"], queryFn: fetchNetWorthByAccount });
}

export function useCategories() {
  return useQuery({ queryKey: ["categories"], queryFn: fetchCategories, staleTime: Infinity });
}

/** `batchId` null: nothing to fetch yet. */
export function useReview(batchId: number | null) {
  return useQuery({
    queryKey: ["batches", "review", batchId],
    queryFn: () => fetchReview(batchId!),
    enabled: batchId !== null,
  });
}

/** A batch staged, committed or rejected changes the batch lists, freshness, the ledger and
 * the backlog (a commit's unpicked rows join it). */
function useInvalidateBatches() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all(
      ["batches", "accounts", "ledger", "backlog"].map((key) => queryClient.invalidateQueries({ queryKey: [key] })),
    );
}

export function useImportFile() {
  const invalidate = useInvalidateBatches();
  return useMutation({
    mutationFn: ({ accountId, file }: { accountId: number; file: File }) => importFile(accountId, file),
    onSuccess: invalidate,
  });
}

export function useCommitBatch() {
  const invalidate = useInvalidateBatches();
  return useMutation({
    mutationFn: ({ batchId, acceptWarnings, picks }: { batchId: number; acceptWarnings: boolean; picks: Pick[] }) =>
      commitBatch(batchId, acceptWarnings, picks),
    onSuccess: invalidate,
  });
}

export function useRejectBatch() {
  const invalidate = useInvalidateBatches();
  return useMutation({
    mutationFn: ({ batchId, reason }: { batchId: number; reason: string }) => rejectBatch(batchId, reason),
    onSuccess: invalidate,
  });
}

export function useBacklogMonths() {
  return useQuery({ queryKey: ["backlog", "months"], queryFn: fetchBacklogMonths });
}

/** `month` null: nothing to fetch yet. */
export function useBacklogMonth(month: string | null) {
  return useQuery({
    queryKey: ["backlog", "month", month],
    queryFn: () => fetchBacklogMonth(month!),
    enabled: month !== null,
  });
}

/** Suggestions are worked out from confirmations and marks: the backlog and an open batch
 * review are fetched again, and the mutation stays pending until they are. */
function refetchSuggestions(queryClient: QueryClient) {
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: ["backlog"] }),
    queryClient.invalidateQueries({ queryKey: ["batches", "review"] }),
  ]);
}

/** Each confirmation changes the suggestions of the rest, so they are fetched again. */
export function useConfirmEntries() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (picks: EntryPick[]) => confirmEntries(picks),
    onSuccess: () => refetchSuggestions(queryClient),
  });
}

/** A mark changes which entries memory suggests for, so suggestions are fetched again. */
export function useMarkMixed() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ counterpartyName, mixed }: { counterpartyName: string; mixed: boolean }) =>
      markMixed(counterpartyName, mixed),
    onSuccess: () => refetchSuggestions(queryClient),
  });
}

/** A change to the category list. A move shows at once (`moved` turns the list on screen
 * into the list as it will be; a fetch still on its way is cancelled so it can't undo that);
 * every edit then fetches the list again, and the suggestions, which a merge or removal
 * changes by moving or deleting confirmations. */
export function useEditCategories() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ edit }: { edit: CategoryEdit; moved?: (list: Category[]) => Category[] }) =>
      editCategories(edit),
    onMutate: async ({ moved }) => {
      if (!moved) return;
      await queryClient.cancelQueries({ queryKey: ["categories"] });
      queryClient.setQueryData<Category[]>(["categories"], (list) => list && moved(list));
    },
    onSettled: () =>
      Promise.all([queryClient.invalidateQueries({ queryKey: ["categories"] }), refetchSuggestions(queryClient)]),
  });
}
