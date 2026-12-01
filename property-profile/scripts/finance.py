"""Affordability and investment scenarios for a Singapore private property purchase.

Usage example:
  python -I finance.py --price 1.8e6 2.0e6 2.2e6 --income 15000 --age 45 [--other-debt 0]
         [--properties-owned 0] [--rent-yield 0.04] [--rates 0.02 0.035] [--maintenance 5000]
         [--compare-value 700000 --compare-rent 3300]   # an existing asset to compare against (e.g. an HDB flat kept and rented)

Rules encoded as the author understood them in Nov 2026. VERIFY with IRAS / MAS / a bank before relying on them:
  BSD bands (IRAS, from 15 Feb 2023); ABSD for Singapore citizens 0% / 20% / 30% (from 27 Apr 2023);
  TDSR 55% of gross income at a 4% stress rate (MAS, from 30 Sep 2022);
  LTV 75% if the loan ends by age 65 and tenure <= 30 years, otherwise 55% (first housing loan; bank age cap assumed 75);
  non-owner-occupied property tax 12% / 20% / 28% / 36% bands on annual value (gov.sg; IRAS pages conflict).
Assumes annual value = annual rent, one month's vacancy a year, and that the compared asset grows at the same rate.
"""
import argparse


def bands(x, table):
    t, r = 0.0, x
    for amt, rate in table:
        y = min(r, amt)
        t += y * rate
        r -= y
        if r <= 0:
            break
    return t


def bsd(p):
    return bands(p, [(180e3, .01), (180e3, .02), (640e3, .03), (500e3, .04), (1.5e6, .05), (1e15, .06)])


def ptax_noo(av):
    return bands(av, [(30e3, .12), (15e3, .20), (15e3, .28), (1e15, .36)])


def pmt_factor(rate, years):
    r, n = rate / 12, years * 12
    return r / (1 - (1 + r) ** -n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--price", type=float, nargs="+", required=True)
    ap.add_argument("--income", type=float, required=True, help="gross monthly income of the borrower(s)")
    ap.add_argument("--age", type=int, required=True, help="age of the borrower (income-weighted average age for joint loans)")
    ap.add_argument("--other-debt", type=float, default=0, help="other monthly debt payments")
    ap.add_argument("--properties-owned", type=int, default=0, help="residential properties already owned (Singapore citizen ABSD)")
    ap.add_argument("--rent-yield", type=float, default=0.04)
    ap.add_argument("--rates", type=float, nargs="+", default=[0.02, 0.035])
    ap.add_argument("--stress", type=float, default=0.04)
    ap.add_argument("--maintenance", type=float, default=5000, help="per year")
    ap.add_argument("--compare-value", type=float)
    ap.add_argument("--compare-rent", type=float, help="monthly rent of the compared asset")
    ap.add_argument("--compare-costs", type=float, default=1100, help="yearly costs of the compared asset besides property tax")
    a = ap.parse_args()

    cap = a.income * 0.55 - a.other_debt
    absd_rate = [0, .20, .30][min(a.properties_owned, 2)]
    t75 = max(0, min(30, 65 - a.age))
    t55 = max(0, min(30, 75 - a.age))
    print(f"TDSR cap: S${cap:,.0f}/month after other debts (55% of S${a.income:,.0f}).")
    opts = []
    if t75 >= 5:
        opts.append(("A: ends by 65", t75, .75))
    if t55 > t75:
        opts.append(("B: to age 75", t55, .55))
    for lab, t, ltv in opts:
        print(f"  Option {lab}: tenure {t}y, LTV cap {ltv:.0%}, max loan at {a.stress:.0%} stress S${cap / pmt_factor(a.stress, t):,.0f}")
    cmp_net = None
    if a.compare_value and a.compare_rent:
        cr = a.compare_rent * 12
        cmp_net = cr - ptax_noo(cr) - a.compare_costs - cr / 12
        print(f"Compared asset: value S${a.compare_value:,.0f}, rent S${cr:,.0f}/yr, net S${cmp_net:,.0f} = {cmp_net / a.compare_value:.1%}")
    for P in a.price:
        stamp = bsd(P) + P * absd_rate
        rent = a.rent_yield * P
        net0 = rent - rent / 12 - a.maintenance - ptax_noo(rent)
        print(f"\n## Price S${P:,.0f}: BSD S${bsd(P):,.0f}" + (f" + ABSD S${P * absd_rate:,.0f}" if absd_rate else "") +
              f"; rent S${rent:,.0f}/yr; net before financing S${net0:,.0f} ({net0 / P:.2%})")
        for lab, t, ltv in opts:
            L = min(cap / pmt_factor(a.stress, t), ltv * P)
            eq = P - L + stamp + 5000
            print(f"  Option {lab}: loan S${L:,.0f} ({L / P:.0%}), cash+CPF needed S${eq:,.0f}")
            for ir in a.rates:
                inst = L * pmt_factor(ir, t)
                cf = net0 - L * ir
                line = (f"    {ir:.1%}: instalment S${inst:,.0f}/mo, salary top-up S${inst * 12 - net0:,.0f}/yr, "
                        f"income after interest S${cf:,.0f} ({cf / eq:.1%} of equity) | returns on equity: ")
                line += ", ".join(f"{g:+.0%}/yr -> {(cf + P * g) / eq:+.1%}" for g in (-.02, 0, .02, .04))
                if cmp_net is not None:
                    be = (cmp_net / a.compare_value - cf / eq) / (P / eq - 1)
                    line += f" | break-even growth vs compared asset {be:.1%}/yr"
                print(line)
    print("\nRules are encoded from Nov 2026 understanding; verify with IRAS, MAS and a bank.")


if __name__ == "__main__":
    main()
