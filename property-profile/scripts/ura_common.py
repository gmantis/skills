"""Shared helpers for the URA Data Service API (private residential transactions and rentals).

Needs env URA_ACCESS_KEY (free: https://www.developer.tech.gov.sg/products/categories/data-and-apis/ura-apis/getting-started).
Responses are cached in ../cache (transactions for 24 h, rentals for 7 days) because a full pull is ~4 large calls.
"""
import datetime, json, os, re, sys, time, urllib.request

BASE = "https://eservice.ura.gov.sg/uraDataService/"
UA = {"User-Agent": "Mozilla/5.0"}
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache")
SQM_TO_SQFT = 10.7639
_token = None


def _get(path, headers):
    req = urllib.request.Request(BASE + path, headers={**UA, **headers})
    raw = urllib.request.urlopen(req, timeout=180).read()
    return json.loads(raw.decode("utf-8", "replace"))  # feed has occasional non-UTF-8 bytes


def _headers():
    global _token
    key = os.environ.get("URA_ACCESS_KEY")
    if not key:
        sys.exit("URA_ACCESS_KEY is not set. Register for a free key (see README) and run: setx URA_ACCESS_KEY \"<key>\"")
    if _token is None:
        _token = _get("insertNewToken/v1", {"AccessKey": key})["Result"]  # token lasts one day
    return {"AccessKey": key, "Token": _token}


def service(name, **params):
    q = "&".join(f"{k}={v}" for k, v in params.items())
    r = _get(f"invokeUraDS/v1?service={name}" + (f"&{q}" if q else ""), _headers())
    if r.get("Status") != "Success":
        raise RuntimeError(f"URA {name} {params}: {r.get('Message')}")
    return r.get("Result", [])


def _cached(name, fn, max_age_h):
    os.makedirs(CACHE, exist_ok=True)
    f = os.path.join(CACHE, name + ".json")
    if os.path.exists(f) and time.time() - os.path.getmtime(f) < max_age_h * 3600:
        return json.load(open(f, encoding="utf-8"))
    data = fn()
    json.dump(data, open(f, "w", encoding="utf-8"))
    return data


def all_transactions():
    """All private residential transactions of about the last 5 years, as URA project records."""
    return _cached("ura_transactions", lambda: [p for b in range(1, 5) for p in service("PMI_Resi_Transaction", batch=b)], 24)


def rentals(ref):
    """Rental contracts for one reference quarter, e.g. '26q3' (URA files overlap across quarters)."""
    return _cached(f"ura_rentals_{ref}", lambda: service("PMI_Resi_Rental", refPeriod=ref), 24 * 7)


def recent_quarters(n=8, today=None):
    d = today or datetime.date.today()
    y, q = d.year, (d.month - 1) // 3 + 1
    out = []
    for _ in range(n):
        q -= 1
        if q == 0:
            y, q = y - 1, 4
        out.append(f"{y % 100:02d}q{q}")
    return out


def rental_records(project_filter, quarters=None):
    """De-duplicated rental contracts for projects where project_filter(name) is true.
    Quarter files overlap, so identical records are counted at the highest count seen in any single file."""
    best = {}
    for ref in quarters or recent_quarters(8):
        try:
            res = rentals(ref)
        except Exception:
            continue
        counts = {}
        for p in res:
            if not project_filter(p["project"]):
                continue
            for x in p.get("rental", []):
                k = (p["project"], x["leaseDate"], x["areaSqft"], x["noOfBedRoom"], x["rent"])
                counts[k] = counts.get(k, 0) + 1
        for k, v in counts.items():
            best[k] = max(best.get(k, 0), v)
    out = []
    for (proj, ld, area, bed, rent), n in best.items():
        a = area.replace(",", "")
        if a.startswith(">"):
            sqft = float(a.lstrip(">=")) * 1.1  # open-ended top band: rough guess
        elif a.startswith("<"):
            sqft = float(a.lstrip("<=")) * 0.9  # open-ended bottom band: rough guess
        else:
            sqft = sum(map(float, a.split("-"))) / 2  # band mid-point
        out += [{"project": proj, "idx": month_idx(ld), "sqft": sqft, "band": area, "bed": bed, "rent": float(rent)}] * n
    return out


def month_idx(mmyy):
    return (2000 + int(mmyy[2:])) * 12 + int(mmyy[:2])


def idx_label(i):
    y, m = divmod(i - 1, 12)
    return f"{y}-{m + 1:02d}"


def lease_start(tenure):
    m = re.search(r"from (\d{4})", tenure)
    return int(m.group(1)) if m else None


def is_freehold(tenure):
    t = tenure.lower()
    return "freehold" in t or t.startswith("999") or t.startswith("9999")


def rows(projects, landed=False):
    """Flatten URA project records into one dict per transaction."""
    out = []
    for p in projects:
        for t in p.get("transaction", []):
            if not landed and t["propertyType"] not in ("Apartment", "Condominium"):
                continue
            sqft = float(t["area"]) * SQM_TO_SQFT
            price = float(t["price"])
            out.append({"project": p["project"], "street": p.get("street"), "segment": p.get("marketSegment"),
                        "district": t["district"], "idx": month_idx(t["contractDate"]),
                        "year": 2000 + int(t["contractDate"][2:]), "month": int(t["contractDate"][:2]),
                        "sqft": sqft, "price": price, "psf": price / sqft, "sale": t["typeOfSale"],
                        "units": int(t["noOfUnits"]), "floor": t["floorRange"], "tenure": t["tenure"],
                        "lease_start": lease_start(t["tenure"]), "freehold": is_freehold(t["tenure"])})
    return out


def size_band(sqft):
    return "<=800" if sqft <= 800 else "800-1300" if sqft <= 1300 else "1300-2000" if sqft <= 2000 else ">2000"


SALE_TYPE = {"1": "new sale", "2": "sub-sale", "3": "resale"}
