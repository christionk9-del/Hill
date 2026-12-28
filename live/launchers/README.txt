TOPSTEP MNQ BOT - QUICK START

You need
  1. A Topstep account and the TopstepX API add-on (TopstepX > Settings > API). Copy your API key.
  2. Your own Windows PC or Mac. Topstep reportedly does not allow a VPS, VPN or remote server.
  3. Python 3.9 or newer from python.org.

First time
  1. Unzip this folder somewhere permanent, such as Documents.
  2. Open Setup (Windows: Setup.bat, Mac: Setup.command).
     Mac may block it the first time: System Settings > Privacy & Security > Open Anyway.
  3. Enter your username and API key, pick your account, press Enter to keep the preset 2 MNQ,
     and press Enter for PRACTICE mode.

Every weekday
  Open Start before 9:30 AM New York time and leave the window open. Keep the computer plugged in,
  the lid open and the internet on. It flattens after 4:00 PM New York; it can stay open for the next day.
  To quit: open Stop. It closes positions and ends the bot. Then check TopstepX to confirm you are flat.

Going live
  Run practice for at least two weeks. Check logs/daily.csv and the "pts worse than the model" lines.
  Then open Setup again and type LIVE at the last question.
  After passing a Combine, run Setup again to pick the funded account.

Auto-flatten: the bot closes everything by itself when
  - the clock reaches 4:02 PM New York (auto_flatten_time in live/config.json; the strategy exits at 4:00)
  - the day's loss, open trade included, reaches the daily limit ($600 at 1 MNQ, $1,000 at 2 or 3);
    that account is then done for the day
  - it is in a trade and gets no fresh prices for 2 minutes
  - you open Stop
  Fast markets can fill past the limit. Also set a Personal Daily Loss Limit in TopstepX if it is offered:
  that one can work even when your computer is off.

Know this
  - Practice results assume perfect fills. Real fills will be worse.
  - If the computer or internet dies mid-trade, the last stop order stays at the broker, but it stops
    trailing and nothing closes the trade at 4:00 PM. Close it yourself in TopstepX.
  - Closing the window does not close positions. Use Stop.
  - Do not trade the same account by hand while the bot runs: it closes positions it did not open.
  - The program holds market holidays through 2027 only.
