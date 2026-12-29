"""Identity, completeness and publication boundary for the historical Base run."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

from . import census, results, rules
from .constants import X402SCAN_COMMIT, X402_CONTRACTS_COMMIT


# Only populate in a reviewed change backed by independent provenance.
# The key is the original capture digest and the value its observed UTC date.
REVIEWED_CAPTURES = {}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def code_hash():
    h = hashlib.sha256()
    for path in sorted(Path(__file__).parent.glob("*.py")):
        h.update((path.name + digest(path)).encode())
    return h.hexdigest()


def validate(db, capture):
    expected = census.complete_buckets(capture)
    rows = db.execute("select bucket_start,first_block,last_block,x402scan_transfers,x402scan_atomic,done "
                      "from buckets order by bucket_start").fetchall()
    if len(rows) != 47 or len(expected) != 47:
        raise ValueError("Expected exactly 47 complete buckets")
    for i, ((stamp, first, last, n, amount, done), item) in enumerate(zip(rows, expected)):
        if (stamp, n, amount, done) != (census.iso(item["start"]), item["transfers"], item["atomic"], 1):
            raise ValueError("Incomplete or mismatched bucket")
        if first != 52864927 + i*6300 or last != first + 6299:
            raise ValueError("Unexpected Base block bounds")
    days = {datetime.fromtimestamp((rules.BASE_GENESIS_TS + 2*b), timezone.utc).date()
            for b in (r[1] for r in rows)}
    observed = {datetime.fromtimestamp(r[0], timezone.utc).date() for r in db.execute(
        "select distinct ((? + 2*block)/86400)*86400 from payments", (rules.BASE_GENESIS_TS,))}
    if days - observed:
        raise ValueError(f"missing data for {min(days-observed)}")
    for table in census.COLUMNS:
        if db.execute(f"select 1 from {table} p left join buckets b using(bucket_start) "
                      "where b.done is null or p.block is null or p.block not between first_block and last_block limit 1").fetchone():
            raise ValueError(f"Unbound {table} rows")


def check_totals(w):
    for rule, key in (("W1","w1_payments_check"), ("W5","kept")):
        row = next(s for s in reversed(w["steps"]) if s["rule"] == rule)
        if any(row["remaining_"+k] != w[key][k] for k in ("count","atomic")):
            raise ValueError(f"{rule} does not balance")
    if min(w["steps"][0]["remaining_atomic"], w["w1_payments_check"]["atomic"]) <= 0:
        raise ValueError("Empty denominator")


def publish(db, rpc, db_path, capture, pin):
    out = db_path.parent
    validate(db, capture)
    if digest(capture) != pin:
        raise ValueError("Capture changed during census")
    with tempfile.TemporaryDirectory(dir=out) as folder:
        stage = Path(folder)
        coverage = out / "reconcile/hour-coverage.json"
        if coverage.exists():
            hour = json.loads(coverage.read_text())
            if (hour["first_block"],hour["last_block"]) != (53073727,53075526):
                raise ValueError("Unexpected hour coverage window")
            (stage/"reconcile").mkdir()
            shutil.copyfile(coverage, stage/"reconcile/hour-coverage.json")
        w = results.write(db, rpc, stage, X402SCAN_COMMIT, X402_CONTRACTS_COMMIT)
        check_totals(w)
        db.commit()
        if coverage.exists() and digest(coverage) != digest(stage/"reconcile/hour-coverage.json"):
            raise ValueError("Hour coverage changed during run")
        files = {str(p.relative_to(stage)):digest(p) for p in stage.rglob("*") if p.is_file()}
        manifest = dict(files=files, capture_sha256=pin, capture_date=REVIEWED_CAPTURES[pin], code_sha256=code_hash(),
                        registry=X402SCAN_COMMIT, contracts=X402_CONTRACTS_COMMIT,
                        database=db_path.name, database_sha256=digest(db_path),
                        completed=datetime.now(timezone.utc).isoformat(), thresholds=rules.DEFAULTS)
        (stage/"manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
        # Manifest is the commit marker. Readers reject partial or mismatched sets.
        for name in [*files, "manifest.json"]:
            if name == "reconcile/hour-coverage.json":
                continue
            (out/name).parent.mkdir(exist_ok=True)
            (stage/name).replace(out/name)
    return w


def verify(out):
    m = json.loads((out/"manifest.json").read_text())
    # A copied result, or one whose capture approval was withdrawn, is not a release.
    approved = REVIEWED_CAPTURES.get(m.get("capture_sha256"))
    if approved is None or approved != m.get("capture_date"):
        raise ValueError("No independently reviewed capture matches this result")
    required = {"waterfall.json","sensitivity.csv","reconcile/x402scan.csv", "diagnostics.json",
                *(f"examples/W{i}.csv" for i in range(1,6))}
    if not required <= m["files"].keys() or code_hash() != m["code_sha256"]:
        raise ValueError("Incomplete or incompatible result set")
    if {p.name for p in (out/"examples").glob("*.csv")} != {f"W{i}.csv" for i in range(1,6)}:
        raise ValueError("Unexpected example set")
    for name, expected in {**m["files"], m["database"]:m["database_sha256"]}.items():
        if digest(out/name) != expected:
            raise ValueError(f"Changed result: {name}")
    return m
