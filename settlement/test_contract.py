import json
import unittest
from copy import deepcopy
from pathlib import Path
from .check import check, unique
from .study import ROOT, records


class Contracts(unittest.TestCase):
    def setUp(self):
        self.rows=list(map(json.loads,Path(__file__).with_name("verified.jsonl").read_text().splitlines()))

    def test_replay(self):
        archived=list(map(json.loads,(ROOT/"docs/settlement.jsonl").read_text().splitlines()))
        self.assertEqual(list(records()),archived)
        for p,n in zip(("blind","unique","fenced","verified"),(26,22,20,0)):
            group=[r for r in archived if r["policy"]==p]
            self.assertEqual(check(group)["failed"],n)
            if p in ("blind","verified"):
                self.assertEqual(group,list(map(json.loads,Path(__file__).with_name(p+".jsonl").read_text().splitlines())))

    def test_mutations(self):
        for field,value,code in (("ledger",[],"ledger_count"),("ledger",[[1,1,99]],"amount"),
                                 ("ledger",[[2,1,2500]],"authority"),("voice",[[1,True,0]],"voice_length"),
                                 ("voice",[[0,True,30720]],"voice_timing"),("notices",[[1,False]],"notices_timing"),
                                 ("notices",[],"notices_count")):
            rows=deepcopy(self.rows)
            rows[0][field]=value
            if field=="ledger" and not value:
                rows[0]["voice"]=rows[0]["notices"]=[]
            self.assertIn(code,check(rows)["violations"][rows[0]["id"]])

    def test_limits(self):
        self.assertFalse(check(self.rows,71680)["over_budget"])
        self.assertTrue(check(self.rows,71679)["over_budget"])
        for rows in ([],self.rows[:-1],self.rows+self.rows[:1]):
            with self.assertRaises(ValueError):
                check(rows)
        with self.assertRaises(ValueError):
            json.loads('{"id":1,"id":2}',object_pairs_hook=unique)
        self.rows[0]["usage"]=[[True,0]]
        with self.assertRaises(ValueError):
            check(self.rows)
