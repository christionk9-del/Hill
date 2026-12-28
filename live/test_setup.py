"""Checks for the setup wizard, calendar, target stop, order safety and flatten retries. No network, no orders."""
import builtins
import getpass
import json
import logging
import os
import sys
import tempfile
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from live import market_calendar as cal, setup_wizard, topstep_bot as tb  # noqa: E402
from live.engine import Event  # noqa: E402
from live.projectx import ApiError, ProjectX  # noqa: E402

logging.disable(logging.CRITICAL)
ACC = [dict(id=1, name="50KTC-A", balance=53100.0, canTrade=True), dict(id=2, name="50KTC-B", balance=50000.0, canTrade=True)]


class Fake:
    def __init__(self, *a):
        self.sent, self.pos, self.fail_flat, self.tr = [], {}, 0, []
    def login(self): pass
    def accounts(self): return ACC
    def find_contract(self, s): return dict(id="C", name="MNQH7", tickSize=0.25)
    def positions(self, a): return [self.pos[a]] if a in self.pos else []
    def open_orders(self, a):
        if self.fail_flat:
            self.fail_flat -= 1
            raise ApiError("down")
        return []
    def close_position(self, a, c): self.pos.pop(a, None)
    def place(self, a, c, typ, side, size, stop_price=None, tag=None):
        self.sent.append((a, typ, side, size))
        if typ == 2: self.pos[a] = dict(contractId="C", size=size, type=1 if side == 0 else 2, averagePrice=100.0)
        return len(self.sent)
    def trades(self, a, s, e): return self.tr


class Clock:
    def now(self): return datetime(2027, 1, 5, 10, 0, tzinfo=tb.NY)
    def sleep(self, s): pass


def bot(api, **kw):
    b = tb.Bot(dict(accounts=["50KTC-A"], dry_run=False, log_dir=tempfile.mkdtemp(), profit_target=3000, **kw), api, Clock())
    b.contract, b.accounts = dict(id="C"), [tb.Account("50KTC-A", 1)]
    return b


# wizard: practice by default, LIVE only when typed exactly, key never in the file
def wizard(answers):
    path, saved, it = os.path.join(tempfile.mkdtemp(), "c.json"), [], iter(answers)
    builtins.input, getpass.getpass = lambda *_: next(it), lambda *_: "SECRETKEY"
    setup_wizard.main(Fake, lambda u, k: saved.append((u, k)), path)
    assert saved == [("me", "SECRETKEY")] and "SECRETKEY" not in open(path).read()
    return json.load(open(path))

c = wizard(["me", "9", "1,2", "7", "2", "y", ""])
assert c["dry_run"] and c["accounts"] == ["50KTC-A", "50KTC-B"] and c["contracts_per_account"] == 2 and c["daily_loss_limit"] == 1000
assert wizard(["me", "1", "1", "n", "live"])["dry_run"] is True
c = wizard(["me", "1", "1", "n", "LIVE"])
assert c["dry_run"] is False and c["profit_target"] is None and c["accounts"] == ["50KTC-A"]

# calendar
assert cal.closed(date(2027, 1, 18)) and cal.closed(date(2026, 12, 24)) and not cal.closed(date(2027, 1, 5))
assert not cal.in_session(datetime(2026, 12, 24, 13, 0)) and cal.in_session(datetime(2026, 12, 24, 12, 55))

# target: stop when met and consistent, keep going when the best day is too big
api = Fake(); b = bot(api)
api.tr = [dict(creationTimestamp=f"2026-12-{d}T15:00:00Z", profitAndLoss=p, fees=0) for d, p in ((14, 1000), (15, 1100), (16, 1000))]
b._new_day(Clock().now()); assert b.accounts[0].disabled_today
api.tr[0]["profitAndLoss"] = 2500
b._new_day(Clock().now()); assert not b.accounts[0].disabled_today

# entry: market then stop; never add to a position that is already there
ev = Event("entry", 1, 100.0, 90.0, info=dict(R=10, hi=99, lo=80))
api = Fake(); b = bot(api); b._enter(b.accounts[0], ev)
assert [o[1] for o in api.sent] == [2, 4] and b.accounts[0].stop_id
api = Fake(); b = bot(api); api.pos[1] = dict(contractId="C", size=1, type=1, averagePrice=99.0); b._enter(b.accounts[0], ev)
assert not api.sent and not api.pos

# flatten reports failure, then succeeds on a retry
api = Fake(); b = bot(api); api.pos[1] = dict(contractId="C", size=1, type=1, averagePrice=99.0); api.fail_flat = 1
assert b.flatten_all("t") is False and b.flatten_all("t") is True and not api.pos

# a timed-out order is not sent a second time
import requests  # noqa: E402
px = ProjectX("http://x", "u", "k", calls_per_minute=1e9); px.token_time = 9e12; calls = []
def post(*a, **k): calls.append(1); raise requests.Timeout("t")
px.session.post = post
try: px.place(1, "C", 2, 0, 1); raise AssertionError
except ApiError: assert len(calls) == 1

# second copy refuses to start
s = tb.single_instance(47999)
try: tb.single_instance(47999); raise AssertionError
except SystemExit: pass
print("all setup and safety checks passed")
