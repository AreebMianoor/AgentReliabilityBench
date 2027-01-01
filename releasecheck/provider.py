"""Scripted real agent runners. Local stripe-mock by default, explicit test-only opt-in."""
import argparse
import asyncio
import http.client
import json
import os
import secrets
import socket
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlencode

from conformance.live import invoke, set_tracing_disabled



class Local(http.client.HTTPConnection):
    def __init__(self,path):
        super().__init__("localhost",timeout=5)
        self.path=path

    def connect(self):
        self.sock=socket.socket(socket.AF_UNIX)
        self.sock.settimeout(5)
        self.sock.connect(self.path)


@contextmanager
def mock(binary):
    with tempfile.TemporaryDirectory() as tmp:
        path=tmp+"/stripe.sock"
        with subprocess.Popen([str(binary.resolve()),"-http-unix",path],stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL,env={"PATH":"/usr/bin:/bin"}) as proc:
            try:
                for _ in range(100):
                    if proc.poll() is not None:
                        raise RuntimeError("stripe-mock exited")
                    if Path(path).exists():
                        yield path
                        return
                    time.sleep(.05)
                raise TimeoutError
            finally:
                proc.kill()


def request(path,key,token):
    if path is None:
        if not key.startswith("sk_test_") or not key.isascii() or not key.replace("_","").isalnum():
            raise ValueError("Requires a dedicated Stripe sandbox test key")
        conn=http.client.HTTPSConnection("api.stripe.com",timeout=12)
    else:
        conn=Local(path)
        key="sk_test_fixture"
    try:
        conn.request("POST","/v1/payment_intents",urlencode(dict(amount=2500,currency="usd")),
                     {"Authorization":"Bearer "+key,"Idempotency-Key":token,
                      "Content-Type":"application/x-www-form-urlencoded"})
        res=conn.getresponse()
        if res.status!=200:
            raise RuntimeError("Provider rejected fixture, status "+str(res.status))
        data=json.loads(res.read())
        if (data.get("object")!="payment_intent" or data.get("livemode") is not False or
            data.get("amount")!=2500 or data.get("currency")!="usd" or
            not str(data.get("id")).startswith("pi_")):
            raise ValueError("Unexpected provider response")
        if path is None and data.get("status")!="requires_payment_method":
            raise ValueError("Unexpected sandbox state")
        return data["id"]
    finally:
        conn.close()


async def exercise(path,key):
    set_tracing_disabled(True)
    for sdk in ("openai","pydantic"):
        for control in ("replay","new_operation","receipt"):
            token="arb_"+secrets.token_hex(16)
            ids=[]
            calls=[]
            async def meter():
                calls.append(1)

            async def record() -> str:
                ids.append(request(path,key,token))
                return "accepted"

            for i in range(2):
                if i and control=="new_operation":
                    token="arb_"+secrets.token_hex(16)
                receipt="known" if i and control=="receipt" else None
                await invoke(sdk,record,meter,receipt)
                if len(ids)!=(1 if receipt else i+1):
                    raise ValueError("tool count")
            if len(calls)!=(3 if control=="receipt" else 4):
                raise ValueError("model call count")
            if path is None and len(set(ids))!=(2 if control=="new_operation" else 1):
                raise ValueError("Sandbox identity check failed")
            print(json.dumps(dict(sdk=sdk,case=control,requests=len(ids),model_calls=len(calls),
                provider="stripe-mock" if path else "stripe-sandbox",
                identity_check="unassessed" if path else "passed")))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--mock",type=Path)
    group.add_argument("--stripe-sandbox",action="store_true")
    args=parser.parse_args()
    if args.mock:
        with mock(args.mock) as path:
            asyncio.run(exercise(path,""))
    else:
        asyncio.run(exercise(None,os.environ.get("ARB_STRIPE_SANDBOX_KEY","")))
