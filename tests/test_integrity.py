"""Synthetic regressions for the December 2026 audit. No chain access."""
import json
import random
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from ground_truth import census, results, rules, figure, returns, rpc
from scripts import check_examples


class Integrity(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_missing(self):
        self.assertEqual(check_examples.main(self.root), 1)

    def test_projection(self):
        r = rpc.Rpc(cache_dir=self.root)
        r._post = Mock(return_value=[{'id':0,'result':{'x':1,'y':2}}])
        r.batch([('fake',[])],shrink=lambda a:a['x'])
        self.assertEqual(r.call('fake',[]),{'x':1,'y':2})
        for p in self.root.glob('*.json'):
            p.write_text('{')
        self.assertEqual(r.call('fake',[]),{'x':1,'y':2})

    def test_throttling(self):
        r = Mock()
        r.call.side_effect = rpc.RpcError('throttle',429)
        with self.assertRaises(rpc.RpcError):
            returns.logs(r,['synthetic'],['synthetic'],1,50000)
        self.assertEqual(r.call.call_count,1)

    def test_figure(self):
        w = dict(first_block=1,last_block=2,w1_payments_check={'atomic':10000000},kept={'atomic':0})
        for amount in (10000000,6000000,1000000):
            obj = figure.spec(w,(1,amount))
            self.assertNotIn('CHECKED',str(obj))
            self.assertNotIn('Oct 20',str(obj))

    def test_resume(self):
        path = self.root/'sample.json'
        def run(amount):
            row = dict(bucket_start='2000-01-01T00:00:00Z', total_transactions=1,total_amount=amount)
            path.write_text(json.dumps({'bucketed':{'data':[{},row,{}]}}))
            with patch.object(census,'block_at',side_effect=lambda r,t:t), patch.object(
                    census,'bucket_rows',return_value=({k:[] for k in census.COLUMNS},{})):
                census.run(None,path,self.root/'db',{},log=lambda m:None).close()
        run(100)
        run(100)
        with self.assertRaises(ValueError):
            run(200)

    def test_w3_equivalence(self):
        rng=random.Random(123)
        for _ in range(50):
            def rows(prefix,n,a,b):
                return [dict(tx=prefix+str(i),log_index=i,block=rng.randrange(90000),
                             payer=a,payee=b,atomic=rng.randrange(100)) for i in range(n)]
            ps,rs=rows('p',75,'A','B'),rows('r',65,'B','A')
            order=lambda p:(p['block'],p['log_index'])
            for share in (.45,.9,1.8):
                available=sorted(rs,key=order)
                expected=[]
                for p in sorted(ps,key=order):
                    for r in available:
                        if order(p)<order(r) and r['block']-p['block']<=43200 and r['atomic']>=share*p['atomic']:
                            available.remove(r)
                            expected.append(p)
                            break
                self.assertEqual(rules.w3(ps,rs,share),expected)

    def test_return_marker_is_scoped(self):
        from tests.test_waterfall import db_with
        db=db_with([("synthetic-a","synthetic-b",100)])
        self.addCleanup(db.close)
        with patch.object(results.return_query,"fetch",return_value=[]):
            results.stored_returns(None,db,results.payments(db))
            db.execute("update payments set atomic=200")
            with self.assertRaisesRegex(ValueError,"Return scan"):
                results.stored_returns(None,db,results.payments(db))

    def test_distinct_transactions(self):
        from tests.test_waterfall import db_with
        db=db_with([])
        self.addCleanup(db.close)
        removed=[dict(tx=f"synthetic-{i//2}",log_index=i) for i in range(12)]
        picked=results.examples(db,[("W2","self",removed)])["W2"]
        self.assertEqual(len({r["tx"] for r in picked}),5)

    def test_explicit_size_error_can_split(self):
        r=Mock()
        r.call.side_effect=[rpc.RpcError("too many results"),[1],[2]]
        self.assertEqual(returns.logs(r,["synthetic"],["synthetic"],1,50000),[1,2])

    def test_real_node_cap(self):
        node=Mock()
        node.call.side_effect=[rpc.RpcError("query exceeds max results 20000, retry with the range"),[1],[2]]
        self.assertEqual(returns.logs(node,["synthetic"],["synthetic"],1,50000),[1,2])

    def test_block_resume_scoped_to_facilitators(self):
        node=rpc.Rpc(cache_dir=self.root)
        node._post=Mock(return_value=[{"id":0,"result":{"transactions":[]}}])
        for f in (["a"],["a"],["b"]):
            census.parallel_blocks(node,[1],lambda b:b["transactions"],f)
        self.assertEqual(node._post.call_count,2)

    def test_nested_export(self):
        from scripts.check_export import inspect
        import io, zipfile
        data=io.BytesIO()
        with zipfile.ZipFile(data,"w") as z:
            z.writestr("synthetic.txt","0x"+"2"*40)
        with self.assertRaises(ValueError):
            inspect("evidence.zip",data.getvalue())
        with self.assertRaises(ValueError):
            inspect("summary.json",b'{"private":1}')
