# Trip expenses

One ledger per trip, `expenses/expenses.csv`, is the source of truth. Never edit the generated files (`expenses.html`, `spending.xlsx`, `summary.md`); change the CSV or the Markdown notes and rebuild. Column names and the `expenses.json` settings are documented at the top of `scripts/build_expenses.py`.

## 1. Collect

- **Card records** from every traveller, covering booking time (often months ahead) to a few days after the return, because some charges post late.
- **Check the image width first.** A chat app can shrink a long screenshot until it can't be read. Ask for the original file rather than guess at digits.
- Slice a long screenshot into overlapping tiles about 1.3 to 1.8 times as tall as they are wide, and read each one.
- **Booking emails** for flights, stays, car, insurance, lift tickets and airport rides ([bookings-from-gmail.md](bookings-from-gmail.md)).
- **Ask what was paid another way:** other credit cards, WeChat or Alipay, cash, points and credits.

## 2. Enter

- One row per charge. The payer is a short code.
- Leave out top-ups, reversed charges and subscriptions that aren't part of the trip. List them in the notes.
- Use the charged amount, not the booking price, when they differ, and note the difference.
- Split a charge that mixes categories, or refundable and non-refundable parts.
- Expected refunds go in the `refundable_` column. The row keeps the full amount paid. When the refund arrives, reduce the paid amount and clear the column.
- **No home-currency amount?** The charge was paid from foreign currency already in the wallet, often left by a reversed charge. If the leftover amounts tie out, use what that currency cost. Otherwise leave the column empty and the script estimates it.
- For a third currency (a transit airport), enter only the home amount and put the original in the note.
- Count a cash withdrawal once: either the withdrawal or what it bought.
- Suggested categories: Flights, Stays, Car, Food, Activities, Shopping, Insurance, Local transport, Cash, plus one for the trip's main activity.
- Look up unclear merchant names on the web by name and town before guessing. Send only the merchant name, never the traveller's details.

## 3. Check

1. Type each screenshot's amounts again, separately from the ledger, and compare the sums with the per-statement totals the script prints.
2. Go through trip-details night by night and leg by leg. Anything booked but not charged was paid another way or missed.
3. Look for the same item from two sources (an email and a card).
4. Open the page and the workbook. Both must show the same net total.

## 4. Report

Give the net cost, the amount paid so far, expected refunds, cost per person and the category table. Say how much is estimated and list what is missing. Keep open items in `expenses/notes.md`. An optional `cost-review.md` can say what was avoidable; show both through `sections` in `expenses.json`.

The ledger is private: it stays in the trip folder and is never copied into the skill.
