# Imports Screen Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The first React screen, Imports (freshness per account and batch history), over a thin FastAPI.

**Architecture:** `services/batches.py` reads batches; `interfaces/api/` turns it into JSON under
`/api`; `frontend/` (Vite + React) shows it, with types generated from the API's OpenAPI schema.

**Tech Stack:** Python 3.13, SQLAlchemy Core, FastAPI, uvicorn, Pydantic; Node 22, npm, Vite,
React, TypeScript, Tailwind, shadcn/ui, TanStack Query, openapi-typescript, Vitest, ESLint.

**Spec:** [docs/superpowers/specs/2026-12-08-imports-screen-design.md](../specs/2026-12-08-imports-screen-design.md)

## Global Constraints

- Words from [docs/glossary.md](../../glossary.md); new ones get a line there first. Full-word names.
- Stale: no committed batch, or more than `STALE_AFTER_DAYS = 14` days since its `decided_at` date.
- `interfaces/api/` reaches data only through `services/`; no SQL, no `etl` imports.
- Every route under `/api`.
- Committed data is invented (CLAUDE.md privacy).
- `make check` passes after every task; commits follow docs/checks.md, scope `web` or `api`.

## Review Focus

1. An account with batches but none committed: stale, "Never", data through empty (Task 1 test).
2. A rejected-at-intake batch (no rows): data through `None`, new count 0, listed in history (Task 1 test).
3. A household with no accounts or no batches: empty lists, hero shows 0, "No batches." (Task 1, Task 4).
4. API down when the page loads: the page shows an error line, not a blank screen (Task 4).
5. `?status=` with an unknown value: 422, not 500 (Task 2 test).

---

### Task 1: `BatchService`: freshness and batch history

**Files:**
- Modify: `docs/glossary.md` (three lines from the spec, "stale" moved to Import)
- Create: `src/our_pocket/services/batches.py`
- Modify: `src/our_pocket/services/__init__.py` (export `BatchService`, `AccountFreshness`, `BatchSummary`, `STALE_AFTER_DAYS`)
- Test: `tests/services/test_batches.py`

**Interfaces:**
- Produces:
  - `STALE_AFTER_DAYS: int = 14`
  - `@dataclass(frozen=True) AccountFreshness(account: str, institution: str, last_committed_on: date | None, days_since_commit: int | None, data_through: date | None, staged_count: int, is_stale: bool)`
  - `@dataclass(frozen=True) BatchSummary(batch_id: int, account: str, file_name: str, status: str, imported_on: date, decided_on: date | None, data_through: date | None, row_count: int, duplicate_count: int, decision_note: str | None)` with property `new_count -> int`
  - `BatchService(conn).freshness(today: date) -> list[AccountFreshness]`
  - `BatchService(conn).history(status: str | None = None) -> list[BatchSummary]` (raises `ValueError` for a status not in `BATCH_STATUSES`)

- [ ] **Step 1: Write the failing tests** (`pytestmark = pytest.mark.db`). A helper `_import(conn, account, content) -> int` stages a synthetic export via `ImportPipeline`; `_commit_on(conn, batch_id, day)` commits with `accept_warnings=True` then sets `decided_at` to noon local time on `day`.
  - `test_fresh_at_14_days_stale_at_15`: commit on day D; `freshness(D + 14 days)` → `is_stale False, days_since_commit 14`; `D + 15` → `True, 15`.
  - `test_staged_and_rejected_batches_dont_refresh`: account with one staged and one rejected batch only → `is_stale True`, `last_committed_on None`, `days_since_commit None`, `data_through None`, `staged_count 1`.
  - `test_commit_counts_from_decided_at_not_import`: `created_at` 20 days before today, committed today → `days_since_commit 0`.
  - `test_data_through_ignores_uncommitted_batches`: committed batch's max booking date is X; a later staged batch → account `data_through == X`.
  - `test_stale_accounts_first`: never-committed account, then 30 days, then 2 days.
  - `test_no_accounts`: `freshness(...) == []`, `history() == []`.
  - `test_history_newest_first_and_filtered`: three batches → ids descending; `history("staged")` only staged.
  - `test_history_counts_new_rows`: second import of an overlapping export → `new_count == row_count - duplicate_count` and `duplicate_count > 0`.
  - `test_rejected_at_intake_has_no_rows`: a file with an unknown header → in history, `data_through None`, `new_count 0`, `decision_note` starts with `"rejected at intake"`.
  - `test_unknown_status_is_refused`: `pytest.raises(ValueError)` on `history("done")`.

