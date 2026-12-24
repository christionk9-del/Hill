# Big Air Smash

A draft one-touch 3D car jumping game that runs in the browser. Open `index.html`; there is nothing to build.

- **Hold** (touch, mouse or space bar) to drive. In the air, hold to spin back and release to tip forward.
- Land in line with the slope, smash what is in the way and reach the finish before the fuel runs out.
- 12 levels, 6 vehicles, 3 stars per level. Progress is saved in the browser.

| File | What it holds |
| --- | --- |
| `sim.js` | Physics, vehicles and level layouts. Edit `CARS` and `LEVELS` to change the game. |
| `game.js` | Graphics, sound, menus and controls |
| `test/levels.test.js` | A bot that checks every level can be won in every vehicle: `node test/levels.test.js` |

Uses [three.js](https://threejs.org) r128 (MIT, in `vendor/`).
