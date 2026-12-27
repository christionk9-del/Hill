"""Runs the compiled scripts, wired up from the real plugin file.

usage: python3 test_renown.py <SkyrimRenown.esp> <pex dir>
"""
import math, pathlib, random, re, struct, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "skyrim-ventures/tests"))
import esp
from pexvm import Pex, Script

ESP, PEX = sys.argv[1:3]
RECS = {r["id"]: r for r in esp.read(ESP)}
F = lambda r, t: [d for k, d in r["fields"] if k == t]
S = lambda b: b[:-1].decode()
byedid = {S(F(r, "EDID")[0]): r for r in RECS.values() if F(r, "EDID")}
WPEX = Pex(f"{PEX}/RNR_WorldQuest.pex")
QPEX, EPEX = Pex(f"{PEX}/RNR_RenownQuest.pex"), Pex(f"{PEX}/RNR_PowerEffect.pex")
JARL = 0x50920
HOLDS = (0x267EA, 0x2816C, 0x29DB0, 0x2816B, 0x28170, 0x267E3, 0x2816E, 0x2816D, 0x2816F)


class Crime:
    def __init__(self):
        self.calm = self.violent = 0

    def call(self, fn, *a):
        fn = fn.lower()
        if fn == "getcrimegold":
            return self.calm + self.violent
        setattr(self, {"setcrimegold": "calm", "setcrimegoldviolent": "violent"}[fn], a[0])


class Jarl:
    dead = hostile = False
    factions = (JARL,)

    def call(self, fn, *a):
        return {"isinfaction": a and a[0] in self.factions, "isdead": self.dead, "ishostiletoactor": self.hostile}[fn.lower()]


class Player:
    gold, level, powers = 0, 1, 0

    def __init__(self):
        self.perks = set()

    def call(self, fn, *a):
        fn = fn.lower()
        if fn == "getitemcount": return self.gold
        if fn == "removeitem":
            assert 0 < a[1] <= self.gold
            self.gold -= a[1]
        elif fn == "getlevel": return self.level
        elif fn == "hasperk": return a[0] in self.perks
        elif fn == "addperk": self.perks.add(a[0])
        elif fn == "removeperk": self.perks.discard(a[0])
        elif fn == "addspell":
            self.powers += 1
            return True
        else: raise KeyError(fn)


class Menu:
    def __init__(self, w, rec):
        self.w, self.name, self.text = w, S(F(rec, "EDID")[0]), S(F(rec, "DESC")[0])
        self.buttons = [S(x) for x in F(rec, "ITXT")]

    def call(self, fn, *a):
        used = self.text.count("%.0f")
        assert all(x == 0 for x in a[used:]), self.name
        self.w.shown.append((self.name, a[:used]))
        c = self.w.clicks
        if len(self.buttons) == 1 and c[:1] != self.buttons:
            return 0
        return self.buttons.index(c.pop(0) if c else self.buttons[-1])


class World:
    def __init__(self, level=1, start=True, **stats):
        self.p, self.day, self.controls, self.near = Player(), 40.0, True, []
        self.p.level = level
        self.stats = {"Quests Completed": 0, "Misc Objectives Completed": 0, "Dungeons Cleared": 0, "Dragon Souls Collected": 0, "Murders": 0}
        self.set(**stats)
        self.crime = {h: Crime() for h in HOLDS}
        self.notes, self.shown, self.clicks, rng = [], [], [], random.Random(1)
        st = {("game", "querystat"): lambda s: self.stats[s], ("game", "ismovementcontrolsenabled"): lambda: self.controls,
              ("game", "findrandomactorfromref"): lambda c, r: rng.choice([self.p, *self.near]),
              ("utility", "getcurrentgametime"): lambda: self.day, ("math", "ceiling"): math.ceil,
              ("debug", "notification"): self.notes.append}
        self.q = Script(QPEX, st, {"registerforsingleupdate": lambda s: None, "registerforsingleupdategametime": lambda h: None})
        for k, v in esp.vmad(F(byedid["RNR_RenownQuest"], "VMAD")[0])[2]["RNR_RenownQuest"].items():
            self.q.setprop(k, [self.res(x) for x in v] if isinstance(v, list) else self.res(v))
        self.e = Script(EPEX, st); self.e.setprop("RenownQuest", self.q)
        self.q.call("OnInit")
        if start:
            self.q.call("OnUpdate")

    def set(self, quests=None, misc=None, dungeons=None, dragons=None, murders=None):
        for k, v in zip(self.stats, (quests, misc, dungeons, dragons, murders)):
            if v is not None: self.stats[k] = v

    def res(self, i):
        if i == 0x14: return self.p
        if i in self.crime: return self.crime[i]
        r = RECS.get(i)
        return Menu(self, r) if r and r["type"] == "MESG" else i

    renown = property(lambda s: s.q.v["renown"])
    rep = property(lambda s: s.q.v["reputation"])

    def tick(self, **k):
        self.set(**k); self.q.call("OnUpdateGameTime")

    def page(self, *clicks):
        self.clicks, self.shown = list(clicks), []
        self.e.call("OnEffectStart", self.p, self.p); self.q.call("OnUpdate")
        assert not self.clicks, self.clicks
        return [n for n, _ in self.shown]

    def prices(self):
        assert len(self.p.perks) <= 1
        return int(S(F(RECS[next(iter(self.p.perks))], "EDID")[0])[-2:]) if self.p.perks else 0


