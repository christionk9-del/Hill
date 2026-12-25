"""Runs the farm script against the released Skyrim Ventures script.

usage: python3 test_farm.py <PlainsFarm.esp> <pex dir> <Skyrim Ventures pex dir>
"""
import math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "skyrim-ventures/tests"))
import esp
from pexvm import Pex, Script

plugin, pexdir, skv = sys.argv[1:4]
recs = esp.read(plugin)
assert [r["type"] for r in recs] == ["TES4", "QUST"]
f = dict(recs[1]["fields"])
assert f["EDID"] == b"PLF_FarmQuest\0" and esp.vmad(f["VMAD"])[2] == {"PLF_FarmQuest": {"PlayerRef": 0x14}}


class Marker:
    disabled = True

    def call(self, fn, *a):
        fn = fn.lower()
        if fn == "isdisabled":
            return self.disabled
        assert fn in ("enable", "disable")
        self.disabled = fn == "disable"


class Player:
    distance = 99999.0

    def call(self, fn, *a):
        assert fn.lower() == "getdistance"
        return self.distance


class World:
    def __init__(self, ventures=True, markers=True):
        self.notes, self.next = [], None
        st = {("utility", "getcurrentgametime"): lambda: 50.0, ("math", "floor"): math.floor,
              ("debug", "notification"): self.notes.append,
              ("game", "getformfromfile"): lambda i, n: self.land if (i, n) == (0x804, "SkyrimVentures.esp") else None}
        reg = {"registerforsingleupdategametime": lambda h: setattr(self, "next", h)}
        self.land = Script(Pex(f"{skv}/SKV_EstateQuest.pex"), st, {**reg}) if ventures else None
        if ventures:
            self.land.call("OnInit")
        self.farm, self.player = Script(Pex(f"{pexdir}/PLF_FarmQuest.pex"), st, reg), Player()
        self.farm.setprop("PlayerRef", self.player)
        self.m = [Marker() for _ in range(3)]
        if markers:
            for i, m in enumerate(self.m, 1):
                self.farm.setprop(f"Level{i}Marker", m)
        self.farm.call("OnInit")

    def hour(self):
        self.next = None
        self.farm.call("OnUpdateGameTime")
        assert self.next == 1.0
        return sum(not m.disabled for m in self.m)


w = World()
L = w.land.v
assert w.hour() == 0
L["bought"][0] = True
for guards in (False, True):
    L["guarded"][0] = guards
    for level in (0, 1, 2, 3, 1, 0):
        L["level"][0] = level
        assert w.farm.call("VenturesLevel") == level and w.hour() == level
        assert [m.disabled for m in w.m] == [i >= level for i in range(3)]
print("ok   follows the level, with and without guards")
L["level"][0] = 2; w.player.distance = 500.0; assert w.hour() == 0
w.player.distance = 5000.0; assert w.hour() == 2
print("ok   waits until the player steps away")
L["bought"][0], L["level"][0] = False, 0; assert w.hour() == 0
print("ok   disappears when the land is sold")
w.player.distance = 10.0
for n in (3, 1, 0, 2):
    w.farm.call("SetTestLevel", n); assert w.hour() == n
w.farm.call("EndTest"); assert w.hour() == 0
print("ok   test commands")
assert World(ventures=False).hour() == 0
w = World(markers=False); w.hour(); w.farm.call("SetTestLevel", 1); assert "aren't filled in" in w.notes[-1]
print("ok   safe without Skyrim Ventures or before the markers are set")
