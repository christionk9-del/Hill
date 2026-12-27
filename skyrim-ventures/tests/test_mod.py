"""Runs the compiled scripts, wired up from the real plugin file.

usage: python3 test_mod.py <plugin.esp> <pex dir> [checks|shares|loans|land|caravan]
"""
import math, random, re, statistics, sys
import esp
from pexvm import Pex, Script

ESP, PEX = sys.argv[1:3]
PART = sys.argv[3] if len(sys.argv) > 3 else "checks"
RECS = {r["id"]: r for r in esp.read(ESP)}
TAX_PEX = Pex(f"{PEX}/SKV_TaxQuest.pex")
PEOPLE_PEX, COURT_PEX = Pex(f"{PEX}/SKV_PeopleQuest.pex"), Pex(f"{PEX}/SKV_CourtQuest.pex")
REALTY_PEX, STEWARD = Pex(f"{PEX}/SKV_RealtyQuest.pex"), 0x50922
KHAJIIT, MERCHANT, JARL = 0x13745, 0x51596, 0x50920
OWNERS = (0x13BA3, 0x1347A, 0x13BB9, 0x133B8, 0x1327A)
FAVORS = {0x267EA: 0xA2C9E, 0x2816C: 0xA2C86, 0x29DB0: 0xA2C9B, 0x2816B: 0x65BDF, 0x28170: 0xA34DE,
          0x267E3: 0xA2CA6, 0x2816E: 0xA34D4, 0x2816D: 0xA34CE, 0x2816F: 0xA34D7}
FAVOR_ORDER = tuple(FAVORS)
HOLDS = (0x267EA, 0x2816C, 0x29DB0, 0x2816B)
CARAVAN_PEX = Pex(f"{PEX}/SKV_CaravanQuest.pex")
ESTATE_PEX = Pex(f"{PEX}/SKV_EstateQuest.pex")
BANK_PEX = Pex(f"{PEX}/SKV_BankQuest.pex")
QUEST_PEX, EFFECT_PEX = Pex(f"{PEX}/SKV_LedgerQuest.pex"), Pex(f"{PEX}/SKV_LedgerEffect.pex")
F = lambda r, t: [d for k, d in r["fields"] if k == t]
FRONT = ("Business shares", "Khajiit caravan", "Land and farms", "Investment property", "Bank", "Taxes", "Who to see", "Close")
byedid = {F(r, "EDID")[0][:-1].decode(): r for r in RECS.values() if F(r, "EDID")}


class Menu:
    def __init__(self, world, rec):
        self.w, self.name = world, F(rec, "EDID")[0][:-1].decode()
        self.text = F(rec, "DESC")[0][:-1].decode()
        self.buttons = [x[:-1].decode() for x in F(rec, "ITXT")]

    def call(self, fn, *args):
        assert fn.lower() == "show" and len(args) == 9 and all(type(a) is float for a in args)
        used = self.text.count("%.0f")
        assert all(a == 0 for a in args[used:]), f"{self.name}: more values than placeholders"
        self.w.shown.append((self.name, self.text % args[:used], args[:used]))
        if len(self.buttons) == 1 and self.w.clicks[:1] != self.buttons:
            return 0  # dismiss simple pop-ups
        want = self.w.clicks.pop(0) if self.w.clicks else self.buttons[-1]
        return self.buttons.index(want)


class Crime:
    gold = 0

    def call(self, fn, *a):
        if fn.lower() == "getcrimegold":
            return self.gold
        assert fn.lower() == "modcrimegold" and a[0] > 0 and a[1] is False
        self.gold += a[0]


class Favor:
    """A base game quest."""
    def __init__(self):
        self.stages, self.completed = set(), False

    def call(self, fn, *a):
        return a[0] in self.stages if fn.lower() == "getstagedone" else {"iscompleted": self.completed}[fn.lower()]


class Person:
    def __init__(self, base=1, race=0x13746, factions=(), hold=None, rank=0, hostile=False, dead=False):
        self.d = dict(getactorbase=base, getrace=race, getcrimefaction=hold, getrelationshiprank=rank,
                      ishostiletoactor=hostile, isdead=dead)
        self.factions = factions

    def call(self, fn, *a):
        return a[0] in self.factions if fn.lower() == "isinfaction" else self.d[fn.lower()]


class Thug:
    def __init__(self):
        self.loaded, self.log = True, []

    def call(self, fn, *a):
        self.log.append(fn.lower())
        return self.loaded


class Outside:
    inside = False

    def call(self, fn, *a):
        assert fn.lower() == "isinterior"
        return self.inside


class Player:
    def __init__(self, gold):
        self.gold, self.powers, self.cell, self.combat, self.thugs = gold, 0, Outside(), False, []

    def call(self, fn, *a):
        fn = fn.lower()
        if fn == "getitemcount":
            return self.gold
        if fn == "additem":
            assert a[1] > 0
            self.gold += a[1]
        elif fn == "removeitem":
            assert 0 < a[1] <= self.gold
            self.gold -= a[1]
        elif fn == "addspell":
            self.powers += 1
            return True
        elif fn in ("isincombat", "isonmount"):
            return self.combat
        elif fn == "getparentcell":
            return self.cell
        elif fn == "getanglez":
            return 90.0
        elif fn == "placeactoratme":
            assert a == (0x3DECB, 4, None)
            self.thugs.append(Thug())
            return self.thugs[-1]
        else:
            raise KeyError(fn)


