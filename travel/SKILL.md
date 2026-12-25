---
name: travel
description: Plan and run a trip from a travel folder. Use to set up a trip folder, gather bookings from Gmail, keep trip-details.html current, shop for travel insurance, handle entry forms and car rental, build a packing checklist, map the itinerary, produce the offline trip pack before departure, or work out what a trip cost (spending ledger, category breakdown, expenses page).
---

# travel

One skill for the whole life of a trip, built from real trips and extended after each one. A trip is a folder; one JSON block in `trip-details.html` is its **source of truth**; everything else is generated from it or points at it.

## Layout

```
travel/
  checklist.md              general packing list (mirrored into reference/items.json base)
  checklist-personal.json   private checklist items: names, relatives, pets (never published)
  passports.md              passport/ID numbers (private, never copied into the skill)
  <region>/<country>/       country notes (visa, driving, SIM)
  <region>/<country>/<year>/
    CLAUDE.md               how this trip's files fit together, where its data comes from
    trip-details.html       source of truth (JSON in <script id="trip-data">)
    checklist.json -> checklist.html
    itinerary json -> trip-map.html
    documents/trip-pack.md  offline copy, generated
    expenses/               expenses.csv + expenses.json -> expenses.html, spending.xlsx, summary.md
```

## Workflows

Pick the branch that matches the request. Each ends on a **done when** line.

### 1. New trip
Create `<region>/<country>/<year>/`, copy [assets/trip-details-template.html](assets/trip-details-template.html) to `trip-details.html`, fill the JSON (schema and status rules: [reference/trip-details.md](reference/trip-details.md)), write a short trip `CLAUDE.md` saying where bookings come from and who books what, and add the trip to the root README table.
**Done when** the page renders, the JSON parses and the README links to it.

### 2. Bookings and refreshes
Pull confirmations from Gmail and fold them into the JSON: [reference/bookings-from-gmail.md](reference/bookings-from-gmail.md). Every edit bumps `lastUpdated`, adds a changelog line (newest first) and a `sources` entry. Then regenerate the trip pack (workflow 7).
**Done when** every night has exactly one stay, every status reflects evidence actually seen, and overlaps, gaps and upcoming cancellation deadlines are listed in `todo`.

### 3. Travel insurance
Shop and record it: [reference/insurance-sg.md](reference/insurance-sg.md). Rank on what the user cares about; test each plan against the trip's riskiest activity using the insurer's own wording. Record the bought policy in the JSON `insurance` block and the checklist.
**Done when** the user has one recommendation with a ruled-out list, or the purchased policy, its 24 h assistance number and its conditions are in trip-details and the trip pack.

### 4. Entry, driving and country rules
Read `reference/countries/<country>.md` if it exists ([japan](reference/countries/japan.md), [egypt](reference/countries/egypt.md)). For a new country, check official sources for: visa or e-arrival for the travellers' passport, the driving permit their licence needs, plugs, cash vs card, and medicine import rules. Write what you learn into a new `reference/countries/<country>.md`.
**Done when** each entry form is done per traveller with QR codes saved offline, and each driver holds the permit the country requires.

### 5. Packing checklist
```bash
python -I <skill>/scripts/build_checklist.py checklist.json -o checklist.html   # run in the trip folder
```
Ask the user first about purpose, kids, driving, climate and activities (skip what the trip folder already answers). Spec fields, tags and countries are documented at the top of the script. Library: [reference/items.json](reference/items.json). Trip-specific items go in the spec's `extra`; household items go in `checklist-personal.json`. When `travel/checklist.md` changes, mirror it into `base`.
**Done when** the script prints its section/item count with no unknown-tag or missing-country warnings.

### 6. Itinerary map
Write the itinerary JSON with explicit `lat`/`lon` for anything booked ([reference/map-schema.md](reference/map-schema.md)), then:
```bash
python <skill>/scripts/build_map.py plan.json [plan-b.json] -o trip-map.html --routes
```
Run once without `--geocode` to list unresolved places. Tell the user what the map shows: long transfer days, backtracking, stops off the line.
**Done when** every place resolves and you've told the user what the map reveals.

### 7. Trip pack (offline)
```bash
python -I <skill>/scripts/build_trip_pack.py trip-details.html -o documents/trip-pack.md --append "Title=file.md" ...
```
Regenerate it after any JSON change. To add to it, change the JSON or an appended file; edits made directly in trip-pack.md are lost on the next build. A calendar (.ics, one event per flight, car pickup and check-in, with alarms) and a printable documents page can also be made from the same JSON.
**Done when** the pack's sections match the page and it opens offline on every traveller's phone.

### 8. Activity plans
For skill-based activities (snowboarding, diving), build a day-by-day progression: [reference/activities.md](reference/activities.md).

### 9. Trip expenses
Turn card screenshots, statements and booking emails into one ledger, then a cost breakdown: [reference/expenses.md](reference/expenses.md).
```bash
python -I <skill>/scripts/build_expenses.py <trip>/expenses
```
**Done when** each statement's row count and totals match the ledger, every booking in trip-details has a charge or is listed as missing, and the user has the net cost, the expected refunds and the open questions.

## Keep building this skill

This skill grows with every trip. At the end of any trip task:
1. Add a dated line to [reference/lessons.md](reference/lessons.md) for anything non-obvious: a gotcha, a rule that changed, a step that was missing.
2. Fold durable knowledge into the right file: country facts into `reference/countries/`, insurer findings into `insurance-sg.md`, checklist items into `items.json`, new repeatable steps into this file.
3. Publish: `bash <skill>/scripts/publish.sh "travel: <what changed>"`. The script scans for personal data (NRIC, passport and email patterns, plus a private `travel/.publish-denylist`) and refuses to push if it finds any. It then syncs this folder to `gmantis/skills/travel`, which is a **public** repo.

The published skill is generic: write it with placeholders and patterns, and keep names, booking codes, policy numbers and addresses in the trip folders.
