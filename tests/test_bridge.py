import os
import sys
import time
import json
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin"))
import bridge as b


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.board = b.Dashboard(0)
        self.rows = {}
        self.t = 0

    def send(self, **kw):
        self.t += 1
        self.rows.update({k: (v, self.t) for k, v in kw.items()})
        return self.board.update(self.rows, self.t)[1]

    def test_one_success_per_group(self):
        self.send(agent="B", child="T")
        self.send(child="D")
        self.assertEqual(self.send(),"N")
        self.assertEqual(self.send(agent="D"),"N")
        self.assertEqual(self.send(),"C")
        self.assertEqual(self.send(),"N")
        self.send(agent="B")
        self.send(agent="D")
        self.assertEqual(self.send(),"C")

    def test_fast_turn(self):
        rows = {"fast": ("D", int(time.time()*1000))}
        self.assertEqual(self.board.update(rows,1)[1],"N")
        self.assertEqual(self.board.update(rows,2)[1],"C")
        self.assertEqual(self.board.update(rows,3)[1],"N")

    def test_late_error(self):
        self.send(s="B")
        self.send(s="D")
        self.send(s="E")
        self.assertEqual(self.send(),"N")

    def test_failed_or_aborted_not_successful(self):
        for stop in ["X","E","."]:
            self.send(a="B",b="T")
            self.send(a=stop)
            self.send(b="D")
            self.assertEqual(self.send(),"N")

    def test_fire_thresholds_not_repeated(self):
        self.assertEqual(self.send(a="E", b="E"),"N")
        self.assertEqual(self.send(c="E",p="W"),"N")
        self.assertEqual(self.send(p="B"),"F")
        self.assertEqual(self.send(),"N")
        self.assertEqual(self.send(d="E",e="E"),"G")
        self.assertEqual(self.send(f="E",g="E",h="E"),"H")
        self.assertEqual(self.send(h="B"),"N")
        self.assertEqual(self.send(h="E"),"N")
        self.send(**{k:"B" for k in self.rows})
        self.assertEqual(self.send(d="E",e="E",b="E"),"F")

    def test_sleep_wake(self):
        self.assertEqual(self.board.update({},599)[1],"N")
        self.assertEqual(self.board.update({},600)[1],"Z")
        self.assertEqual(self.board.update({"s":("W",1)},606)[1],"N")
        self.assertEqual(self.board.update({"s":("W",1)},1900)[1],"N")

    def test_slots(self):
        self.send(a="B",b="B",c="B")
        self.send(b=".",a="T",d="W")
        self.assertEqual(self.board.slots,dict(a=0,d=1,c=2))
        self.send(**{str(i):"D" for i in range(90)})
        self.assertEqual(len(self.board.slots),64)
        self.assertEqual(self.board.slots["d"],1)
        self.assertEqual(self.board.slots["a"],0)

    def test_linger(self):
        rows={"old":("D",0),"bad":("E",500),"new":("D",59000),"red":("E",61000),"busy":("B",0),"ask":("W",0)}
        self.assertEqual(set(b.fresh(rows,60,61000)),{"new","red","busy","ask"})
        self.assertEqual(set(b.fresh(rows,3600,61000)),set(rows))

    def test_linger_setting(self):
        with TemporaryDirectory() as folder:
            p=Path(folder)
            self.assertEqual(b.settings(p)["linger_seconds"],3600)
            (p/"settings.json").write_text(json.dumps({"linger_seconds":60}))
            self.assertEqual(b.settings(p)["linger_seconds"],60)
            for bad in [1,7200,True,"60"]:
                (p/"settings.json").write_text(json.dumps({"linger_seconds":bad}))
                with self.assertRaises(ValueError):
                    b.settings(p)

    def test_port_discovery(self):
        from serial.tools import list_ports
        devices = [SimpleNamespace(device=d,vid=v,pid=0x1001) for d,v in [
            ("COM5",0x303a),("COM10",None),("COM12",0x2341)]]
        with patch.object(list_ports,"comports",return_value=devices):
            self.assertEqual(b.ports(),["COM5"])
        for d in devices:
            d.device="/dev/tty.usbmodem123"
        with patch.object(list_ports,"comports",return_value=devices),patch.object(
                sys,"platform","darwin"),patch.object(os.path,"exists",return_value=True):
            self.assertEqual(b.ports(),["/dev/cu.usbmodem123"])

    def test_packet(self):
        self.assertEqual(b.packet(b.DEFAULTS,"B"*64),b"C11501N"+b"B"*64+b"\n")
        self.assertTrue(b.packet(dict(b.DEFAULTS,rotation=270,motion=False),"W"*64).startswith(b"C11530N"))

    def test_records_and_ownership(self):
        with TemporaryDirectory() as folder:
            p=Path(folder)
            id="abcde"*4
            for i, status in enumerate(["B","E"]):
                b.atomic(p/f"oc-{i}.json",json.dumps([[id,status,i]]))
            self.assertEqual(b.records(p),{id:("E",1)})
            old=time.time()-8
            os.utime(p/"oc-1.json",(old,old))
            self.assertEqual(b.records(p),{id:("B",0)})
            with b.ownership(p) as primary,b.ownership(p) as secondary:
                self.assertTrue(primary)
                self.assertFalse(secondary)
            with b.ownership(p) as next_leader:
                self.assertTrue(next_leader)


if __name__ == "__main__":
    unittest.main()
