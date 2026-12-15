# Categories and the classical baseline

*2026-12-10 · stories U11, U14–U16, U21, new U24 · decisions D-041, D-043, new D-049–D-051*

## Why

V2's payoff is a benchmark of when an LLM categorises better than rules, and at what cost (U21).
That needs three things first: categories an entry can be set to (D-041), entries a member has
confirmed to score against, and a classical method for the LLM to beat. This branch builds
those. The LLM, kNN and the benchmark itself come next, on top of the methods here.

## The evaluation this serves

One evaluation, a **learning curve**:

- **x:** how many confirmed entries a method has learned from (or months of history).
  **y:** accuracy on the gold set booked after them. One line per method.
- **Time split:** to score month M, a method learns only from entries *booked* before M. The
  booking date counts, not when an entry was confirmed: years of history get confirmed in a few
  sittings, so the click date says nothing about what was knowable in M.
- **Gold set:** entries confirmed **blind**, without a suggestion on screen. Only these are
  trusted as answers; a confirmation made while looking at a suggestion is biased toward it.
- **Slices:** intermediary entries (below) are reported on their own: that's where counterparty
  memory fails and the LLM and kNN should win. Entries whose subcategory follows from the entry
  type are left out: every method gets them right for free.
- **Expected shape:** memory starts near zero and rises; the LLM stays roughly flat. Where the
  lines cross is the result.

## Goals

- **Categories (D-041):** `category` and `subcategory` tables, seeded with D-041's starter list.
- **Confirmation:** a member sets an entry's subcategory; each confirmation records whether it was
  blind.
- **The classical baseline (D-049):** every suggestion comes from one of
  1. the entry type (space transfers, buys, sells, dividends, interest),
  2. an accepted **rule**: a word in the counterparty name or payment reference → a subcategory,
     proposed by the app from confirmed entries,
  3. **counterparty memory**: the subcategory most often confirmed for the exact counterparty name.
  
  No rule is written by hand.
- **Rule proposals on an entry (U24):** confirming an entry can propose a rule from that entry's
  words; accepting it turns the matching unconfirmed entries green.
- **Confidence (D-051):** every suggestion is high, middle or low, as the LLM's will be (D-043).
- **Service methods** for all of it, and a CLI to confirm the history in bulk.
- **Pure suggesters** the benchmark can rebuild for any month from entries booked before it.

## Non-goals

- The LLM, kNN, BM25, and the benchmark runner and its curve: next branch.
- React screens and API routes for Review and Categories. This spec says what they need
  (Frontend, below) so the mockups can be updated; they're built later.
- Spending by category (U14), and managing categories: rename, move, merge, remove (U15, U17).
- Intermediary rows in the synthetic N26 generator: next branch, with the benchmark.
- Cleaning counterparty names. Rules on single words cover what cleaning would.

## Anti-goals

- **Hand-written rules.** A rule written from what a member knows isn't counted on the x-axis, so
  the classical line would start above zero, and the crossing point would measure the rules
  written rather than the learning.
- **Suggestions counted as confirmations.** An entry turned green by a rule is still a
  suggestion. If rule results became confirmations, rules would learn from their own output and
  the benchmark would score it as accuracy.
- **Overwriting a confirmed entry.** Rules and memory only ever suggest for unconfirmed entries.
- Real merchant names, amounts or counts in committed files (CLAUDE.md).

## Approaches considered

Where suggestions come from:

| Approach | Trade-off | |
|---|---|---|
| **Rules mined from confirmed entries, accepted by a member; then exact counterparty memory** | No rules to write; the miner finds the word that covers every branch name, and the word in the payment reference for intermediaries; one accept turns many entries green | **chosen** |
| Counterparty memory alone | Simplest; misses every new branch name and every intermediary | rejected: too weak to be a fair baseline |
| Hand-written rules, then memory | Strong on day one | rejected: see anti-goals |
| Cleaning names (drop GmbH, branch suffixes, store numbers) before memory | One key per merchant | rejected for now: rule words do this without a list of patterns to keep up to date |

How the history gets confirmed now, before the Review screen exists:

| Approach | Trade-off | |
|---|---|---|
| **CSV round trip:** export unconfirmed entries, fill a column in a spreadsheet, import it back | Fastest for thousands of rows (sort by counterparty, fill down); blind by default | **chosen** |
| An interactive CLI, one entry per prompt | No file on disk; slow for a backfill, and hard to test | rejected |

## Glossary first

Added to [glossary.md](../../glossary.md) before code; category, subcategory, confidence and
unreviewed move from Planned into a new **Categories** section.

