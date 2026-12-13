# Lessons log

Append one dated line per lesson after each trip task: what went wrong or was non-obvious, and what to do next time. When a lesson becomes a rule, move it into the relevant reference file or SKILL.md and leave a pointer here. No names, booking codes or personal details (this file is published).

- 2026-12-07: Travel insurance was left until the day of departure. Shop at least a week ahead, once the risky activities are known. (insurance-sg.md)
- 2026-12-07: Affiliate comparison sites disagreed on whether FWD covered skiing. Only trust the insurer's own policy wording.
- 2026-12-07: An insurer's "instructor required where available" clause would have voided a self-taught snowboarder's claim. Check activity conditions, not just "covered: yes".
- 2026-12-07: Driving without the right IDP can void insurance through the "unlawful act" exclusion. Link the IDP item to the insurance item.
- 2026-12-07: The person who books often isn't the one running the trip files. Bookings stay `planned` until the confirmation is forwarded.
- 2026-12-07: A first-night hotel was cancelled the day before departure; Visit Japan Web addresses and QR codes had to follow.
- 2026-12-07: The trip pack was hand-edited and drifted from trip-details.html. Generate it with build_trip_pack.py instead.
- 2026-12-07: Personal checklist items (names, pets, relatives) were in the shared item library. They now live in a private checklist-personal.json.
- 2026-12-12: Early-season ski areas: the planned resort opened with only the summit runs (gondola up and down), and a nearby municipal hill had closed for good. Check every hill near the base about a week out, and record it in ski-areas.md.
- 2026-12-13: After a small rental-car scrape in Japan, the store charged the full excess (免責料) plus NOC at return, and the traveller took it for a deposit. When the insurance is booked through the platform (Klook Protect and similar), the store collects the money and the platform's insurer pays it back after a claim. Report every accident to police (110) on the spot, even a kerb hit with nobody else involved. Get the receipt itemised, keep the store's accident report, and file the claim within the policy deadline (about 30 days).
- 2026-12-13: The Klook Protect claim is in the Klook booking page: Insurance claim service → Make a claim. It has 3 steps (personal, claim, bank) and wants itemised costs, the damage report, proof of payment, ID, licence, the rental contract and other evidence. The description is limited to 500 characters. Playwright attached through the browser extension (`attach --cdp="extension://msedge/<profile>"`) can fill forms but cannot upload files ("DOM.setFileInputFiles: Not allowed"), and a failed upload leaves a file-chooser modal that blocks clicks until you detach and re-attach. The user uploads the files themselves. If the store's accident report shows the time and place it was reported rather than where it happened, say so in the claim.
