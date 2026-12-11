// One query per API read, so screens sharing data (the tab badge, the Imports page) fetch it once.
import { useQuery } from "@tanstack/react-query";

import {
  type BatchStatus,
  fetchBatches,
  fetchFreshness,
  fetchMonthEnds,
  fetchNetWorthByAccount,
  fetchPositions,
} from "./client";

export function useFreshness() {
  return useQuery({ queryKey: ["accounts", "freshness"], queryFn: fetchFreshness });
}

export function useBatchHistory(status?: BatchStatus) {
  return useQuery({ queryKey: ["batches", status ?? "all"], queryFn: () => fetchBatches(status) });
}

/** `account` null: every account. */
export function useMonthEnds(account: string | null) {
  return useQuery({ queryKey: ["ledger", "month-ends", account], queryFn: () => fetchMonthEnds(account) });
}

export function usePositions(account: string | null) {
  return useQuery({ queryKey: ["ledger", "positions", account], queryFn: () => fetchPositions(account) });
}

export function useNetWorthByAccount() {
  return useQuery({ queryKey: ["accounts", "net-worth"], queryFn: fetchNetWorthByAccount });
}
