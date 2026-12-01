---
name: property-profile
description: Research a Singapore private property project (condo, EC, new launch or resale) from official data (URA transactions and rentals, HDB resale data, OneMap) plus portals, news and social sentiment, then write an evidence-first profile with selling points, risks and an assessment; also compares projects, screens the market for a budget, and checks affordability. Triggers on "property profile", "profile this project", "research this condo", "compare these condos", "find condos under $X", "can I afford", "/property-profile <project>".
---

# Property Profile (Singapore)

Writes `<project-folder>/profile.md` for one project, and `comparison.md` when two or more are profiled. Every figure carries a source and date. The user decides; the skill lists evidence, trade-offs and open questions.

Scripts live in `scripts/` next to this file. Run them as `python -I <this skill dir>/scripts/<name>.py ...`.

| Script | What it gives | Needs |
|---|---|---|
| `ura_project.py "<PROJECT>" [--out DIR] [--units N] [--listings N]` | 12/24-month psf by sale type and size band, half-year trend, like-for-like yearly psf by size band, latest deals, rents by bedroom, gross yield; liquidity (resales per year, turnover % with `--units`, months of supply with `--listings`); `--out` saves raw records | `URA_ACCESS_KEY` |
| `wayback.py "<portal project URL>" [--from YEAR] [--max N]` | listing-count history from Wayback Machine snapshots of a portal page (about one reading per month where snapshots exist) | none |
| `ura_market.py peers "<PROJECT>"` | resale psf by year for every active project in the same district, plus the district | `URA_ACCESS_KEY` |
| `ura_market.py districts` | 12-month psf by district: new sale vs newer resale vs older resale vs freehold; CCR/RCR/OCR trend | `URA_ACCESS_KEY` |
| `ura_market.py launch-test` | how new launches from the start of the data window resell now, by segment | `URA_ACCESS_KEY` |
| `ura_market.py screen --min-price --max-price [--min-sqft --max-sqft --min-lease-start --districts]` | resale projects with in-budget deals: growth since 2022, gross yield, volume | `URA_ACCESS_KEY` |
| `onemap.py "<PROJECT or postal>" [radius]` | MRT/LRT with walking minutes, hawker centres, hospitals, polyclinics, parks, CCs, sports facilities, primary schools within 1 km and 1-2 km | `ONEMAP_TOKEN` |
| `hdb.py --town --flat-type [--street --block --lease-year]` | HDB resale prices (block, same-age, floor bands, yearly trend) and HDB rents | none |
| `finance.py --price ... --income --age [...]` | BSD/ABSD, TDSR max loan by tenure, LTV options, cash needed, instalments, net yield, return scenarios, break-even vs an existing asset | none |

URA data is cached in `scripts/cache/` (transactions 24 h, rentals 7 days). If a key or token is missing, the script says how to get one; tell the user, mark the fields "not retrieved", and continue with the other sources.

## Rules
- **Currency SGD**, stated at the top. Areas in sq ft (URA sqm x 10.7639). psf = price per sq ft.
- **Evidence-first:** each fact is `value (source, date)`. Anything recalled from memory is "to verify". Never fill gaps silently. Never fabricate numbers.
- **Compare like with like.** New sale vs new sale, resale vs resale, the same size band, a similar lease start. Most "this area is cheaper than that one" puzzles come from comparing old resale with new launches.
- **Agent figures** (psf, yield, "x minutes to MRT", unit counts) are claims; check them against URA/OneMap.
- **Privacy:** never send the user's own address, names or finances to external services. Fetch by town or project and filter locally (`hdb.py` does this). Keep personal finances in memory or the project folder, never in this skill.
- **No decisions for the user.** Give an assessment, trade-offs and the questions that would change it. Explain the reasons behind a pattern only as hypotheses unless data shows them.
- If the workspace has a `CLAUDE.md` or `criteria.md`, read them first and follow their conventions.

