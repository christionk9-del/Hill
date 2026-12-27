# Skyrim Renown

Adds renown and reputation to Skyrim Special Edition and Anniversary Edition. It works on an existing save and doesn't need SKSE or any other mod. It is separate from Skyrim Ventures, and the two can run together.

**Status:** version 2. The compiled scripts and the plugin pass automated checks outside the game. Nobody has played it in Skyrim yet, so make a separate save before you install it.

## Install

1. Install `dist/SkyrimRenown.zip` with your mod manager and enable `SkyrimRenown.esp`.
2. Load your save. After a few seconds, a message says your renown is under Powers.
3. Equip the **Renown** power and use it to open the page.

## Renown (1 to 1000)

| Deed | Renown |
|---|---|
| Level up | 10 |
| Quest completed | 5 |
| Dragon soul collected | 5 |
| Dungeon cleared | 3 |
| Misc objective completed | 1 |
| Festival | 50 |

Every 100 renown makes buying and selling prices 5 percent better, up to 50 percent. This multiplies with Speech perks. The game's own limits on prices still apply.

To throw a festival, stand next to a jarl and use the power. It costs 5,000 gold, once every 28 days.

## Reputation (-1000 to 1000)

| Reputation | Rank |
|---|---|
| -1000 to -750 | Evil |
| -749 to -400 | Villain |
| -399 to -100 | Outlaw |
| -99 to 99 | Neutral |
| 100 to 399 | Respected |
| 400 to 749 | Hero |
| 750 to 1000 | Saint |

A quest gives 10, a misc objective gives 2, and a murder costs 50. Only the game's own Murders count is used, so other kills don't matter.

## How people react

- **Guards** near you say something that fits your rank, at most once every 3 in-game hours. It appears as a message in the corner, without a voice. Guards ignore you while you are neutral, sneaking or fighting.
- **Bounty hunters** come for you while your rank is Evil. Two or three attack outdoors, first after 1 to 3 days and then every 3 to 6 days. They stop once your reputation is above -750. They scale with your level.

## Clearing a bounty

Spend 1 point of renown or good reputation for every 20 gold of bounty, rounded up. Spending renown can also lower your price bonus.

## Starting on an existing save

Past deeds count, but they can't take renown above 500 or reputation past 500 either way.

## Known gaps

- Deeds are read from the game's General Stats every 15 in-game minutes. The **Deeds counted** page shows the numbers the mod sees. They should match the game's own menu.
- Anything the game counts as a quest helps your reputation, including evil ones.

## Updating from version 1

Save and exit, replace the old version, and load your save. Your renown and reputation carry over.

## Build

`CAPRICA=/path/to/caprica ./build.sh`. The requirements are the same as for `../skyrim-ventures`, whose test tools it shares.