def test_plugin():
    hd = RECS[0]
    assert hd["flags"] & 0x200 and F(hd, "MAST") == [b"Skyrim.esm\0"] and abs(struct.unpack("<f", F(hd, "HEDR")[0][:4])[0] - 1.7) < 1e-6
    for r in RECS.values():
        assert r["type"] == "TES4" or (r["id"] >> 24 == 1 and 0x800 <= r["id"] & 0xFFFFFF <= 0xFFF)
        for v in F(r, "VMAD"):
            for name, props in esp.vmad(v)[2].items():
                assert set(props) == {n for n, _, _ in Pex(f"{PEX}/{name}.pex").props.values()}
        if r["type"] == "MESG":
            t = S(F(r, "DESC")[0])
            assert t.isascii() and not re.search(r"%(?!\.0f)", t) and t.count("%.0f") <= 9 and len(F(r, "ITXT")) <= 10
    for i in range(1, 11):
        r = byedid[f"RNR_Prices{i * 5:02}"]
        vals = [struct.unpack("<f", d)[0] for d in F(r, "EPFD")]
        assert len(vals) == 2 and abs(vals[0] - (1 - .05 * i)) < 1e-6 and abs(vals[1] - (1 + .05 * i)) < 1e-6
        assert F(r, "DATA")[0][4 if len(F(r, "DATA")[0]) > 5 else 3] in (0, 1)


def test_start():
    w = World(start=False); w.controls = False; w.q.call("OnUpdate"); assert not w.q.v["ready"]
    w.controls = True; w.q.call("OnUpdate"); w.q.call("OnUpdate")
    assert w.renown == 1 and w.rep == 0 and w.p.powers == 1 and w.prices() == 0
    w = World(level=20, quests=10, dungeons=5, murders=1)
    assert w.renown == 1 + 190 + 50 + 15 and w.rep == 50 and w.prices() == 10, "credit for past deeds"
    w = World(level=80, quests=200, dungeons=100); assert (w.renown, w.rep, w.prices()) == (500, 500, 25)
    w.tick(); assert w.renown == 500, "past deeds are not counted twice"
    w = World(murders=40); assert w.rep == -500


def test_deeds():
    w = World()
    w.p.level = 2; w.tick(); assert w.renown == 11 and w.rep == 0
    w.tick(quests=1); assert w.renown == 16 and w.rep == 10
    w.tick(dungeons=1); assert w.renown == 19 and w.rep == 10
    w.tick(misc=1); assert w.renown == 20 and w.rep == 12
    w.tick(dragons=1); assert w.renown == 25
    w.tick(murders=1); assert w.renown == 25 and w.rep == -38
    n = len(w.notes); w.tick(); assert len(w.notes) == n, "quiet when nothing happens"
    w.p.level = 1; w.tick(); w.p.level = 2; w.tick(); assert w.renown == 25, "level drops can't be farmed"
    w.tick(quests=5000); assert w.renown == 1000 and w.rep == 1000 and w.prices() == 50
    w.tick(murders=500); assert w.rep == -1000


def test_prices_and_ranks():
    w = World()
    for r in range(1, 1001, 7):
        w.q.v["renown"] = r; w.q.call("UpdatePrices"); assert w.prices() == r // 100 * 5
    w.q.v["renown"] = 99; w.q.call("UpdatePrices"); assert w.prices() == 0
    names = {}
    for r in range(-1000, 1001):
        w.q.v["reputation"] = r; k = w.q.call("Rank"); names.setdefault(k, r)
        if r % 50 == 0:
            assert w.page()[0] == "RNR_" + w.q.call("RankName", k)
    assert names == {0: -1000, 1: -749, 2: -399, 3: -99, 4: 100, 5: 400, 6: 750}