| Term | Means | In code |
|---|---|---|
| confirm | A member sets an entry's subcategory, e.g. "Frischmarkt, 12 Nov" → Groceries. Not "label" | `ConfirmationService.confirm`, `confirmation` |
| blind | A confirmation made with no suggestion on screen, e.g. a row in a CSV exported without suggestions | `confirmation.blind` |
| gold set | The blind confirmations: the answers the benchmark scores against | `ConfirmationService.confirmed(blind=True)` |
| suggestion | A subcategory offered for an unconfirmed entry, with its source and confidence, e.g. Groceries · rule · high | `Suggestion`, `SuggestionService` |
| source | Where a suggestion came from: `type`, `rule` or `memory` (later `llm`, `knn`), tried in that order | `Suggestion.source` |
| type suggestion | A subcategory that follows from the entry type alone, e.g. `space_transfer_out` → Transfers › Between own accounts / spaces; `buy` → Investments › Buy | `TYPE_SUBCATEGORIES` |
| rule | A word → a subcategory that a member accepted, e.g. `frischmarkt` → Groceries; it suggests for every unconfirmed entry whose counterparty name or payment reference contains the word | `category_rule`, `RuleService` |
| rule proposal | A rule the app offers from confirmed entries, e.g. "frischmarkt → Groceries · 32 of 33"; applied only once accepted | `RuleProposal`, `propose_rules` |
| counterparty memory | Suggests the subcategory most often confirmed for the same counterparty name (case ignored), e.g. "Stadtwerke Nord" confirmed 12 of 12 as Utilities → Utilities, high. "Stadtwerke Nord GmbH" is another name | `CounterpartyMemory` |
| intermediary | A counterparty that stands for many merchants, e.g. PayPal; its memory is low, and the merchant is only in the payment reference | `CounterpartyMemory.is_intermediary` |
| baseline | The classical suggester: a type suggestion, else a rule, else counterparty memory. The LLM and kNN are the other suggesters it is compared with | `categorisation/baseline.py`, `suggest` |
| payment reference | The free text that comes with a payment, e.g. "1043… Vodafone GmbH" on a PayPal entry (N26 "Payment Reference") | `description` |

## Design

### Database: migration 0005, all in `core`

| Table | Columns | Constraints |
|---|---|---|
| `category` | `id`, `household_id`, `name`, `position`, `created_at` | unique (`household_id`, `name`) |
| `subcategory` | `id`, `household_id`, `category_id`, `name`, `position`, `created_at` | unique (`household_id`, `name`): a subcategory is found by its name alone; FK to `category` |
| `confirmation` | `id`, `ledger_entry_id`, `subcategory_id`, `blind`, `confirmed_by` (person, NULL for now), `confirmed_at` | unique `ledger_entry_id`; FKs restrict delete |
| `category_rule` | `id`, `household_id`, `word`, `subcategory_id` (NULL when rejected), `status` (`accepted`, `rejected`), `decided_at` | unique (`household_id`, `word`); CHECK on `status` |

- One confirmation per entry. Confirming again replaces subcategory, `blind` and `confirmed_at`:
  a later confirmation with a suggestion on screen makes the entry non-blind.
- A rejected rule is kept so the same word isn't proposed again.
- Constraint names explicit and passed through `op.f()` (CLAUDE.md).
- No stored suggestions: they're computed on read from confirmations and rules (D-032, no stored
  aggregates), which is what lets an accepted rule turn entries green at once.
- The starter list is **not** in the migration: households may not exist yet. It's seeded by
  `CategoryService.add_starter_list`, which skips names that exist.

### Pure suggesters: no database, rebuilt per month by the benchmark

Everything for categorisation lives in `services/categorisation/`, grouped by feature: five pure
modules (`models`, `entry_words`, `counterparty_memory`, `rule_proposals`, `baseline`) and four
services over the database (`categories`, `confirmations`, `rules`, `suggestions`). An
import-linter contract keeps the five pure: they may not import `sqlalchemy` or `our_pocket.db`.

`services/categorisation/models.py` holds the values they share: `Entry` (`entry_id`, `booking_date`,
`entry_type`, `counterparty_name`, `description`), `ConfirmedEntry` (an `Entry` plus
`subcategory` name and `blind`), `Suggestion`, `Confidence` (`"high" | "middle" | "low"`) and
`Source` (`"type" | "rule" | "memory"`). Subcategories are passed by name, unique per household.
The benchmark filters `ConfirmedEntry`s by booking date before building anything.

