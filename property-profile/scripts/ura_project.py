"""URA price and rent profile for one project.

Usage: python -I ura_project.py "<PROJECT NAME>" [--out DIR]
Matches projects whose URA name contains the text (case-insensitive); lists matches if more than one.
--out saves the project's raw records as transactions.json and rentals.json.
Bedroom type is not in the transaction feed, so sales are grouped by size band.
"""
import argparse, json, os, statistics as st, sys
from collections import Counter, defaultdict
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import ura_common as U


def med(v):
    return round(st.median(v)) if v else None


def summ(rs):
    if not rs:
        return "-"
    ps = [r["psf"] for r in rs]
    return (f"n={len(rs)} median psf {med(ps):,} (mean {round(st.mean(ps)):,}, {round(min(ps)):,}-{round(max(ps)):,}), "
            f"median price {med([r['price'] for r in rs]):,}, median size {med([r['sqft'] for r in rs]):,} sqft")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--out")
    ap.add_argument("--units", type=int, help="total units in the project, for turnover %%")
    ap.add_argument("--listings", type=int, help="current sale listings (portal count), for months of supply")
    a = ap.parse_args()
    q = a.name.upper()
    projs = [p for p in U.all_transactions() if q in p["project"].upper()]
    names = sorted({p["project"] for p in projs})
    if not names:
        sys.exit(f"No URA project matches {a.name!r} (URA names are upper case, e.g. 'THE SAIL @ MARINA BAY').")
    if len(names) > 1 and q not in names:
        sys.exit("Several projects match; use the exact name: " + "; ".join(names))
    name = q if q in names else names[0]
    projs = [p for p in projs if p["project"] == name]
    R = U.rows(projs)
    if not R:
        sys.exit("Project found but has no apartment/condo transactions.")
    latest = max(r["idx"] for r in R)
    print(f"# {name}  ({projs[0].get('street')}, {projs[0].get('marketSegment')}, D{R[0]['district']})")
    print("Tenure:", Counter(r["tenure"] for r in R).most_common(2))
    print(f"Transactions: {len(R)}, {U.idx_label(min(r['idx'] for r in R))} to {U.idx_label(latest)}; by type:",
          {U.SALE_TYPE[k]: v for k, v in Counter(r['sale'] for r in R).items()})
    multi = [r for r in R if r["units"] > 1]
    if multi:
        print(f"Note: {len(multi)} bulk transactions (several units in one price) are included; check them.")
    for months in (12, 24):
        rs = [r for r in R if r["idx"] > latest - months]
        print(f"\nLast {months} months: {summ(rs)}")
        for s in "123":
            sub = [r for r in rs if r["sale"] == s]
            if sub and len(sub) != len(rs):
                print(f"  {U.SALE_TYPE[s]}: {summ(sub)}")
        if months == 12:
            for b in ("<=800", "800-1300", "1300-2000", ">2000"):
                sub = [r for r in rs if U.size_band(r["sqft"]) == b]
                if sub:
                    print(f"  size {b} sqft: {summ(sub)}" + ("  (small sample)" if len(sub) < 10 else ""))
    print("\nMedian psf by half-year (n):")
    hy = defaultdict(list)
    for r in R:
        hy[(r["year"], 1 if r["month"] <= 6 else 2)].append(r["psf"])
    print("  " + "; ".join(f"{y}H{h} {med(v):,} ({len(v)})" for (y, h), v in sorted(hy.items())))
    print("Like-for-like, median psf by year and size band (n):")
    yb = defaultdict(list)
    for r in R:
        yb[(U.size_band(r["sqft"]), r["year"])].append(r["psf"])
    for b in ("<=800", "800-1300", "1300-2000", ">2000"):
        cells = [f"{y}:{med(yb[(b, y)]):,}({len(yb[(b, y)])})" for y in range(min(r['year'] for r in R), max(r['year'] for r in R) + 1) if yb.get((b, y))]
        if cells:
            print(f"  {b}: " + "  ".join(cells))
    print("Latest 8:", "; ".join(f"{U.idx_label(r['idx'])} {round(r['sqft'])}sqft ${r['price']:,.0f} ({round(r['psf']):,} psf, {U.SALE_TYPE[r['sale']]})"
                                for r in sorted(R, key=lambda r: -r["idx"])[:8]))

    print("\nLiquidity (resales and sub-sales; new sales excluded):")
    sec = [r for r in R if r["sale"] in ("2", "3")]
    by_year = Counter(r["year"] for r in sec)
    print("  deals by year: " + "  ".join(f"{y}:{n}" + (f" ({n / a.units:.1%} of units)" if a.units else "") for y, n in sorted(by_year.items()))
          + f"  [{U.idx_label(min(r['idx'] for r in R))[:4]} and {U.idx_label(latest)[:4]} are partial years]")
    print("  deals by size band: " + ", ".join(f"{b}: {n}" for b, n in sorted(Counter(U.size_band(r['sqft']) for r in sec).items())))
    print("  most traded floor bands: " + ", ".join(f"{f}: {n}" for f, n in Counter(r['floor'] for r in sec).most_common(5)))
    s12n = len([r for r in sec if r["idx"] > latest - 12])
    if a.listings:
        pace = s12n / 12
        print(f"  months of supply: {a.listings} listings / {pace:.1f} deals a month (last 12 months) = "
              f"{a.listings / pace:.0f} months" if pace else "  months of supply: no deals in 12 months")
        print("  (portal listings may count one unit several times; treat as an upper bound)")

    rent = U.rental_records(lambda p: p == name)
    if rent:
        li = max(r["idx"] for r in rent)
        rs = [r for r in rent if r["idx"] > li - 12]
        print(f"\nRentals: {len(rent)} de-duplicated contracts, latest lease {U.idx_label(li)}; last 12 months n={len(rs)}, "
              f"median rent psf/month {st.median(r['rent'] / r['sqft'] for r in rs):.2f} (band mid-points)")
        for bed in sorted({r["bed"] for r in rs}):
            b = [r for r in rs if r["bed"] == bed]
            print(f"  {bed}BR: n={len(b)} median rent {med([x['rent'] for x in b]):,} (range {min(x['rent'] for x in b):,.0f}-{max(x['rent'] for x in b):,.0f}), "
                  f"psf {st.median(x['rent'] / x['sqft'] for x in b):.2f}, sizes {sorted(Counter(x['band'] for x in b).items())}")
        hy = defaultdict(list)
        for r in rent:
            y, m = divmod(r["idx"] - 1, 12)
            hy[(y, 1 if m < 6 else 2)].append(r["rent"] / r["sqft"])
        print("  rent psf by half-year: " + "; ".join(f"{y}H{h} {st.median(v):.2f} ({len(v)})" for (y, h), v in sorted(hy.items())))
        s12 = [r for r in R if r["idx"] > latest - 12]
        if s12:
            y = st.median(r["rent"] / r["sqft"] for r in rs) * 12 / st.median(r["psf"] for r in s12)
            print(f"  whole-project gross yield (median rent psf x 12 / median sale psf): {y:.1%}")
    else:
        print("\nRentals: none found (not completed yet, or no contracts in the quarters checked).")

    if a.out:
        os.makedirs(a.out, exist_ok=True)
        json.dump(projs, open(os.path.join(a.out, "transactions.json"), "w"), indent=1)
        json.dump([r for r in rent], open(os.path.join(a.out, "rentals.json"), "w"), indent=1)
        print(f"\nSaved raw records to {a.out}")


if __name__ == "__main__":
    main()
