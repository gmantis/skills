# property-profile

A Claude Code skill for researching Singapore private property: one project, a shortlist, or the whole market within a budget. It pulls official data (URA private residential transactions and rentals, HDB resale and rental data, OneMap), adds portal, news and forum evidence, and writes an evidence-first `profile.md` per project plus a `comparison.md`.

Ask Claude things like:
- "property profile The Sail @ Marina Bay"
- "compare Marina One Residences with One Marina Gardens"
- "find condos between $1.8M and $2.2M with a lease from 2012 or later"
- "can I afford a $2M condo on a $15K income at 45?"

## Setup

1. Copy this folder to `~/.claude/skills/property-profile/` (or a project's `.claude/skills/`).
2. Python 3.9+ with the standard library only; no packages needed.
3. Keys (both free):
   - **URA Data Service API**: register on the [URA API getting-started page](https://www.developer.tech.gov.sg/products/categories/data-and-apis/ura-apis/getting-started). The access key arrives by email.
   - **OneMap**: register at [onemap.gov.sg/apidocs](https://www.onemap.gov.sg/apidocs/). Tokens last about 3 days. Either set a fresh `ONEMAP_TOKEN` each time, or set `ONEMAP_EMAIL` and `ONEMAP_PASSWORD` and the script renews the token itself.
   - data.gov.sg (HDB data) needs no key.

   Windows:
   ```
   setx URA_ACCESS_KEY "<key>"
   setx ONEMAP_TOKEN "<token>"
   ```
   macOS/Linux: `export URA_ACCESS_KEY=...` in your shell profile.

## Scripts

| Script | Purpose |
|---|---|
| `scripts/ura_project.py "<PROJECT>" [--out DIR]` | Prices by size band and sale type, half-year trend, like-for-like yearly table, rents by bedroom, gross yield |
| `scripts/wayback.py "<portal project URL>"` | Listing-count history from Wayback Machine snapshots of a portal page |
| `scripts/ura_market.py peers "<PROJECT>"` | Resale psf by year for district peers |
| `scripts/ura_market.py districts` | 12-month psf by district: new sale vs newer vs older resale vs freehold |
| `scripts/ura_market.py launch-test` | How recent new launches resell now, by CCR/RCR/OCR |
| `scripts/ura_market.py screen --min-price ... --max-price ...` | Market screen by budget, size, lease start and district, with growth and yield |
| `scripts/onemap.py "<PROJECT or postal>"` | MRT walking times, amenities, primary schools within 1 km and 2 km |
| `scripts/hdb.py --town ... --flat-type ...` | HDB resale prices and rents (address filters are applied locally) |
| `scripts/finance.py --price ... --income ... --age ...` | Stamp duties, TDSR/LTV loan limits, cash needed, instalments, return scenarios |

Run them with `python -I scripts/<name>.py --help`. URA responses are cached in `scripts/cache/`.

## Notes and limits

- Not financial, legal or tax advice. Rules in `finance.py` (stamp duty, TDSR, LTV, property tax) reflect the author's understanding in November 2026 and are marked "verify". Check with IRAS, MAS, CPF, a bank and a lawyer before acting.
- Data comes from URA, HDB/data.gov.sg and OneMap under their terms of use; no data is included in this repository.
- URA's transaction feed covers about five years and has no bedroom field, so sales are grouped by size. Rental sizes are bands, and the scripts use mid-points.
- School distances from `onemap.py` are straight-line and indicative; MOE uses its own home-school distance for balloting.
