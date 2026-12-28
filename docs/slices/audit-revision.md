# Audit revision and rerun conditions · December 28, 2026

Status is local engineering verification. Original PRD acceptance, historical observations and sign-offs stay with their original revisions. There is no new census.

## Rerun conditions

The public repository does not contain the required historical capture. A rolling summary cannot recreate a series of 47 complete buckets. Recover the original capture and its independent source digest, and identify the original hour check at blocks 53,073,727–53,075,526. Do not use a candidate file's own new hash as proof of its origin. A SHA-256 match only establishes byte identity against a trusted reference.

Follow the README in two clean checkouts with separate caches and database paths. Keep one writer per output directory. The Base node must support historical logs, receipts, nonces and the 24-hour return tail. Use only keyless public sources. Compare waterfall, reconciliation, sensitivity, examples and diagnostics by relative path and hash. The manifest includes execution time and a database file digest. Neither is a canonical comparison across clean runs. The original pinned hashes remain historical targets. Investigate differences before release.

The command checks the capture before opening a node connection. SQLite resume requires the same input, facilitator mapping and code. Deleting selected tables is not a recovery procedure. Use a fresh run after a change. Exit 2 means unavailable input or failed validation, 3 means RPC failure and 4 means the return horizon has not elapsed. An older successful result can remain after failure. Check the process exit code first. Require a valid manifest, exact input digest and current database before using outputs. Derived files stage privately. The manifest is replaced last. A crash during the replacements can require rebuilding. Never distribute the database, web cache or RPC logs.

## Interpretation

The dashboard total and reconstructed W0 differ. W1 is counted payment by payment. One seller with one customer can fail the activity test despite genuine settlement. A new wallet does not establish a new customer. Repeated metered API usage can meet W5, especially away from partial UTC days. The four payments explain about 99% of the $332,332.32 increase between the two-payer and one-payer scenarios, calculated from the rounded S4 amounts. Independent receipt checks cannot show whether the seller had another customer.

The registered waterfall keeps its original machine labels for historical comparison. Reader labels describe observable conditions. Each row exits once. W3 uses an ordered index to find the earliest unused qualifying return. Three threshold settings per rule reuse the baseline and unaffected earlier steps. Half of three is effectively two payments, while twice 90% is 180%. Those settings are sensitivity tests.

## Additional diagnostics

The address-free diagnostics file uses USDC atomic units and counts. It reports unresolved payer or payee totals, five largest known directed pairs, W1 count and amount without each pair, and survivors with the seller and burst rules recalculated. All observed return events remain fixed. Each W3 match is local to one direction of one pair, so other pairs' W3 decisions remain unchanged. Independent overlap counts evaluate W2 through W5 on W1 before sequential removals, using available returns. They are nonadditive. A separate exploratory split-refund scenario pools transfers in time order, using a transfer at most once, committing a group only once it covers 90% within 24 hours. It reruns W4 and W5. These results require the raw historical run. Synthetic tests exercise the mechanism only.

## Further study and review

Proposed extension, outside the single-window baseline. Before viewing results, freeze at least two nonoverlapping Base windows with equal coverage, a documented facilitator snapshot, threshold versions and a full return horizon. Use complete UTC days for a second burst test to expose edge effects. Report unresolved coverage and counts and dollars with each largest pair removed. Explain dashboard bucket discrepancies before generalizing. Record a null or reversed finding as prominently as confirmation.