## Workflow (one project)
1. **Identify:** exact URA name (upper case), address, district, URA segment (CCR/RCR/OCR), developer, tenure and lease start, units, TOP, site area, plot ratio. Sources: brochure in the folder, developer site, URA, portals (PropertyGuru, 99.co, EdgeProp, SRX). Note conflicts between sources (TOP year, storeys, unit count and site area often differ). **Confirm the exact project first** when the user's wording could match more than one project or folder (e.g. Marina One Residences vs One Marina Gardens); state which one you assumed at the top of the answer. Also record towers, unit types with size ranges and facing: brochure, developer site, portals and the stack chart have them; **URA never does** (caveats give only a floor-range band, not unit or stack). Say "not found" for facing rather than repeating marketing view claims.
2. **Prices:** `ura_project.py "<NAME>" --out <folder>/ura-data`. Report 12-month medians by size band, the half-year trend, and the like-for-like yearly table (it separates real price moves from unit-mix effects). Flag samples under 10. For a new launch: number sold vs total units, psf drift since launch.
3. **Rent and yield:** from the same output. Gross yield = median rent x 12 / median price of the matching size band; also price-to-rent. URA rent sizes are bands, so state the mid-point method. Cross-check with asking rents (portals) and portal yields.
4. **Holding costs:** maintenance fee by unit size, sinking fund, levies or major repairs, from the MCST, the agent or listing detail fields (median of several, with unit size and date). Net yield = (annual rent - 12 x fee) / price. Property tax, vacancy, agent fees and financing are still excluded unless `finance.py` is used.
5. **Peers and market:** `ura_market.py peers "<NAME>"` for district peers. Compute premium/discount versus peers now and in the first full year, which shows whether a project's premium is shrinking. Use `districts` and `launch-test` when the question is about an area or about buying new vs resale.
6. **Location:** `onemap.py "<NAME>"`: MRT walking times, amenities, primary schools within 1 km / 1-2 km (straight line; MOE uses its own distance, so verify for balloting). Add what OneMap lacks (malls, supermarkets) from the `gmaps` skill or search. Portal "nearby schools" lists often name private colleges or language schools, and portal "x MRT lines" claims are marketing: check both against the `onemap.py` output. Note negatives: expressway or flight-path noise, construction, flood-prone areas.
7. **Lease reality (leasehold):** years left now and at the user's planned exit. CPF use and bank loans depend on remaining lease (check current CPF/MAS rules). En bloc is not automatic: it needs a high owner majority (verify the current threshold), a lease top-up payment for leasehold land, and spare plot ratio. Tall, dense, many-owner or mixed-use towers are weak candidates. Expect refurbishment and levies instead.
8. **Future supply and plans:** URA Master Plan zoning, GLS sites and nearby launches, new MRT lines, with sources.
9. **Sentiment:** web search (standard first; extended when thin) across news (Straits Times, Business Times, EdgeProp, 99.co, Stacked Homes, PropertyGuru), Reddit (r/singaporefi, r/askSingapore), HardwareZone, YouTube and condo reviews. Summarise recurring praise and complaints (management, defects, pests, noise, lifts, fees), loss/profit headlines and buyer mix. Label as anecdotal, give dates, and flag sponsored or agent content.
10. **Supply and liquidity** (resale projects; for a new launch use units sold vs total):
   - Resales per quarter/year and turnover % of total units: `ura_project.py ... --units N`. Thin years (turnover about 1%) are a liquidity warning.
   - Listings now: read the portal's project page (PropertyGuru, 99.co, EdgeProp). On PropertyGuru the `script#__NEXT_DATA__` JSON (`props.pageProps.pageData.data.listingsData`) holds each listing's size, price, psf, tower, agent, agency and `postedOn`, and `paginationData.totalPages`. Portal pages beyond page 1 often return a Cloudflare "Just a moment" 403. Do **not** work around it: use page 1, say it covers only the newest listings (biased fresh), or ask the user to clear the check in the headed browser. Never overwrite a saved page without checking the output is JSON.
   - Listings are not units: one flat can be listed by several agents, and floor/unit numbers are not shown, so duplicates can only be bounded (count listings sharing bedrooms + size + tower), not confirmed. Report listings as a share of total units and say so.
   - History: `wayback.py "<portal URL>"`. Counts are sparse and the page label can change ("Results" vs "Units for Sale"); show the series with that caveat.
   - Months of supply = listings / (resales in last 12 months / 12) via `--listings N`; label it as your arithmetic and an upper bound.
   - **Days on market and time-to-sell are not in URA.** Use EdgeProp's "Days in Market" column or listing "Listed on" dates when readable; otherwise say "not retrieved".
