# Collecting bookings from Gmail

Bookings arrive as emails, often in a travel partner's inbox and forwarded later. The `gws` CLI reads Gmail (see the gws-gmail skills; run `gws auth login` again on `invalid_grant`).

## Find

```bash
# recent, by keyword
gws gmail users messages list --params '{"userId":"me","q":"newer_than:2d (booking OR confirmation OR reservation OR policy)","maxResults":20}'
# headers only, to triage quickly
gws gmail users messages get --params '{"userId":"me","id":"<ID>","format":"metadata","metadataHeaders":["From","Subject","Date"]}'
# body as text
gws gmail +read --id <ID> --headers
```

Useful queries: `from:(booking.com OR airbnb OR agoda OR ikyu OR klook OR jetstar OR jal OR cathaypacific OR flightnetwork)`, `subject:(Fwd)`, the confirmation number itself, `has:attachment filename:pdf`.

## Extract

For each booking capture: provider and confirmation code / PIN, dates and times (local), address and phone, room/class and party size, price and **whether it is paid or charged later**, the free-cancellation deadline, check-in method (lockbox, key pickup, arrival window), and any requirements (names of all guests, ID, tattoo rules, parking reservation).

Then update trip-details.html (status `confirmed`), add a `sources` entry ("Gmail: <provider> <code> (date, forwarded by X)"), bump `lastUpdated`, add a changelog line.

## Watch for

- **Schedule changes**: airlines send them months later (new times, new stops). The newest email wins; note the old time in the leg's `note`.
- **Duplicates and cancellations**: a cancelled booking can still look active in an old list. Search for "cancel" plus the code before trusting it.
- **Overlapping stays**: two bookings for one night usually means one should be cancelled before its deadline.
- **Bookings with no email seen**: keep them `planned` and add a todo to ask the person who booked to forward the confirmation.
- **Domestic low-cost flights** (Jetstar, Peach) split a party into several bookings and usually exclude checked bags; check the allowance.
- **Ticketing deadlines**: some fares (JAL Special Saver) are held until a purchase deadline. Check they were ticketed.

## Sites that block automation

Klook blocks automated browsers when loaded directly. It worked in a persistent Playwright Edge session (`playwright-cli -s=edge`) after the user opened Klook and signed in themselves. Don't try to log in for the user.
