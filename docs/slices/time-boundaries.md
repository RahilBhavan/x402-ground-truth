# Historical block lookup · checked 28 December 2026

The head-based two-second estimate can miss the registered October range after the block interval changes. Resolve the first block at or after each UTC boundary. Check the historical estimate on both sides and otherwise search the timestamp sequence for its lower bound. Repeated seconds must return the first block.

On Base (chain 8453, Blast public RPC), two approaches agreed on these half-open intervals. A timestamp interpolation search produced candidates. The project lookup used a separate empty cache. The block immediately before each start and stop had an earlier timestamp.

| Start UTC | First | Stop, exclusive | Blocks in one hour |
|---|---:|---:|---:|
| 2026-10-25 14:00 | 53073727 | 53075527 | 1800 |
| 2026-12-14 21:00 | 70458122 | 70476122 | 18000 |
| 2026-12-21 14:00 | 73356122 | 73374122 | 18000 |

Recheck with ground_truth.hour.block_at on the start and one hour later using an empty cache. This verifies timestamps only. The registered study remains restricted to October. Applying the day grouping or 43,200-block W3 horizon to December would give incorrect times. A new census requires separate rule and coverage review.

## Repeat the lookup from the checkout root

The following Python 3.12 command checks the boundaries directly.

```sh
GROUND_TRUTH_RPC=https://base-mainnet.public.blastapi.io python3 - <<'PY'
import tempfile
from ground_truth.hour import block_at
from ground_truth.rpc import Rpc
with tempfile.TemporaryDirectory() as cache:
    rpc = Rpc(cache_dir=cache)
    assert int(rpc.call("eth_chainId", [], cache=False), 16) == 8453
    for target, block, before, at in [
        (1792936800, 53073727, 1792936799, 1792936801),
        (1792940400, 53075527, 1792940399, 1792940401),
        (1797282000, 70458122, 1797281999, 1797282000),
        (1797285600, 70476122, 1797285599, 1797285600),
        (1797861600, 73356122, 1797861599, 1797861600),
        (1797865200, 73374122, 1797865199, 1797865200),
    ]:
        assert block_at(rpc, target) == block
        times = [int(rpc.call("eth_getBlockByNumber", [hex(n), False])["timestamp"], 16)
                 for n in (block - 1, block)]
        assert times == [before, at] and before < target <= at
        print(target, block, times)
PY
```
