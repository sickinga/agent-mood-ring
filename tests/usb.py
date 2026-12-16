"""Integration test: both plugin APIs -> actual subprocess -> pseudo USB tty, macOS/Linux."""
import sys
import os
import pty
import select
import subprocess
import tempfile
import time
import json
import shutil
import threading
from pathlib import Path
import tty

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
import install

class USB:
    def __init__(self):
        master,slave=pty.openpty()
        tty.setraw(slave)
        self.master,self.slave=master,slave
        self.name=os.ttyname(slave)
        self.lines=[]
        self.greet=False
        self.running=True
        self.thread=threading.Thread(target=self.process,daemon=True)
        self.thread.start()

    def process(self):
        buf=b""
        while self.running:
            if self.greet:
                os.write(self.master,b"CLAWD64/1 IMU=1\r\n")
            if select.select([self.master],[],[],.09)[0]:
                buf+=os.read(self.master,4096)
                while b"\n" in buf:
                    s,buf=buf.split(b"\n",1)
                    self.lines.append(s.decode('ascii'))
                    os.write(self.master,b"C1 OK\r\n")

    def wait(self, pattern, mode="N", timeout=4):
        limit=time.monotonic()+timeout
        expected="C11501"+mode+pattern.ljust(64,".")
        while time.monotonic()<limit:
            if expected in self.lines:
                del self.lines[:self.lines.index(expected)+1]
                return
            time.sleep(.025)
        raise AssertionError((expected,self.lines[-5:]))

    def close(self):
        self.running=False
        self.thread.join()
        os.close(self.master)
        os.close(self.slave)


def test(folder):
    usb=USB()
    try:
        # Keep port name constant when the simulated device is unplugged.
        port=folder/"port"
        port.symlink_to(usb.name)
        install.APP=folder
        install.EXE=sys.executable
        shutil.copy(BASE/"plugin/bridge.py",folder)
        (folder/"settings.json").write_text(json.dumps({"port":str(port)}))
        plugin=folder/"plugin.mjs"
        plugin.write_text(install.plugin_text(False),encoding="utf-8")
        with subprocess.Popen(["node",str(BASE/"tests/events.mjs"),str(plugin)],text=True,
                              stdin=subprocess.PIPE,stdout=subprocess.PIPE) as node:
            try:
                assert node.stdout.readline().strip()=="ready"
                def event(sid,t,version=1,**properties):
                    obj={"type":t,"properties" if version==1 else "data":{"sessionID":sid,**properties}}
                    node.stdin.write(json.dumps(obj)+"\n")
                    node.stdin.flush()
                    assert node.stdout.readline().strip()=="ok"
                def busy(id):
                    event(id,"session.status",status={"type":"busy"})
                time.sleep(.6)
                assert not usb.lines, "No packets are permitted before the beacon"
                usb.greet=True
                usb.wait("")
                busy("secret-session")
                usb.wait("B")
                event("secret-session","message.part.updated",part={
                  "sessionID":"secret-session","type":"tool","callID":"1","tool":"read",
                  "state":{"status":"running","input":{"text":"secret-text"}}})
                usb.wait("T")
                event("secret-session","permission.asked",id="q")
                usb.wait("W")
                event("secret-session","permission.replied",requestID="q")
                usb.wait("T")
                event("secret-session","session.status",status={"type":"retry"})
                usb.wait("R")
                event("child","session.execution.started",2)
                usb.wait("RB")
                event("child","session.tool.input.started",2,id="q",name="question")
                event("child","session.tool.called",2,id="q")
                usb.wait("RW")
                event("child","session.tool.success",2,id="q")
                usb.wait("RB")
                event("child","session.execution.succeeded",2)
                usb.wait("RD")
                event("secret-session","session.idle")
                usb.wait("DD","C")
                for f in (folder/"run").glob("*.json"):
                    assert "secret" not in f.read_text()
                busy("a")
                busy("b")
                busy("c")
                usb.wait("DDBBB")
                for name in "abc":
                    event(name,"session.error",error={"name":"APIError"})
                    event(name,"session.idle")
                usb.wait("DDEEE","F")
                usb.close()
                usb=USB()
                port.unlink()
                port.symlink_to(usb.name)
                usb.greet=True
                event("c","session.execution.interrupted",2,reason="user")
                usb.wait("DDEE",timeout=6)
                print("PASS: v1 + v2 -> USB, parallel sessions, alert, completion, fire, reconnect, no content")
            finally:
                node.stdin.close()
                node.wait(timeout=4)
    finally:
        usb.close()


if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="Clawd test ") as directory:
        test(Path(directory))
