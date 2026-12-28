"""Builds the plug-and-play folder as a zip:  python live/build_zip.py out.zip"""
import os, sys, zipfile
H = os.path.dirname(os.path.abspath(__file__))
CORE = ["engine.py", "projectx.py", "topstep_bot.py", "market_calendar.py", "setup_wizard.py", "run.py", "config.example.json", "requirements.txt"]
with zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir(os.path.join(H, "launchers"))):
        z.write(os.path.join(H, "launchers", f), f"TopstepBot/{f}")
    for f in CORE:
        z.write(os.path.join(H, f), f"TopstepBot/live/{f}")