def test_festival():
    w = World(); w.p.gold = 12000
    assert w.page("How this works", "Deeds counted")[0] == "RNR_Neutral"
    j = Jarl(); w.near = [j]
    j.dead = True; assert w.page()[0] == "RNR_Neutral"
    j.dead = False; j.hostile = True; assert w.page()[0] == "RNR_Neutral"
    j.hostile = False
    w.page("Throw a festival", "Not now"); assert w.p.gold == 12000
    assert "RNR_FestivalDone" in w.page("Throw a festival", "Pay for the festival") and w.p.gold == 7000 and w.renown == 51
    assert "RNR_FestivalWait" in w.page("Throw a festival") and w.shown[1][1] == (28,) and w.p.gold == 7000
    w.day += 28.1; w.page("Throw a festival", "Pay for the festival"); assert w.p.gold == 2000 and w.renown == 101 and w.prices() == 5
    w.day += 28.1; assert "RNR_NoGold" in w.page("Throw a festival", "Pay for the festival") and w.renown == 101


def test_bounty():
    w = World(); assert "RNR_NoBounty" in w.page("Clear a bounty")
    names = ("Whiterun", "The Reach", "Haafingar", "The Rift", "Falkreath", "Eastmarch", "The Pale", "Hjaalmarch", "Winterhold")
    for h, n in zip(HOLDS, names):
        w.q.v["renown"], w.q.v["reputation"] = 200, 200
        w.crime[h].calm, w.crime[h].violent = 41, 1000
        other = w.crime[HOLDS[(HOLDS.index(h) + 1) % 9]]; other.calm = 7
        w.page("Clear a bounty", n, "Spend renown"); assert w.renown == 147 and w.rep == 200 and w.prices() == 5
        assert w.crime[h].call("getcrimegold") == 0 and other.calm == 7
        w.crime[h].violent = 1000
        w.page("Clear a bounty", n, "Spend reputation"); assert w.rep == 150 and w.renown == 147 and not w.crime[h].violent
        assert "RNR_NoBounty" in w.page("Clear a bounty", n)
    c = w.crime[HOLDS[0]]; c.calm = 1000
    for ren, rep in ((50, 49), (1, -800)):
        w.q.v["renown"], w.q.v["reputation"] = ren, rep
        for how in ("Spend renown", "Spend reputation"):
            assert "RNR_NotEnough" in w.page("Clear a bounty", "Whiterun", how) and (w.renown, w.rep) == (ren, rep) and c.calm == 1000
    w.q.v["renown"] = 51; w.page("Clear a bounty", "Whiterun", "Spend renown"); assert w.renown == 1 and c.calm == 0



class Guard(Jarl):
    guard, fighting, looks = True, False, 0

    def call(self, fn, *a):
        fn = fn.lower()
        if fn == "isguard": return self.guard
        if fn == "isincombat": return self.fighting
        if fn == "setlookat": self.looks += 1; return
        if fn == "clearlookat": self.looks -= 1; return
        return super().call(fn, *a)


class Hunter:
    def __init__(self): self.loaded, self.log = True, []

    def call(self, fn, *a):
        self.log.append(fn.lower())
        return self.loaded


class Outside:
    inside = False

    def call(self, fn, *a):
        assert fn.lower() == "isinterior"
        return self.inside


class Wanderer:
    """The player as RNR_WorldQuest sees them."""
    def __init__(self): self.d, self.cell, self.hunters = dict(isincombat=False, issneaking=False, isonmount=False), Outside(), []

    def call(self, fn, *a):
        fn = fn.lower()
        if fn == "placeactoratme":
            assert a[0] == byedid["RNR_BountyHunter"]["id"]
            self.hunters.append(Hunter()); return self.hunters[-1]
        return {"getanglez": 90.0, "getparentcell": self.cell, **self.d}[fn]


