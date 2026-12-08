# ICE PEAK

A small climbing game for the Clementina 6502 computer, in the spirit of
the early-80s mountain climbers: jump up through the ice, break the blocks
overhead with your head, keep the marmots and birds off with your hammer, and
pick the edelweiss at the summit.

| Key (or gamepad) | Action |
| --- | --- |
| Arrows / WASD | Walk |
| Z or Space (A) | Jump; break the ice above |
| X (B) | Swing the hammer |
| Enter (Start) | Start |

## How it is made

The game is the test bed for the SDK's sprite stream, actors, maps and
camera, and for Clementina Studio's map layers, stamps and hitboxes.
Everything the player sees is an asset you can open in Studio
(`clementina.yaml`):

- **The art** is in the drawings (`assets/drawings`): the hero, the marmot,
  the bird, the edelweiss and the ice chunk pack into the *Sprites* bank; the
  ice, steel, rock, flag, cloud, stars and far mountains into *Mountain*; the
  font and panel pieces into *UI*. Draw in the drawings; Studio makes the
  tiles. If you edit a drawing file outside Studio, pack it with
  `npm run pack-drawings -- ../games/clementina-icepeak` in clementina-studio.
- **Ice spikes** were made entirely in Studio: the `icicle` drawing (a drop,
  a drip, a growing spike, the spike) is a sprite with its origin at the top,
  an `enemy` box on the spike frame only, and three animations
  (`icicle_form`, `icicle_hang`, `icicle_jolt`); four `icicle` objects hang
  under floors 2, 4, 6 and 8. The game grows each one, drops it when the hero
  passes under it on the floor below, kills the hero it touches and lets it
  form again after it shatters; the hammer shatters it too.
- **The mountain** (`assets/backgrounds/mountain.background.json`) is a
  40 × 80 map. Its **collision boxes** say what is `solid` (rock, steel)
  and what is `ice` (breakable); its **objects** are the marmots (`marmot`), the
  birds and the `prize`; its **regions** are the whole `mountain` (the
  camera's bounds) and the `summit`.
- **Stamps** (`assets/stamps`) are the map's building pieces: `ice`, `hard`,
  `rock`, `cloud`, `flag`, and `hole`, which the game places when the hero
  breaks a block.
- **Shapes and animations** (`assets/shapes`, `assets/animations`) carry
  **hitboxes**: the hero's `body`, the hammer swing's `hammer`, the
  enemies' `enemy` and the prize's `goal`.
- The **overlays** are the title and the HUD; the HUD's placeholders say
  where the score, floor, lives and messages go.

The code (`src/main.s`) is the game's rules only. The library does the rest:

| What | Library |
| --- | --- |
| Scrolling the mountain | `CameraInit`, `CameraSet`, `CameraRegion` |
| What the hero stands on, bumps into, breaks | `MapProbe`, `MapStamp` |
| Enemies appearing as the camera climbs | `NextSpawn` |
| Hammer, enemies and the prize | `ActorHits` on the shapes' hitboxes |
| Reaching the summit | `RegionAt` |
| Drawing every sprite each frame | `SpritesBegin`, `PutAnim`, `SpritesEnd` |
| Animations | `PlayAnim`, `StartAnim`, `TickAnim` |
| HUD | `TextAt`, `PrintDec`, `PrintStr` |
| A new game: the map as it was | `Load`, `MapReset` |

`tools/gen_assets.py` wrote the first version of the assets, drawings
included. From then on they are edited in Studio; running the script again
would overwrite them.

## Build and run

```sh
clementina build
clementina run .
```

or copy `build/sd` to a card and `RUN "BOOT.BAS"`.

`late` (see `build/icepeak.lbl`) counts frames that missed their 60 Hz tick,
for checking speed in the emulator: at 1.2 MHz it counts the start of a game
(which loads and draws the whole map) and, rarely, a frame where the camera
draws a new row while a lot else happens.

## Playtest bot

`tools/play.mjs` plays the game in the SDK's headless emulator: it climbs,
breaks ice, swings at enemies and walks to the prize, logging every floor,
miss and frame that ran late, and saving screenshots. After a build:

    node tools/play.mjs build/sd build/icepeak.lbl play 120

A healthy run takes the peak in about 20 s with `late` in single digits.
`--spike` checks the ice spikes instead: it climbs to floor 1, stands under
the spike there and expects to be killed by it.


## License

GPLv3. See [LICENSE](LICENSE).
