# Net worth screen in React, and Streamlit retired

*2026-12-10 · stories U7, U9 · decisions D-031, D-042, D-045, new D-047, D-048*

## Why

The Balances chart is the last reason to run the Streamlit app next to the React one. Porting it
to the approved Net worth screen leaves one app, one look (D-042) and one way the data is read
(services → API → React). Review stays out of React for now: the Streamlit page can't correct an
entry, so porting it would be throwaway work before U11; the CLI already applies the same rules.

## Goals

- **Net worth screen**, built to the Net worth mockup with the changes settled on 2026-12-09
  (`docs/mockups/net-worth-history.html`, options A + 1):
  - hero: net worth today, or at the end of a picked month; the change since the month before;
  - monthly stacked bars, Cash then each asset class at cost, every month since the first entry;
    the chart opens at the latest month and scrolls left for older ones, the axis fixed;
  - tapping a bar picks that month (hero and cards follow); tapping it again un-picks;
  - a pill row *All accounts · <each account>* filters everything to one account; tapping a row of
    the Accounts list does the same;
  - one card per stack part (Cash, Stocks, ETFs, …): value and share of the total;
  - Positions · at cost · today, Accounts · today;
  - a line saying positions are at cost and market value comes with daily prices.
- The Net worth tab is live and the default; Imports stays reachable.
- **Streamlit retired:** `interfaces/web/`, its tests, `.streamlit/`, `make streamlit`, the `ui`
  dependency group. The Imports sheet's "Review in Streamlit" points at the CLI instead.

## Non-goals

- At market (U19): needs daily prices. No toggle, no gains.
- Review in React (U11). Until then `our-pocket batch show / commit / reject`.
- An institution scope (Streamlit had "N26: all accounts"): one pill per account is enough for a
  household; add it when accounts outgrow a pill row.
- Stacking bars by account (option 2 of the mockup): loses the asset split.
- Joint marker on accounts ("N26 · joint"): `Account` doesn't carry the owner yet.

## Anti-goals

- Month-end balances, cost basis or totals computed in React. React orders, labels and draws.
- A chart that disagrees with the hero: both read the same month-end points.
- Real names or amounts in committed files.

## Approaches considered

History of older months (decided with the mockup, 2026-12-09):

| Approach | Trade-off | |
|---|---|---|
| **A · Scroll left**, fixed bar width, opens at today | All history, no extra control; on a wide screen most of it fits anyway | **chosen** |
| B · 1Y / 3Y / All pills | Another pill row; "All" makes bars thin as years add up | rejected |
| C · Year by year pager | Can't see a trend across a year boundary | rejected |

Account breakdown: **1 · filter to one account** (chosen) over 2 · stack by account (loses the
asset split; past four accounts the tints blur).

Drawing the bars: **Recharts** as D-042 says (`stackOffset="sign"` stacks negative cash below
zero), one narrow chart for the fixed axis and one wide chart in a scroll box, both on the same
domain; over a hand-drawn SVG (the mockup's), which would need its own stacking and negatives.

Money in JSON: **floats** in the responses; sums and cost basis stay `Decimal` in services. Over
strings (exact, but every screen would parse them). The screen rounds to whole euros anyway.

## Glossary first

| Term | Means | In code |
|---|---|---|
| month end | An account's or the household's cash and positions at cost at the end of a month; for the current month, today | `LedgerService.month_ends`, `/api/ledger/month-ends` |

"net worth" changes its *In code* column from Balances page "Total" to `/api/accounts/net-worth`,
Net worth screen. "review" points at `batch show` and the planned Review screen.

## Design

### Services: `services/ledger.py`

- `month_ends(account_id=None, through: date) -> list[HistoryPoint]`: one point per calendar
  month from the first entry's month through `through`'s month. Each point is the latest
  `history()` point on or before the month's last day (or `through`), dated that day. A month
  without entries repeats the previous end. Empty ledger (or scope): `[]`. Raises `MissingBuys`.
- `positions_at_cost(account_id=None) -> list[PositionAtCost]`: shares still held per ISIN,
  summed over the accounts in scope, each account's cost by average cost (D-031) as in
  `history()`. `PositionAtCost(isin, instrument_name, asset_class, quantity, cost)`, cost
  descending. A position bought at no cost is listed with cost 0. Raises `MissingBuys`.
- `net_worth_by_account() -> list[AccountNetWorth]`: per account, `account_id`, `account`, `institution`, `cash`,
  `positions_at_cost` (from its latest `history()` point; zeros with no entries), and `total`;
  ordered by name. Raises `MissingBuys`.
- `CostBasis.holdings()`: quantity and cost per key, so positions use the same arithmetic.

### API: `interfaces/api/`

| Route | Returns |
|---|---|
| `GET /api/ledger/month-ends?account_id=` | `[{month: "2026-12", cash, positions_by_asset_class: {class: cost}, total}]` |
| `GET /api/ledger/positions?account_id=` | `[{isin, instrument_name, asset_class, quantity, cost}]` |
| `GET /api/accounts/net-worth` | `[{account_id, account, institution, cash, positions_at_cost, total}]` |

An unknown `account_id` is 404; `MissingBuys` is 409 with its message (Streamlit showed it the same
way). `through` is today.

### Frontend: `frontend/src/pages/networth/`

- `NetWorthPage.tsx`: the screen; scope and picked month are state. Loading shows "–" in the hero;
  an API error shows its detail line; an empty ledger says "No committed entries yet".
- `MonthBars.tsx`: the two Recharts charts; a ResizeObserver keeps the scroll at the latest month
  until someone scrolls (the layout settles after mount). Bar width 30 px; when all months fit,
  bars share the width.
- `monthEnds.ts` (tested): stack parts in order (Cash, Stocks, ETFs, others A–Z, Unclassified
  last), their labels and tints (fixed per part, so a part keeps its tint in every scope). The
  hero's delta counts from the month before the shown one.
- `App.tsx`: tabs switch by URL hash (`#/imports`); Net worth is the default.
- Formatting in `format.ts`: whole euros (`€35,694`, `−€48`, `+€4,582`).

### Streamlit retired

Deleted: `src/our_pocket/interfaces/web/`, `tests/interfaces/web/`, `.streamlit/`, `make
streamlit`, the `ui` group (and `uv.lock` refreshed). Docs updated: README, architecture.md,
PROJECT_PLAN V1 item 6, glossary, D-032 and D-042 notes, design.md approved screens unchanged.
The batch sheet's footer reads `our-pocket batch show <id>`.

## Left to the builder

Component split inside `pages/networth/`, Recharts details, test names.