class Wide:
    def __init__(self, rank, seed=1):
        self.rank, self.day, self.controls, self.near, self.notes, self.p = rank, 40.0, True, [], [], Wanderer()
        rng = random.Random(seed)
        self.s = Script(WPEX, {
            ("utility", "getcurrentgametime"): lambda: self.day, ("utility", "wait"): lambda s: None,
            ("utility", "randomfloat"): rng.uniform, ("utility", "randomint"): rng.randint,
            ("game", "ismovementcontrolsenabled"): lambda: self.controls,
            ("game", "findrandomactorfromref"): lambda c, r: rng.choice([self.p, *self.near]),
            ("math", "sin"): lambda d: math.sin(math.radians(d)), ("math", "cos"): lambda d: math.cos(math.radians(d)),
            ("debug", "notification"): self.notes.append},
            {"registerforsingleupdate": lambda s: setattr(self, "next", s)})
        props = esp.vmad(F(byedid["RNR_WorldQuest"], "VMAD")[0])[2]["RNR_WorldQuest"]
        assert props["PlayerRef"] == 0x14 and props["RenownQuest"] == byedid["RNR_RenownQuest"]["id"]
        self.s.setprop("PlayerRef", self.p); self.s.setprop("RenownQuest", self); self.s.setprop("HunterBase", props["HunterBase"])
        self.s.call("OnInit")

    def call(self, fn, *a):
        assert fn.lower() == "rank"
        return self.rank

    def go(self, days=0.0, times=1):
        self.day += days
        for _ in range(times):
            self.next = None; self.s.call("OnUpdate"); assert self.next == 10
        return len(self.p.hunters)


def test_hunter_record():
    r = byedid["RNR_BountyHunter"]
    assert r["type"] == "NPC_" and S(F(r, "FULL")[0]) == "Bounty Hunter"
    assert struct.unpack("<I", F(r, "TPLT")[0])[0] == 0x3DECB
    flags = struct.unpack_from("<H", F(r, "ACBS")[0], 18)[0]
    assert flags == 0x1FFF & ~0x80 & ~0x200, hex(flags)  # all but base data and script


def test_guards():
    said = set()
    for rank in range(7):
        w = Wide(rank); g = w.near = [Guard(), Guard()]
        for _ in range(40):
            w.go(0.13)
        lines = {n for n in w.notes if n.startswith("Guard: ")}
        assert len(lines) == (0 if rank == 3 else 3) and not said & lines and all(x.looks == 0 for x in g)
        assert all(len(n) < 70 for n in w.notes)
        said |= lines
    w = Wide(6); w.near = [Guard()]
    w.go(times=20); assert len(w.notes) == 1, "one greeting, not a stream"
    w.go(1, 20); assert len(w.notes) == 1, "same guard doesn't repeat straight away"
    w.near = [Guard()]; w.go(); assert len(w.notes) == 2
    for k in ("dead", "hostile", "fighting"):
        w = Wide(6); g = Guard(); setattr(g, k, True); w.near = [g]; w.go(times=5); assert not w.notes, k
    w = Wide(6); g = Guard(); g.guard = False; w.near = [g]; w.go(times=5); assert not w.notes
    for k in ("isincombat", "issneaking"):
        w = Wide(6); w.p.d[k] = True; w.near = [Guard()]; w.go(times=5); assert not w.notes, k


def test_hunters():
    for rank in range(1, 7):
        w = Wide(rank)
        for _ in range(60): w.go(1)
        assert not w.p.hunters, "only the evil are hunted"
    counts = set()
    for seed in range(30):
        w = Wide(0, seed); assert w.go() == 0 and "price on your head" in w.notes[0]
        assert w.go(.99) == 0
        n = w.go(2.02); counts.add(n)
        assert all(h.log == ["moveto", "startcombat"] for h in w.p.hunters)
        assert w.go(20, 5) == n, "none while the last ones are still around"
        for h in w.p.hunters: h.loaded = False
        assert w.go() > n and all(h.log[-2:] == ["disable", "delete"] for h in w.p.hunters[:n])
        for h in w.p.hunters: h.loaded = False
        m = len(w.p.hunters); assert w.go(2.9, 5) == m and w.go(3.2) > m
    assert counts == {2, 3}
    # Waits for a good moment
    w = Wide(0); w.go(); w.day += 5
    w.p.cell.inside = True; assert w.go() == 0
    w.p.cell.inside = False; w.controls = False; assert w.go() == 0
    w.controls = True
    for k in ("isincombat", "isonmount"):
        w.p.d[k] = True; assert w.go() == 0
        w.p.d[k] = False
    assert w.go() > 0
    # Redemption ends it, and falling again starts a new countdown
    w = Wide(0); w.go(); w.rank = 1; assert w.go(5) == 0
    w.rank = 0; assert w.go() == 0 and w.go(.9) == 0 and w.go(2.2) > 0


for n, f in list(globals().items()):
    if n.startswith("test_"):
        f(); print("ok  ", n)
