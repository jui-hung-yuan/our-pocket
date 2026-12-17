import { describe, expect, test } from "vitest";

import { backlogMonth, reviewedBatchId } from "./route";

describe("Review hashes", () => {
  test("a batch by id", () => {
    expect(reviewedBatchId("#/review/12")).toBe(12);
    expect(reviewedBatchId("#/review")).toBeNull();
    expect(reviewedBatchId("#/review/backlog")).toBeNull();
  });
  test("the backlog, with or without a month", () => {
    expect(backlogMonth("#/review/backlog")).toEqual({ month: null });
    expect(backlogMonth("#/review/backlog/2025-04")).toEqual({ month: "2025-04" });
    expect(backlogMonth("#/review")).toBeNull();
    expect(backlogMonth("#/review/12")).toBeNull();
  });
});