- [ ] **Step 2: Run** `uv run pytest tests/services/test_batches.py -q`. Expected: FAIL on import.
- [ ] **Step 3: Implement** in `services/batches.py`. `freshness`: one grouped query per account
  (last committed `decided_at`, `count` of staged batches) plus one grouped `max(staged_row.booking_date)`
  over committed batches; combine in Python over `AccountService(conn).list_accounts()`-shaped rows
  (include `institution`). Sort key: `(not is_stale, -(days_since_commit if not None else inf))`.
  `history`: one query joining `account`, with `max(booking_date)` and duplicate count from
  `staged_row` via outer-joined subqueries grouped by batch. Timestamps to dates with
  `.astimezone().date()`.
- [ ] **Step 4: Run** the tests, then `make check`. Expected: PASS.
- [ ] **Step 5: Commit** `feat(web): freshness and batch history in BatchService` with `Refs: D-039`.

### Task 2: The thin FastAPI and D-045

**Files:**
- Modify: `pyproject.toml` (group `api = ["fastapi", "uvicorn[standard]"]`, added to `default-groups`; `httpx` in `dev` for `TestClient`), `uv.lock`
- Create: `src/our_pocket/interfaces/api/__init__.py`, `app.py`, `database.py`, `responses.py`, `routes/__init__.py`, `routes/accounts.py`, `routes/batches.py`
- Modify: `tests/repo/test_architecture.py`; `docs/decisions.md` (D-045); `docs/architecture.md` (diagram node, module map, the API rule)
- Test: `tests/interfaces/api/conftest.py`, `tests/interfaces/api/test_routes.py`

**Interfaces:**
- Consumes: Task 1's `BatchService`, `AccountFreshness`, `BatchSummary`.
- Produces:
  - `create_app() -> FastAPI` in `app.py`, routers mounted with `prefix="/api"`
  - `get_connection() -> Iterator[Connection]` in `database.py` (FastAPI dependency; `engine()` cached with `functools.cache` over `our_pocket.db.get_engine`)
  - `AccountFreshnessResponse`, `BatchSummaryResponse` in `responses.py` (`model_config = ConfigDict(from_attributes=True)`; `BatchSummaryResponse` includes `new_count`)
  - `GET /api/accounts/freshness -> list[AccountFreshnessResponse]`, `GET /api/batches?status=<Literal["staged","committed","rejected"]> -> list[BatchSummaryResponse]`

- [ ] **Step 1: Write the failing tests.** `conftest.py`: fixture `client` overriding `get_connection` with the test's `conn` (`app.dependency_overrides`). Tests (db):
  - `test_freshness_shape`: one TR account, one committed batch → JSON keys exactly the `AccountFreshness` fields, dates as ISO strings.
  - `test_batches_shape_and_filter`: keys include `new_count`; `?status=staged` filters.
  - `test_unknown_status_is_422`: `?status=done` → 422.
  - Architecture: add `"interfaces/api": ("our_pocket.etl", "our_pocket.db.schema", "sqlalchemy.sql")` to `FORBIDDEN` (the `Connection` type from `sqlalchemy` stays allowed).
