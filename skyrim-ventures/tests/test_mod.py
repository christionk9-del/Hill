"""Runs the compiled scripts, wired up from the real plugin file.

usage: python3 test_mod.py <plugin.esp> <pex dir>
"""
import math, random, re, statistics, sys
import esp
from pexvm import Pex, Script

ESP, PEX = sys.argv[1:3]
RECS = {r["id"]: r for r in esp.read(ESP)}
BANK_PEX = Pex(f"{PEX}/SKV_BankQuest.pex")
QUEST_PEX, EFFECT_PEX = Pex(f"{PEX}/SKV_LedgerQuest.pex"), Pex(f"{PEX}/SKV_LedgerEffect.pex")
F = lambda r, t: [d for k, d in r["fields"] if k == t]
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
        want = self.w.clicks.pop(0) if self.w.clicks else self.buttons[-1]
        return self.buttons.index(want)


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
        self.rt = self.gt = self.bt = None
        st = {("utility", "getcurrentgametime"): lambda: self.day,
              ("utility", "randomfloat"): self.rng.uniform,
              ("utility", "randomint"): self.rng.randint,
              ("math", "floor"): math.floor, ("math", "ceiling"): math.ceil,
              ("game", "ismovementcontrolsenabled"): lambda: self.controls,
              ("game", "getformfromfile"): lambda i, f: {(0x803, "SkyrimVentures.esp"): self.bank}[i, f],
              ("utility", "wait"): lambda s: None,
              ("math", "sin"): lambda d: math.sin(math.radians(d)),
              ("math", "cos"): lambda d: math.cos(math.radians(d)),
              ("debug", "notification"): self.notes.append}
        nat = {"registerforsingleupdate": lambda s: setattr(self, "rt", s),
               "registerforsingleupdategametime": lambda h: setattr(self, "gt", self.day + h / 24)}
        self.q = Script(QUEST_PEX, st, nat)
        self.bank = Script(BANK_PEX, st, {"registerforsingleupdategametime": lambda h: setattr(self, "bt", self.day + h / 24)})
        # Fill properties exactly as the plugin's VMAD does
        for name, inst in (("SKV_LedgerQuest", self.q), ("SKV_BankQuest", self.bank)):
            for k, v in esp.vmad(F(byedid[name], "VMAD")[0])[2][name].items():
                inst.setprop(k, [self.res(x) for x in v] if isinstance(v, list) else self.res(v))
        self.bank.call("OnInit")
        self.e = Script(EFFECT_PEX, st)
        self.e.setprop("LedgerQuest", self.q)
        self.q.call("OnInit")

    def res(self, fid):
        if fid == 0x14:
            return self.player
        if fid == byedid["SKV_LedgerQuest"]["id"]:
            return self.q
        r = RECS.get(fid)
        return Menu(self, r) if r and r["type"] == "MESG" else fid

    def update(self):
        if self.rt is not None:
            self.rt = None
            self.q.call("OnUpdate")

    def wait(self, days):
        end = self.day + days
        while min(self.gt or 1e9, self.bt or 1e9) <= end:
            if (self.gt or 1e9) <= (self.bt or 1e9):
                self.day, self.gt = max(self.day, self.gt), None
                self.q.call("OnUpdateGameTime")
            else:
                self.day, self.bt = max(self.day, self.bt), None
                self.bank.call("OnUpdateGameTime")
        self.day = end

    def ledger(self, *clicks):
        self.clicks, self.shown = list(clicks), []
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
                        assert i in RECS or i in (0x14, 0xF, 0x3DECB)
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
        seen.add(w.shown[1][0])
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
    w.ledger("Bank", "Deposit", "1,000", "Deposit", "10,000")
    B = w.bank.v
    assert w.player.gold == 0 and B["savings"] == 5500
    w.ledger("Bank", "Deposit", "100"); assert "SKV_NoGoldMenu" in [s[0] for s in w.shown]
    w.wait(7.1); assert abs(B["savings"] - 5555) < .01
    w.ledger("Bank", "Withdraw", "Everything")
    assert w.player.gold == 5555 and B["savings"] < 1
    w.ledger("Bank", "Withdraw", "100"); assert "SKV_NoSavingsMenu" in [s[0] for s in w.shown]
    w.ledger("Bank", "How the bank works")
    w.player.gold = 10**6
    w.ledger("Bank", "Deposit", "Everything")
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
    w.ledger("Bank", "Borrow", "1,000", "Deposit", "10,000")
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


for n, f in list(globals().items()):
    if n.startswith("test_"):
        f()
        print("ok  ", n)
economy(weeks=8)
economy(weeks=26)
borrowed_investing()