class World:
    def __init__(self, gold=10000, seed=1, day=57.3):
        self.rng, self.day, self.controls = random.Random(seed), day, True
        self.player, self.shown, self.clicks, self.notes = Player(gold), [], [], []
        self.rt = self.gt = self.bt = self.lt = self.ct = self.tt = None
        self.crime = {h: Crime() for h in FAVORS}
        self.favors = {q: Favor() for q in (*FAVORS.values(), 0x2610C)}
        self.jt = None
        self.everyone()
        st = {("utility", "getcurrentgametime"): lambda: self.day,
              ("utility", "randomfloat"): self.rng.uniform,
              ("utility", "randomint"): self.rng.randint,
              ("math", "floor"): math.floor, ("math", "ceiling"): math.ceil,
              ("game", "ismovementcontrolsenabled"): lambda: self.controls,
              ("game", "getformfromfile"): lambda i, f: {0x803: self.bank, 0x804: self.land, 0x805: self.van, 0x806: self.tax, 0x807: self.people, 0x808: self.court, 0x809: self.realty}.get(i) or self.res(0x1000000 + i) if f == "SkyrimVentures.esp" else None,
              ("game", "findrandomactorfromref"): lambda c, r: self.meet(),
              ("utility", "wait"): lambda s: None,
              ("math", "sin"): lambda d: math.sin(math.radians(d)),
              ("math", "cos"): lambda d: math.cos(math.radians(d)),
              ("debug", "notification"): self.notes.append}
        nat = {"registerforsingleupdate": lambda s: setattr(self, "rt", s),
               "registerforsingleupdategametime": lambda h: setattr(self, "gt", self.day + h / 24)}
        self.q = Script(QUEST_PEX, st, nat)
        self.bank = Script(BANK_PEX, st, {"registerforsingleupdategametime": lambda h: setattr(self, "bt", self.day + h / 24)})
        self.land = Script(ESTATE_PEX, st, {"registerforsingleupdategametime": lambda h: setattr(self, "lt", self.day + h / 24)})
        self.van = Script(CARAVAN_PEX, st, {"registerforsingleupdategametime": lambda h: setattr(self, "ct", self.day + h / 24)})
        self.tax = Script(TAX_PEX, st, {"registerforsingleupdategametime": lambda h: setattr(self, "tt", self.day + h / 24)})
        self.rng2 = random.Random(seed + 1)
        self.people = Script(PEOPLE_PEX, st)
        self.court = Script(COURT_PEX, st, {"registerforsingleupdategametime": lambda h: setattr(self, "jt", self.day + h / 24)})
        self.pt, rng3 = None, random.Random(seed + 2)
        self.realty = Script(REALTY_PEX, {**st, ("utility", "randomfloat"): rng3.uniform, ("utility", "randomint"): rng3.randint},
                             {"registerforsingleupdategametime": lambda h: setattr(self, "pt", self.day + h / 24)})
        # Fill properties exactly as the plugin's VMAD does
        for name, inst in (("SKV_LedgerQuest", self.q), ("SKV_BankQuest", self.bank), ("SKV_EstateQuest", self.land), ("SKV_CaravanQuest", self.van), ("SKV_TaxQuest", self.tax),
                           ("SKV_PeopleQuest", self.people), ("SKV_CourtQuest", self.court), ("SKV_RealtyQuest", self.realty)):
            for k, v in esp.vmad(F(byedid[name], "VMAD")[0])[2][name].items():
                inst.setprop(k, [self.res(x) for x in v] if isinstance(v, list) else self.res(v))
        self.bank.call("OnInit")
        self.land.call("OnInit")
        self.tax.call("OnInit")
        self.court.call("OnInit")
        self.realty.call("OnInit")
        self.e = Script(EFFECT_PEX, st)
        self.e.setprop("LedgerQuest", self.q)
        self.q.call("OnInit")

    def meet(self):
        self.turn = getattr(self, "turn", 0) + 1
        crowd = [self.player, *self.near]
        return crowd[self.turn % len(crowd)] if len(crowd) > 6 else self.rng2.choice(crowd)

    def everyone(self):
        """Stand next to every kind of dealer, so tests can buy freely."""
        self.near = [Person(o) for o in OWNERS] + [Person(factions=(MERCHANT,)), Person(race=KHAJIIT)]
        self.near += [self.jarl(h, rank=1) for h in HOLDS]

    def jarl(self, hold, **k):
        return Person(factions=(JARL,), hold=self.crime[hold], **k)

    def res(self, fid):
        if fid == 0x14:
            return self.player
        if fid == byedid["SKV_LedgerQuest"]["id"]:
            return self.q
        if fid == byedid["SKV_EstateQuest"]["id"]:
            return self.land
        for name, inst in (("SKV_BankQuest", self.bank), ("SKV_PeopleQuest", self.people)):
            if fid == byedid[name]["id"]:
                return inst
        if fid in self.favors:
            return self.favors[fid]
        if fid in self.crime:
            return self.crime[fid]
        r = RECS.get(fid)
        return Menu(self, r) if r and r["type"] == "MESG" else fid

    def update(self):
        if self.rt is not None:
            self.rt = None
            self.q.call("OnUpdate")

    def wait(self, days):
        end = self.day + days
        timers = {"gt": self.q, "bt": self.bank, "lt": self.land, "ct": self.van, "tt": self.tax, "jt": self.court, "pt": self.realty}
        while True:
            t = min(timers, key=lambda k: getattr(self, k) or 1e9)
            if (getattr(self, t) or 1e9) > end:
                break
            self.day = max(self.day, getattr(self, t))
            setattr(self, t, None)
            timers[t].call("OnUpdateGameTime")
        self.day = end

    def ledger(self, *clicks):
        self.clicks, self.shown = list(clicks), []
        if clicks and clicks[0] not in FRONT:
            self.clicks.insert(0, "Business shares")
        self.e.call("OnEffectStart", self.player, self.player)
        self.update()
        assert not self.clicks, f"unused clicks {self.clicks}"

    def var(self, n):
        return self.q.v[n.lower()]


MARE, EEC = "The Bannered Mare", "East Empire Company"


