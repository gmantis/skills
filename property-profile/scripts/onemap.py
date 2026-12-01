"""OneMap location report for a Singapore property.

Usage:  python -I onemap.py "<project name or postal code>" [radius_m]
Needs env ONEMAP_TOKEN (valid ~3 days). If ONEMAP_EMAIL and ONEMAP_PASSWORD are
set, an expired token is renewed automatically (not saved back to the env).
Prints JSON: location, nearest MRT/LRT with walking time, amenities and
schools within radius (straight-line distance; MOE balloting uses OneMap's
home-school distance, so treat 1 km / 2 km lists as indicative).
"""
import base64, json, math, os, sys, time, urllib.parse, urllib.request

B = "https://www.onemap.gov.sg"
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
UA = {"User-Agent": "Mozilla/5.0"}


def token():
    t = os.environ.get("ONEMAP_TOKEN", "")
    try:
        exp = json.loads(base64.urlsafe_b64decode(t.split(".")[1] + "==")).get("exp", 0)
    except Exception:
        exp = 0
    if exp - time.time() > 300:
        return t
    e, p = os.environ.get("ONEMAP_EMAIL"), os.environ.get("ONEMAP_PASSWORD")
    if e and p:
        req = urllib.request.Request(B + "/api/auth/post/getToken", data=json.dumps({"email": e, "password": p}).encode(),
                                     headers={**UA, "Content-Type": "application/json"})
        return json.load(urllib.request.urlopen(req, timeout=60))["access_token"]
    sys.exit("OneMap token missing or expired. Get a new one at https://www.onemap.gov.sg/apidocs/ "
             "and run: setx ONEMAP_TOKEN \"<token>\"  (or set ONEMAP_EMAIL/ONEMAP_PASSWORD for auto-renewal)")


TOK = None


def get(path):
    req = urllib.request.Request(B + path, headers={**UA, "Authorization": TOK})
    return json.loads(urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace"))


def search(q):
    r = get("/api/common/elastic/search?" + urllib.parse.urlencode(
        {"searchVal": q, "returnGeom": "Y", "getAddrDetails": "Y", "pageNum": 1}))
    return r.get("results", [])


def dist(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def walk(a, b):
    try:
        r = get("/api/public/routingsvc/route?" + urllib.parse.urlencode(
            {"start": f"{a[0]},{a[1]}", "end": f"{b[0]},{b[1]}", "routeType": "walk"}))
        s = r["route_summary"]
        return {"walk_min": round(s["total_time"] / 60, 1), "walk_m": s["total_distance"]}
    except Exception:
        return {}


def theme(q, c, radius):
    d = radius / 111000
    ext = f"{c[0]-d},{c[1]-d},{c[0]+d},{c[1]+d}"
    r = get(f"/api/public/themesvc/retrieveTheme?queryName={q}&extents={urllib.parse.quote(ext)}")
    out = []
    for x in r.get("SrchResults", [])[1:]:
        try:
            lat, lng = map(float, x["LatLng"].split(","))
        except Exception:
            continue
        m = dist(c, (lat, lng))
        if m <= radius:
            out.append({"name": x.get("NAME"), "m": round(m)})
    return sorted(out, key=lambda z: z["m"])


def schools():
    os.makedirs(CACHE, exist_ok=True)
    f = os.path.join(CACHE, "schools.json")
    if os.path.exists(f) and time.time() - os.path.getmtime(f) < 180 * 86400:
        return json.load(open(f, encoding="utf-8"))
    q = urllib.parse.urlencode({"resource_id": "d_688b934f82c1059ed0a6993d2a829089", "limit": 1000})
    recs = json.load(urllib.request.urlopen(urllib.request.Request(
        "https://data.gov.sg/api/action/datastore_search?" + q, headers=UA), timeout=120))["result"]["records"]
    out = []
    for s in recs:
        pc = str(s.get("postal_code", "")).zfill(6)
        try:
            g = search(pc)[0]
            out.append({"name": s["school_name"], "level": s.get("mainlevel_code"),
                        "lat": float(g["LATITUDE"]), "lng": float(g["LONGITUDE"])})
        except Exception:
            pass
        time.sleep(0.25)
    json.dump(out, open(f, "w", encoding="utf-8"))
    return out


def main():
    global TOK
    TOK = token()
    q = sys.argv[1]
    radius = int(sys.argv[2]) if len(sys.argv) > 2 else 1000
    hits = search(q)
    if not hits:
        sys.exit(f"No OneMap match for {q!r}")
    h = hits[0]
    c = (float(h["LATITUDE"]), float(h["LONGITUDE"]))
    rep = {"query": q, "match": h["ADDRESS"], "postal": h["POSTAL"], "lat": c[0], "lng": c[1]}
    mrt = get(f"/api/public/nearbysvc/getNearestMrtStops?latitude={c[0]}&longitude={c[1]}&radius_in_meters=1500")
    seen, st = set(), []
    for m in sorted(mrt if isinstance(mrt, list) else [], key=lambda m: dist(c, (m["lat"], m["lon"]))):
        st.append({"code": m["id"], "name": m["name"], "straight_m": round(dist(c, (m["lat"], m["lon"])))})
    for s in st:
        if s["name"] not in seen and len(seen) < 3:
            seen.add(s["name"])
            m = next(x for x in mrt if x["id"] == s["code"])
            s.update(walk(c, (m["lat"], m["lon"])))
    rep["mrt_within_1500m"] = st
    for label, qn in [("hawker_centres", "ssot_hawkercentres"), ("hospitals", "moh_hospitals"),
                      ("polyclinics", "vaccination_polyclinics"), ("parks", "nationalparks"),
                      ("community_clubs", "communityclubs"), ("sport_facilities", "sportsg_sport_facilities")]:
        try:
            rep[label] = theme(qn, c, radius)
        except Exception as e:
            rep[label] = f"error: {e}"
    sc = schools()
    near = [{"name": s["name"], "level": s["level"], "m": round(dist(c, (s["lat"], s["lng"])))} for s in sc]
    rep["primary_within_1km"] = sorted([s for s in near if s["level"] == "PRIMARY" and s["m"] <= 1000], key=lambda z: z["m"])
    rep["primary_1_to_2km"] = sorted([s for s in near if s["level"] == "PRIMARY" and 1000 < s["m"] <= 2000], key=lambda z: z["m"])
    rep["other_schools_within_1km"] = sorted([s for s in near if s["level"] != "PRIMARY" and s["m"] <= 1000], key=lambda z: z["m"])
    rep["note"] = "Distances straight-line except walk_min/walk_m (OneMap walking route). School distances indicative; MOE uses its own home-school distance."
    print(json.dumps(rep, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
