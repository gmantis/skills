# Itinerary schema

A single JSON object. Only `days` is required; everything below it is optional.

```jsonc
{
  "title": "Japan 2026 — Plan 1",     // shown in the sidebar header
  "subtitle": "Yokohama + Hokkaido",  // optional second line
  "days": [ Day, Day, ... ]
}
```

## Day

```jsonc
{
  "date": "2026-12-08",          // ISO. Used for ordering and the sidebar date chip.
  "label": "Arrive Narita",      // short outcome-style title
  "status": "confirmed",         // confirmed | planned | option   (default: planned)
  "notes": "Red-eye lands 14:10; don't plan to drive.",
  "legs": [ Leg, ... ],          // movement between places
  "activities": [ Activity, ... ],
  "stay": Place,                 // where you sleep that night
  "alternatives": [ Activity, ... ]  // weather/plan-B options, drawn dotted
}
```

`status: "option"` days render at 40% opacity and start hidden behind a toggle.

## Place

Either a string (geocoded with `--geocode`):

```json
"Sounkyo Onsen, Hokkaido"
```

…or an object. `lat`/`lon` win over `name` if both are present:

```jsonc
{
  "name": "Comfort Hotel Yokohama Kannai",
  "lat": 35.4437, "lon": 139.6380,
  "booked": true,                // solid vs dashed marker
  "ref": "IN1669220327",         // booking reference, shown in the popup
  "url": "https://...",          // optional link in the popup
  "note": "breakfast included"
}
```

## Leg

Movement from A to B.

```jsonc
{
  "mode": "flight",              // see table below
  "from": Place,
  "to": Place,
  "depart": "01:25",             // local wall-clock at origin
  "arrive": "14:10",             // local wall-clock at destination
  "operator": "CX714 + CX504",   // airline/train name/rental company
  "duration": "2h",              // free text; overridden by --routes for drives
  "booked": true,
  "note": "via Hong Kong"
}
```

| `mode` | Drawn as | Colour |
|---|---|---|
| `flight` | dashed great-circle arc | day colour, heavier |
| `drive` | solid line (road geometry with `--routes`) | day colour |
| `train` | long-dash line | day colour |
| `bus` | dash-dot line | day colour |
| `ferry` | dotted line | day colour |
| `walk` | fine dotted line | day colour |

If `from` is omitted, the previous leg's `to` (or the previous day's `stay`) is used.

## Activity

Something you do at one place.

```jsonc
{
  "name": "Kamui Ski Links",
  "type": "ski",                 // drives the pin icon; see below
  "lat": 43.7461, "lon": 142.2069,
  "start": "09:00", "end": "16:00",
  "booked": false,
  "cost": "¥5,500 pp",
  "note": "lift pass + rental for 2 kids",
  "url": "https://..."
}
```

`type` values and their pins:

| type | pin | type | pin |
|---|---|---|---|
| `airport` | ✈️ | `onsen` | ♨️ |
| `ski` | ⛷️ | `museum` | 🏛️ |
| `snowplay` | ⛄ | `shrine` | ⛩️ |
| `hike` | 🥾 | `themepark` | 🎡 |
| `sightseeing` | 📷 | `zoo` | 🦁 |
| `viewpoint` | 🔭 | `aquarium` | 🐟 |
| `waterfall` | 💧 | `shopping` | 🛍️ |
| `food` | 🍜 | `park` | 🌳 |
| `ropeway` | 🚡 | `rest` | 😴 |
| `hotel` | 🛏️ | *(anything else)* | 📍 |

## Worked example

```json
{
  "title": "Hokkaido leg",
  "days": [
    {
      "date": "2026-12-14",
      "label": "Sounkyo day trip",
      "status": "planned",
      "legs": [
        {"mode": "drive", "from": {"name": "Asahikawa", "lat": 43.7706, "lon": 142.3649},
         "to": {"name": "Sounkyo Onsen", "lat": 43.7186, "lon": 142.9169},
         "depart": "08:30", "arrive": "09:50"}
      ],
      "activities": [
        {"name": "Kurodake Ropeway", "type": "ropeway",
         "lat": 43.7156, "lon": 142.9119, "start": "09:50", "end": "12:15"},
        {"name": "Ginga & Ryusei Falls", "type": "waterfall",
         "lat": 43.7053, "lon": 142.9628, "start": "13:45", "end": "14:30"},
        {"name": "Hotel Taisetsu day onsen", "type": "onsen",
         "lat": 43.7226, "lon": 142.9203, "start": "15:00", "end": "17:00"}
      ],
      "stay": {"name": "Asahikawa", "lat": 43.7706, "lon": 142.3649, "booked": false}
    }
  ]
}
```

## Validation

The script fails loudly on: missing `days`, a day with no `date`, a leg with no `to`, and unknown `mode`. It warns (but continues) on: unresolved place names, days with no geography at all, and `end` earlier than `start`.
