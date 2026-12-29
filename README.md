# x402 ground truth: four payments made up 85.21% of volume

[![ci](https://github.com/RahilBhavan/x402-ground-truth/actions/workflows/ci.yml/badge.svg)](https://github.com/RahilBhavan/x402-ground-truth/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-142e28)](LICENSE)

**Live:** <a href="https://x402.rahilbhavan.com">x402.rahilbhavan.com</a>

[![Every $100 of October 2026 x402 volume on Base as one square. Four payments between the same two wallets cover $329,000, 85.21% of the baseline, and one rule empties them. $44,690.08, or 11.57% of $386,106.22, is left after all rules.](docs/hero.png)](https://x402.rahilbhavan.com)

> **Read this limit first.** The original October capture of 47 time buckets is missing. The figures below are the published October results. They cannot be recounted from this repository until that file is recovered. The offline check below confirms only that the published tables agree with each other.

This study asks how much of the x402 payment volume on Base survives five named exclusion rules. It covers the 47 complete 3.5-hour buckets of x402scan's 7-day Base series, 2026-10-20 18:00 to 2026-10-27 14:30 UTC, blocks 52,864,927 to 53,161,026. Of a $386,106.22 baseline, $44,690.08 (11.57%) is left. One pair of wallets decides that result.

| Read it in | Start here |
| --- | --- |
| 30 seconds | [The research note](https://x402.rahilbhavan.com) with the interactive figure |
| 3 minutes | [The one-page memo (PDF)](https://www.rahilbhavan.com/research/x402/memo.pdf) |
| 30 minutes | [The full study](https://www.rahilbhavan.com/research/x402/study/) and the [rules and thresholds](docs/slices/s4.md) |

## Results

**Four payments from one wallet to another total $329,000.** They are 85.21% of the baseline, W0. The seller rule, W4, removes them because that seller had one payer. A real seller with one customer would fail the same rule. Neither share measures adoption or proves fraud.

| Step | Rows left | USDC left | Share of W0 |
| --- | ---: | ---: | ---: |
| W0, x402scan's filter, rebuilt | 705,466 | $386,106.22 | 100.00% |
| W1, one row per x402 payment | 705,390 | $386,146.33 | 100.01% |
| W2, self-payments removed | 704,524 | $385,996.36 | 99.97% |
| W3, round trips removed | 695,095 | $382,373.48 | 99.03% |
| W4, sellers under 3 payments or 2 payers removed | 673,144 | $47,215.31 | 12.23% |
| W5, repeated identical payments removed | 444,768 | $44,690.08 | 11.57% |

Row counts and dollars are from [slice 4](docs/slices/s4.md). Shares are USDC left divided by $386,106.22.

- **78.20% is a different question.** Leave the four payments out of the start and the same $44,690.08 is 78.20% of $57,146.33. That changes the sample, and it also changes the base from W0 rows to W1 payments. No extra dollar survives.
- **The payer minimum decides the result.** With three payments still required, a minimum of one, two or four payers leaves $377,022.40, $44,690.08 or $40,146.61 ([slice 4](docs/slices/s4.md)).
- **Rule order matters.** Each payment is charged to the first rule that catches it. A different order could change the amount each rule removes and the final total. The overlap between rules has not been published.
- **W0 and W1 are different counts.** Seven signed adjustments net to 76 fewer rows and $40.11 more ([slice 3](docs/slices/s3.md)).
- **The baseline is close to the dashboard, not equal to it.** x402scan showed 702,744 rows and $385,770.37 for the same buckets. W0 is 2,722 rows and $335.85 higher, and the difference is unexplained.
- **The registered comparison is historical only.** 11.57% is within the preregistered five points of the 11.05% in the Visa and Artemis report. That report covers other dates and all chains, so the match does not validate either figure ([slice 6](docs/slices/s6.md)).

## How it works

`ground_truth/capture.py` saves x402scan's figures. `ground_truth/census.py` reads each bucket from Base and `ground_truth/settlements.py` classifies one row per payment. `ground_truth/rules.py` applies W2 to W5 in order, using thresholds in the [preregistration](docs/preregistration.md). `ground_truth/integrity.py` refuses a census run without an independently reviewed capture. No capture is registered today.

## Run it

You need Python 3.12 and Git. There are no packages, keys or paid services.

```sh
git clone https://github.com/RahilBhavan/x402-ground-truth.git
cd x402-ground-truth
python3 scripts/published.py              # check the published steps and shares
python3 -m unittest discover -s tests     # 80 offline tests, synthetic fixtures
```

A new census of the October window needs the original file, `x402scan-buckets-2026-10-27T173936Z.json`. `capture --days 7` returns a rolling summary and cannot recreate it. If the file is recovered, verify where it came from, add its digest to `REVIEWED_CAPTURES`, then follow the [rerun conditions](docs/slices/audit-revision.md).

The original run's `waterfall.json` has SHA-256 `f91e9d15a62af5fe7d42ec3bf10e4e4c23b3c8a0166ce757ec63348f85ee22e0`. That file is not in this repository.

## Repository layout

- `ground_truth/`: capture, census, classification, rules and input checks
- `scripts/`: checks for published tables, examples and generated pages
- `tests/`: offline tests with synthetic fixtures
- `docs/`: product plan, preregistration and results by slice
- `research/`: source registers
- `review/`: first-round plan reviews

## Documentation

- [Preregistration](docs/preregistration.md): the rules and thresholds, fixed before the census ran. The wording was made exact on 2026-10-28, before any W2 to W5 result existed
- [Slice 3](docs/slices/s3.md): the census and the W0 to W1 adjustments
- [Slice 4](docs/slices/s4.md): the rules, the four payments and the threshold tests
- [Rerun conditions](docs/slices/audit-revision.md): what a valid recount needs
- [Block time boundaries](docs/slices/time-boundaries.md): why the October rules cannot run on December blocks
- [Product plan](docs/prd/1-product.md), [evidence](docs/prd/2-evidence.md) and [build record](docs/prd/3-build.md)

## Sources

Base receipts and logs came from keyless public nodes. The comparison series came from x402scan. The [source register](research/sources.md) and [observed sources](research/sources-observed.md) record links and dates. The MIT license covers this code, not third-party data.

## Scope and limits

- The original capture and the raw October outputs are not in this repository. Two independent runs from an empty cache were never completed.
- This is one window on one chain. It is not a current census or a measure of adoption.
- The rules find patterns. They do not show intent, and they are not accusations.
- The tests use synthetic data. They show how the code behaves, not that the October counts are right.
- This is independent work. It is not affiliated with Base, Coinbase, x402scan, Visa or Artemis.

## License

MIT. See [LICENSE](LICENSE).

Part of [Rahil Bhavan's projects](https://github.com/RahilBhavan).
