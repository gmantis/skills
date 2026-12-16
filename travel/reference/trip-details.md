# trip-details.html: the trip's source of truth

One self-contained page per trip, at `<region>/<country>/<year>/trip-details.html`. The page renders from a JSON block, `<script id="trip-data" type="application/json">`. Everything else (trip pack, calendar, printable documents) is generated from that JSON, so it is the only thing you edit.

Start a new trip by copying [../assets/trip-details-template.html](../assets/trip-details-template.html) and replacing the sample data.

## Refresh rules

- Edit only the JSON. Never hand-edit the rendered HTML or the CSS/JS for one trip's data.
- On every edit: set `lastUpdated` to today, and add a `changelog` entry at the **top** of the list (newest first) saying what changed and where it came from.
- Add a `sources` entry for each new piece of evidence (an email, a doc, a booking page) so later readers can trace any fact.
- After editing, check the JSON still parses:
  `python -c "import re,json,sys;s=open(sys.argv[1],encoding='utf-8').read();json.loads(re.search(r'<script id=\"trip-data\"[^>]*>(.*?)</script>',s,re.S).group(1));print('ok')" trip-details.html`
- Then regenerate the trip pack (`scripts/build_trip_pack.py`) so the offline copy matches.

## Status values

Used on flight legs, cars, stays and insurance:

| status | meaning |
|---|---|
| `confirmed` | a confirmation (email, voucher, receipt) has been seen |
| `planned` | the plan doc or a person says it is booked, but no confirmation has been seen |
| `todo` | not booked yet |
| `info` | a note only (e.g. "Home" on the last night) |

Never mark `confirmed` on someone's word. Ask for the confirmation to be forwarded and leave it `planned` until then.

## Fields

| key | type | notes |
|---|---|---|
| `title` | string | "Japan 2026" |
| `lastUpdated` | `YYYY-MM-DD` | bump on every edit |
| `travellers` | string[] | display names; mark children "(child)" if it matters for fares or insurance |
| `plan` | string | one-line route |
| `contacts` | {label, value}[], optional | emergency numbers and the phones you need on the road (police/ambulance, roadside assistance, ski patrol, hosts, car rental store, insurer). Printed first in the trip pack |
| `flights` | object | `booking` (agent order, PNR, total), `otherBookings`, `legs[]` (`date`, `flight`, `route`, `time` as local wall-clock "01:25 → 05:20", `status`, `note`), `tickets[]` (`name`, `ticket`) |
| `insurance` | object, optional | `status`, `insurer`, `policy`, `period`, `premium`, `emergency[]`, `limits[]`, `conditions[]`, `claims`. Rendered as its own section and in the trip pack |
| `cars` | object[], optional | `name`, `pickup`, `dropoff`, `status`, `recommend` (price, cover, extras, cancellation), `note` (booking ref) |
| `carNotes` | string[] | licence/IDP and seasonal driving notes |
| `days` | object[] | one per calendar day: `date` (ISO), `area`, `tag` (optional; each distinct tag becomes a filter button, e.g. `snowboard`), `plan[]`, `stay` {`status`, `name`, `link`}, `car`, `maps[]` {`label`, `stops[]`} (embedded Google Maps driving route) |
| `todo` | string[] | open items; prefix done items with ✅ rather than deleting them while the trip is still ahead |
| `sources` | {label, link?}[] | where facts came from |
| `changelog` | {date, text}[] | newest first |

## What goes in a stay's `name`

Everything you need at the door, in one line: property name, address, booking ref / PIN, room, price and whether it is paid, check-in and check-out times, phone, cancellation deadline, and any warning (overlapping booking, tattoo rules, key pickup). The trip pack prints it verbatim, so it works offline.

## Overlaps and gaps

Look for nights with two stays (an old booking that was never cancelled) or none. Put a ⚠️ line in both the day and `todo`. Free-cancellation deadlines are money: list the nearest ones in `todo`.

## Changes during the trip

- **Extending a stay** is usually a new booking (non-refundable rates can't change dates). Check the night on the property page itself, because a search card can say "unavailable" while the property page shows the night open. Keep the new night `planned` until its confirmation is seen; it often goes to whoever booked it, so ask them to forward it.
- When a stay moves, **rewrite the days on either side**. Change the next morning's drive (route, distance, departure time from the wind forecast), drop plans that no longer fit, and note any paid stay that now sits empty.
- **Log what happened** as a "DONE <date>: …" line at the top of that day's `plan` (checked in, rental collected, skills reached), so the trip pack shows progress.
