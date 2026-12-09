"""Turtle rules on IBIT daily bars (from Robinhood). Short trades are also re-priced
roughly as buying BITI (-1x daily inverse ETF), close-to-close on the same dates."""
import pandas as pd, turtle

def load(f):
    d = pd.read_csv(f); d.index = pd.to_datetime(d.date, utc=True); return d

ib, bi = load("ibit_1d.csv"), load("biti_1d.csv")
ibp = turtle.prep(ib)
FEE = 0.0005  # spread/slippage estimate; no commission
for start in ("2024-03-15", "2026-01-01"):
    sub = ib[ib.index >= start]
    print(f"\n== from {start}: IBIT buy&hold {(sub.close.iloc[-1]/sub.open.iloc[0]-1)*100:.1f}% ==")
    for sysn in (1, 2):
        for sh in (True, False):
            st, tr, _ = turtle.run(ibp, start, None, system=sysn, shorts=sh, max_lev=1.0, fee=FEE, conservative=True)
            extra = ""
            if sh and len(tr):
                adj = 0
                for _, t in tr[tr.side == "short"].iterrows():
                    move = (t.avg_entry - t.exit) / t.avg_entry
                    if abs(move) > 1e-9 and t.pnl:
                        notional = t.pnl / move
                        adj += notional * (bi.close.asof(t.exit_time) / bi.close.asof(t.entry_time) - 1) - t.pnl
                extra = f" | shorts via BITI (rough): {(st['final']+adj)/100-100:.1f}%"
            print(f"S{sysn} {'long+short' if sh else 'long only '}: {st['ret']:6.1f}%  trades {st['trades']:2d} "
                  f"win {st['win']:.0f}% maxDD {st['dd']:.1f}%{extra}")