def test_plugin():
    recs = list(RECS.values())
    hd = recs[0]
    assert hd["type"] == "TES4" and hd["flags"] & 0x200, "light flag"
    assert abs(esp.struct.unpack("<f", F(hd, "HEDR")[0][:4])[0] - 1.7) < 1e-6, "loads on older game versions"
    assert [d for d in F(hd, "MAST")] == [b"Skyrim.esm\0"]
    for r in recs[1:]:
        assert r["id"] >> 24 == 1 and 0x800 <= r["id"] & 0xFFFFFF <= 0xFFF, "new light-range records only"
        assert r["ver"] == 44
    for r in recs:
        for v in F(r, "VMAD"):
            ver, fmt, scripts = esp.vmad(v)
            assert (ver, fmt) == (5, 2)
            for name, props in scripts.items():
                want = {n for n, _, _ in Pex(f"{PEX}/{name}.pex").props.values()}
                assert set(props) == want, "every script property is filled"
                for x in props.values():
                    for i in x if isinstance(x, list) else [x]:
                        assert i in RECS or 0 < i < 0x100000, "ours or the base game's"
    for r in recs:
        if r["type"] == "MESG":
            t = F(r, "DESC")[0][:-1].decode()
            assert not re.search(r"%(?!\.0f)", t) and t.count("%.0f") <= 9
            assert len(F(r, "ITXT")) <= 10 and t.isascii()


def test_start():
    w = World()
    w.controls = False
    w.update()
    assert not w.var("Ready") and w.rt, "waits for the intro"
    w.controls = True
    w.q.call("OnInit")
    w.update()
    w.q.call("OnUpdate")
    assert w.var("Ready") and w.player.powers == 1


def test_trading():
    w = World(gold=1000); w.update()
    w.ledger(MARE, "Buy up to 5")
    assert w.player.gold == 0 and w.var("Owned")[0] == 4, "limited by gold"
    w.ledger(MARE, "Buy 1"); assert "SKV_NoGoldMenu" in [s[0] for s in w.shown]
    w.ledger(MARE, "Sell 1", "Sell all")
    assert w.player.gold == 900 and w.var("Owned")[0] == 0, "10% fee"
    w.ledger(MARE, "Sell all"); assert "SKV_NoSharesMenu" in [s[0] for s in w.shown]
    w = World(gold=99999); w.update()
    w.ledger(MARE, *["Buy up to 5"] * 5)
    assert w.var("Owned")[0] == 20 and "SKV_SoldOutMenu" in [s[0] for s in w.shown]
    w.ledger("How this works")


def test_events():
    w = World(gold=100000); w.update()
    w.ledger(EEC, *["Buy up to 5"] * 4)
    seen = set()
    for _ in range(80):
        w.wait(7)
        st = w.var("Status")[4]
        d = w.var("Dividends")
        w.ledger(EEC)
        seen.add(w.shown[2][0])
        if st == 2:
            w.wait(7 * 0.99)
            g = w.player.gold
            if w.var("Status")[4] == 2:
                w.ledger(EEC, "Pay the ransom")
                assert g - w.player.gold == 2250 and w.var("Status")[4] == 0
        w.ledger("Collect dividends")
        assert w.var("Dividends") < 1
    assert seen == {"SKV_CompanyNormal", "SKV_CompanyBoom", "SKV_CompanyTrouble"}
    assert any("in trouble" in n for n in w.notes) and any("booming" in n for n in w.notes)


def test_long_absence():
    w = World(gold=10000); w.update()
    w.ledger(MARE, "Buy up to 5")
    w.day += 7000
    w.gt = None
    s = w.q.steps
    w.q.call("OnUpdateGameTime")
    assert w.var("NextPayday") > w.day and w.gt > w.day and w.q.steps - s < 10000


def test_random_play():
    rng = random.Random(5)
    for seed in range(40):
        w = World(gold=rng.randint(0, 80000), seed=seed); w.update()
        for _ in range(30):
            w.wait(rng.uniform(0, 12))
            i = rng.randrange(5)
            names = [byedid["SKV_MainMenu"]]
            top = [x[:-1].decode() for x in F(names[0], "ITXT")]
            trouble = w.var("Status")[i] == 2 or w.day >= w.var("NextPayday")
            w.ledger(*([top[i]] + ([] if trouble else [rng.choice(["Buy 1", "Buy up to 5", "Sell 1", "Sell all"])])))
            assert all(0 <= o <= 20 for o in w.var("Owned")) and w.player.gold >= 0
            for k, p in enumerate(w.var("Price")):
                b = w.q.call("BasePrice", k)
                assert b * .3 <= p <= b * 1.6


def test_savings():
    w = World(gold=5500); w.update()
    w.ledger("Bank", "Deposit with merchant", "1,000", "Deposit with merchant", "10,000")
    B = w.bank.v
    assert w.player.gold == 0 and B["savings"] == 5500
    w.ledger("Bank", "Deposit with merchant", "100"); assert "SKV_NoGoldMenu" in [s[0] for s in w.shown]
    w.wait(7.1); assert abs(B["savings"] - 5555) < .01
    w.ledger("Bank", "Withdraw from merchant", "Everything")
    assert w.player.gold == 5555 and B["savings"] < 1
    w.ledger("Bank", "Withdraw from merchant", "100"); assert "SKV_NoSavingsMenu" in [s[0] for s in w.shown]
    w.ledger("Bank", "How the bank works")
    w.player.gold = 10**6
    w.ledger("Bank", "Deposit with merchant", "Everything")
    w.wait(7); assert B["savings"] < 10**6 + 202, "interest is capped"


def test_loan():
    w = World(gold=0); w.update(); B = w.bank.v
    w.ledger("Bank", "Borrow", "5,000")
    assert w.player.gold == 5000 and B["debt"] == 5250
    w.ledger("Bank"); assert w.shown[1][0] == "SKV_LoanMenu"
    w.ledger("Bank", "Repay loan", "1,000"); assert B["debt"] == 4250
    w.wait(7.1); assert abs(B["debt"] - 4505) < .01
    w.player.gold = 9000
    w.ledger("Bank", "Repay loan", "As much as I can")
    assert B["debt"] == 0 and w.player.gold == 9000 - 4505
    w.wait(60); assert not w.player.thugs and not B["collectorsdue"]
    # Savings cover an overdue loan before collectors are sent
    w = World(gold=20000); w.update(); B = w.bank.v
    w.ledger("Bank", "Borrow", "1,000", "Deposit with merchant", "10,000")
    w.wait(36); assert B["debt"] == 0 and 8000 < B["savings"] < 10000 and not w.player.thugs


