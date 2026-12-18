# Glossary

One word per idea, on screen, in docs and in code. A new idea gets a line here before it gets
code ([D-040](decisions.md#d-040-one-glossary-parser-batch-and-schema)).

## Import

| Term | Means | In code |
|---|---|---|
| export | The file a bank or broker gives us | `RawFile`; on disk in `data/raw/` |
| format | A file type: CSV. Not an export's columns; that is its schema | `extract/` |
| schema | One export's column layout, at a version. Our tables are the *database schema* (`db/schema.py`); `raw`, `staging`, `core` are *Postgres schemas*: always spelled out | `schema_id`, `schema_version` |
| header fingerprint | Hash of the header that identifies a schema | `header_fingerprint` |
| parser | Reads one schema into typed rows and flags | `Parser`, `parse/`, `parser_version` |
| import | Verb only: run an export through the pipeline into a new batch | `ImportPipeline`, CLI `import` |
| batch | One export imported into one account | `import_batch`, `BatchStore` |
| stage | Store a batch's rows and flags without touching the ledger | `BatchStore.stage`, status `staged` |
| commit / reject | End a batch's review: its new rows enter the ledger, or none do | statuses `committed`, `rejected` |
| reject at intake | Refuse a file before parsing (unknown schema, wrong institution) | `reject_at_intake` |
| review | Looking at a staged batch's new rows, their flags and subcategories, before committing or rejecting it; subcategories picked there are confirmed on commit ([D-053](decisions.md#d-053-review-keeps-picks-on-screen-and-sends-them-with-the-commit-one-counterparty-in-ten-blind)) | `ReviewService`, Review screen; `batch show` |
| pick | A subcategory chosen in Review: on a staged row, confirmed on commit; in the backlog, confirmed at once | `RowPick`, `ConfirmationRow` |
| backlog | Committed entries no member has confirmed, by month and counterparty; Review's second mode ([D-054](decisions.md#d-054-the-backlog-committed-entries-confirmed-a-counterparty-at-a-time-at-once)). A month shows them as To check, Looks right and Done ([D-055](decisions.md#d-055-a-backlog-month-in-three-sections-to-check-looks-right-done)) | `BacklogService`, `entrySection` |
| shown blind | A counterparty whose suggestions Review hides in one batch or month, about one in ten, so picks on it are blind | `is_shown_blind` |
| flag | Something about a row or file that can't be trusted as read: code, severity, message | `Flag`, `import_flag` |
| severity | `error` blocks the commit, `warning` needs accepting, `info` is audit trail | `FLAG_SEVERITIES` |
| duplicate | A row already in the ledger; skipped on commit | `duplicate_of`, flag `already_in_ledger` |
| external id | A row's id at the source, unique per account | `external_id` |
| data through | The latest booking date in a batch's rows; for an account, in its committed batches | `data_through` |
| freshness | Per account: days since its last committed batch, data through, batches to review | `AccountFreshness`, `BatchService.freshness` |
| stale | An account with no committed batch in the last 14 days ([D-039](decisions.md#d-039-an-account-is-stale-after-14-days-shown-in-the-app-only)) | `is_stale`, `STALE_AFTER_DAYS` |
| batch history | Every batch of the household, whatever its status | `BatchService.history`, Imports page |

## Ledger

| Term | Means | In code |
|---|---|---|
| raw row → staged row → ledger entry | One row in each layer: as read, as parsed, as committed | `raw_row`, `staged_row` (`ParsedRow` before it is stored), `ledger_entry` |
| entry | What a person sees: one booking, in any layer. Not "transaction" | — |
| account | One account at one institution; each N26 space is one | `account` |
| institution | Trade Republic, N26 | `Institution`, `institution` |
| space | An N26 sub-account, named in the export's `Account Name` | `export_account_name` |
| household, member | The people sharing the ledger; every member sees every account | `household`, `person` |
| owner, joint | The member an account belongs to; joint: no owner | `owner_person_id` NULL |
| entry type | Our type, the same for every institution | `entry_type`, `ENTRY_TYPES` |
| source type | The export's own type, kept beside it | `source_type` |
| space transfer | Money moved between two N26 spaces: not income or spending | `space_transfer_in`, `_out` |
| counterparty | The other side of a payment (N26 calls it "partner") | `counterparty_name`, `_iban` |
| cash effect | The entry's net change to the account's cash | `cash_effect` |
| unverified | A source type whose cash meaning isn't settled; its cash effect is NULL | flag `cash_semantics_unverified` |
| position | Shares of one ISIN held in one account | `positions` |
| asset class | Stock, ETF, …, as the export names it | `asset_class` |
| at cost / at market | A position valued at what was paid (average cost), or at today's price | `CostBasis` |
| balance | Cash in one account | `CashBalance` |
| net worth | Cash plus positions, across accounts | Net worth screen, `/api/accounts/net-worth` |
| month end | Cash and positions at cost at the end of a month; for the current month, today | `LedgerService.month_ends` |
| snapshot | Cash and positions as an app shows them, typed in by hand | `AppSnapshot` |
| reconciliation | The ledger checked against a snapshot | `ReconciliationService` |

## Categories

| Term | Means | In code |
|---|---|---|
| category | A group of subcategories (Food, Housing…), from a list we manage. Follows from the subcategory; never set on an entry | `category`, `CategoryService` |
| in spending | Whether spending counts a category's entries; Income, Transfers and Investments aren't (D-041) | `category.in_spending` |
| merge | Fold one subcategory into another: its confirmations, rules and entry types move there, then it is removed ([D-058](decisions.md#d-058-members-edit-the-category-list-a-merge-or-removal-takes-entries-along)) | `remove_subcategory(…, move_to=)` |
| remove | Take a subcategory off the list; its entries go to another subcategory, or uncategorised (U17). A category is removed with its subcategories moved to another | `remove_subcategory`, `remove_category` |
| subcategory | What an entry is set to (Food › Groceries). Names are unique in a household; a typed name becomes its id at the edge (D-052). No subcategory: uncategorised | `subcategory` |
| confirm | A member sets an entry's subcategory, e.g. "Frischmarkt, 12 Nov" → Groceries. Not "label" | `ConfirmationService.confirm`, `confirmation` |
| blind | A confirmation made with no suggestion on screen, e.g. a row in a CSV exported without suggestions | `confirmation.blind` |
| gold set | The blind confirmations: the answers the benchmark scores against | `ConfirmationService.confirmed(blind=True)` |
| suggestion | A subcategory offered for an unconfirmed entry, with its source and confidence, e.g. Groceries · rule · high | `Suggestion`, `SuggestionService` |
| source | Where a suggestion came from: `type`, `rule` or `memory` (later `llm`, `knn`), tried in that order | `Suggestion.source` |
| type suggestion | A subcategory that follows from the entry type alone, e.g. `space_transfer_out` → Transfers › Between own accounts / spaces; `buy` → Investments › Buy; `tax` → Admin & fees › Taxes (D-057) | `type_subcategory`, seeded from `TYPE_SUBCATEGORIES` (D-058) |
| rule | A word → a subcategory that a member accepted, e.g. `frischmarkt` → Groceries; it suggests for every unconfirmed entry whose counterparty name or payment reference contains the word | `category_rule`, `RuleService` |
| rule proposal | A rule the app offers from confirmed entries, e.g. "frischmarkt → Groceries · 32 of 33"; applied only once accepted | `RuleProposal`, `propose_rules` |
| counterparty memory | Suggests the subcategory most often confirmed for the same counterparty name (case ignored), e.g. "Stadtwerke Nord" confirmed 12 of 12 as Utilities → Utilities, high. "Stadtwerke Nord GmbH" is another name | `CounterpartyMemory` |
| mixed | A counterparty a member marked as paying for different things, e.g. PayPal: the merchant is only in the payment reference, so memory never suggests for it and nothing suggests above middle; each entry is picked ([D-056](decisions.md#d-056-a-member-marks-a-counterparty-mixed-its-entries-are-never-green)). Was "intermediary" | `mixed_counterparty`, `MixedCounterpartyService`; `CounterpartyMemory.looks_mixed` when picks disagree |
| baseline | The classical suggester: a type suggestion, else a rule, else counterparty memory. The LLM and kNN are the other suggesters it is compared with | `categorisation/baseline.py`, `suggest` |
| payment reference | The free text that comes with a payment, e.g. "1043… Vodafone GmbH" on a PayPal entry (N26 "Payment Reference") | `description` |
| confidence | How sure a suggestion is: high, middle or low, whatever its source. High counts as looks right; low counts as no suggestion ([D-043](decisions.md#d-043-the-llm-rates-each-suggestion-high-middle-or-low-spending-counts-suggestions), D-051) | `Suggestion.confidence` |
| unreviewed | An entry whose category no member has confirmed, e.g. committed in bulk. Not "unverified", which is about cash | no `confirmation` row |

## Planned (V2)

| Term | Means |
|---|---|
| correction | A changed field, stored with the original value, who and when |
