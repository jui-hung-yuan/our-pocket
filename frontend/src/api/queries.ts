// One query per API read, so screens sharing data (the tab badge, the Imports page) fetch it once.
import { useQuery } from "@tanstack/react-query";

import { type BatchStatus, fetchBatches, fetchFreshness } from "./client";

export function useFreshness() {
  return useQuery({ queryKey: ["accounts", "freshness"], queryFn: fetchFreshness });
}

export function useBatchHistory(status?: BatchStatus) {
  return useQuery({ queryKey: ["batches", status ?? "all"], queryFn: () => fetchBatches(status) });
}
