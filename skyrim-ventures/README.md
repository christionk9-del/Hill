# Skyrim Ventures

An investing mod for Skyrim Special Edition and Anniversary Edition on PC. Buy shares in five businesses, collect weekly dividends, back Khajiit caravans, buy and develop land, pay taxes to the jarls, save or borrow at the bank, and deal with debt collectors if you don't pay. It needs no other mods and no SKSE.

**Status:** version 5. The ledger power has been confirmed to appear in-game. The rest passes automated tests outside the game, but has not been confirmed in Skyrim. Test it on a copy of your save.

## Install

1. Make a new manual save, then back up `Documents\My Games\Skyrim Special Edition\Saves`.
2. In Mod Organizer 2 or Vortex, install `dist/SkyrimVentures.zip` from file and enable it.
3. Load your save and wait a few seconds for the message about your business ledger.
4. Open the magic menu, choose **Powers**, equip **Business Ledger**, and press your shout key.

By hand: extract the zip into Skyrim's `Data` folder and enable `SkyrimVentures.esp` in the game's mod menu.

## Doing business in person

Stand within a few steps of the right person and open the ledger. You can sell, collect, withdraw, repay and pay taxes from anywhere, except for caravan winnings.

| To do this | Stand next to |
|---|---|
| Buy shares in The Bannered Mare | Hulda or Ysolda |
| Buy shares in Riverwood Trader | Lucan or Camilla Valerius |
| Buy shares in Warmaiden's | Adrianne Avenicci or Ulfberth War-Bear |
| Buy shares in Left Hand Mine | Skaggi Scar-Face or Sosia Tremellia |
| Buy shares in East Empire Company | Vittoria Vici (Solitude) or Orthus Endario (Windhelm) |
| Buy or develop land | The hold's jarl or steward |
| Buy investment property | The hold's jarl or steward (jarl or Bulfrek in Dawnstar) |
| Back a caravan or collect winnings | Any friendly Khajiit |
| Deposit with a merchant | Any merchant |
| Deposit with a jarl | A jarl who trusts you |
| Borrow | Any merchant, or a jarl who trusts you |

A jarl trusts you if they count you as a friend, or you have done the work that leads to becoming thane of their hold. In Whiterun, finishing Dragon Rising, which earns the Axe of Whiterun, also counts.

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

## Khajiit caravans

Back one caravan at a time with 500 to 5,000 gold. If it is lost, you lose the whole stake to bandits, corrupt guards, a crooked partner, a dragon or a blizzard.

| Route | Time | Payout, stake included | Chance of loss |
|---|---|---|---|
| Across Skyrim | 7 days | 2 to 3 times | 55 percent |
| To Cyrodiil | 14 days | 3 to 5 times | 70 percent |
| To Elsweyr | 28 days | 5 to 10 times | 84 percent |

## Land and farms

| Land | Price | Full development | Weekly income at levels 1, 2, 3 |
|---|---|---|---|
| Plains Farm | 3,000 | 6,750 | 120, 270, 480 |
| Timber Lot | 4,000 | 9,000 | 160, 360, 640 |
| Honey Orchard | 6,000 | 13,500 | 240, 540, 960 |
| Stone Quarry | 8,000 | 18,000 | 320, 720, 1,280 |
| Vineyard | 12,000 | 27,000 | 480, 1,080, 1,920 |

- Building takes one week for level 1, two for level 2 and three for level 3.
- Raids stop income and building for two to four weeks unless you pay to fix the damage. Guards cut the weekly chance from 8 percent to 2 percent.
- Selling returns three quarters of what the land is worth now plus what you spent on building.
- Land exists only in the ledger. No buildings or fields appear in the world.

## Taxes

- Every four weeks, jarls bill you 2.5 percent of what your shares and land in their hold would sell for. You have two weeks to pay.
- After that, the jarl adds a quarter of the unpaid tax to your bounty in that hold every week, from 40 to 500 gold at a time, until you pay or the bounty reaches 2,000.
- These are real bounties, so guards will act on them. Paying the tax does not clear a bounty you already have.
- Whiterun taxes The Bannered Mare, Riverwood Trader, Warmaiden's, Plains Farm and Timber Lot. The Reach taxes Left Hand Mine and Stone Quarry. Haafingar taxes the East Empire Company and Vineyard. The Rift taxes Honey Orchard.
- Savings and caravans are not taxed.

## The bank

- Savings with merchants earn 1 percent a week, up to 200 gold. Every four weeks there is a 1 in 10 chance that a corrupt merchant takes 20 to 60 percent of them.
- Savings with jarls earn 2 percent a week, up to 400 gold, and are safe from corruption.
- Borrow 1,000, 5,000 or 10,000 gold, one loan at a time. There is a 5 percent fee up front and 6 percent interest a week. Debt stops growing at twice the amount borrowed.
- Loans are due in four to five weeks. You can repay early, in full or in part.
- If a loan is overdue, your savings are taken, merchants' first and then the jarls'. If you still owe money, collectors come every week, when you are outdoors and not fighting or riding.
- You can pay in full, pay half, hand over shares, or fight. Two attack the first time, then three, then four. Killing them does not clear the debt.
- The collectors are the game's own levelled bandits, so they are named "Bandit".

## Land values

Land in each hold gains about 1 percent a week, whether you own any there or not. Some weeks it dips, and it never falls below the starting price or rises above four times it. Building costs and farm income don't change. Selling returns three quarters of what the land is worth now plus what you spent on building.

## Investment property

Each of the nine holds has one house to buy. Tenants pay 3 percent of its value every week, and the value rises with land values in that hold. You can't enter these houses.

| Hold | House | Starting price | Starting rent a week |
|---|---|---|---|
| Whiterun | Plains District house | 8,000 | 240 |
| The Reach | Markarth stone flats | 7,000 | 210 |
| Haafingar | Solitude townhouse | 15,000 | 450 |
| The Rift | Riften canal lodgings | 6,000 | 180 |
| Falkreath | Falkreath cottage | 4,000 | 120 |
| Eastmarch | Windhelm row house | 5,000 | 150 |
| The Pale | Dawnstar boarding house | 4,500 | 135 |
| Hjaalmarch | Morthal lake cabin | 2,500 | 75 |
| Winterhold | Winterhold lodge | 3,000 | 90 |

Tenants have an 8 percent chance of leaving each week, and the house then stands empty for one or two weeks. Selling pays 90 percent of the current value. Whiterun, the Reach, Haafingar and the Rift tax property. The other holds don't.

## Updating from an earlier version

Save, exit the game, replace the old mod with the new zip, and load your save. Your shares, dividends, land, caravan, savings and loan carry over. Existing savings count as savings with merchants.

## Quick test

1. Open the console with `~` and enter `player.additem f 20000`.
2. Stand next to Hulda in The Bannered Mare, open the ledger and buy shares, then check that your gold drops by the right amount.
3. Wait eight in-game days. You should see a dividend message.
4. Open the ledger, collect the dividends, then save, reload and check that your shares are still there.
5. To test the collectors, borrow 1,000 gold, spend it or drop it, keep no savings, and wait 36 days. Then go outdoors, away from towns, and wait up to an hour.

## Removing it

Scripted mods leave data in saves. Go back to a save from before you installed it.

## Changing it

The tuning numbers are at the top of each quest script in `scripts`. Changes to them apply to existing saves. `build.sh` compiles the scripts, generates the plugin, runs the tests and makes the zip. `build/stubs` holds only the function declarations the compiler needs, not Bethesda's sources.