- [ ] **Step 2: Run** `uv run pytest tests/interfaces/api -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the modules above. Routes call `BatchService(conn)`; `freshness` passes `date.today()`.
- [ ] **Step 4: Write D-045** (Chose: a thin FastAPI in `interfaces/api/` over `services/`, local, Vite proxies `/api` in development, served with the built app later; Over: Streamlit for V2 screens, the API reading `etl` directly; Why: the React app is the second client D-032 waited for). Mark D-032's FastAPI line superseded. Update architecture.md.
- [ ] **Step 5: Run** `make check`. Expected: PASS.
- [ ] **Step 6: Commit** `feat(api): a thin FastAPI over services for the React app` with `Refs: D-045`.

### Task 3: The React shell, generated types, frontend checks

**Files:**
- Create: `frontend/` (Vite React-TS template; Tailwind; shadcn/ui init; TanStack Query; `openapi-typescript`; Vitest), `frontend/src/index.css` (design.md tokens, Onest), `frontend/vite.config.ts` (proxy `/api` → `http://localhost:8000`), `frontend/src/api/schema.ts` (generated), `frontend/src/api/client.ts`, `frontend/src/format.ts`, `frontend/src/format.test.ts`, `scripts/dump_openapi.py`
- Modify: `Makefile` (`api-types`, `frontend`, `check`), `.gitignore` (`frontend/node_modules`, `frontend/dist`), `.github/workflows/ci.yml` (`actions/setup-node@v4`, Node 22, npm cache on `frontend/package-lock.json`), `docs/checks.md` (the `frontend` row)

**Interfaces:**
- Consumes: Task 2's `create_app()`.
- Produces:
  - `formatDaysSince(days: number | null): string` → `null` "Never", `0` "Today", `1` "1 day", `n` "n days"
  - `formatDay(iso: string): string` → `"2026-12-08"` "8 Dec"
  - `formatCount(n: number): string` → `1234` "1,234"
  - `fetchFreshness(): Promise<AccountFreshness[]>`, `fetchBatches(status?: BatchStatus): Promise<BatchSummary[]>` in `client.ts`, types taken from `components["schemas"]` in `schema.ts`
  - `make api-types`: `uv run python scripts/dump_openapi.py > frontend/openapi.json && npx openapi-typescript openapi.json -o src/api/schema.ts` (json git-ignored)
  - `make frontend`: `npm ci` (when `package-lock.json` is newer than `node_modules`), `tsc --noEmit`, `eslint .`, `vitest run`, `make api-types` then `git diff --exit-code frontend/src/api/schema.ts`

- [ ] **Step 1: Write** `format.test.ts` with the values above (plus `formatDay("2026-01-31")` → "31 Jan").
- [ ] **Step 2: Run** `npx vitest run` in `frontend/`. Expected: FAIL.
- [ ] **Step 3: Implement** `format.ts`, the client, and the scaffold; generate `schema.ts`.
- [ ] **Step 4: Run** `make check` (now including `frontend`). Expected: PASS.
- [ ] **Step 5: Commit** `feat(web): React shell with generated API types and frontend checks` with `Refs: D-042, D-045`.

### Task 4: The Imports page, `make app`, docs

**Files:**
- Create: `frontend/src/App.tsx` (tab bar: Net worth, Spending, Imports, Review, Categories; only Imports enabled, badge = stale count), `frontend/src/pages/imports/ImportsPage.tsx`, `FreshnessList.tsx`, `BatchList.tsx`, `BatchSheet.tsx`
- Modify: `Makefile` (`app`: uvicorn `--factory --port 8000` and `npm run dev` together, a `trap 'kill 0' INT TERM EXIT`; `streamlit`: the old target), `README.md` (run command), `docs/architecture.md` (frontend line in module map), `PROJECT_PLAN.md` (V2 row: freshness and batch history ✅)

**Interfaces:**
- Consumes: Task 3's client and format helpers.

- [ ] **Step 1: Build the page** as in the approved Imports mockup and design.md: hero (stale count, red when > 0, "stale account(s)"); card "Accounts · today" (dot red/green; name; "Data through 8 Dec" or the institution; "· N to review" in warning colour; right: `formatDaysSince`, "since a commit" or "no commit yet"); "Batches" with status pills All / To review / Committed / Rejected; rows (dot; account; "#id · day · note"; right: new count or "—", "new · committed" etc.); empty list "No batches."; a batch opens a sheet with Status, Reason, Account, Export, Imported, Data through, Rows, New, Already in ledger; a staged batch's sheet ends with "Review in Streamlit". A failed fetch shows one destructive line "Can't reach the API".
- [ ] **Step 2: Run** `make app` against `make demo` data and check the page in the browser: counts match `uv run our-pocket batch show <id>`, pills filter, sheet opens, a stale account shows red.
- [ ] **Step 3: Run** `make check`. Expected: PASS.
- [ ] **Step 4: Commit** `feat(web): Imports screen in React` with `Refs: D-039, D-045`.
