"""AC-8: every out/examples/<rule>.csv holds 5 transaction hashes, and each returns a receipt with status 0x1."""
import csv
import sys
import sqlite3
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ground_truth.rpc import Rpc  # noqa: E402


def main(folder=Path("out/examples")):
    rpc, bad = Rpc(cache_dir=Path("out/cache-examples")), []
    paths = sorted(folder.glob("W*.csv"))
    if [p.name for p in paths] != [f"W{i}.csv" for i in range(1,6)]:
        print("Missing or unexpected example files")
        return 1
    from ground_truth import integrity, results, rules
    manifest = integrity.verify(folder.parent)
    with closing(sqlite3.connect(folder.parent/manifest["database"])) as db:
        pays = results.payments(db)
        steps, _ = rules.apply(pays, results.stored_returns(None, db, pays))
        expected = results.examples(db, steps)
    for path in paths:
        with path.open() as stream:
            rows = list(csv.DictReader(stream))
        hashes = [r["tx"] for r in rows]
        fields = ("tx","log_index","block","atomic")
        selected = [{k:str(p[k]) for k in fields} for p in expected[path.stem]]
        if len(hashes) != 5 or len(set(hashes)) != 5 or selected != rows:
            bad.append(path.stem)
            continue
        receipts = rpc.batch([("eth_getTransactionReceipt", [h]) for h in hashes], cache=False, label=path.name)
        ok = [r["status"] == "0x1" and r["transactionHash"] == row["tx"]
              and int(r["blockNumber"], 16) == int(row["block"])
              and any(int(log["logIndex"], 16) == int(row["log_index"]) for log in r["logs"])
              for r, row in zip(receipts, rows, strict=True)]
        print(f"{path.stem}: {len(hashes)} hashes, {sum(ok)} with status 0x1")
        if len(hashes) != 5 or not all(ok):
            bad.append(path.stem)
    if bad:
        print("failed:", ", ".join(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
