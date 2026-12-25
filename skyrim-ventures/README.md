# Skyrim Ventures

An investing mod for Skyrim Special Edition and Anniversary Edition on PC. Buy shares in five businesses, collect weekly dividends, and ride out booms and disasters. It needs no other mods and no SKSE.

**Status:** first version. The compiled scripts pass automated tests outside the game, but it has not been run in Skyrim yet. Test it on a copy of your save.

## Install

1. Make a new manual save, then back up `Documents\My Games\Skyrim Special Edition\Saves`.
2. In Mod Organizer 2 or Vortex, install `dist/SkyrimVentures.zip` from file and enable it.
3. Load your save and wait a few seconds for the message about your business ledger.
4. Open the magic menu, choose **Powers**, equip **Business Ledger**, and press your shout key.

By hand: extract the zip into Skyrim's `Data` folder and enable `SkyrimVentures.esp` in the game's mod menu.

## How it works

| Business | Base share price | Usual weekly dividend | Risk |
|---|---|---|---|
| The Bannered Mare | 250 | 6 to 7 | Low |
| Riverwood Trader | 400 | 12 | Low |
| Warmaiden's | 600 | 21 | Medium |
| Left Hand Mine | 900 | 47 | High |
| East Empire Company | 1500 | 98 | High |

- You can own up to 20 shares in each business.
- Prices and events update every seven in-game days. Dividends wait in the ledger until you collect them.
- Selling costs a 10 percent fee.
- A boom doubles dividends. Trouble stops them and cuts the share price. Wait two to four weeks, or pay to fix it.

## Quick test

1. Open the console with `~` and enter `player.additem f 20000`.
2. Buy shares, then check that your gold drops by the right amount.
3. Wait eight in-game days. You should see a dividend message.
4. Open the ledger, collect the dividends, then save, reload and check that your shares are still there.

## Removing it

Scripted mods leave data in saves. Go back to a save from before you installed it.

## Changing it

The tuning numbers are at the top of `scripts/SKV_LedgerQuest.psc`. Changes to them apply to existing saves. `build.sh` compiles the scripts, generates the plugin, runs the tests and makes the zip. `build/stubs` holds only the function declarations the compiler needs, not Bethesda's sources.
