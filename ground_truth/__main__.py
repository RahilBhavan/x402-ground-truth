import argparse
import json
import sys
from pathlib import Path

from . import capture, census, facilitators, hour, results
from .returns import NotReady
from .rpc import Rpc, RpcError
from .pipeline import CHUNK


def main():
    ap = argparse.ArgumentParser(prog="python -m ground_truth")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("capture", help="save x402scan's rolling Base figure")
    c.add_argument("--days", type=int, default=7)
    h = sub.add_parser("hour", help="slice 1: one hour of Base blocks")
    h.add_argument("--start", default="2026-10-25T14:00:00Z")
    h.add_argument("--out", default="out/s1")
    h.add_argument("--cache", default="out/cache")
    h.add_argument("--log-blocks", type=int, default=CHUNK, help="blocks per marker log request")
    h.add_argument("--no-scan", action="store_true", help="skip the block-by-block coverage scan")
    r = sub.add_parser("run", help="census of the complete x402scan buckets, reconciliation, rules W1-W5 and waterfall")
    r.add_argument("--buckets", required=True, help="out/reconcile/x402scan-buckets-*.json")
    r.add_argument("--sha256", help="Trusted SHA-256 of the original bucket capture")
    r.add_argument("--db", default="out/settlements.sqlite")
    r.add_argument("--cache", default="out/cache")
    a = ap.parse_args()
    if a.cmd == "hour" and a.log_blocks < 1:
        h.error("--log-blocks must be positive")
    if a.cmd == "run":
        from contextlib import closing
        from scripts.published import preflight
        from . import integrity
        import tempfile
        try:
            path = Path(a.db)
            pin = preflight(Path(a.buckets))["candidate_sha256"]
            if pin not in integrity.REVIEWED_CAPTURES:
                raise ValueError("No independently reviewed capture matches this input")
            if a.sha256 is not None and a.sha256 != pin:
                raise ValueError("Missing or mismatched trusted --sha256 for the historical capture")
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=path.parent) as folder:
                snapshot = Path(folder)/"capture.json"
                snapshot.write_bytes(Path(a.buckets).read_bytes())
                if integrity.digest(snapshot) != pin:
                    raise ValueError("Capture changed")
                rpc = Rpc(cache_dir=Path(a.cache)/pin/integrity.code_hash())
                if int(rpc.call("eth_chainId", [], cache=False), 16) != 8453:
                    raise ValueError("Expected Base mainnet")
                registry = facilitators.load()
                if not registry:
                    raise ValueError("Empty facilitator registry")
                with closing(census.run(rpc, snapshot, path, registry, log=lambda m: print(m, flush=True))) as db:
                    w = integrity.publish(db, rpc, path, snapshot, pin)
        except (ValueError, OSError) as exc:
            print(f"Run unavailable: {exc}", file=sys.stderr)
            sys.exit(2)
        except RpcError as e:
            print(e, file=sys.stderr)
            sys.exit(3)
        except NotReady as e:  # the census is kept; rerun once the chain has 24 hours past the window
            print(e, file=sys.stderr)
            sys.exit(4)
        print(json.dumps({"reconcile": w["reconcile"], "kept": w["kept"]}, indent=1))
        return
    if a.cmd == "capture":
        path, rec = capture.capture(a.days)
        print(f"{path}: {rec['stats']['total_transactions']:,} tx, ${rec['usdc']:,.2f} ({a.days}d, base)")
    else:
        try:
            result, rows = hour.run(Rpc(cache_dir=Path(a.cache)), a.start, scan=not a.no_scan, log_blocks=a.log_blocks)
        except RpcError as e:
            print(e, file=sys.stderr)
            sys.exit(3)
        hour.write(result, rows, Path(a.out), Path(a.out).parent / "reconcile" / "hour-coverage.json")
        print(json.dumps({k: result.get(k) for k in ("first_block", "last_block", "w0", "w1_removed", "w1", "coverage")}, indent=1))


if __name__ == "__main__":
    main()
