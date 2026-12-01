"""HDB resale price and rent check from data.gov.sg (no key needed).

Usage: python -I hdb.py --town TAMPINES --flat-type "4 ROOM" [--street "TAMPINES ST 21"] [--block 123A] [--lease-year 1990]
Privacy: only town and flat type are sent to data.gov.sg; street, block and lease year are filtered locally,
so a user's own address never leaves the machine.
"""
import argparse, json, statistics as st, urllib.parse, urllib.request
from collections import defaultdict

RESALE = "d_8b84c4ee58e3cfc0ece0d773c8ca6abc"   # Resale flat prices, Jan 2017 onwards
RENT = "d_c9f57187485a850908655db0e8cfe651"     # Renting out of flats, 2021 onwards
UA = {"User-Agent": "Mozilla/5.0"}


def fetch(rid, filters):
    out, off = [], 0
    while True:
        q = urllib.parse.urlencode({"resource_id": rid, "filters": json.dumps(filters), "limit": 10000, "offset": off})
        r = json.load(urllib.request.urlopen(urllib.request.Request(
            "https://data.gov.sg/api/action/datastore_search?" + q, headers=UA), timeout=180))["result"]["records"]
        out += r
        off += 10000
        if len(r) < 10000:
            return out


def med(v):
    return round(st.median(v)) if v else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--town", required=True)
    ap.add_argument("--flat-type", required=True, help='e.g. "4 ROOM", "5 ROOM", "EXECUTIVE"')
    ap.add_argument("--street")
    ap.add_argument("--block")
    ap.add_argument("--lease-year", type=int)
    a = ap.parse_args()
    town, ft = a.town.upper(), a.flat_type.upper()
    R = fetch(RESALE, {"town": town, "flat_type": ft})
    if not R:
        raise SystemExit("No resale records; check town and flat type spelling (e.g. 'KALLANG/WHAMPOA', '5 ROOM').")
    last = max(x["month"] for x in R)
    y, m = map(int, last.split("-"))
    cut = f"{y - 1}-{m:02d}"
    rec = [x for x in R if x["month"] > cut]
    print(f"# {town} {ft} resale (data.gov.sg), {len(R)} records to {last}")
    print(f"Last 12 months: n={len(rec)}, median S${med([float(x['resale_price']) for x in rec]):,}")
    if a.block:
        b = [x for x in R if x["block"].upper() == a.block.upper() and (not a.street or x["street_name"] == a.street.upper())]
        if b:
            print(f"Block {a.block}: lease from {b[0]['lease_commence_date']}, models {sorted({x['flat_model'] for x in b})}")
            for x in sorted(b, key=lambda x: x["month"])[-8:]:
                print(f"  {x['month']} floor {x['storey_range']} {x['floor_area_sqm']} sqm S${float(x['resale_price']):,.0f}")
            a.lease_year = a.lease_year or int(b[0]["lease_commence_date"])
        else:
            print(f"Block {a.block} not found in these records; check the address (or no resales since 2017).")
    if a.street:
        s = [x for x in rec if x["street_name"] == a.street.upper()]
        print(f"Street {a.street.upper()}, last 12 months: n={len(s)}, median S${med([float(x['resale_price']) for x in s]) or 0:,}")
    if a.lease_year:
        same = [x for x in rec if abs(int(x["lease_commence_date"]) - a.lease_year) <= 1]
        print(f"Lease {a.lease_year} +/- 1, last 12 months: n={len(same)}, median S${med([float(x['resale_price']) for x in same]) or 0:,}")
        for band in (("01 TO 03", "04 TO 06"), ("07 TO 09", "10 TO 12"), ("13 TO 15", "16 TO 18", "19 TO 21"), ("22 TO 24", "25 TO 27", "28 TO 30")):
            v = [float(x["resale_price"]) for x in same if x["storey_range"] in band]
            if v:
                print(f"  floors {band[0][:2]}-{band[-1][-2:]}: n={len(v)} median S${med(v):,}")
        yr = defaultdict(list)
        for x in R:
            if abs(int(x["lease_commence_date"]) - a.lease_year) <= 1:
                yr[x["month"][:4]].append(float(x["resale_price"]))
        print("  median by year: " + "  ".join(f"{k}:{med(v):,}({len(v)})" for k, v in sorted(yr.items())))
    rft = ft.replace(" ", "-") if "ROOM" in ft else ft
    try:
        rent = fetch(RENT, {"town": town, "flat_type": rft})
        rl = max(x["rent_approval_date"] for x in rent)
        ry, rm = map(int, rl.split("-"))
        rr = [float(x["monthly_rent"]) for x in rent if x["rent_approval_date"] > f"{ry - 1}-{rm:02d}"]
        print(f"Rent, {town} {rft}, 12 months to {rl}: n={len(rr)}, median S${med(rr):,}/month (range {min(rr):,.0f}-{max(rr):,.0f})")
    except Exception as e:
        print("Rent data unavailable:", e)


if __name__ == "__main__":
    main()
