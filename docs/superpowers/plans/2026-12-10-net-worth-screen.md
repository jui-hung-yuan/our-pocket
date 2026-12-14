# Net Worth Screen Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The Net worth screen in React (monthly bars at cost, scroll left, filter by account),
then Streamlit removed.

**Architecture:** `LedgerService` gains month ends, positions at cost and net worth per account;
`interfaces/api/routes/ledger.py` and `accounts.py` serve them; `frontend/src/pages/networth/`
draws them with Recharts. Then `interfaces/web/` and everything that runs it goes.

**Tech Stack:** Python 3.13, SQLAlchemy Core, FastAPI, Pydantic; React 19, TypeScript, Tailwind,
TanStack Query, Recharts, Vitest.

**Spec:** [docs/superpowers/specs/2026-12-10-net-worth-screen-design.md](../specs/2026-12-10-net-worth-screen-design.md)

## Global Constraints

- Words from [docs/glossary.md](../../glossary.md); "month end" gets its line before code. Full-word names.
- Positions at cost by average cost, fees included (D-031); `Decimal` in services, `float` in responses.
- `interfaces/api/` reaches data only through `services/`; every route under `/api`.
- Stack order: Cash, `STOCK` (Stocks), `FUND` (ETFs), other classes A–Z by label, `""` (Unclassified) last.
- Tints of `--primary`: Cash 0.32, Stocks 0.6, ETFs 1, any other class 0.8, Unclassified 0.15.
- Amounts in whole euros, US style: `€35,694`, `−€48`, `+€4,582`.
- Committed data is invented. No commits without the user's go-ahead (memory); each task ends with
  `make check` passing and a suggested commit message.

## Review Focus

1. A month with no entries between two that have some: repeats the previous month end (Task 1 test).
2. Ledger entries end months before today: months run on to today's month at the last values (Task 1 test).
3. A sale with its buys missing (`MissingBuys`): 409 with the message, the screen shows it (Task 2 test, Task 3).
4. Cash below zero: bar stacks below the axis, hero shows the true total (Task 3, by `stackOffset="sign"`; Task 1 test keeps negative cash).
5. An account with no committed entries: listed at €0 in Accounts, its scope says "No committed entries" (Task 1 test, Task 3).

---

### Task 1: Month ends, positions and net worth per account in `LedgerService`

**Files:**
- Modify: `docs/glossary.md`, `src/our_pocket/services/cost_basis.py`, `src/our_pocket/services/ledger.py`, `src/our_pocket/services/__init__.py`
- Test: `tests/services/test_ledger.py`, `tests/services/test_cost_basis.py`

**Interfaces:**
- Produces:
  - `CostBasis.holdings() -> dict[Hashable, tuple[Decimal, Decimal]]` (quantity, cost per key; a copy)
  - `LedgerService.month_ends(account_name: str | None = None, *, through: date) -> list[HistoryPoint]`
  - `@dataclass(frozen=True) PositionAtCost(isin: str, instrument_name: str | None, asset_class: str, quantity: Decimal, cost: Decimal)`
  - `LedgerService.positions_at_cost(account_name: str | None = None) -> list[PositionAtCost]`
  - `@dataclass(frozen=True) AccountNetWorth(account: str, institution: str, cash: Decimal, positions_at_cost: Decimal)` with property `total`
  - `LedgerService.net_worth_by_account() -> list[AccountNetWorth]`

- [ ] **Step 1: Glossary line** "month end" (spec); "net worth" in-code column → `/api/accounts/net-worth`, Net worth screen.
- [ ] **Step 2: Failing tests** (db tests insert entries through the existing helpers in `tests/services/test_ledger.py`):
  - `test_month_ends_one_per_month_through_today`: entries 2025-01-15 and 2025-03-02, `through=2025-05-10` → days `[2025-01-31, 2025-02-28, 2025-03-31, 2025-04-30, 2025-05-10]`, February equal to January's values.
  - `test_month_ends_keep_negative_cash`: a payment larger than cash → the point's cash is negative.
  - `test_month_ends_for_one_account` and `test_month_ends_empty_ledger_is_empty`.
  - `test_positions_sum_an_isin_across_accounts`, `test_positions_keep_average_cost_after_partial_sale`, `test_sold_out_position_is_not_listed`, `test_position_bought_at_no_cost_is_listed`.
  - `test_net_worth_by_account_matches_latest_history` and `test_account_without_entries_is_zero`.
  - `test_cost_basis_holdings` in `test_cost_basis.py`: after buy 10 for 100 and sell 4 → `{key: (6, 60)}`.
