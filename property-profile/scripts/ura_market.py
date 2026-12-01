"""Market context from URA data.

Usage:
  python -I ura_market.py districts                    # 12-month median psf by district: new sale vs newer vs older resale
  python -I ura_market.py peers "<PROJECT>" [--more "A,B"]  # resale psf by year for the project's district peers
  python -I ura_market.py launch-test                  # did 2021-22 new launches hold value? by segment
  python -I ura_market.py screen --min-price 1800000 --max-price 2200000 [--min-sqft 900 --max-sqft 1300]
                                 [--min-lease-start 2012] [--districts 15,16]
                                 # projects with recent resales in budget: growth since 2022, rent yield, volume
"""
import argparse, statistics as st
from collections import defaultdict
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import ura_common as U

DISTRICTS = {"01": "Raffles Pl, Marina, CBD", "02": "Tanjong Pagar, Chinatown", "03": "Queenstown, Tiong Bahru",
             "04": "Telok Blangah, Harbourfront, Sentosa", "05": "Pasir Panjang, Clementi, West Coast",
             "06": "City Hall, High Street", "07": "Beach Rd, Bugis, Rochor", "08": "Farrer Park, Little India",
             "09": "Orchard, River Valley", "10": "Tanglin, Holland, Bukit Timah", "11": "Newton, Novena",
             "12": "Balestier, Toa Payoh", "13": "Macpherson, Braddell", "14": "Geylang, Eunos, Paya Lebar",
             "15": "Katong, Marine Parade, East Coast", "16": "Bedok, Upper East Coast, Bayshore",
             "17": "Loyang, Changi", "18": "Tampines, Pasir Ris", "19": "Serangoon, Hougang, Punggol",
             "20": "Bishan, Ang Mo Kio", "21": "Upper Bukit Timah, Clementi Park", "22": "Jurong, Boon Lay",
             "23": "Bukit Batok, Bukit Panjang, Choa Chu Kang", "24": "Lim Chu Kang, Tengah", "25": "Kranji, Woodlands",
             "26": "Upper Thomson, Springleaf", "27": "Yishun, Sembawang", "28": "Seletar, Yio Chu Kang"}


def med(v):
    return round(st.median(v)) if v else None


def cell(rs):
    return f"{med([r['psf'] for r in rs]):,} ({len(rs)})" if rs else "-"


def last12(R):
    latest = max(r["idx"] for r in R)
    return [r for r in R if r["idx"] > latest - 12], latest


def districts(R):
    rs, latest = last12(R)
    print(f"Non-landed, 12 months to {U.idx_label(latest)}: median psf (n)")
    print("| District | New sale | Resale, lease from 2015 on | Resale, lease before 2010 | Resale, freehold | All |")
    print("|---|---|---|---|---|---|")
    by = defaultdict(list)
    for r in rs:
        by[r["district"]].append(r)
    for d, v in sorted(by.items(), key=lambda kv: -st.median(r["psf"] for r in kv[1])):
        res = [r for r in v if r["sale"] == "3"]
        print(f"| D{d} {DISTRICTS.get(d, '')} | {cell([r for r in v if r['sale'] == '1'])} | "
              f"{cell([r for r in res if r['lease_start'] and r['lease_start'] >= 2015])} | "
              f"{cell([r for r in res if r['lease_start'] and r['lease_start'] < 2010])} | "
              f"{cell([r for r in res if r['freehold']])} | {cell(v)} |")
    print("\nSegment resale median psf by year (n):")
    seg = defaultdict(lambda: defaultdict(list))
    for r in R:
        if r["sale"] == "3":
            seg[r["segment"]][r["year"]].append(r["psf"])
    for s in ("CCR", "RCR", "OCR"):
        print(f"  {s}: " + "  ".join(f"{y}:{med(v):,}({len(v)})" for y, v in sorted(seg[s].items())))