def overdue(gold=0):
    w = World(gold=20000); w.update()
    w.ledger(MARE, "Buy up to 5", "Buy up to 5")
    w.ledger("Bank", "Borrow", "10,000")
    w.player.gold = gold
    w.player.cell.inside = True
    w.wait(36)
    assert w.bank.v["collectorsdue"] and not w.player.thugs, "they wait until you are outdoors"
    w.player.cell.inside = False
    return w


def test_collectors():
    # Refuse: 2, then 3, then 4 attackers. Old ones are removed once out of sight.
    w = overdue(); B = w.bank.v
    w.player.combat = True; w.wait(.2); assert not w.player.thugs, "not during combat"
    w.player.combat = False
    total = 0
    for n in (2, 3, 4, 4):
        w.clicks = ["Refuse and fight"]
        w.wait(.1)
        total += n
        assert len(w.player.thugs) == total and not B["collectorsdue"]
        assert all("startcombat" in t.log for t in w.player.thugs)
        for t in w.player.thugs: t.loaded = False
        w.player.cell.inside = True; w.wait(7); w.player.cell.inside = False
        assert all("delete" in t.log for t in w.player.thugs) and B["debt"] <= 20000
    # Paying half sends them away for a week, paying in full ends it
    d = B["debt"]; w.player.gold = 50000
    w.clicks = ["Pay half"]; w.wait(.1)
    assert abs(B["debt"] - d / 2) <= 1 and len(w.player.thugs) == total
    w.clicks = ["Pay in full"]; w.wait(7.1)
    assert B["debt"] == 0 and not B["collectorsdue"] and len(w.player.thugs) == total
    # No gold: shares are taken, and that alone is not enough here
    w = overdue(); d = w.bank.v["debt"]
    w.clicks = ["Pay in full", "Back", "Hand over shares", "Hand over shares", "Back", "Refuse and fight"]
    w.wait(.1)
    assert sum(w.var("Owned")) == 0 and 0 < w.bank.v["debt"] < d and len(w.player.thugs) == 2
    # Shares worth more than the debt: change is returned
    w = overdue(); w.q.v["owned"][4] = 20; w.q.v["price"][4] = 1500.0; d = w.bank.call("DebtOwed")
    value = w.q.call("PortfolioValue")
    w.clicks = ["Hand over shares"]; w.wait(.1)
    assert w.bank.v["debt"] == 0 and not w.player.thugs
    assert abs(value - w.q.call("PortfolioValue") - d - w.player.gold) < 1


def test_bank_long_absence():
    w = overdue(); w.day += 7000; w.bt = None
    w.bank.call("ProcessWeeks")
    assert w.bank.v["nextweek"] > w.day and w.bank.v["debt"] <= 20000


LAND = "Land and farms"


def test_land():
    w = World(gold=6900, seed=3); w.update(); L = w.land.v
    w.pt = None  # prices stand still here; test_growth covers them
    w.ledger(LAND, "How land works", "Collect income")
    assert "SKV_NoIncomeMenu" in [s[0] for s in w.shown]
    w.ledger(LAND, "Vineyard", "Buy this land"); assert "SKV_NoGoldMenu" in [s[0] for s in w.shown]
    w.ledger(LAND, "Plains Farm", "Buy this land", "Develop", "Develop")
    assert w.player.gold == 6900 - 3000 - 1500 and L["buildweeks"][0] == 1 and "SKV_BusyMenu" in [s[0] for s in w.shown]
    w.wait(7.1); assert L["level"][0] == 1 and L["income"] == 0
    L["troubleweeks"][0] = 0
    w.wait(7); assert 102 <= L["income"] <= 138
    g = w.player.gold; w.ledger(LAND, "Collect income")
    assert w.player.gold - g in range(102, 139) and L["income"] < 1
    # Two weeks for level 2, three for level 3, then no more
    w.player.gold = 5250
    for lvl, weeks in ((2, 2), (3, 3)):
        L["troubleweeks"][0] = 0
        w.ledger(LAND, "Plains Farm", "Develop")
        for _ in range(weeks):
            assert L["level"][0] == lvl - 1
            L["troubleweeks"][0] = 0
            w.wait(7)
        assert L["level"][0] == lvl
    assert w.player.gold == 0
    L["troubleweeks"][0] = 0
    w.ledger(LAND, "Plains Farm", "Develop", "Hire guards"); assert L["guarded"][0] and "SKV_FullMenu" in [s[0] for s in w.shown]
    w.ledger(LAND, "Plains Farm"); assert w.shown[2][0] == "SKV_FarmGuarded" and w.shown[2][2][1] == 480 - 45
    # Raid: no income, can be repaired, sale returns 75% of 9750
    L["troubleweeks"][0] = 3; before = L["income"]
    w.wait(7); assert L["income"] == before and L["troubleweeks"][0] == 2
    w.player.gold = 300; w.ledger(LAND, "Plains Farm", "Pay to replant", "Dismiss guards")
    assert w.player.gold == 0 and L["troubleweeks"][0] == 0 and not L["guarded"][0]
    w.ledger(LAND, "Plains Farm", "Sell", "Keep it"); assert L["bought"][0]
    w.ledger(LAND, "Plains Farm", "Sell", "Sell it")
    assert w.player.gold == 7312 and not L["bought"][0] and L["level"][0] == 0


