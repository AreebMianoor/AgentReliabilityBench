import json
import os
import secrets
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

root = Path(tempfile.mkdtemp(prefix="arb-gw-"))
trace = root / "events"
print(root, flush=True)
state = root / ".openclaw"
state.mkdir(mode=0o700)
plugin = state / "extensions" / "arb"
plugin.mkdir(parents=True)


def write(p, obj):
    p.write_text(json.dumps(obj))


write(
    plugin / "package.json",
    {
        "name": "arb",
        "version": "1.0.0",
        "type": "module",
        "openclaw": {"extensions": ["./index.mjs"]},
    },
)
write(
    plugin / "openclaw.plugin.json",
    {
        "id": "arb",
        "name": "ARB",
        "categories": ["other"],
        "contracts": {"tools": ["arb_pause", "arb_second"]},
        "activation": {"onStartup": True},
        "configSchema": {"type": "object", "additionalProperties": False},
    },
)
(
    plugin / "index.mjs"
).write_text("""export default {id:'arb',name:'ARB',description:'fixture',register(api){
 for(const name of ['arb_pause','arb_second'])api.registerTool({name,label:name,description:'fixture',parameters:{type:'object',properties:{}},
 async execute(id,args,signal){globalThis.arb(name);if(name==='arb_pause'){
 signal?.addEventListener('abort',()=>globalThis.arb('tool-abort'),{once:true});
 await new Promise(r=>setTimeout(r,Number(process.env.ARB_DELAY)));globalThis.arb('tool-finished')}
 return {content:[{type:'text',text:'done'}],details:{}}}})
}}""")


class Model(BaseHTTPRequestHandler):
    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        names = [
            t["function"]["name"]
            for t in data.get("tools", [])
            if t["type"] == "function"
        ]
        i = sum(m["role"] == "tool" for m in data["messages"])
        print("model", i, names, flush=True)
        delta = {"role": "assistant", "content": "Finished"}
        if i:
            print(
                "response", str(data["messages"][-1].get("content"))[:190], flush=True
            )
        if i < 2 and "dispatch_action" in names:
            delta = {
                "role": "assistant",
                "tool_calls": [
                    {
                        "index": 0,
                        "id": "call_" + str(i),
                        "type": "function",
                        "function": {
                            "name": "dispatch_action",
                            "arguments": json.dumps(
                                {"id": ["arb_pause", "arb_second"][i], "args": {}}
                            ),
                        },
                    }
                ],
            }
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for d, finish in [
            (delta, None),
            ({}, "tool_calls" if "tool_calls" in delta else "stop"),
        ]:
            msg = {
                "id": "chatcmpl-test",
                "object": "chat.completion.chunk",
                "created": int(time.time()),
                "model": "probe",
                "choices": [{"index": 0, "delta": d, "finish_reason": finish}],
            }
            self.wfile.write(("data: " + json.dumps(msg) + "\n\n").encode())
        self.wfile.write(b"data: [DONE]\n\n")


server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
threading.Thread(target=server.serve_forever, daemon=True).start()
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
token = secrets.token_hex(32)
env = {
    "PATH": os.environ["PATH"],
    "HOME": str(root),
    "OPENCLAW_STATE_DIR": str(state),
    "OPENCLAW_CONFIG_PATH": str(state / "openclaw.json"),
    "OPENCLAW_GATEWAY_PORT": str(port),
    "OPENCLAW_GATEWAY_TOKEN": token,
    "OPENCLAW_DISABLE_BONJOUR": "1",
    "ARB_TRACE": str(trace),
    "ARB_DELAY": os.getenv("ARB_DELAY", "14000"),
}
cfg = {
    "gateway": {
        "mode": "local",
        "bind": "loopback",
        "port": port,
        "auth": {"mode": "token", "token": token},
    },
    "plugins": {"allow": ["arb", "openai"], "entries": {"arb": {"enabled": True}}},
    "agents": {
        "defaults": {
            "workspace": str(root / "workspace"),
            "model": {"primary": "fixture/probe"},
        }
    },
    "models": {
        "providers": {
            "fixture": {
                "baseUrl": f"http://127.0.0.1:{server.server_port}/v1",
                "api": "openai-completions",
                "apiKey": "fixture",
                "models": [
                    {
                        "id": "probe",
                        "name": "probe",
                        "contextWindow": 128000,
                        "maxTokens": 8192,
                    }
                ],
            }
        }
    },
    "tools": {"alsoAllow": ["arb_pause", "arb_second"]},
}
write(state / "openclaw.json", cfg)
cli = shutil.which("openclaw")
if (
    not cli
    or not (Path(cli).resolve().parent / "package.json").exists()
    or json.loads((Path(cli).resolve().parent / "package.json").read_text())["version"]
    != "2026.12.21"
):
    raise RuntimeError("requires local openclaw 2026.12.21")


