"""What the Start / Setup / Stop buttons call: python live/run.py start|setup|stop"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from live import setup_wizard, topstep_bot  # noqa: E402

STOP = os.path.join(setup_wizard.HERE, "STOP")


def main(cmd):
    if cmd == "stop":
        open(STOP, "w").close()
        print("Stop sent. A running bot closes its positions and exits within a few seconds.\n"
              "Check TopstepX to confirm you are flat. If the bot is not running, close positions there yourself.")
        return
    if cmd == "setup" or not os.path.exists(setup_wizard.CONFIG):
        setup_wizard.main()
        if cmd == "setup":
            return
    if os.path.exists(STOP):
        os.remove(STOP)
    cfg = json.load(open(setup_wizard.CONFIG))
    print(f"\n*** {'PRACTICE MODE: no orders are sent' if cfg.get('dry_run', True) else 'LIVE MODE: REAL ORDERS'} ***"
          "\nLeave this window open. Use the Stop button to close positions and quit.\n")
    topstep_bot.run_config(setup_wizard.CONFIG)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "start")
