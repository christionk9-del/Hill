# Big Air Smash

A 3D street racer that runs in the browser. Open `index.html`; there is nothing to build.

- **Steer:** hold the left or right side of the screen, or use the arrow keys. The car accelerates by itself.
- **Nitro:** the Nitro button or Space. **Drift/brake:** the Drift button, Down or Shift.
- Beat five rivals, dodge traffic, smash barriers and jump the broken bridge.
- 3 tracks, 3 cars. Best times are saved in the browser.

| File | What it holds |
| --- | --- |
| `race.js` | Tracks, cars, driving, rivals and traffic. Edit `TRACKS` and `CARS` to change the game. |
| `car.js` | Car models, generated in code |
| `world.js` | Road, terrain, city, trees and sky, generated in code |
| `game.js` | Rendering, effects, sound, dials and controls |
| `test/race.test.js` | Drives every track in every car: `node test/race.test.js` |
| `classic/` | The first version: the one-touch ramp jumping game |

Uses [three.js](https://threejs.org) r128 (MIT, in `vendor/`).
