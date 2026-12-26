# Honshu Drift

A 3D street racer that runs in the browser. Open `index.html`; there is nothing to build.

- **Steer:** hold the left or right side of the screen, or use the arrow keys. The car accelerates by itself.
- **Nitro:** the Nitro button or Space. **Drift/brake:** the Drift button, Down or Shift.
- **In the air:** the same Drift button does a barrel roll. Finish it before you land.
- **Walls:** thread the lit holes, or smash through and lose most of your speed. Amber ones slide.
- **Boost:** five tokens. You start with one, and neon shapes are the main way to earn more: hoops on the road and the holes in walls. Near misses, rolls, dodges and drifts add a little.
- **Speed kicks:** every hoop and hole gives a short burst of speed. Gold hoops, perfect fits and rings of fire give big ones. Values are in `KICK` in `race.js`.
- **Points:** drifts, holes, hoops and rings of fire score, and the five CPU cars score too. Values are in `POINTS` in `race.js`. Points are separate from race position.
- **Grip:** each track has a `wet` value. Wet roads slide further and settle more slowly, and hard slides rumble (screen, sound and phone vibration where supported).
- **Music:** five original beats, synthesised live in `music.js`. M or the Next button skips.
- **Police:** halfway through, pay all your boost (at least 3 tokens) or be chased. They warn before each PIT manoeuvre: swerve or boost clear, or ram them first.
- **Upgrades:** winnings buy engine, nitro, tyres and armour. Police top speed is `COP_TOP`; from about engine level 3 you can lose them.
- 4 tracks, 5 cars. Progress is saved in the browser.

| File | What it holds |
| --- | --- |
| `race.js` | Tracks, cars, driving, rivals and traffic. Edit `TRACKS` and `CARS` to change the game. |
| `car.js` | Car models, generated in code |
| `world.js` | Road, terrain, city, trees and sky, generated in code |
| `music.js` | The beats: edit `SONGS` for patterns, chords and tempo |
| `sound.js` | Engines, gear shifts, tyres and street traffic, synthesised. `ENGINES` sets each car's cylinders and tone |
| `game.js` | Rendering, effects, sound, dials and controls |
| `test/race.test.js` | Drives every track in every car: `node test/race.test.js` |
| `classic/` | The first version: the one-touch ramp jumping game |

Uses [three.js](https://threejs.org) r128 (MIT, in `vendor/`).