`services/categorisation/entry_words.py`
- `words(counterparty_name, description) -> frozenset[str]`: lowercased, split on anything not a
  letter or digit, keeping words of 3+ characters that contain a letter. Ids and amounts in the
  payment reference fall out as digits or as words too rare to mine.

`services/categorisation/counterparty_memory.py`, `CounterpartyMemory.learn(confirmed)`
- Key: the counterparty name, case ignored and runs of spaces made one ("STADTWERKE  NORD" =
  "Stadtwerke Nord"); nothing else is cleaned. Empty names aren't learned.
- `suggest(counterparty_name) -> Suggestion | None`: the most frequent subcategory, with
  confidence:
  - **high:** 2+ confirmations and 90%+ of them in that subcategory;
  - **middle:** exactly one confirmation;
  - **low:** under 90% in one subcategory. Low counts as no suggestion (D-043).
- `is_intermediary(counterparty_name)`: 2+ confirmations and low. Defines the benchmark slice.

`services/categorisation/rule_proposals.py`
- `propose_rules(confirmed, decided_words, *, min_entries=5, min_share=0.9) -> list[RuleProposal]`:
  for every word, the confirmed entries containing it; propose word → subcategory when the word is
  in `min_entries`+ of them and `min_share`+ of those share one subcategory, and the word isn't
  already accepted or rejected. `RuleProposal`: `word`, `subcategory`, `supporting` (entries in
  that subcategory), `containing` (entries with the word). Sorted by `supporting`, most first.
- A word shared by many merchants (`gmbh`, `paypal`) fails `min_share`, so it's never proposed.
- Thresholds are constants beside the function; the benchmark may sweep them.

`services/categorisation/baseline.py`: the classical baseline, beside the LLM and kNN suggesters to come
- `TYPE_SUBCATEGORIES`: `space_transfer_in`, `space_transfer_out` → Transfers › Between own
  accounts / spaces; `buy` → Investments › Buy; `sell` → Investments › Sell; `dividend` →
  Income › Dividends; `interest` → Income › Interest. Dividends and interest go beyond D-041's
  Transfers and Investments: their entry type says what they are, so nothing needs learning.
- `suggest(entry, rules, memory) -> Suggestion | None`, the first that answers:
  1. entry type in `TYPE_SUBCATEGORIES`: source `type`, high;
  2. accepted rules whose word is in the entry's words: source `rule`, high; if matching rules
     disagree, middle, with the rule backed by more confirmed entries;
  3. counterparty memory, as above: source `memory`.
- `Suggestion`: `subcategory`, `source`, `confidence`, `reason` (`"rule: frischmarkt"`,
  `"memory: 12 of 12"`, `"type: buy"`), for the screen to say why.

The benchmark applies the same `suggest` with rules taken from `propose_rules` as if each were
accepted, so no member's accept or reject counts on the curve.

### Services over the database

| Module | Class and methods |
|---|---|
| `services/categorisation/categories.py` | `CategoryService`: `add_starter_list(household)`, `tree() -> list[CategoryNode]` (categories in `position` order, each with its subcategories), `subcategory(name)` (raises `SubcategoryNotFound`). `STARTER_LIST` is D-041's table |
| `services/categorisation/confirmations.py` | `ConfirmationService`: `confirm(entry_id, subcategory, *, blind) -> list[RuleProposal]` (the proposals whose word is in this entry), `confirm_many(rows, *, blind)` (one transaction; any unknown entry id or subcategory refuses all, naming each row), `confirmed(*, booked_before=None, blind=None) -> list[ConfirmedEntry]`, `unconfirmed(*, booked_from=None, booked_to=None)` (entries with no confirmation and no `type` suggestion, oldest first) |
| `services/categorisation/rules.py` | `RuleService`: `proposals() -> list[RuleProposal]`, `accept(word, subcategory) -> int` (unconfirmed entries it now suggests for), `reject(word)`, `remove(word)`, `accepted() -> list[Rule]` |
| `services/categorisation/suggestions.py` | `SuggestionService`: `suggestions(entry_ids) -> dict[int, Suggestion \| None]`, building memory and rules once per call from current confirmations and accepted rules |

`LedgerService` stays read-only (it's the agent's surface); writes live in the new services.
All of them read `ledger_entry`, never staging, so nothing unreviewed by import is categorised.

### CLI

