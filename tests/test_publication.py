"""Synthetic CLI and release fixtures. No network, private addresses or empirical claims."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from ground_truth import __main__ as cli, census, diagnostics, integrity, results, rules, site


class Publication(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.cap = self.root/"synthetic.json"
        self.out = self.root/"out"
        start = datetime(2026,10,20,18,tzinfo=timezone.utc)
        rows = [dict(bucket_start=(start + timedelta(seconds=i*12600)).isoformat(),
                     total_transactions=1,total_amount=1) for i in range(-1,48)]
        rows[1].update(total_transactions=702744-46,total_amount=385770370000-46)
        self.cap.write_text(json.dumps({"bucketed":{"data":rows}}))
        self.pin = integrity.digest(self.cap)
        self.enterContext(patch.dict(integrity.REVIEWED_CAPTURES, {self.pin:"synthetic"}))
        self.start = int(start.timestamp())
        self.empty = set()
        self.rpc = self.enterContext(patch.object(cli,"Rpc")).return_value
        self.rpc.call.return_value = "0x2105"
        self.enterContext(patch.object(cli.facilitators,"load",return_value={"synthetic":True}))
        self.enterContext(patch.object(census,"block_at",side_effect=lambda rpc,t:52864927+(t-self.start)//2))
        self.enterContext(patch.object(census,"bucket_rows",side_effect=self.bucket))
        self.enterContext(patch.object(results.return_query,"fetch",return_value=[]))

    def bucket(self,rpc,first,last,facilitators):
        row = dict(tx=f"synthetic-{first}",log_index=0,block=first,
                   payer=f"synthetic-{first%11}",payee="synthetic-seller",atomic=100,
                   facilitator="synthetic",sender="synthetic",x402scan_synced=True,
                   scheme="eip3009",via=None)
        rows = [] if (first-52864927)//6300 in self.empty else [row]
        return dict(transfers=rows,w0=rows,payments=rows,removed=[]),{}

    def invoke(self):
        args = ["ground_truth","run","--buckets",str(self.cap),"--sha256",self.pin,
                "--db",str(self.out/"settlements.sqlite"),"--cache",str(self.root/"cache")]
        with patch.object(sys,"argv",args), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            cli.main()

    def test_self_computed_pin_rejected(self):
        with patch.dict(integrity.REVIEWED_CAPTURES, {}, clear=True), self.assertRaises(SystemExit) as e:
            self.invoke()
        self.assertEqual(e.exception.code,2)
        self.rpc.call.assert_not_called()

    def test_readers_reject_withdrawn_or_redated_approval(self):
        self.invoke()
        integrity.verify(self.out)
        for approvals in ({}, {self.pin: "another date"}):
            with patch.dict(integrity.REVIEWED_CAPTURES, approvals, clear=True):
                with self.assertRaisesRegex(ValueError, "independently reviewed"):
                    integrity.verify(self.out)
                with self.assertRaisesRegex(ValueError, "independently reviewed"):
                    site.build(self.out, self.root/"site")

    def test_wrong_digest_fails_before_network(self):
        self.pin = "bad"
        with self.assertRaises(SystemExit) as e:
            self.invoke()
        self.assertEqual(e.exception.code,2)
        self.rpc.call.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_missing_middle_day_preserves_old_output(self):
        self.out.mkdir()
        old = self.out/"waterfall.json"
        old.write_bytes(b"prior")
        self.empty = set(range(5,18))
        with self.assertRaises(SystemExit) as e:
            self.invoke()
        self.assertEqual(e.exception.code,2)
        self.assertEqual(old.read_bytes(), b"prior")
        self.assertFalse((self.out/"manifest.json").exists())

    def test_missing_all(self):
        self.empty = set(range(47))
        with self.assertRaises(SystemExit) as e:
            self.invoke()
        self.assertEqual(e.exception.code,2)
        self.assertFalse((self.out/"waterfall.json").exists())

    def test_repeat_resume_tampering_and_interruption(self):
        self.invoke()
        first = integrity.verify(self.out)
        with patch.object(results,"sensitivity",side_effect=OSError("synthetic interruption")):
            with self.assertRaises(SystemExit):
                self.invoke()
        self.assertEqual(integrity.verify(self.out),first)
        self.invoke()
        self.assertEqual(first["files"],integrity.verify(self.out)["files"])
        site.build(self.out,self.root/"site")
        self.assertIn(self.pin,(self.root/"site/method.html").read_text())
        (self.out/"sensitivity.csv").write_bytes(b"stale")
        with self.assertRaises(ValueError):
            site.build(self.out,self.root/"site")
        self.out=self.root/"second"
        self.invoke()
        self.assertEqual(first["files"],integrity.verify(self.out)["files"])

    def test_exclusions_and_split_refunds(self):
        def pay(i, a, b, value):
            return dict(tx=f"synthetic-{i}",log_index=0,block=i,payer=a,payee=b,atomic=value)
        ps=[pay(i,a,"S",100) for i,a in enumerate("ABBCC")]
        rs=[pay(6,"S","A",45),pay(7,"S","A",45)]
        steps, kept=rules.apply(ps,rs)
        report=diagnostics.analyze(ps,rs,steps)
        self.assertEqual(len(kept),5)
        self.assertEqual(report["split_returns"]["count"],4)
        self.assertEqual(report["top_known_pairs"][0]["kept_without"]["count"],3)
        self.assertNotIn("synthetic",json.dumps(report))
        for row in results.sensitivity(ps,rs):
            for f in results.FACTORS:
                _,expected=rules.apply(ps,rs,**{row["threshold"]:row["default"]*f})
                self.assertEqual(row[f"kept_usdc_{f}x"],sum(p["atomic"] for p in expected)/1e6)
