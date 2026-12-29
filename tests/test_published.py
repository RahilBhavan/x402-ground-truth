"""Check published aggregates only. Malformed captures here are synthetic."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from scripts import published


class Published(unittest.TestCase):
    def test_bridge(self):
        summary = published.report()
        self.assertEqual(summary['net'], [-76, '40.11'])
        self.assertEqual(summary['shares_pct'], ['11.57', '11.57', '78.20'])
        self.assertEqual(summary['pair_removed'], [705386, '57146.33'])
        self.assertEqual(summary['payer_floors'], ['377022.40', '44690.08', '40146.61'])
        self.assertEqual(summary['pair_share_w0_pct'], '85.21')
        self.assertEqual(summary['pair_share_w1_pct'], '85.20')

    def test_stale(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 's3.md'
            path.write_text('stale')
            with self.assertRaisesRegex(ValueError, 'digest'):
                published.read(path, 's3')

    def test_missing_or_rolling_capture(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'capture.json'
            with self.assertRaises(FileNotFoundError):
                published.preflight(path)
            path.write_text('{"stats":{}}')
            with self.assertRaisesRegex(ValueError, 'bucket'):
                published.preflight(path)

    def test_synthetic_capture_window_and_drift(self):
        import json
        from datetime import datetime, timedelta, timezone
        # Synthetic boundary test only. Put the published totals into a single row.
        start = datetime(2026, 10, 20, 18, tzinfo=timezone.utc)
        rows = [{'bucket_start': (start + timedelta(seconds=12600*i)).isoformat(),
                 'total_transactions': 0, 'total_amount': 0} for i in range(-1,48)]
        rows[1].update(total_transactions=702744, total_amount=385770370000)
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'synthetic.json'

            def check():
                path.write_text(json.dumps({'bucketed': {'data': rows}}))
                return published.preflight(path)

            self.assertIn('origin unverified', check()['status'])
            rows[2]['total_amount'] = 10000
            with self.assertRaisesRegex(ValueError, 'totals'):
                check()
            rows[2]['bucket_start'] = rows[1]['bucket_start']
            with self.assertRaisesRegex(ValueError, 'spacing'):
                check()
