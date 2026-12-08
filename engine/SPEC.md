# Episode spec format (engine/specs/NNN.json)

Coordinates are `[lon, lat]`. A camera is `[lon, lat, width_in_degrees_of_longitude]` (smaller = closer; 2.5 ≈ one city area, 7 ≈ northern Vietnam, 17 ≈ whole region).

```json
{
 "slug": "003-hai-ba-trung",
 "era": "Bắc thuộc",                 // shown at the top of the Short: "LỊCH SỬ VIỆT NAM · BẮC THUỘC"
 "title_vi": "…",                    // used for long-video chapters
 "music_seed": 3,
 "start_cam": [lon, lat, w],         // = last beat cam of the previous episode (continuity)
 "hook": {"dur": 5.0, "cam_from": [..], "cam": [..], "text": "Question with *highlight*?"},
 "beats": [ {"dur": 4.4, "cam": [..], "cap": "Caption, *gold words*.", "do": [ACTIONS]} ],
 "next": {"dur": 4.0, "cam": [..], "outro": "optional big closing line", "text": "Tiếp theo: *…*"}
}
```
Short = hook + beats + next (target 55–60 s). Long segment = beats only (16:9).
Captions: 1–2 lines, ≤ ~95 characters, 4–4.6 s each. `*word*` = gold highlight.

## Actions (`do`)
Common keys: `t` (seconds after the beat starts, default 0.3), `hold` (beats it stays; 0 = until the end).

| type | keys |
|---|---|
| `region` | `id`, `poly`, `color` (gold/red/blue/green/purple/teal/orange/gray), `grow_from`, `note`, `note_pos`, `dim_outside` (default true), `sea` (default false) — default hold 0 |
| `recolor` | `id`, `color` |
| `remove` | `id` |
| `pin` | `pos`, `label`, `color` (red/dark/blue/gold/green), `pulse` (default true), `dy` — default hold 0 |
| `river` | `key` (Hong, Da, Lo, Ma, Ca, Duong, ThaiBinh, BachDang, CauRiver, Huong, Gianh, BenHai, SaiGon, DongNai, Mekong, Ba, Xi …) or `path`, `label`, `label_pos`, `dur` |
| `text` | `pos`, `text`, `style` (sea/land) — e.g. BIỂN ĐÔNG |
| `title` | `text`, `color` — big serif title (default hold 2) |
| `chip` | `text` — red date chip top-left |
| `arrow` | `from`, `to`, `color`, `label`, `bend` (−0.4…0.4), `dur`, `label_hold` |
| `battle` | `pos`, `label` — crossed swords + pulse |
| `boats` | `path`, `n`, `color`, `label`, `dur` — fleet moving along a path |
| `orb` | `pos`, `to`, `move`, `color` ("sea" = light blue), `label` — a glowing person/legend figure |
| `burst` | `pos`, `n`, `counter`, `split` [{pos,color,label}], `split_at` |
| `dots` | `points`, `color`, `stagger` |
| `card` | `icon` (drum, crossbow, citadel, swords, boat, crown, scroll, flag, rice), `title` — full-screen medallion |

## Rules
- Never draw modern borders. Sea is always "BIỂN ĐÔNG". When the Paracels/Spratlys are on screen, no foreign claim lines.
- Ancient extents are estimates: add `"note": "Phạm vi ước tính"` to such regions.
- Legends must be framed as legends ("Theo truyền thuyết…"); disputed dates as "Khoảng năm …".
- No episode numbers anywhere on screen, in titles or descriptions.