def peers(R, name, more):
    name = name.upper()
    mine = [r for r in R if r["project"] == name]
    if not mine:
        raise SystemExit(f"No transactions for {name!r}")
    d = mine[0]["district"]
    rs, _ = last12(R)
    counts = defaultdict(int)
    for r in rs:
        if r["district"] == d and r["sale"] == "3":
            counts[r["project"]] += 1
    names = {p for p, n in counts.items() if n >= 5} | {name} | {m.strip().upper() for m in more.split(",") if m.strip()}
    years = sorted({r["year"] for r in R})
    print(f"Resale median psf by year (n), D{d} {DISTRICTS.get(d, '')} projects with >=5 resales in 12 months")
    print("| Project | " + " | ".join(map(str, years)) + " | Change first full year -> last |")
    print("|---|" + "---|" * (len(years) + 1))
    allres = [r for r in R if r["district"] == d and r["sale"] == "3"]
    for p in sorted(names):
        g = defaultdict(list)
        for r in R:
            if r["project"] == p and r["sale"] == "3":
                g[r["year"]].append(r["psf"])
        if not g:
            continue
        ys = [y for y in years if g.get(y)]
        base = next((y for y in ys if len(g[y]) >= 5), ys[0])
        ch = f"{med(g[ys[-1]]) / med(g[base]) - 1:+.0%} ({base}->{ys[-1]})"
        print(f"| {p} | " + " | ".join(f"{med(g[y]):,} ({len(g[y])})" if g.get(y) else "-" for y in years) + f" | {ch} |")
    g = defaultdict(list)
    for r in allres:
        g[r["year"]].append(r["psf"])
    print(f"| D{d} all resale | " + " | ".join(f"{med(g[y]):,} ({len(g[y])})" if g.get(y) else "-" for y in years) + " | |")


def launch_test(R):
    latest = max(r["idx"] for r in R)
    first = min(r["idx"] for r in R)
    cut = first + 14  # first ~14 months of the window
    by = defaultdict(lambda: {"new": [], "res": [], "seg": None, "d": None})
    for r in R:
        b = by[r["project"]]
        b["seg"], b["d"] = r["segment"], r["district"]
        if r["sale"] == "1" and r["idx"] <= cut:
            b["new"].append(r["psf"])
        if r["sale"] in ("2", "3") and r["idx"] > latest - 12:
            b["res"].append(r["psf"])
    res = [(p, v["seg"], v["d"], med(v["new"]), len(v["new"]), med(v["res"]), len(v["res"]), med(v["res"]) / med(v["new"]) - 1)
           for p, v in by.items() if len(v["new"]) >= 10 and len(v["res"]) >= 5]
    if not res:
        print("No projects qualify.")
        return
    print(f"Projects with >=10 new sales {U.idx_label(first)} to {U.idx_label(cut)} and >=5 resales/sub-sales in the last 12 months: {len(res)}")
    print("Gross psf change, before stamp duty, fees and interest.")
    print("| Segment | Projects | Median change | Share down |\n|---|---|---|---|")
    for s in ("All", "CCR", "RCR", "OCR"):
        c = [x[7] for x in res if s == "All" or x[1] == s]
        if c:
            print(f"| {s} | {len(c)} | {st.median(c):+.1%} | {sum(x < 0 for x in c) / len(c):.0%} |")
    for lab, srt in (("Worst", sorted(res, key=lambda x: x[7])[:8]), ("Best", sorted(res, key=lambda x: -x[7])[:5])):
        print(f"{lab}: " + "; ".join(f"{x[0]} ({x[1]} D{x[2]}) {x[3]:,}->{x[5]:,} {x[7]:+.0%}" for x in srt))


