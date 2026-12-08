# Design

Numbers first, words last. Taken from the Hevy app: dense screens, one accent, big values over
small labels. Built with shadcn/ui and Tailwind; charts with Recharts (shadcn charts). Mockups
stay local in `docs/mockups/` ([D-044](decisions.md#d-044-mockups-stay-local)).

## Tokens

Light only. Names follow shadcn's CSS variables, so a mockup's classes carry over.

| Token | Value | Use |
|---|---|---|
| `--background` | `#f3f5f8` | page |
| `--card` | `#ffffff` | cards |
| `--secondary` | `#eef1f5` | pills, rows, inputs |
| `--foreground` | `#12161c` | numbers, names |
| `--muted-foreground` | `#6b7482` | labels, units, secondary values |
| `--primary` | `#2f7cf6` | the one accent: actions, selected pill, the main series |
| `--positive` | `#1f9d55` | done, gains. State only, never decoration |
| `--destructive` | `#d93b30` | errors, losses |
| `--warning` | `#b7791f` | needs checking: a warning, an unsure or missing subcategory |
| `--radius` | `14px` | cards; pills are fully round |

Series in one chart are tints of the accent (100 %, 60 %, 30 %), never new hues.

## Type

One family: [Onest](https://fonts.google.com/specimen/Onest), numbers with `tabular-nums`.

| Role | Size / weight |
|---|---|
| Number, hero | 40px / 700 |
| Number, in a card or row | 18px / 600 |
| Label | 12px / 500, capitals, letter-spacing .06em, muted |
| Text | 15px / 400 |
| Detail under a name or number | 13px / 400, muted |

Amounts in US style: `€1,234.56`, `−€48.37`, `+12.5%`. Raw values from an export stay as read.

## Spacing

4, 8, 12, 16, 24, 32 px. Card padding 16, gap between cards 12, between sections 32.

## Cards

- **Hero:** one big number, a muted phrase, one delta. No title.
- **Stat:** label above, number below. Several in a row, same height.
- **Chart:** pills on top, the chart, nothing else.
- **List:** rows of name + muted detail on the left, number + small delta on the right. No
  column headers unless the numbers need them.
- **Tile:** icon and one word, for navigation.

## Rules

1. At most one sentence of text per card. Labels aren't sentences.
2. One accent. Colour otherwise only means state (positive, destructive).
3. Separate by fill and space, not by borders or lines.
4. A choice is a pill row; the selected pill is filled with the accent.
5. Show the number, not a description of it: "€37,775 net worth", not "Your net worth is…".
6. A row's actions sit behind one handle (≡): tap it for a menu, drag it to move the row. No
   rows of buttons.

## Approved screens

Net worth, Categories, Review (2026-12-06); Spending, Imports (2026-12-08). A new screen is
built to these before it is reviewed.

## Corrections

A fix asked for twice becomes a rule here.

- Light theme, not dark.
- Row actions go in a menu behind a handle (rule 6), not as buttons on every row.
- Numbers come in two sizes only: hero and everything else (cards and list rows alike).
- A delta names its start ("since Dec 2025"), not a length that can go stale when a month is picked.
- When one part of a screen shows a picked month, the parts that don't say "today".
- Invented data adds up: account totals equal the net worth.
- Amounts in US style (dot for decimals, comma for thousands), not German.
- A button that changes state must change what the row shows ("Warning accepted · Undo").
