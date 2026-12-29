"""Reconcile the rounded S3/S4 tables without network access. No census data produced."""
import argparse
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1] / 'docs/slices'
PINS = {'s3': '8725695167b51cde445483310cb8abbec13dde2af5fd46d512a9ef92616d5fac',
        's4': 'a65dec3373f38a0b23f898a92c2a73b1eddcc67b93d8e128117949e764e1729b'}


def read(path, name):
    data = path.read_bytes()
    if sha256(data).hexdigest() != PINS[name]:
        raise ValueError(f'{name} digest changed, review the published source')
    return data.decode()


def row(text, prefix):
    line, = [line for line in text.splitlines() if line.startswith('| ' + prefix)]
    return [field.strip() for field in line.strip('|').split('|')]


def number(s):
    return Decimal(s.replace('−', '-').replace('$', '').replace(',', '').strip('*'))


def pct(n, d):
    return f'{Decimal(n)*100/d:.2f}'


def report():
    s3, s4 = (read(ROOT / f'{key}.md', key) for key in PINS)
    steps = []
    for line in s3.splitlines():
        if line.startswith(('| + ', '| − ')):
            label, count, amount, _ = line.strip('|').split('|')
            steps.append([label.strip()[2:], int(number(count)), str(number(amount))])
    levels = []
    for prefix in ['W0:', 'W0 +', '− W2', '− W3', '− W4', '− W5']:
        count, amount = row(s4, prefix)[-2:]
        levels.append([int(number(count)), str(number(amount))])
    (c0, w0), (c1, w1), (_, kept) = levels[0], levels[1], levels[-1]
    w0, w1, kept = map(Decimal, (w0, w1, kept))
    net = [sum(x[1] for x in steps), str(sum(Decimal(x[2]) for x in steps))]
    if net != [c1-c0, str(w1-w0)]:
        raise ValueError('published bridge does not reconcile')
    payments = [int(number(v)) for v in re.findall(r'\$([\d,]+) \((?:block )?[\d,]+\)', s4)]
    if len(payments) != 4 or sum(payments) != 329000:
        raise ValueError('check pair amounts')
    pair = sum(payments)
    floors = [str(number(s)) for s in row(s4, 'W4 distinct payers')[-3:]]
    return dict(basis='Published S3 and S4, rounded USDC. No fresh census.', sha256=PINS,
                steps_count_usdc=steps, net=net, w0_to_w5_count_usdc=levels,
                x402scan=[int(number(row(s3, 'Rows, 47')[1])), str(number(row(s3, 'USDC, 47')[1]))],
                pair_usdc=payments, pair_share_w0_pct=pct(pair,w0), pair_share_w1_pct=pct(pair,w1),
                pair_removed=[c1-len(payments), str(w1-pair)],
                shares_pct=[pct(kept, d) for d in (w0, w1, w1-pair)], payer_floors=floors)


def preflight(path):
    """Reject obvious mismatches before RPC. Aggregate agreement cannot authenticate a capture."""
    raw = path.read_bytes()
    data = json.loads(raw)
    bucketed = data.get('bucketed') if isinstance(data, dict) else None
    rows = bucketed.get('data', []) if isinstance(bucketed, dict) else []
    if not isinstance(rows, list) or len(rows) != 49:
        raise ValueError('need 47 complete buckets and two partial endpoints')
    start = datetime(2026, 10, 20, 18, tzinfo=timezone.utc)
    counts = atomic = 0
    for i, item in enumerate(rows[1:-1]):
        if not isinstance(item, dict) or not isinstance(item.get("bucket_start"), str):
            raise ValueError("Missing bucket timestamp")
        stamp = datetime.fromisoformat(item["bucket_start"])
        if stamp.utcoffset() != timedelta(0) or stamp != start + timedelta(seconds=i*12600):
            raise ValueError('unexpected UTC bucket window or spacing')
        n, a = item.get('total_transactions'), item.get('total_amount')
        if type(n) != int or type(a) != int or min(n, a) < 0:
            raise ValueError('expected nonnegative integer counts and atomic USDC')
        counts += n
        atomic += a
    if [counts, f'{Decimal(atomic)/1000000:.2f}'] != report()['x402scan']:
        raise ValueError('capture totals differ from S3')
    return {'candidate_sha256': sha256(raw).hexdigest(), 'status': 'window and totals only, origin unverified'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(preflight(args.capture) if args.capture else report(), indent=2))
    except (ValueError, OSError, TypeError, KeyError, AttributeError) as exc:
        print(f'Unavailable: {exc}', file=sys.stderr)
        sys.exit(2)