def screen(R, a):
    rs, latest = last12(R)
    want = {d.strip().zfill(2) for d in a.districts.split(",")} if a.districts else None
    by = defaultdict(list)
    for r in R:
        by[r["project"]].append(r)
    names = set()
    for r in rs:
        if r["sale"] == "3" and a.min_sqft <= r["sqft"] <= a.max_sqft and a.min_price <= r["price"] <= a.max_price:
            if (want is None or r["district"] in want) and (r["freehold"] or (r["lease_start"] or 0) >= a.min_lease_start):
                names.add(r["project"])
    rent = U.rental_records(lambda p: p in names)
    rby = defaultdict(list)
    li = max((x["idx"] for x in rent), default=0)
    for x in rent:
        if x["idx"] > li - 12:
            rby[x["project"]].append(x["rent"] / x["sqft"])
    out = []
    for p in names:
        R12 = [r for r in by[p] if r["idx"] > latest - 12 and r["sale"] == "3"]
        fit = [r for r in R12 if a.min_sqft <= r["sqft"] <= a.max_sqft]
        inb = [r for r in fit if a.min_price <= r["price"] <= a.max_price]
        if len(R12) < a.min_deals or not inb:
            continue
        old = [r["psf"] for r in by[p] if r["sale"] == "3" and r["year"] == 2022]
        growth = med([r["psf"] for r in R12]) / med(old) - 1 if len(old) >= 5 else None
        rp = st.median(rby[p]) if len(rby[p]) >= 10 else None
        y = rp * 12 / st.median(r["psf"] for r in R12) if rp else None
        t = by[p][0]
        out.append((p, t["district"], t["segment"], "FH" if t["freehold"] else t["lease_start"], len(R12),
                    med([r["psf"] for r in R12]), med([r["price"] for r in inb]), med([r["sqft"] for r in inb]), growth, y, len(rby[p]), len(inb)))
    out.sort(key=lambda x: (x[8] is None, -(x[8] or 0)))
    size = f"{a.min_sqft:,.0f}-{a.max_sqft:,.0f} sqft" if a.max_sqft < 1e8 else f"{a.min_sqft:,.0f}+ sqft"
    print(f"Resale projects with a {size} deal at S${a.min_price:,.0f}-{a.max_price:,.0f} in the 12 months to "
          f"{U.idx_label(latest)}, lease from {a.min_lease_start} or freehold, >= {a.min_deals} resales. Sorted by growth.")
    print("| Project | District | Seg | Lease from | Resales 12m | Median psf (all) | In-budget deals | Their median price | Their median sqft | psf change 2022 -> 12m | Gross yield | Leases 12m |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for x in out[: a.top]:
        print(f"| {x[0]} | D{x[1]} | {x[2]} | {x[3]} | {x[4]} | {x[5]:,} | {x[11]} | {x[6]:,} | {x[7]:,} | "
              f"{'' if x[8] is None else f'{x[8]:+.0%}'} | {'' if x[9] is None else f'{x[9]:.1%}'} | {x[10]} |")
    print(f"({len(out)} projects qualified; growth blank = fewer than 5 resales in 2022; yield blank = fewer than 10 leases.)")


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("districts")
    p = sp.add_parser("peers")
    p.add_argument("name")
    p.add_argument("--more", default="")
    sp.add_parser("launch-test")
    s = sp.add_parser("screen")
    s.add_argument("--min-price", type=float, required=True)
    s.add_argument("--max-price", type=float, required=True)
    s.add_argument("--min-sqft", type=float, default=0)
    s.add_argument("--max-sqft", type=float, default=1e9)
    s.add_argument("--min-lease-start", type=int, default=0)
    s.add_argument("--districts", default="")
    s.add_argument("--min-deals", type=int, default=5)
    s.add_argument("--top", type=int, default=30)
    a = ap.parse_args()
    R = U.rows(U.all_transactions())
    {"districts": lambda: districts(R), "peers": lambda: peers(R, a.name, a.more),
     "launch-test": lambda: launch_test(R), "screen": lambda: screen(R, a)}[a.cmd]()


if __name__ == "__main__":
    main()
