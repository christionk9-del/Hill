# Building Plains Farm in the Creation Kit

You'll place a farm near Whiterun that grows as you level up Plains Farm in your ledger:

- **Level 1:** wheat fields and a fence
- **Level 2:** a barn and animals
- **Level 3:** a mill

This is a separate mod. It reads your farm's level from Skyrim Ventures and doesn't change that mod. The scripts are already done. Your job is to place objects and link them to three markers.

Menu names can differ slightly between Creation Kit versions.

## Before you start

**Don't enable PlainsFarm on your real save until the farm is finished.** A save remembers the mod as it was when first loaded, so markers you add later may be ignored. Test on a new game or a spare save instead.

1. In Steam, search for **Skyrim Special Edition: Creation Kit** and install it. It's free, and you need the Steam version of Skyrim.
2. Start it once. If it asks to extract the script files (`Scripts.zip`), choose **Yes**.
3. Install `PlainsFarm-starter.zip` with your mod manager.
   - **Vortex:** install, enable, then click **Deploy**.
   - **Mod Organizer 2:** install and enable, then add the Creation Kit to MO2's list of programs and always start it from there. Your saved plugin may land in MO2's **Overwrite** folder. If so, move it into the PlainsFarm mod.

## Step 1: Pick the spot in-game

1. Walk to a flat, empty area of the plains outside Whiterun, away from roads and quest locations.
2. Open the console with `~`. Enter `player.getpos x`, then `player.getpos y`. Write both numbers down.
3. Divide each number by 4096 and round **down**. That gives you the cell to open. For example, 20000 becomes 4, and -6000 becomes -2.

## Step 2: Open the mod

1. In the Creation Kit, choose **File > Data**.
2. Tick **Skyrim.esm** and **PlainsFarm.esp**.
3. Select **PlainsFarm.esp** and click **Set as Active File**. This matters: only the active file gets saved.
4. Click **OK** and wait. Loading can take a few minutes. If warnings appear about the base game, you can skip them.

## Step 3: Go to your spot

1. In the **Cell View** window, set **World Space** to **Tamriel**.
2. Type your two numbers into the **X** and **Y** boxes and click **Go**.
3. Click in the **Render Window** and press `A` if it's too dark.

| Action | Control |
|---|---|
| Rotate the view | Hold Shift and move the mouse |
| Pan | Hold the middle mouse button |
| Zoom | Mouse wheel |
| Drop the selected object to the ground | `F` |
| Duplicate the selected object | Ctrl+D |
| Undo | Ctrl+Z |

**Be careful what you click.** Moving or deleting an object that was already there changes the base game world. Press Ctrl+Z if you do it by mistake.

## Step 4: Place the three markers

1. In the **Object Window**, choose **\*All** and type `XMarker` in the filter box.
2. Drag **XMarker** into the middle of your spot. If you can't see it, press `M` to show markers.
3. Double-click it. Set **Reference Editor ID** to `PLF_Level1`.
4. Tick **Initially Disabled**, then click **OK**.
5. Do the same for two more markers, named `PLF_Level2` and `PLF_Level3`.

## Step 5: Tell the script about the markers

1. In the Object Window, go to **Character > Quest** and open **PLF_FarmQuest**.
2. On the **Scripts** tab, select **PLF_FarmQuest** and click **Properties**.
3. Select **Level1Marker** and click **Edit Value**. Choose the cell your marker is in, then **PLF_Level1**. You can also click **Pick Reference in Render Window** and double-click the marker.
4. Do the same for **Level2Marker** and **Level3Marker**.
5. Leave **PlayerRef** alone. Click **OK** on both windows.
6. Save with **File > Save**.

## Step 6: Test it with one object

Do this before building the whole farm, so any problem is easy to find.

1. Find a fence piece by typing `fence` in the Object Window filter, and drag it near the markers.
2. Double-click it and open the **Enable Parent** tab.
3. Click **Select Reference in Render Window** and double-click the Level 1 marker. Leave **Set Enable State to Opposite of Parent** unticked.
4. Save, start the game on a test save, and go to your spot.
5. In the console, enter `cqf PLF_FarmQuest SetTestLevel 1`. The fence should appear.
6. Enter `cqf PLF_FarmQuest SetTestLevel 0`. It should disappear.

If it works, build the rest.

## Step 7: Build the farm

Use these search words in the Object Window filter. Drag things in, press `F` to settle them on the ground, and rotate them so they look natural.

| Level | Link to | What to place | Search for |
|---|---|---|---|
| 1 | `PLF_Level1` | 20 to 30 crops in rows, a fence, a cart | `wheat`, `cabbage`, `potato`, `fence`, `cart` |
| 2 | `PLF_Level2` | A barn or farmhouse, hay, a cow, chickens | `farmhouse`, `barn`, `stable`, `hay`, `cow`, `chicken` |
| 3 | `PLF_Level3` | A mill, sacks, barrels | `mill`, `windmill`, `sack`, `barrel` |

- **Link as you go.** Link one object to its marker first, then duplicate it with Ctrl+D. Check that the copies kept the same enable parent.
- **Look at how the game does it.** Go to one of the farms outside Whiterun in the Cell View and click objects to see their names. Don't move anything there.
- **Buildings are only for looks.** Their doors won't lead anywhere unless you build an interior, so you may want to leave doors off.
- **Don't change the landscape** in this first version. It makes conflicts with other mods more likely.

## Step 8: Test every level

1. Save and load a test save.
2. Use `cqf PLF_FarmQuest SetTestLevel` with 1, 2, 3 and 0. Check that each level shows the right things.
3. Enter `cqf PLF_FarmQuest EndTest` to go back to your real level.

Then enable it on your main save, after making a backup. The farm checks your level every in-game hour. It only changes when you're a short distance away, so buildings don't pop up around you.

## If something goes wrong

| Problem | Likely cause |
|---|---|
| "The level markers aren't filled in" | Step 5 wasn't saved, or this save first loaded the mod before the markers were set. Try a save that never had PlainsFarm. |
| Objects show at every level | They have no enable parent. Repeat Step 6 for them. |
| Nothing shows with the test commands | PlainsFarm.esp wasn't the active file when you saved, or the mod isn't enabled. |
| The test works, but your real farm never shows | Check that you own Plains Farm at level 1 or higher in the ledger. Then walk away and wait two hours. |
| Followers walk into walls | Expected. Characters don't know about the new buildings until the navmesh (their walking map) is edited. That's a good second project. |