- [ ] **Step 3: Run** `uv run pytest tests/services -q` → the new tests FAIL.
- [ ] **Step 4: Implement.** `month_ends` walks `history()` once; `positions_at_cost` replays buys/sells per `(account_id, isin)` with one `CostBasis`, then sums per ISIN, name from the latest entry naming it; `net_worth_by_account` uses `history(account.name)[-1]` per account.
- [ ] **Step 5: Run** `make check` → passes. Suggested commit: `feat(services): month ends, positions at cost and net worth per account`.

### Task 2: Ledger and account routes

**Files:**
- Modify: `src/our_pocket/interfaces/api/responses.py`, `dependencies.py`, `app.py`, `routes/accounts.py`; Create: `routes/ledger.py`; regenerate `frontend/src/api/schema.ts`
- Test: `tests/interfaces/api/test_routes.py`

**Interfaces:**
- Consumes: Task 1.
- Produces: `GET /api/ledger/month-ends?account=` → `MonthEndResponse(month: str "YYYY-MM", cash: float, positions_by_asset_class: dict[str, float], total: float)`; `GET /api/ledger/positions?account=` → `PositionResponse`; `GET /api/accounts/net-worth` → `AccountNetWorthResponse(account, institution, cash, positions_at_cost, total)`. Unknown account → 404, `MissingBuys` → 409 `{"detail": message}`.

- [ ] **Step 1: Failing tests:** `test_month_ends_shape` (last month is today's `YYYY-MM`, `total == cash + sum(classes)`), `test_positions_shape`, `test_net_worth_by_account_shape`, `test_unknown_account_is_404`, `test_missing_buys_is_409` (synthetic export with one ISIN's buys removed, as the old Streamlit test did).
- [ ] **Step 2: Run** → FAIL (404 for unknown routes).
- [ ] **Step 3: Implement** a `get_ledger_service` / `get_account_service` dependency; an exception handler for `MissingBuys` in `create_app`.
- [ ] **Step 4:** `make api-types`; `make check` passes. Suggested commit: `feat(api): month ends, positions and net worth per account`.

### Task 3: The Net worth screen

**Files:**
- Modify: `frontend/package.json` (+`recharts`), `src/App.tsx`, `src/format.ts`, `src/format.test.ts`, `src/api/client.ts`, `src/api/queries.ts`, `src/components/Pills.tsx` (scrolls sideways when the pills don't fit)
- Create: `src/pages/networth/NetWorthPage.tsx`, `MonthBars.tsx`, `PositionList.tsx`, `AccountList.tsx`, `monthEnds.ts`, `monthEnds.test.ts`

**Interfaces:**
- Consumes: Task 2's types via `schema.ts`.
- Produces: `formatEuros(value: number): string`, `formatSignedEuros(value: number): string`, `formatAssetClass(assetClass: string, plural: boolean): string`; in `monthEnds.ts`: `type StackPart = { key: string; label: string; tint: number }`, `stackParts(monthEnds: MonthEnd[]): StackPart[]`, `partValue(monthEnd: MonthEnd, key: string): number` (key `"cash"` or an asset class), `deltaStart(shown: number): number`.

- [ ] **Step 1: Failing tests:** `stackParts` order and labels for `{FUND, "", BOND, STOCK}` → Cash, Stocks, ETFs, Bond, Unclassified; a part keeps its tint whichever others are present; `deltaStart(20) === 8`, `deltaStart(5) === 0`; `formatEuros(35694.4) === "€35,694"`, `formatSignedEuros(-48.2) === "−€48"`, `formatSignedEuros(4582) === "+€4,582"`; `formatAssetClass("FUND", false) === "ETF"`.
- [ ] **Step 2: Run** `cd frontend && npx vitest run` → FAIL.
- [ ] **Step 3: Implement** the helpers, then the screen to the spec and the mockup; hash tabs in `App.tsx` (`#/imports`, default Net worth).
- [ ] **Step 4:** `make check` passes; run `make app` against the demo data and look at the screen at phone and desktop width. Suggested commit: `feat(web): Net worth screen in React`.

### Task 4: Retire Streamlit

**Files:**
- Delete: `src/our_pocket/interfaces/web/`, `tests/interfaces/web/`, `.streamlit/`
- Modify: `Makefile`, `pyproject.toml`, `uv.lock`, `frontend/src/pages/imports/BatchSheet.tsx`, `README.md`, `docs/architecture.md`, `docs/decisions.md` (D-047, D-048; notes on D-032, D-042), `docs/glossary.md` ("review"), `PROJECT_PLAN.md` (V1 item 6, V2 line)

- [ ] **Step 1:** Delete; drop `make streamlit` and the `ui` group; `uv lock`.
- [ ] **Step 2:** Batch sheet footer for a staged batch: `our-pocket batch show <id>`.
- [ ] **Step 3:** Docs as listed; `grep -ri streamlit` leaves only decision history.
- [ ] **Step 4:** `make check` passes. Suggested commit: `refactor!: retire the Streamlit app`.