def run(*args):
    return subprocess.check_output(
        [cli, *args], env=env, cwd=root, timeout=45, text=True
    )


with open(root / "log", "w") as log:
    p = subprocess.Popen(
        [
            "node",
            "--import",
            str(Path("observe.mjs").resolve()),
            str(Path(cli).resolve()),
            "gateway",
            "run",
            "--port",
            str(port),
        ],
        env=env,
        cwd=root,
        stdout=log,
        stderr=log,
    )
    try:
        for _ in range(90):
            if p.poll() is not None:
                raise RuntimeError("gateway stopped")
            try:
                socket.create_connection(("127.0.0.1", port), 0.3).close()
                break
            except OSError:
                time.sleep(0.5)
        else:
            raise TimeoutError()
        job = json.loads(
            run(
                "cron",
                "add",
                "--name",
                "arb",
                "--every",
                "1h",
                "--session",
                "isolated",
                "--message",
                "Use arb_pause and then arb_second",
                "--tools",
                "arb_pause,arb_second",
                "--timeout-seconds",
                "10",
                "--no-deliver",
                "--json",
            )
        )
        print(run("cron", "run", job.get("job", job)["id"]), flush=True)
        for _ in range(300):
            if trace.exists() and "runner-" in trace.read_text():
                break
            time.sleep(0.1)
        else:
            raise TimeoutError("missing runner settlement")
        cfg["plugins"]["entries"]["arb"]["enabled"] = False
        write(state / "next", cfg)
        (state / "next").replace(state / "openclaw.json")
        time.sleep(25)
    finally:
        p.terminate()
        try:
            p.wait(15)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
        server.shutdown()
        if trace.exists():
            print(trace.read_text())

events = [json.loads(line) for line in trace.read_text().splitlines()]
for line in (root / "log").read_text().splitlines():
    for text, event in [
        ("config change detected", "reload-start"),
        ("Plugin replacement applied", "replacement"),
        ("config hot reload applied", "reload-applied"),
    ]:
        if text in line and "arb" in line:
            events.append(
                {
                    "event": event,
                    "ms": round(
                        datetime.fromisoformat(line.split()[0]).timestamp() * 1000
                    ),
                }
            )
events.sort(key=lambda e: e["ms"])
start = events[0]["ms"]
for e in events:
    e.pop("pid", None)
    e["ms"] -= start
names = [e["event"] for e in events]
assert (
    names.count("runner+")
    == names.count("runner-")
    == names.count("arb_pause")
    == names.count("tool-finished")
    == 1
)
assert "reload-applied" in names and "replacement" in names
assert "lease+" in names and "lease-error" not in names
assert sorted(e["id"] for e in events if e["event"] == "lease+") == sorted(
    e["id"] for e in events if e["event"] == "lease-"
)
delay = int(env["ARB_DELAY"])
if delay >= 10000:
    assert (
        names.index("deadline") < names.index("tool-finished")
        and "arb_second" not in names
    )
    assert "tool-abort" in names and "drain" in names
else:
    assert "deadline" not in names and names.index("arb_second") > names.index(
        "tool-finished"
    )
print("RESULT", json.dumps({"delay": delay, "events": events}))
shutil.rmtree(root)
