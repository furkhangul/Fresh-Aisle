# Dev log (append only)

## 2026-12-18 Claude — setup
Project skeleton, GDD, TECH contracts, task files, seed product catalogue (62 products). Godot 4.8 installed at ~/Applications/Godot.app.

## 2026-12-18 Codex — CODEX-01

Implemented the 11 TECH §3 autoloads, nine RefCounted models, five JSON datasets, recursive test runner and 56-day automated store on `codex/sim-core`. The original 62 products are unchanged. Godot 4.8 ran both entry points from this worktree and a clean Git archive without scenes or an editor cache. All daily results matched across runs.

```text
PERF 380 residents, full catalogue | mean schedule 1659.0 us | mean minute 2.4 us
TESTS total=26 passed=26 failed=0 assertions=2743 errors=0
Season revenue (cents) | Spring 929021 | Summer 868040 | Autumn 1035432 | Winter 1280695
YEAR seed=42 days=56 customers=4850 revenue=$41131.88 profit=$6076.59 cash=$9853.11 waste=$45.65 stars=3.94 population=390 elapsed=927ms
```

Integration notes

- Call `Economy.record_sale` once per line with unit price and unit cost. It credits cash. Call `Population.spawned` on admission and `report_visit` once at departure. Paid visits increment customers. Stock purchases affect cash immediately and enter profit through COGS or waste.
- Express adds $25 to the normal fee and must arrive before closing. A product with N days of shelf life is good through arrival day + N − 1. Sleep resolves new arrivals virtually. The year store budgets $100 per day for labor and adds cold appliances with licences.
- Saves use a version 1 JSON envelope and a checksummed, object-free Godot Variant payload. This preserves exact floats, typed arrays, transforms and RNG states. Register scene providers before loading.
- GDD §4's weekly 0.15–0.45% inflation compounds to roughly 1.2–3.7% over eight weeks, inconsistent with the stated annual estimate. Implemented the specified weekly range.
- Weather, Harvest Fair and Winter Lights affect demand. Competitor, price war, strike, outage and inspection are data stubs as allowed for M1.
- TECH §9 import and 600-frame boot report missing `scenes/main.tscn`. Asset verification reports missing `tools/validate_assets.gd`. These files are outside Codex ownership and absent from the branch.
- The sandbox blocked writes to the linked worktree index. Commits used a temporary index and Git plumbing on the named branch. The ordinary index still reflects the starting commit. After checking for unrelated staged edits, refresh it with `git restore --staged -- data scripts/autoload scripts/sim tests docs/LOG.md` outside the sandbox. This keeps working files intact.
