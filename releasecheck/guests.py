"""Two independent Alpine Linux guests on an isolated QEMU socket link."""
import gzip
import json
import os
import select
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

root=Path(sys.argv[1]).resolve()
image=Path(__file__).with_name("init")
env=dict(os.environ,LD_LIBRARY_PATH=f"{root}/usr/lib:{root}/lib")


def boot(node,port,work,stack):
    link="listen" if node==1 else "connect"
    proc=subprocess.Popen([root/"usr/bin/qemu-system-x86_64","-L",root/"usr/share/qemu",
        "-nodefaults","-display","none","-serial","stdio","-no-reboot","-m","192",
        "-accel","tcg","-kernel",root/"boot/vmlinuz-virt","-initrd",work/"ram.gz",
        "-append",f"console=ttyS0 quiet panic=1 node={node}",
        "-netdev",f"socket,id=n,{link}=127.0.0.1:{port}",
        "-device",f"virtio-net-pci,netdev=n,romfile=,mac=52:54:00:12:34:0{node}"],
        env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    stack.callback(proc.wait)
    stack.callback(proc.kill)

    def command(text,marker):
        if text:
            proc.stdin.write((text+"\n").encode())
            proc.stdin.flush()
        data=b""
        end=time.monotonic()+55
        while time.monotonic()<end:
            if select.select([proc.stdout],[],[],1)[0]:
                part=os.read(proc.stdout.fileno(),4096)
                if not part:
                    break
                data+=part
                if marker.encode() in data:
                    return
        raise RuntimeError((node,marker,data[-500:]))
    command("",f"READY-{node}")
    return command


with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
    work=Path(tmp)
    fs=work/"fs"
    for name in ("bin","proc","sys","dev"):
        (fs/name).mkdir(parents=True)
    for name,src in (("bin/busybox",root/"bin/busybox.static"),("init",image)):
        (fs/name).write_bytes(src.read_bytes())
        (fs/name).chmod(0o755)
    for name in ("virtio_net","failover","net_failover"):
        (fs/(name+".ko")).write_bytes(gzip.decompress(next(root.rglob(name+".ko.gz")).read_bytes()))
    archive=subprocess.check_output(["cpio","-o","-H","newc"],cwd=fs,
        input="".join(str(p.relative_to(fs))+"\n" for p in sorted(fs.rglob("*"))).encode())
    (work/"ram.gz").write_bytes(gzip.compress(archive))
    with socket.socket() as s:
        s.bind(("127.0.0.1",0))
        port=s.getsockname()[1]
    db=boot(1,port,work,stack)
    client=boot(2,port,work,stack)
    for policy in ("commit","commit-once"):
        db("reset","RESET")
        client("probe","ONLINE")
        db("listen","LISTENING")
        client("send","SENT")
        db(policy,"ROWS-1")
        db("cut","PARTITION")
        client("probe","BLOCKED")
        client("kill","KILLED")
        db("stop","STOPPED")
        db("heal","HEALED")
        client("probe","ONLINE")
        db("listen","LISTENING")
        client("send","SENT")
        expected=2 if policy=="commit" else 1
        db(policy,f"ROWS-{expected}")
        db("ack","REPLIED")
        client("confirm","CONFIRMED")
        db("stop","STOPPED")
        print(json.dumps(dict(policy=policy,link=["online","blocked","online"],
                              client_exit=137,rows=expected,retry_ack=True)),flush=True)
