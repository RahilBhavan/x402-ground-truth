import unittest
from ground_truth.hour import block_at


class Chain:
    def call(self, method, params, **kwargs):
        n = 100000 if params[0] == "latest" else int(params[0], 16)
        assert 0 <= n <= 100000
        # Synthetic chain switches from 2 s per block to 5 blocks per second.
        ts = 2*n if n < 10000 else 20000 + (n - 10000)//5
        return {"timestamp": hex(ts), "number": hex(n)}


class ClockTests(unittest.TestCase):
    def test_cadence_change(self):
        for stamp, expected in [(0, 0), (999, 500), (20000, 10000), (21001, 15005), (38000, 100000)]:
            with self.subTest(stamp=stamp):
                self.assertEqual(block_at(Chain(), stamp), expected)

    def test_future(self):
        with self.assertRaisesRegex(ValueError, "head"):
            block_at(Chain(), 38001)

    def test_checked_historical_estimate_and_later_fallback(self):
        from ground_truth.rules import BASE_GENESIS_TS

        class Offset(Chain):
            def call(self, method, params, **kwargs):
                row = super().call(method, params, **kwargs)
                row["timestamp"] = hex(BASE_GENESIS_TS + int(row["timestamp"], 16))
                return row

        self.assertEqual(block_at(Offset(), BASE_GENESIS_TS + 999), 500)
        self.assertEqual(block_at(Offset(), BASE_GENESIS_TS + 21001), 15005)

    def test_wrong_header(self):
        class Wrong(Chain):
            def call(self, method, params, **kwargs):
                row = super().call(method, params, **kwargs)
                if params[0] != "latest":
                    row["number"] = "0x0"
                return row

        with self.assertRaisesRegex(ValueError, "Unexpected block"):
            block_at(Wrong(), 999)
