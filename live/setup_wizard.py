"""Asks a few questions, checks the login, and writes config.json. Places no orders."""
import getpass
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from live.projectx import ProjectX, ApiError  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, "config.json")


def ask(q, default, ok):
    while True:
        a = input(f"{q} [{default}]: ").strip() or str(default)
        if ok(a):
            return a
        print("  Sorry, that is not one of the choices.")


def pick_accounts(accts):
    print("\nYour accounts:")
    for i, a in enumerate(accts, 1):
        print(f"  {i}. {a['name']}   balance ${a.get('balance', 0):,.2f}" + ("" if a.get("canTrade", True) else "   (cannot trade now)"))
    good = lambda s: all(p.strip().isdigit() and 1 <= int(p) <= len(accts) for p in s.split(","))
    nums = ask("Which should the bot trade? Numbers separated by commas", "1", good)
    return [accts[i - 1] for i in sorted({int(p) for p in nums.split(",")})]


def main(api_class=ProjectX, store=None, config=CONFIG):
    if store is None:
        import keyring
        store = lambda u, k: keyring.set_password("topstep-bot", u, k)
    print("\n=== Topstep bot setup ===\nYou need your TopstepX username and an API key (TopstepX > Settings > API).")
    while True:
        user = input("TopstepX username: ").strip()
        key = getpass.getpass("API key (hidden while you paste): ").strip()
        api = api_class("https://api.topstepx.com", user, key)
        try:
            api.login()
            accts = api.accounts()
            contract = api.find_contract("MNQ")
            break
        except ApiError as e:
            print(f"  Could not sign in: {e}\n  Check the username, the key and your API subscription, then try again.")
    print(f"Signed in. Trading contract: {contract.get('name', contract['id'])}")
    if not accts:
        raise SystemExit("No active accounts on this login.")
    chosen = pick_accounts(accts)
    size = int(ask("MNQ contracts per account (press Enter for 2, or type 1 or 3)", 2, lambda s: s in ("1", "2", "3")))
    combine = ask("Are these accounts still in the Trading Combine? (y/n)", "y", lambda s: s.lower() in ("y", "n")).lower() == "y"
    print("\nPractice mode runs on live prices and logs every trade but sends NO orders.")
    live = input("Press Enter for practice mode, or type LIVE to send real orders to these accounts: ").strip() == "LIVE"
    cfg = json.load(open(os.path.join(HERE, "config.example.json")))
    cfg.update(username=user, accounts=[a["name"] for a in chosen], contracts_per_account=size, dry_run=not live,
               daily_loss_limit=min(600 * size, 1000), profit_target=3000 if combine else None)
    store(user, key)                       # key goes to the computer's password store, never into a file
    json.dump(cfg, open(config, "w"), indent=2)
    print(f"\nSaved. Mode: {'LIVE ORDERS' if live else 'PRACTICE (no orders)'}, {size} MNQ on {', '.join(cfg['accounts'])}.")
    print("Use 'Start' each weekday before 9:30 AM New York time.")
    return cfg


if __name__ == "__main__":
    main()
