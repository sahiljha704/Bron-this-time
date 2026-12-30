# story.json

Canvas is 1080 x 1920. x goes right, y goes down. Named x slots: farleft 150, left 290, center 540, right 790, farright 930.

## Top level
| key | meaning |
|---|---|
| title, search, sources[] | required. `search` is typed on the phone at the end |
| place {country, city, lat, lon, exact} | country and city required. lat/lon filled and verified from an offline list; `"exact": true` skips the check |
| cast {name: {type, ...}} | required. Optional hair, headwear, facial, outfit, skin, glasses, mask |
| beats[] | required |
| theme | green, blue, sepia, crimson, slate |
| accent | hex colour of the danger |
| voice, speed | default am_onyx, 1.03. Others: am_michael, bm_george, af_heart, bf_emma |
| hook ["..","..."], outro_say, disclaimer | optional overrides |
| captions | "karaoke" (default) or "classic" |
| custom_props | your own SVG objects |

English narration only.

## Beat
`{"say": "...", "mood": "calm|mystery|tension|dread|somber|hope", "pause": 0.2, "shots": [...]}`

## Shot
`set` (required on the first; later shots inherit set and time), `time` night/day/dawn/dusk, `at` (word from `say`, or 0-0.95), `camera`, `shake` 0-20, `transition`, `actors[]`, `props[]`, `fx[]`, `overlays[]`, `sfx[]`, `caption_y`.
Camera and transition are chosen automatically if omitted. Ambience, effect sounds and score are automatic too.

## Actor
`{"who": "mom", "view": "closeup", "x": "left", "expr": "neutral", "expr_to": "terror", "expr_at": 0.5}`
- view: `full`, `mid`, `far` (whole body, y = feet) use `pose`; `medium`, `bust`, `closeup`, `eyes` (upper body, y = head centre) use `hands`.
- move: enter_left/right, exit_left/right, rise, sink, drop_in, approach, recede, collapse, tremble, pop.
- also: size (multiplier), flip, silhouette, delay (seconds), rot.

## Prop
`{"name": "barrel", "x": 540, "y": 1650, "size": 1.1, "anim": "drop", "count": 4, "rows": 2, "layer": "back|mid|front"}`
x, y is the bottom centre. `python scripts/bt.py catalog` lists sizes.

## FX (`{"type": ...}`)
gas, smoke, fog, dust_cloud (y, size, density, color, alpha), fire (y, x0, x1, height), rain, snow, ash, embers, dust, flood (from, to), light (x, y, radius, strength), sparkle (x, y, spread, count), pulse_rings (x, y), cracks (x, y), lightning, flash (at), explosion (x, y, at), speedlines, alarm, flicker, darken (amount, at), greyscale, eyes_in_dark (y, gap, at). `"color"` is "accent" or a hex. `"layer": "back"` puts it behind characters.
`at` inside fx/overlays is a fraction of the shot.

## Overlays
- `{"type":"date","text":"26 April 1986","sub":"Pripyat"}` or `title`
- `{"type":"counter","to":112000,"text":"people checked","prefix":"","suffix":""}`
- `{"type":"stamp","text":"Evacuated","y":640}`
- `{"type":"label","text":"Tank 610","x":540,"y":900,"tx":700,"ty":500}`
- `{"type":"circle_mark","x":540,"y":900,"r":220}`, `{"type":"x_mark",...}`

## SFX
Also available: globe_spin, pin_drop, sub_drop, reverse, swish, pop, camera_shutter. Files in `assets/sfx/<name>.wav` override built-ins.

`"sfx": ["glass", {"name": "siren", "at": 0.4, "gain": 0.8, "dur": 3}]`

## Custom props
```json
"custom_props": {
  "buoy": {"w": 200, "h": 300,
    "svg": "<path d='M40 280 L100 40 L160 280 Z' fill='{g6}' stroke='{ink}' stroke-width='9'/><circle cx='100' cy='40' r='30' fill='{accent}' stroke='{ink}' stroke-width='8'/>"}
}
```
Draw inside 0..w by 0..h, bottom centre is the anchor. Tokens: {g0}-{g9} greys dark to light, {p0}-{p9} theme colours, {ink}, {accent}. Outline everything with {ink} 7-10 px to match the style. No external images or fonts.

## Stand-ins for missing sets
earthquake or collapse: street or slum + rubble + dust_cloud + shake. volcano: mountain + ash + embers. flood or tsunami: village or sea + flood. plane crash: cockpit, then field. mine: tunnel. nuclear: control_room, power_plant. outbreak: hospital, market.
