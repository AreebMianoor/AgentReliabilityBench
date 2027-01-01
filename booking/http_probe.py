"""File-backed HTTP integration controls with a real connection drop after commit."""
import json
import sqlite3
from contextlib import closing
from http.client import HTTPConnection, RemoteDisconnected
from http.server import BaseHTTPRequestHandler, HTTPServer
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from .study import POLICIES, ENDINGS, setup, run, step
from .verify import predict

PATHS = ("AaBbCc", "ABCcba", "ABCacb", "AaBCbcabc", "AaBbCcabc")


def replay(path, policy, ending):
    with TemporaryDirectory() as tmp:
        file = Path(tmp)/"ledger.sqlite"
        log = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                if self.path not in ("/drop","/reply") or self.headers.get("Content-Length")!="1":
                    self.send_error(400)
                    return
                token = self.rfile.read(1).decode("ascii")
                if token not in ("a","b","c"):
                    self.send_error(400)
                    return
                with closing(sqlite3.connect(file)) as db:
                    decision = step(db,policy,ending,token)
                log.append(decision)
                if self.path == "/drop":
                    self.close_connection = True
                    return
                self.send_response(200)
                self.end_headers()
                self.wfile.write(decision.encode())

        with HTTPServer(("127.0.0.1",0), Handler) as server, closing(sqlite3.connect(file)) as db:
            setup(db)
            thread = Thread(target=server.serve_forever, args=(0.01,),daemon=True)
            thread.start()

            def deliver(token, lost):
                n = len(log)
                with closing(HTTPConnection(*server.server_address,timeout=5)) as conn:
                    conn.request("POST","/drop" if lost else "/reply",body=token)
                    try:
                        response = conn.getresponse()
                    except RemoteDisconnected:
                        if not lost or len(log)!=n+1:
                            raise
                        return log[-1]  # observer instrumentation, never returned to client
                    if lost or response.status!=200:
                        raise ValueError("unexpected response")
                    return response.read().decode()

            try:
                return run(db,path,policy,ending,deliver)
            finally:
                server.shutdown()
                thread.join(timeout=2)


if __name__ == "__main__":
    for args in product(PATHS,POLICIES,ENDINGS):
        row = replay(*args)
        if row!=predict(*args):
            raise ValueError(args)
        print(json.dumps(row,separators=(",",":")))
