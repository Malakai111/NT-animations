# nt-track-py

A **hybrid Python reimplementation** of [`teachingcom/nt-track`](https://github.com/teachingcom/nt-track)
&mdash; the Track / Garage / Preview modes for Nitro Type.

The original is a browser **userscript** (JavaScript, bundled with Parcel) that
hooks into the Nitro Type web app's Phaser game and renders custom race tracks
inside the page. Python cannot execute inside a browser page, so a pure-Python
userscript is not possible. This project keeps the split honest:

| Layer | Language | What it does |
|-------|----------|--------------|
| **Layout logic** | Python | Seeded RNG, config constants, deterministic track generation |
| **Renderer** | JavaScript | Pseudo-3D canvas renderer + Nitro Type adapter stub |

Python generates a deterministic **track layout** (JSON). A tiny JavaScript
renderer draws it &mdash; either standalone (preview) or as a userscript.

## Why not pure Python?

A userscript runs in the page's JS runtime to hook Phaser, read game state, draw
with WebGL, play audio, and capture input. None of that is reachable from
Python. What *is* portable &mdash; and faithfully ported here &mdash; is the
deterministic logic: the **Alea** PRNG (identical to the JS `random-seed`
package), the `config.js` tuning constants, and the track-generation math.

## Install

```bash
cd nt-track-py
python -m pip install -e .          # optional; or just run from this directory
python -m pip install -e ".[dev]"   # with pytest
```

No third-party runtime dependencies. Requires Python 3.10+.

## Usage

Emit the layout JSON:

```bash
python -m ntrack generate --seed NEON --lanes 4 --out track.json
```

Build the browser artifacts (userscript + standalone preview + JSON):

```bash
python -m ntrack build --seed NEON --lanes 4 --outdir dist
```

Outputs in `dist/`:

- `preview-2d.html` &mdash; top-down **2D track map**: the segment curvature is
  integrated into a closed circuit and drawn with lane markings, scenery and
  animated cars. Open it directly in a browser.
- `preview.html` &mdash; pseudo-3D road preview of the same layout. No Nitro Type
  account or network needed.
- `nt-track.user.js` &mdash; install in Tampermonkey/Greasemonkey for the Nitro Type
  overlay. The live-site adapter is stubbed (see *Limitations*).
- `track.json` &mdash; the raw layout.

### Car animation preview

Build a standalone page that animates a single Nitro Type car the way the game
does (composited with nt-animator, rendered with PIXI, steered by the mouse):

```bash
python -m ntrack car 372 --outdir dist
```

`372` is a Nitro Type car id; an asset key such as `wflower` works too. Outputs
in `dist/`:

- `car-preview.html` &mdash; the car page; composition, spritesheet frames and the
  spritesheet image are inlined, so only `nt-animator.js` sits next to it.

Every animated car in one page, with a picker (and `cars.html#<asset key>` to
open on a specific car):

```bash
python -m ntrack cars --outdir dist
```

- `cars.html` &mdash; ~10 MB self-contained gallery of all 117 animated cars
- `nt-animator.js` &mdash; vendored browser bundle of
  [teachingcom/nt-animator](https://github.com/teachingcom/nt-animator)

The animation data (compositions, spritesheet frames, car id map, spritesheets)
is vendored in `ntrack/vendor/`, so both pages work offline.

### Race view

Watch a generated track with real animated cars:

```bash
python -m ntrack race --seed NEON --lanes 4 --racers 5 --outdir dist
start dist\race.html
```

- Pseudo-3D road drawn with PIXI from the Python layout (segment curves + lengths),
  with rumble strips, lane dashes and a scrolling sky.
- Racers are real nt-animator car compositions from `ntrack/vendor/` (spinning
  wheels, emitters), scaled by perspective and sorted far-to-near.
- 3-2-1-GO countdown, speed/position/lap HUD, the camera follows the player car.
- `--car wflower,amg` picks specific cars; `--racers N` picks N deterministically
  from the seed. Outputs `race.html`, `nt-animator.js` and `track.json`.

### Loot designer

Design custom loot in the browser and export it:

```bash
python -m ntrack gen --outdir dist
start dist\generate.html
```

- Pick a type (car, trail, nametag, nitro, doodad), a name, a seed and a hue, then hit
  **Generate**. The spritesheet is painted on a canvas at runtime, sliced into PIXI
  textures and composed with nt-animator, so the result is a real animation &mdash;
  spinning wheels, emitting trails, twinkling doodads.
- **PNG** exports the spritesheet, **JSON** the composition + frame map, and
  **Download standalone HTML** a single-file page that plays the design
  (it needs `nt-animator.js` next to it).
- `generate.html?type=trail&seed=1337&hue=190` opens on a specific setup.

### Loot animation preview

Same idea for loot &mdash; trails, nitros, nametags and doodads:

```bash
python -m ntrack loots --outdir dist
start dist\loots.html
```

- `loots.html` (~11 MB) inlines all 199 animated items with a category picker and
  an item picker; `loots.html#trails/binary` deep-links to one.
- Doodads are tiered, so a level selector (1-5) filters the composed children the
  same way the archive does.
- Trails and nitros are particle emitters, so they need WebGL &mdash; the page
  prefers WebGL and falls back to the canvas renderer (particles need WebGL).
  Nitro bursts are made continuous, otherwise the one-shot emitter never restarts.
- A few authored items cannot be built (a layer without a `type`, or `repeater`
  layers, which hit a bug in nt-animator); they are skipped, see `loot_skipped()`.
- Spritesheets live in `ntrack/vendor/loots/` (including the shared
  `particles.png`), the manifest in `loot-data.json` and names/ids in
  `loot-names.json`.

### CLI options

```
--seed TEXT     deterministic seed (same seed -> same track)
--lanes N       number of lanes (1-8, default 4)
--length FLOAT  track length in world units (default 175)
--cars N        number of cars (default 6)
--segments N    number of road segments (default 40)
```

## Deterministic seeds

`ntrack.rng` is a faithful port of the **Alea 0.9** PRNG used by the `random-seed`
npm package. The same seed produces the same sequence in Python and in the
browser, so the Python-generated layout matches what the JS side computes for
that seed.

```python
from ntrack import generate_track
layout = generate_track(seed="NEON")
print(layout.name, layout.lane_count, len(layout.cars))
```

## Project layout

```
ntrack/
  rng.py         Alea PRNG + Random helpers (port of src/rng.js)
  config.py      tuning constants (port of src/config.js)
  track.py       deterministic TrackLayout generator
  userscript.py  JS renderers (pseudo-3D + top-down 2D) and HTML/userscript builders
  carpreview.py  standalone nt-animator car preview + all-cars gallery builders
  lootpreview.py nt-animator loot gallery (trails, nitros, nametags, doodads)
  genpage.py     procedural loot designer (generate.html)
  racepage.py    pseudo-3D race view with nt-animator cars (race.html)
  vendor/        nt-animator bundle, car/loot manifests, id/name maps, spritesheets
  cli.py         `generate` / `build` / `car` / `cars` / `loots` / `gen` / `race` commands
tests/           pytest suite
```

## Car animations (nt-animator)

`ntrack/vendor/nt-animator.js` is the published browser bundle of
[nt-animator](https://github.com/teachingcom/nt-animator) (GPL-3.0-or-later, same
license as this project). Two things use it:

**`car-preview.html` / `cars.html` (the car itself).** `ntrack car 372` composes
the car from the vendored manifest &mdash; body, shadow, wheels and any particle
emitters &mdash; and renders it with PIXI. The spritesheet is sliced into textures at
load time and handed to nt-animator pre-initialised, so nothing is fetched.
Moving the mouse feeds the stage pointer values the composition reads, which is
what makes the car lean and the wheels spin. `ntrack cars` builds the same thing
for all 117 animated cars with a picker; switching disposes the old car and its
textures.

**`preview-2d.html` (track cars).** Each car is a PIXI sprite whose texture is
drawn procedurally in the car colour, and its pace is an `animate()` tween
(keyframes, `easeInOutSine`, `alternate` looping) so cars surge and fall back
instead of sliding at constant speed. Without the bundle it falls back to plain
rectangles.

**`loots.html` (trails, nitros, nametags, doodads).** Same composition pipeline
over the loot categories: sprites are sliced from the vendored sheets, particle
emitters are activated after composing, and doodad tiers are filtered by level.

nt-animator ships as a Parcel CommonJS bundle, so the pages define `window.module`
plus a small `require("url")` shim before including it, and pick the exports up
from `module.exports`.

## Limitations / what is *not* ported

- **The Phaser renderer.** The original `src/views/**` renders with WebGL inside
  the Nitro Type page. Here it is replaced with a dependency-free pseudo-3D canvas
  renderer good enough to preview a layout.
- **Live-site adapter.** `window.NTTRACK` exposes `findGame`, `onRaceStart`,
  `destroy` as no-op stubs. Wiring these requires the Nitro Type game internals
  (game instance, scene graph, car/texture loading), which are not public.
- **Car / paint data.** The original fetches real cars from the Nitro Type API;
  the track preview uses a deterministic placeholder palette. The car pages use
  the real animation data mirrored by the Nitro Type data archive: 117 cars have
  published animation (compositions + spritesheets), the rest do not.

## License

Upstream `nt-track` is GPL-3.0. This port is released under **GPL-3.0-or-later**
to stay compatible.
