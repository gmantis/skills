"""Listing-count history for a portal page from Wayback Machine snapshots.

Usage: python -I wayback.py "<portal project URL>" [--from 2021] [--max 24] [--pattern REGEX]
Example: python -I wayback.py "https://www.propertyguru.com.sg/property-for-sale/at-marina-one-residences-21458"
Takes at most one snapshot per month, fetches the archived raw page, and pulls the listing count with a regex
(default matches "<n> Units for Sale", "<n> Results", "<n> properties for sale", "Sale (<n>)").
Counts are portal listings, not unique units (one unit can be listed by several agents), and the page's
wording or definition can change between years. Snapshots are sparse; gaps are normal.
"""
import argparse, json, re, time, urllib.parse, urllib.request

UA = {"User-Agent": "Mozilla/5.0"}
DEFAULT = r"([\d,]+)\s+(?:Units? for Sale|Results|properties for sale|Listings)|Sale\s*\(([\d,]+)\)"


def fetch(url, timeout=60):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read().decode("utf-8", "replace")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--from", dest="frm", default="2021")
    ap.add_argument("--max", type=int, default=24)
    ap.add_argument("--pattern", default=DEFAULT)
    a = ap.parse_args()
    q = urllib.parse.urlencode({"url": a.url, "output": "json", "from": a.frm, "filter": "statuscode:200",
                                "collapse": "timestamp:6", "fl": "timestamp,original"})
    rows = json.loads(fetch("https://web.archive.org/cdx/search/cdx?" + q, 120) or "[]")[1:]
    if not rows:
        raise SystemExit("No archived snapshots found for that URL (try the URL without query parameters, or another portal page).")
    if len(rows) > a.max:  # spread the sample across the whole period
        step = len(rows) / a.max
        rows = [rows[int(i * step)] for i in range(a.max)] + [rows[-1]]
    pat = re.compile(a.pattern, re.I)
    print("| Snapshot | Count | Matched text |\n|---|---|---|")
    for ts, orig in rows:
        try:
            html = fetch(f"https://web.archive.org/web/{ts}id_/{orig}")
            m = pat.search(re.sub(r"<[^>]+>", " ", html))
            n = next((g for g in m.groups() if g), None) if m else None
            print(f"| {ts[:4]}-{ts[4:6]}-{ts[6:8]} | {n.replace(',', '') if n else '-'} | {m.group(0).strip()[:40] if m else 'no count found'} |")
        except Exception as e:
            print(f"| {ts[:4]}-{ts[4:6]}-{ts[6:8]} | - | error: {str(e)[:40]} |")
        time.sleep(1)  # be polite to archive.org


if __name__ == "__main__":
    main()