def test_land_random():
    rng = random.Random(9)
    for seed in range(30):
        w = World(gold=rng.randint(0, 150000), seed=seed); w.update(); L = w.land.v
        for _ in range(40):
            i = rng.randrange(5)
            g0, v0 = w.player.gold, w.land.call("SaleValue", i) if L["bought"][i] else 0
            w.clicks = []
            fn = rng.choice(["BuyLand", "Develop", "Repair"]) if not L["bought"][i] or L["troubleweeks"][i] else "Develop"
            if fn == "BuyLand" and not L["bought"][i] or fn != "BuyLand" and L["bought"][i]:
                w.land.call(fn, i)
            w.wait(rng.uniform(0, 15))
            assert w.player.gold >= 0 and L["income"] >= 0
            assert all(0 <= x <= 3 for x in L["level"]) and all(x >= 0 for x in L["buildweeks"] + L["troubleweeks"])
            assert L["nextweek"] > w.day - .01


def test_land_long_absence():
    w = World(gold=99999); w.update(); w.land.call("BuyLand", 0); w.land.call("Develop", 0)
    w.day += 7000; w.land.call("ProcessWeeks")
    assert w.land.v["nextweek"] > w.day


ROUTES = (("Across Skyrim", 7, 2, 3), ("To Cyrodiil", 14, 3, 5), ("To Elsweyr", 28, 5, 10))


def test_caravan():
    van = "Khajiit caravan"
    w = World(gold=1200); w.update(); V = w.van.v
    w.ledger(van, "How caravans work", "Collect winnings", "Across Skyrim", "2,500")
    assert w.player.gold == 1200 and V["route"] == 0 and w.shown[-2][0] == "SKV_CaravanMenu"
    w.ledger(van, "Across Skyrim", "1,000")
    assert w.player.gold == 200 and V["route"] == 1 and "SKV_CaravanRoad" in [x[0] for x in w.shown]
    w.wait(6.9); w.ledger(van); assert V["route"] == 1, "still travelling"
    reasons = set()
    for name, days, low, high in ROUTES:
        results = set()
        for seed in range(120):
            w = World(gold=500, seed=seed); w.update(); V = w.van.v
            w.ledger(van, name, "500"); assert w.player.gold == 0
            w.wait(days - .1); assert V["route"]
            w.wait(.2)
            x = V["winnings"] / 500
            assert V["route"] == 0 and V["stake"] == 0 and w.ct is None
            assert x == 0 or low - .01 <= x <= high
            results.add(x > 0)
            if x:
                won = V["winnings"]
                w.ledger(van, "Collect winnings"); assert w.player.gold == won and V["winnings"] == 0
            else:
                reasons |= {n for n in w.notes if "stake is lost" in n}
        assert results == {True, False}
    assert len(reasons) == 5
    # Overdue return is picked up when the menu opens, once only
    w = World(gold=500); w.update(); w.ledger(van, "To Elsweyr", "500")
    w.day += 500; w.ct = None; w.ledger(van); assert w.van.v["route"] == 0
    a = w.van.v["winnings"]; w.van.call("OnUpdateGameTime"); assert w.van.v["winnings"] == a


def test_taxes():
    w = World(gold=100000); w.update(); w.pt = None; T = w.tax.v
    w.ledger("Taxes", "How taxes work"); assert w.shown[1][0] == "SKV_TaxClear" and w.shown[1][2] == (28, 0, 100000)
    w.wait(28.1); assert T["owed"] == [0] * 4, "nothing owned, nothing owed"
    w.ledger(MARE, *["Buy up to 5"] * 4)
    w.ledger(EEC, *["Buy up to 5"] * 4)
    w.ledger(LAND, "Honey Orchard", "Buy this land")
    w.ledger(LAND, "Stone Quarry", "Buy this land")
    w.wait(27.8); assert T["owed"] == [0] * 4
    w.wait(.2)
    assert T["owed"][3] == 112 and T["owed"][1] == 150, "2.5% of the sale value"
    assert T["owed"][0] == int(w.q.call("OwnedValue", 0) * .025) and T["owed"][2] == int(w.q.call("OwnedValue", 4) * .025) > 0
    w.ledger("Taxes"); assert w.shown[1][0] == "SKV_TaxDue" and w.shown[1][2][4] == 14
    g = w.player.gold; w.ledger("Taxes", "Pay the Rift", "Pay the Rift")
    assert g - w.player.gold == 112 and "SKV_TaxNothingDue" in [x[0] for x in w.shown]
    w.wait(13.8); assert not any(c.gold for c in w.crime.values()), "two weeks to pay"
    w.wait(.3)
    assert w.crime[HOLDS[1]].gold == 40 and w.crime[HOLDS[0]].gold >= 40 and w.crime[HOLDS[2]].gold >= 40 and w.crime[HOLDS[3]].gold == 0
    w.ledger("Taxes"); assert w.shown[1][0] == "SKV_TaxOverdue"
    w.wait(7); assert w.crime[HOLDS[1]].gold == 80
    w.player.gold = 5; w.ledger("Taxes", "Pay everything"); assert "SKV_NoGoldMenu" in [x[0] for x in w.shown]
    w.player.gold = 50000; owed = sum(T["owed"])
    w.ledger("Taxes", "Pay everything")
    assert w.player.gold == 50000 - owed and T["owed"] == [0] * 4
    before = [c.gold for c in w.crime.values()]
    w.wait(6); assert before == [c.gold for c in w.crime.values()], "paying stops the bounty growing"
    # Never paying: the bounty levels off
    w.wait(7 * 150); assert all(c.gold < 2500 for c in w.crime.values()) and max(c.gold for c in w.crime.values()) >= 2000


