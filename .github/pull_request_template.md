## What

<!-- One or two sentences: what this changes, for whom. -->

## Why

<!-- The problem, and the decision behind the fix (link D-NNN in docs/decisions.md). -->

## Review map

<!-- A mermaid flowchart of the files touched and what calls what (green: new, orange: changed, red: deleted),
plus a sequence diagram for the main flow when there is one. -->

## How to check

<!-- Commands or pages a reviewer runs; what they should see. -->

### Tests

<!-- Not every test: the few that pin the new behaviour, each with the bug it would catch.
Then what isn't tested, and why (checked by hand, left for later). -->

- [ ] `make check` passes
- [ ] Docs describing the changed code are updated
- [ ] No real names, amounts or export file names (see CLAUDE.md, Privacy)
- [ ] The title reads `type(scope): description`: "Squash and merge" makes it the commit on main
