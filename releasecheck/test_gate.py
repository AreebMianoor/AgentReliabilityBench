import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from . import provider


class Suite(unittest.TestCase):
    def test_gate(self):
        for file,args,status in [
            ("verified",[],0),("blind",[],1),("verified",["--max-tokens","1"],1),
            ("verified",["--require-sandbox","docs/provider.jsonl"],2),
            ("verified",["--require-guests","docs/guest-failures.jsonl"],0),
            ("verified",["--require-guests","docs/provider.jsonl"],2),
            ("verified",["--require-guests","../outside.jsonl"],2),("unknown",[],2)]:
            rc=subprocess.run([sys.executable,"-I","releasecheck/gate.py","settlement/"+file+".jsonl",
                               "--workspace-only",*args],env=dict(os.environ,GITHUB_WORKSPACE=str(Path.cwd())),
                              capture_output=True)
            self.assertEqual(rc.returncode,status)
            self.assertEqual(json.loads(rc.stdout)["passed"],status==0)

    def test_sandbox_boundary(self):
        with patch.object(provider.http.client,"HTTPSConnection") as conn:
            for key in ("","sk_live_fake","sk_test_bad\r\n"):
                with self.assertRaises(ValueError):
                    provider.request(None,key,"synthetic")
            conn.assert_not_called()
            response=conn.return_value.getresponse.return_value
            response.status=200
            for live in (True,False):
                response.read.return_value=json.dumps(dict(livemode=live,object="payment_intent",
                    amount=2500,currency="usd",status="requires_payment_method",id="pi_fixture")).encode()
                if live:
                    with self.assertRaises(ValueError):
                        provider.request(None,"sk_test_fixture","test")
                else:
                    self.assertEqual(provider.request(None,"sk_test_fixture","test"),"pi_fixture")
            self.assertEqual(conn.call_args.args[0],"api.stripe.com")

    def test_sandbox_contract_double(self):
        import asyncio
        import io
        from contextlib import redirect_stdout
        with patch.object(provider,"request",side_effect=lambda path,key,token:"pi_"+token), redirect_stdout(io.StringIO()) as f:
            asyncio.run(provider.exercise(None,"test"))
        with tempfile.TemporaryDirectory() as d:
            evidence=Path(d)/"double.jsonl"
            evidence.write_text(f.getvalue())
            result=subprocess.run([sys.executable,"-I","releasecheck/gate.py","settlement/verified.jsonl",
                                   "--require-sandbox",str(evidence)],capture_output=True)
            self.assertEqual(result.returncode,0)
        with patch.object(provider,"request",return_value="pi_fixed"),redirect_stdout(io.StringIO()):
            with self.assertRaises(ValueError):
                asyncio.run(provider.exercise(None,"test"))