def test_in_person():
    w = World(gold=200000); w.update(); w.near = []
    menus = lambda: [x[0] for x in w.shown]
    w.ledger("Who to see"); assert w.shown[0][0] == "SKV_FrontMenuNoKhajiit", "no caravan button"
    # Shares: each owner sells only their own business
    top = [x[:-1].decode() for x in F(byedid["SKV_MainMenu"], "ITXT")][:5]
    ids = ("Mare", "Trader", "Warmaiden", "Mine", "Company")
    for k, base in enumerate((0x13BA3, 0x13BAB, 0x1347A, 0x1347B, 0x13BB9, 0x13B9F, 0x133B8, 0x133B9, 0x1327A, 0x1413B)):
        w.near = [Person(base)]
        w.ledger(top[k // 2], "Buy 1"); assert w.var("Owned")[k // 2] == k % 2 + 1
        other = (k // 2 + 1) % 5
        w.ledger(top[other]); assert menus()[2] == f"SKV_{ids[other]}NormalAway"
    # Selling works from anywhere, in normal and boom times
    w.near = []
    w.ledger(MARE, "Sell 1"); assert w.var("Owned")[0] == 1
    w.var("Status")[0] = 1
    w.ledger(MARE, "Sell all"); assert w.var("Owned")[0] == 0 and "SKV_MareBoomAway" in menus()
    # Khajiit: must be friendly and alive
    for bad in (dict(hostile=True), dict(dead=True)):
        w.near = [Person(race=KHAJIIT, **bad)]; w.ledger(); assert menus()[0] == "SKV_FrontMenuNoKhajiit"
    w.near = [Person(race=KHAJIIT), Person(), Person()]
    w.ledger("Khajiit caravan", "Across Skyrim", "500"); assert w.van.v["route"] == 1
    # Land: the right hold's jarl or steward
    L, plots = w.land.v, ("Plains Farm", "Timber Lot", "Honey Orchard", "Stone Quarry", "Vineyard")
    for i, (hold, steward) in enumerate(((0, 0x13BBA), (0, 0x1A6A2), (3, 0x13349), (1, 0x133B2), (2, 0x13274))):
        w.near = [w.jarl(HOLDS[(hold + 1) % 4])]
        w.ledger(LAND, plots[i]); assert not L["bought"][i] and menus()[2].endswith("ForSaleAway")
        w.near = [w.jarl(HOLDS[hold])]; w.ledger(LAND, plots[i], "Buy this land"); assert L["bought"][i]
        w.near = [Person(steward)]; w.ledger(LAND, plots[i], "Develop"); assert L["buildweeks"][i] == 1
        w.near = []
        w.ledger(LAND, plots[i], "Hire guards", "Dismiss guards", "Hire guards"); assert L["guarded"][i]
        w.ledger(LAND, plots[i], "Sell", "Sell it"); assert not L["bought"][i]


def test_trust():
    w = World(gold=50000); w.update()
    C, menus = w.court.v, lambda: [x[0] for x in w.shown]
    def try_deposit(*near):
        w.near = list(near); before = C["savings"]
        w.ledger("Bank", "Deposit with jarl", *(["1,000"] if expected else []))
        return C["savings"] - before == 1000
    expected = False
    assert not try_deposit() and "SKV_NeedJarl" in menus()
    for hold, quest in FAVORS.items():
        expected = False
        assert not try_deposit(w.jarl(hold)) and "SKV_NeedTrust" in menus()
        w.favors[quest].stages = {0, 200}
        assert not try_deposit(w.jarl(hold)), "quest shut down without a favor"
        w.favors[quest].stages = {0, 10}
        expected = True; assert try_deposit(w.jarl(hold))
        w.favors[quest].stages = set()
        assert try_deposit(w.jarl(hold, rank=1)), "friends count"
        w.favors[quest].completed = True; assert try_deposit(w.jarl(hold))
        w.favors[quest].completed = False
    w.favors[0x2610C].completed = True
    assert try_deposit(w.jarl(HOLDS[0])), "axe of Whiterun"
    expected = False; assert not try_deposit(w.jarl(HOLDS[1])), "only counts in Whiterun"
    # Merchants and loans
    w.near = []; w.ledger("Bank", "Deposit with merchant"); assert "SKV_NeedMerchant" in menus()
    w.ledger("Bank", "Borrow"); assert "SKV_NeedLender" in menus() and w.bank.v["debt"] == 0
    w.near = [w.jarl(HOLDS[1])]; w.ledger("Bank", "Borrow"); assert "SKV_NeedLender" in menus()
    w.near = [w.jarl(HOLDS[1], rank=2)]; w.ledger("Bank", "Borrow", "1,000"); assert w.bank.v["debt"] == 1050
    w.near = []; w.ledger("Bank", "Repay loan", "As much as I can"); assert w.bank.v["debt"] == 0
    g = w.player.gold; b = int(C["savings"]); w.ledger("Bank", "Withdraw from court", "Everything")
    assert w.player.gold == g + b and C["savings"] < 1


def test_court_savings():
    w = World(gold=20000); w.update(); C = w.court.v
    w.ledger("Bank", "Deposit with jarl", "10,000", "Deposit with merchant", "10,000")
    w.wait(7.1); assert abs(C["savings"] - 10200) < .01 and abs(w.bank.v["savings"] - 10100) < .01
    # Corruption: about 1 month in 10, a fifth to three fifths, never the court's
    hits = 0
    for seed in range(400):
        w = World(gold=20000, seed=seed); w.update()
        w.bank.v["savings"], w.court.v["savings"] = 10000.0, 10000.0
        w.wait(28.1)
        full = 10000 * 1.01 ** 4
        if w.bank.v["savings"] < full - 1:
            hits += 1
            assert .38 < w.bank.v["savings"] / full < .82 and any("corrupt" in n for n in w.notes)
        assert w.court.v["savings"] > 10800
    assert 22 <= hits <= 60, hits
    # Overdue loans reach court savings too, and only take what is owed
    w = World(gold=0); w.update()
    w.ledger("Bank", "Borrow", "10,000", "Deposit with jarl", "Everything")
    w.court.v["savings"] = 20000.0
    w.wait(36); assert w.bank.v["debt"] == 0 and 5000 < w.court.v["savings"] < 12000 and not w.player.thugs


def test_scan_finds_everyone():
    """In a crowd of six, the right person is almost always noticed."""
    w = World(); w.update()
    w.near = [Person() for _ in range(5)] + [Person(race=KHAJIIT)]
    w.meet = lambda: w.rng2.choice([w.player, *w.near])
    found = 0
    for _ in range(500):
        w.people.call("Look"); found += w.people.call("KhajiitNear")
    assert found >= 485, found


ESTATE = "Investment property"
HOUSES = ("Whiterun", "The Reach", "Haafingar", "The Rift", "Falkreath", "Eastmarch", "The Pale", "Hjaalmarch", "Winterhold")
HOUSE_IDS = ("Whiterun", "Reach", "Haafingar", "Rift", "Falkreath", "Eastmarch", "Pale", "Hjaalmarch", "Winterhold")
STEWARDS = (0x13BBA, 0x133B2, 0x13274, 0x13349, 0x13659, 0x14135, 0x13613, 0x135E7, 0x1C182)
house = lambda k, *clicks: (ESTATE, *(["More holds"] if k > 4 else []), HOUSES[k], *clicks)


def test_growth():
    w = World(gold=50000); w.update(); G, L = w.realty.v, w.land.v
    price = lambda i: w.land.call("MarketPrice", i)
    base = [w.land.call("LandPrice", i) for i in range(5)]
    assert [price(i) for i in range(5)] == base
    # Each plot follows its own hold, owned or not
    for i, h in enumerate((0, 0, 3, 1, 2)):
        G["growth"] = [1.0] * 9; G["growth"][h] = 1.5
        assert price(i) == base[i] * 1.5
        w.ledger(LAND, ("Plains Farm", "Timber Lot", "Honey Orchard", "Stone Quarry", "Vineyard")[i])
        assert w.shown[2][2][:2] == (base[i] * 1.5, 50)
    G["growth"] = [1.0] * 9
    w.ledger(LAND, "Plains Farm", "Buy this land", "Develop"); assert w.player.gold == 45500
    assert w.land.call("SaleValue", 0) == 3375
    # Building and income don't grow, so building to resell loses money at any price
    G["growth"][0] = 4.0
    assert w.land.call("SaleValue", 0) == 3375 + 6750 and w.land.call("DevelopCost", 0, 1) == 2250 and w.land.call("IncomeAt", 0, 3) == 480
    v = w.land.call("SaleValue", 0); L["buildweeks"][0], L["level"][0] = 0, 1
    w.ledger(LAND, "Plains Farm", "Develop"); assert w.land.call("SaleValue", 0) - v < 2250
    g = w.player.gold; w.ledger(LAND, "Plains Farm", "Sell", "Sell it"); assert w.player.gold - g == int((12000 + 1500 + 2250) * .75)
    # Rises over time, never below the start or above the limit
    after = []
    for seed in range(40):
        w = World(seed=seed); w.update(); G = w.realty.v
        for _ in range(26):
            w.wait(7); assert all(1 <= x <= 4 for x in G["growth"])
        after += G["growth"]
    avg = sum(after) / len(after); assert 1.22 < avg < 1.38, avg
    for _ in range(300): w.wait(7)
    assert all(3.8 < x <= 4 for x in G["growth"])


def test_property():
    w = World(gold=100000); w.update(); R = w.realty.v; menus = lambda: [x[0] for x in w.shown]
    w.ledger(ESTATE, "How property works", "Collect rent"); assert "SKV_NoRent" in menus()
    total = 0
    for k, hold in enumerate(FAVOR_ORDER):
        value = int(w.realty.call("BasePrice", k)); total += value
        w.near = [w.jarl(FAVOR_ORDER[(k + 1) % 9]), Person(factions=(MERCHANT,)), Person(factions=(STEWARD,), hold=None)]
        w.ledger(*house(k)); assert menus()[-3 if k < 5 else -3] == f"SKV_{HOUSE_IDS[k]}HouseAway", menus()
        for seller in (w.jarl(hold), Person(factions=(STEWARD,), hold=w.crime[hold]), Person(STEWARDS[k])):
            g = w.player.gold; w.near = [seller]
            w.ledger(*house(k, "Buy it")); assert R["bought"][k] and R["paid"][k] == value and w.player.gold == g - value
            w.near = []
            w.ledger(*house(k, "Sell", "Keep it")); assert R["bought"][k]
            w.ledger(*house(k, "Sell", "Sell it")); assert not R["bought"][k] and w.player.gold == g - value + int(value * .9 + 1e-6)
        for bad in (dict(hostile=True), dict(dead=True)):
            w.near = [w.jarl(hold, **bad)]; w.ledger(*house(k)); assert f"SKV_{HOUSE_IDS[k]}House" not in menus()
        w.near = [w.jarl(hold)]; w.player.gold = value; w.ledger(*house(k, "Buy it")); assert w.player.gold == 0
        w.player.gold = 100000
    assert total == 55000
    # Rent: 3 percent a week, paid once, from anywhere
    w.near = []; w.wait(7.1)
    due = sum(int(w.realty.call("BasePrice", k) * R["growth"][k] * .03 + 1e-6) for k in range(9))
    assert abs(R["rent"] - due) <= 9 and 1600 < due < 1720
    g = w.player.gold; w.ledger(ESTATE, "Collect rent"); assert abs(w.player.gold - g - due) <= 9 and R["rent"] < 1
    # An empty house pays nothing, then fills again
    R["emptyweeks"] = [2] + [1] * 8; w.wait(7); assert R["rent"] == 0 and R["emptyweeks"][0] == 1
    w.wait(7); assert R["emptyweeks"][0] == 0 and any("moved in" in n for n in w.notes)
    w = World(gold=100); w.update(); w.ledger(*house(0, "Buy it")); assert "SKV_NoGoldMenu" in [x[0] for x in w.shown] and w.player.gold == 100
    # Taxed in the four holds that tax, and nowhere else
    w = World(gold=100000); w.update()
    for k in range(9): w.realty.call("BuyHouse", k)
    for k in range(4): assert w.tax.call("HoldingsValue", k) == w.realty.call("SaleValue", k) > 0
    t = w.tax.call("HoldingsValue", 0); w.realty.v["growth"][0] = 2.0
    assert w.tax.call("HoldingsValue", 0) == 2 * t, "tax follows the value"
    w.day += 7000; w.realty.call("ProcessWeeks"); assert w.realty.v["nextweek"] > w.day


def property_returns(runs=60, weeks=52):
    print(f"Property over {weeks} weeks, all nine houses (55,000 gold)")
    rent = gain = 0
    for seed in range(runs):
        w = World(gold=55000, seed=seed); w.update()
        for k in range(9): w.realty.call("BuyHouse", k)
        for _ in range(weeks): w.wait(7)
        rent += w.realty.v["rent"]; gain += sum(w.realty.call("SaleValue", k) for k in range(9)) - 55000
    print(f"  Rent {rent / runs / weeks:.0f} gold/week   gain if sold at the end {gain / runs:.0f} gold")


def caravan_returns(runs=20000):
    print("\nKhajiit caravan, per trip")
    w = World()
    for kind, (name, *_) in enumerate(ROUTES, 1):
        x = [w.van.call("RollReturn", kind) for _ in range(runs)]
        # Chance of being behind after ten trips with the same stake
        behind = sum(sum(x[i:i + 10]) < 10 for i in range(0, runs, 10)) / (runs / 10)
        print(f"  {name:14} lost {sum(v == 0 for v in x) / runs:.0%}  average return {statistics.mean(x):.2f}x  behind after 10 trips: {behind:.0%}")


def land_returns(runs=50, weeks=52):
    print(f"\nLand over {weeks} weeks, developed as fast as possible: weekly income and weeks to earn back what was spent")
    for guards in (False, True):
        for k in range(5):
            weekly, back = [], []
            for s in range(runs):
                w = World(gold=100000, seed=s); w.update(); L = w.land.v
                w.land.call("BuyLand", k); L["guarded"][k] = guards
                paid = 0
                for wk in range(weeks):
                    if L["level"][k] < 3 and not L["buildweeks"][k]:
                        w.land.call("Develop", k)
                    if wk == 12:
                        paid = L["income"]
                    w.lt = None; w.day = L["nextweek"] + .01; w.land.call("ProcessWeeks")
                weekly.append((L["income"] - paid) / (weeks - 12))
            spent = 100000 - w.player.gold
            m = statistics.mean(weekly)
            print(f"  {w.land.call('PlotName', k):14}{'guards   ' if guards else 'no guards'} spent {spent:6}  {m:5.0f} gold/week  about {spent / m:.0f} weeks")


def borrowed_investing(runs=100):
    """Is borrowing 10,000 to buy shares free money?"""
    print("\nBorrow 10,000, invest for 4 weeks, sell and repay")
    for k in range(5):
        res = []
        for s in range(runs):
            w = World(gold=0, seed=s); w.update()
            w.bank.call("Setup"); w.clicks = ["10,000"]; w.bank.call("Borrow")
            w.q.call("Buy", k, 20); w.wait(28.1)
            w.q.call("Sell", k, 20); w.q.call("CollectDividends")
            res.append(w.player.gold - w.bank.call("DebtOwed"))
        print(f"  {w.q.call('BusinessName', k):20} average {statistics.mean(res):+.0f} gold, ahead in {sum(r > 0 for r in res) / runs:.0%} of runs")


def economy(runs=60, weeks=26):
    print(f"\nEconomy over {weeks} in-game weeks, {runs} runs (profit on money invested, after selling)")
    for k in range(5):
        res = []
        for s in range(runs):
            w = World(gold=30000, seed=s); w.update()
            w.q.call("Buy", k, 20)
            w.wait(7 * weeks + .1)
            w.q.call("Sell", k, 20); w.q.call("CollectDividends")
            res.append((w.player.gold - 30000) / (20 * w.q.call("BasePrice", k)))
        res.sort()
        print(f"  {w.q.call('BusinessName', k):20} median {statistics.median(res):+.0%}  "
              f"worst {res[0]:+.0%}  best {res[-1]:+.0%}")
    # Exploit check: buy dips, sell peaks, never miss a week. Compare with holding.
    trade, hold = [], []
    for s in range(runs):
        for active, out in ((True, trade), (False, hold)):
            w = World(gold=70000 + 6000, seed=s); w.update()
            start = w.player.gold
            for wk in range(weeks):
                for k in range(5):
                    b, p = w.q.call("BasePrice", k), w.var("Price")[k]
                    if w.var("Status")[k] != 2 and w.var("Owned")[k] < 20 and (p < b * .9 if active else True) and w.player.gold > p + 1:
                        w.q.call("Buy", k, 20)
                    elif active and w.var("Owned")[k] and p * .9 > b * 1.1:
                        w.q.call("Sell", k, 20)
                w.wait(7)
            for k in range(5):
                if w.var("Owned")[k]:
                    w.q.call("Sell", k, 20)
            w.q.call("CollectDividends")
            out.append((w.player.gold - start) / weeks)
    print(f"  Owning everything: {statistics.mean(hold):.0f} gold/week   buying dips and selling peaks: {statistics.mean(trade):.0f} gold/week")


if PART.startswith("checks"):
    # "checks" runs everything; "checks:1/3" runs the first of three shares
    which, of = map(int, (PART.partition(":")[2] or "1/1").split("/"))
    for n, f in [x for x in globals().items() if x[0].startswith("test_")][which - 1::of]:
        f()
        print("ok  ", n)
elif PART == "property":
    property_returns()
elif PART == "shares":
    economy(weeks=8)
    economy(weeks=26)
elif PART == "loans":
    borrowed_investing()
elif PART == "caravan":
    caravan_returns()
elif PART == "land":
    land_returns()