```text
our-pocket categories seed                 add the starter list (D-041)
our-pocket categories show                 the tree, with confirmed entries per subcategory
our-pocket confirm export FILE [--from 2025-01] [--to 2025-06] [--with-suggestions]
our-pocket confirm import FILE             confirm every row with a subcategory filled in
our-pocket rules proposals | accept WORD SUBCATEGORY | reject WORD | remove WORD | list
```

- **Export** writes unconfirmed entries: `entry_id`, `booking_date`, `account`, `amount`,
  `counterparty_name`, `payment_reference`, `subcategory` (empty), and `suggestion` only with
  `--with-suggestions`.
- **Import** confirms rows whose `subcategory` is filled, skips empty ones, and sets
  `blind` = the file has no `suggestion` column. Afterwards it prints the rule proposals.
- Files go under `data/` (git-ignored); the real-data guard already blocks a CSV elsewhere.

### Frontend: what the screens need (mockups to update, built later)

**Review** ([review.html], approved 2026-12-06): its `how` values change.

| Source | Shows | Colour |
|---|---|---|
| `type` | "From entry type" | green |
| `rule` | "Rule: frischmarkt" | green |
| `memory`, high | "Confirmed 12 of 12 before" | green |
| `memory`, middle | "Confirmed once before" | yellow, to check |
| `llm` high / middle (later) | as D-043 | green / yellow |
| none, or low | "Pick a subcategory" | yellow |
| confirmed | "You" | green |

- The mockup's `rule` meant "confirmed before"; that is `memory` now, and `rule` means an accepted
  rule.
- **Gold sample:** about one in ten entries is shown **blind**: no suggestion, a small "test"
  marker, picked by a stable hash of the entry id so it doesn't change on reload. Without these
  the gold set stops growing once the history is confirmed.
- **Rule proposal on the entry (U24):** after a confirm, if a word in that entry has a proposal,
  one line appears under the row: "frischmarkt → Groceries · 32 of 33 · 6 more turn green", with
  one action, **Add rule**, and dismiss. Adding it turns those rows green in place (design.md: a
  button that changes state changes what the rows show).
- An entry's sheet says why it has its suggestion (`Suggestion.reason`).

**Categories** ([categories.html]): each subcategory row opens a sheet listing its rules (word,
entries it matches) with remove behind the row handle (design.md rule 6). Counts are confirmed
entries.

**Spending** (U14): unchanged; it counts suggestions per D-043, now from any source.

### Tests (by the risk they guard)

- `entry_words`: digits-only and short words dropped; case folded. Guards rules on ids.
- `counterparty_memory`: high, middle, low at the thresholds; an intermediary is low and gets no
  suggestion; different spellings are different keys. Guards PayPal rows going in confidently.
- `rule_proposals`: proposed at 5 of 5, not at 4; not at 89% share; a word shared across
  subcategories never proposed; decided words not proposed again.
- `baseline`: type before rule before memory; a confirmed entry is never re-suggested;
  disagreeing rules give middle.
- **Time split:** memory and rules built from `confirmed(booked_before=M)` never see an entry
  booked in M, even when it was confirmed first. Guards a leaky benchmark.
- `confirmations` (db): re-confirming replaces and updates `blind`; `confirm_many` refuses a whole
  file with one bad subcategory and confirms nothing; accepting a rule never changes a confirmed
  entry.
- Migration round trip in `make migrations`.
- CLI (db): export without suggestions → import sets `blind`; with them → not blind.

### Docs in the same change

- decisions.md: **D-049** classical baseline: rules mined from confirmed entries, then exact
  counterparty memory, none written by hand. **D-050** one evaluation: a learning curve, time
  split by booking date, the gold set of blind confirmations, intermediaries as a slice.
  **D-051** confidence for every source; suggestions computed on read and never counted as
  confirmations. (Numbers assume net-worth-react's D-047, D-048 merge first.)
- glossary.md (above); architecture.md: the new services in the diagram and module map;
  PROJECT_PLAN.md: U24, V2 row; design.md unchanged until the mockups are redone.

## Left to the builder

- Ordering within `tree()` beyond `position`; the CSV's encoding and delimiter (match the
  exports: UTF-8, comma).
- How `categories show` prints.

## Calls made without asking (check these)

1. The CSV round trip for the backfill, rather than an interactive CLI.
2. Memory with one confirmation is middle (yellow), not high.
3. A buy always suggests Investments › Buy: the Trade Republic export has one `BUY` type, so a
   savings-plan buy can't be told apart. A member can still confirm one as Savings plan.
4. One blind entry in ten in Review, by hash.

[review.html]: ../../mockups/review.html
[categories.html]: ../../mockups/categories.html