11. **Selling points / potential issues:** each tied to evidence (tenure, lease left, size efficiency, MRT/schools, rental demand, liquidity, price vs peers, price trend, owner outcomes, holding costs, supply).
12. **Fit and assessment:** fit table against `criteria.md` (if present); rating `Strong / Okay / Weak / Not enough data`; three-line rationale; key trade-offs; questions to resolve; suggested next step (view, shortlist, drop), stated as the user's call.
13. **Save, then list data gaps** and how the user can fill them.

## Comparing, screening and affordability
- **Compare:** add a column per project to `comparison.md` (status, tenure and years left, segment, units, 12-month psf, trend, small-unit and 2BR prices, rent psf, gross and net yield, resales per year, owner outcomes, MRT, schools, fees, sentiment, rating), then "what the numbers say", trade-offs and open questions.
- **Screen:** `ura_market.py screen` with the user's budget, size and minimum lease start, then profile the top 3-5. Growth since 2022 is history, not a forecast; show yield next to it.
- **Affordability / investment plan** (only when the user gives finances): `finance.py`. Also cover the ownership structure (ABSD count, the order of sales and transfers, decoupling and IRAS Section 33A anti-avoidance risk with a lawyer check), the spouse's refinancing capacity if a share is transferred, CPF and whose money pays (beneficial interest), and the comparison with keeping an existing asset. Mark every rule "verify with IRAS/MAS/bank/lawyer".

## Output template (`profile.md`)
```
# Profile: <Project> (SGD; generated YYYY-MM-DD)
## Snapshot   (address, district, segment, developer, tenure/lease start/years left, TOP, units, towers, unit types and sizes, facing, site area, plot ratio)
## Prices (URA)   (12m by size band, trend, like-for-like table, latest deals, owner outcomes)
## Rental & yield   (rent by bedroom, gross yield, price-to-rent, method)
## Holding costs   (maintenance by size, sinking fund, levies; net yield)
## Supply & liquidity   (resales per year and turnover %, listings now and history, months of supply, listing age, asking vs transacted psf)
## Peers   (district peers now vs first year; premium/discount)
## Location   (MRT walk times, amenities, schools 1 km / 2 km, negatives)
## Lease   (years left now and at exit; financing/CPF note; en bloc realism)
## Future / master plan
## Sentiment
## Selling points
## Potential issues
## Fit vs criteria
## Assessment (not a decision) + open questions
## Data gaps & sources
```

## Data notes
- URA transactions: about the last 5 years; `contractDate` MMYY; `typeOfSale` 1 new, 2 sub-sale, 3 resale; no bedroom field; `noOfUnits` > 1 means a bulk deal. Recent months are incomplete (caveats lag).
- URA rentals: one file per quarter with overlapping contracts (the scripts de-duplicate); area is a sq ft band.
- New-launch prices exclude unsold units; a project's first resales often reset below launch psf.
- On Windows, set `PYTHONIOENCODING=utf-8` when printing portal text (agent names break cp1252). In Git Bash, `/regex/` arguments to `playwright-cli find` are rewritten as paths: use plain text or `eval`.
- OneMap tokens last about 3 days; with `ONEMAP_EMAIL`/`ONEMAP_PASSWORD` set, `onemap.py` renews them itself.
