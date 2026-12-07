#!/usr/bin/env python3
"""Render a multi-day travel itinerary as a self-contained interactive HTML map.

Stdlib only. Tiles from OpenStreetMap, Leaflet from CDN.
See ../reference/map-schema.md for the input format.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import sys
import time
import urllib.parse
import urllib.request

UA = "trip-map/1.0 (itinerary planning; https://github.com/local)"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
OSRM = "https://router.project-osrm.org/route/v1/driving"

MODES = {
    "flight": {"dash": "12,10", "weight": 3.0, "arc": True},
    "drive":  {"dash": None,    "weight": 4.0, "arc": False},
    "train":  {"dash": "18,8",  "weight": 3.5, "arc": False},
    "bus":    {"dash": "14,6,3,6", "weight": 3.0, "arc": False},
    "ferry":  {"dash": "3,8",   "weight": 3.0, "arc": False},
    "walk":   {"dash": "1,6",   "weight": 2.5, "arc": False},
}

ICONS = {
    "airport": "✈️", "ski": "⛷️", "snowplay": "⛄",
    "hike": "\U0001f97e", "sightseeing": "\U0001f4f7", "viewpoint": "\U0001f52d",
    "waterfall": "\U0001f4a7", "food": "\U0001f35c", "ropeway": "\U0001f6a1",
    "hotel": "\U0001f6cf️", "onsen": "♨️", "museum": "\U0001f3db️",
    "shrine": "⛩️", "themepark": "\U0001f3a1", "zoo": "\U0001f981",
    "aquarium": "\U0001f41f", "shopping": "\U0001f6cd️", "park": "\U0001f333",
    "rest": "\U0001f634", "drive": "\U0001f697",
}
DEFAULT_ICON = "\U0001f4cd"

warnings: list[str] = []


def warn(msg: str) -> None:
    warnings.append(msg)


def die(msg: str) -> None:
    print("error: " + msg, file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------- cache / net

class Cache:
    def __init__(self, path: str, offline: bool):
        self.path = path
        self.offline = offline
        self.data = {"geo": {}, "route": {}}
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as fh:
                    loaded = json.load(fh)
                self.data.update({k: loaded.get(k, {}) for k in ("geo", "route")})
            except (OSError, ValueError):
                warn("cache at %s was unreadable; starting fresh" % path)

    def save(self) -> None:
        try:
            with open(self.path, "w", encoding="utf-8") as fh:
                json.dump(self.data, fh, ensure_ascii=False, indent=1)
        except OSError as exc:
            warn("could not write cache: %s" % exc)


def _get(url: str, timeout: int = 25) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


_last_nominatim = [0.0]


def geocode(name: str, cache: Cache, enabled: bool):
    """Return (lat, lon) or None."""
    key = name.strip().lower()
    if key in cache.data["geo"]:
        hit = cache.data["geo"][key]
        return tuple(hit) if hit else None
    if not enabled or cache.offline:
        return None

    # Nominatim asks for <=1 req/s. Respect it.
    gap = time.monotonic() - _last_nominatim[0]
    if gap < 1.1:
        time.sleep(1.1 - gap)
    _last_nominatim[0] = time.monotonic()

    url = NOMINATIM + "?" + urllib.parse.urlencode(
        {"q": name, "format": "json", "limit": 1})
    try:
        results = json.loads(_get(url))
    except Exception as exc:  # network, JSON, whatever - it is all "no result"
        warn("geocode failed for %r: %s" % (name, exc))
        return None
    if not results:
        cache.data["geo"][key] = None
        return None
    pt = (float(results[0]["lat"]), float(results[0]["lon"]))
    cache.data["geo"][key] = list(pt)
    return pt


def road_route(a, b, cache: Cache, enabled: bool):
    """Return (points, seconds, metres) or None."""
    key = "%.5f,%.5f;%.5f,%.5f" % (a[0], a[1], b[0], b[1])
    if key in cache.data["route"]:
        hit = cache.data["route"][key]
        return (hit["points"], hit["dur"], hit["dist"]) if hit else None
    if not enabled or cache.offline:
        return None
    url = "%s/%f,%f;%f,%f?overview=full&geometries=geojson" % (
        OSRM, a[1], a[0], b[1], b[0])
    try:
        payload = json.loads(_get(url))
        route = payload["routes"][0]
        pts = [[c[1], c[0]] for c in route["geometry"]["coordinates"]]
    except Exception as exc:
        warn("routing failed for %s: %s" % (key, exc))
        cache.data["route"][key] = None
        return None
    entry = {"points": pts, "dur": route["duration"], "dist": route["distance"]}
    cache.data["route"][key] = entry
    return pts, entry["dur"], entry["dist"]


# ---------------------------------------------------------------- geometry

def great_circle(a, b, n: int = 72):
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    d = 2 * math.asin(math.sqrt(
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2))
    if d < 1e-9:
        return [[a[0], a[1]], [b[0], b[1]]]
    out = []
    for i in range(n + 1):
        f = i / n
        A = math.sin((1 - f) * d) / math.sin(d)
        B = math.sin(f * d) / math.sin(d)
        x = A * math.cos(lat1) * math.cos(lon1) + B * math.cos(lat2) * math.cos(lon2)
        y = A * math.cos(lat1) * math.sin(lon1) + B * math.cos(lat2) * math.sin(lon2)
        z = A * math.sin(lat1) + B * math.sin(lat2)
        out.append([math.degrees(math.atan2(z, math.hypot(x, y))),
                    math.degrees(math.atan2(y, x))])
    return out


def split_antimeridian(points):
    """Leaflet draws a line right across the map if longitude wraps. Split it."""
    segments, current = [], [points[0]]
    for prev, cur in zip(points, points[1:]):
        if abs(cur[1] - prev[1]) > 180:
            segments.append(current)
            current = [cur]
        else:
            current.append(cur)
    segments.append(current)
    return [s for s in segments if len(s) > 1]


def day_colour(i: int) -> str:
    hue = (i * 137.508 + 18) % 360
    return hsl_to_hex(hue, 0.62, 0.48)


def hsl_to_hex(h: float, s: float, l: float) -> str:
    c = (1 - abs(2 * l - 1)) * s
    x = c * (1 - abs((h / 60) % 2 - 1))
    m = l - c / 2
    r, g, b = [(c, x, 0), (x, c, 0), (0, c, x),
               (0, x, c), (x, 0, c), (c, 0, x)][int(h // 60) % 6]
    return "#%02x%02x%02x" % tuple(round((v + m) * 255) for v in (r, g, b))


def human_duration(seconds: float) -> str:
    mins = int(round(seconds / 60))
    return "%dh %02dm" % divmod(mins, 60) if mins >= 60 else "%dm" % mins


# ---------------------------------------------------------------- resolving

def resolve_place(place, cache, do_geocode, ctx: str):
    """Normalise a Place (string or object) into a dict with lat/lon or None."""
    if place is None:
        return None
    if isinstance(place, str):
        place = {"name": place}
    if not isinstance(place, dict):
        die("%s: place must be a string or an object, got %r" % (ctx, place))

    out = dict(place)
    if out.get("lat") is not None and out.get("lon") is not None:
        out["lat"], out["lon"] = float(out["lat"]), float(out["lon"])
        return out
    name = out.get("name")
    if not name:
        warn("%s: place has neither name nor coordinates; skipped" % ctx)
        return None
    hit = geocode(name, cache, do_geocode)
    if hit is None:
        warn("%s: could not resolve %r - add explicit lat/lon" % (ctx, name))
        out["lat"] = out["lon"] = None
        return out
    out["lat"], out["lon"] = hit
    out["_geocoded"] = True
    return out


def has_coords(p) -> bool:
    return bool(p) and p.get("lat") is not None and p.get("lon") is not None


def build_plan(doc, plan_index, cache, do_geocode, do_routes, source):
    days_in = doc.get("days")
    if not isinstance(days_in, list) or not days_in:
        die("%s: 'days' must be a non-empty list" % source)

    plan = {
        "name": doc.get("title") or os.path.splitext(os.path.basename(source))[0],
        "subtitle": doc.get("subtitle", ""),
        "days": [],
    }

    previous_end = None  # carries "where you were" across legs and days

    for di, day in enumerate(days_in):
        if not isinstance(day, dict):
            die("%s: day %d is not an object" % (source, di + 1))
        date = day.get("date")
        if not date:
            die("%s: day %d has no 'date'" % (source, di + 1))
        ctx = "%s %s" % (source, date)

        status = day.get("status", "planned")
        if status not in ("confirmed", "planned", "option"):
            warn("%s: unknown status %r, treating as 'planned'" % (ctx, status))
            status = "planned"

        colour = day_colour(di)
        entry = {
            "date": date,
            "label": day.get("label", ""),
            "status": status,
            "notes": day.get("notes", ""),
            "colour": colour,
            "lines": [],
            "markers": [],
            "timeline": [],
        }

        # --- legs
        for li, leg in enumerate(day.get("legs") or []):
            mode = leg.get("mode", "drive")
            if mode not in MODES:
                die("%s: leg %d has unknown mode %r" % (ctx, li + 1, mode))
            frm = resolve_place(leg.get("from"), cache, do_geocode, ctx) or previous_end
            to = resolve_place(leg.get("to"), cache, do_geocode, ctx)
            if to is None:
                die("%s: leg %d has no 'to'" % (ctx, li + 1))

            duration = leg.get("duration", "")
            if has_coords(frm) and has_coords(to):
                a = (frm["lat"], frm["lon"])
                b = (to["lat"], to["lon"])
                if MODES[mode]["arc"]:
                    pts = great_circle(a, b)
                else:
                    routed = road_route(a, b, cache, do_routes) if mode == "drive" else None
                    if routed:
                        pts, secs, dist = routed
                        duration = "%s / %.0f km" % (human_duration(secs), dist / 1000)
                    else:
                        pts = [[a[0], a[1]], [b[0], b[1]]]
                for seg in split_antimeridian(pts):
                    entry["lines"].append({
                        "pts": seg, "mode": mode, "colour": colour,
                        "dash": MODES[mode]["dash"], "weight": MODES[mode]["weight"],
                        "label": "%s → %s" % (frm.get("name", "?") if frm else "?",
                                                   to.get("name", "?")),
                        "detail": " · ".join(x for x in (
                            leg.get("operator", ""), duration, leg.get("note", "")) if x),
                    })
            else:
                warn("%s: leg %d not drawn (missing coordinates)" % (ctx, li + 1))

            for place, kind in ((frm, "from"), (to, "to")):
                if has_coords(place) and place.get("name"):
                    entry["markers"].append({
                        "lat": place["lat"], "lon": place["lon"],
                        "name": place["name"],
                        "icon": ICONS.get("airport" if mode == "flight" else "drive", DEFAULT_ICON),
                        "time": leg.get("depart" if kind == "from" else "arrive", ""),
                        "booked": bool(leg.get("booked")),
                        "note": leg.get("note", ""), "ref": "", "url": place.get("url", ""),
                        "kind": "waypoint", "colour": colour,
                    })

            entry["timeline"].append({
                "kind": "leg", "mode": mode,
                "text": "%s → %s" % (frm.get("name", "?") if frm else "?",
                                          to.get("name", "?")),
                "time": " ".join(x for x in (leg.get("depart", ""),
                                             ("–" + leg["arrive"]) if leg.get("arrive") else "") if x),
                "detail": " · ".join(x for x in (
                    leg.get("operator", ""), duration, leg.get("note", "")) if x),
                "booked": bool(leg.get("booked")),
            })
            previous_end = to

        # --- activities and weather-dependent alternatives
        for bucket, is_alt in (("activities", False), ("alternatives", True)):
            for ai, act in enumerate(day.get(bucket) or []):
                place = resolve_place(act, cache, do_geocode, ctx)
                if act.get("start") and act.get("end") and act["end"] < act["start"]:
                    warn("%s: %r ends before it starts" % (ctx, act.get("name", "?")))
                when = " ".join(x for x in (act.get("start", ""),
                                            ("–" + act["end"]) if act.get("end") else "") if x)
                detail = " · ".join(x for x in (
                    act.get("cost", ""), act.get("note", "")) if x)
                if has_coords(place):
                    entry["markers"].append({
                        "lat": place["lat"], "lon": place["lon"],
                        "name": act.get("name", "?"),
                        "icon": ICONS.get(act.get("type", ""), DEFAULT_ICON),
                        "time": when, "booked": bool(act.get("booked")),
                        "note": detail, "ref": act.get("ref", ""),
                        "url": act.get("url", ""),
                        "kind": "alternative" if is_alt else "activity",
                        "colour": colour,
                    })
                else:
                    warn("%s: activity %r not placed" % (ctx, act.get("name", "?")))
                entry["timeline"].append({
                    "kind": "alternative" if is_alt else "activity",
                    "mode": act.get("type", ""),
                    "text": act.get("name", "?"), "time": when, "detail": detail,
                    "booked": bool(act.get("booked")),
                })

        # --- stay
        stay = resolve_place(day.get("stay"), cache, do_geocode, ctx)
        if stay:
            if has_coords(stay):
                entry["markers"].append({
                    "lat": stay["lat"], "lon": stay["lon"],
                    "name": stay.get("name", "Stay"), "icon": ICONS["hotel"],
                    "time": "overnight", "booked": bool(stay.get("booked")),
                    "note": stay.get("note", ""), "ref": stay.get("ref", ""),
                    "url": stay.get("url", ""), "kind": "stay", "colour": colour,
                })
                previous_end = stay
            entry["timeline"].append({
                "kind": "stay", "mode": "hotel",
                "text": stay.get("name", "Stay"), "time": "overnight",
                "detail": " · ".join(x for x in (
                    stay.get("ref", ""), stay.get("note", "")) if x),
                "booked": bool(stay.get("booked")),
            })

        if not entry["lines"] and not entry["markers"]:
            warn("%s: nothing to draw for this day" % ctx)
        plan["days"].append(entry)

    return plan


# ---------------------------------------------------------------- KML export

def to_kml(plans) -> str:
    def esc(s):
        return html.escape(str(s), quote=False)

    def kml_colour(hexstr, alpha="ff"):
        # KML is aabbggrr, not rrggbb.
        r, g, b = hexstr[1:3], hexstr[3:5], hexstr[5:7]
        return alpha + b + g + r

    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>',
           "<name>%s</name>" % esc(plans[0]["name"] if len(plans) == 1 else "Trip")]
    style_ids = set()
    body = []
    for plan in plans:
        body.append("<Folder><name>%s</name>" % esc(plan["name"]))
        for day in plan["days"]:
            sid = "s" + day["colour"][1:]
            if sid not in style_ids:
                style_ids.add(sid)
                out.append(
                    '<Style id="%s"><LineStyle><color>%s</color><width>4</width>'
                    "</LineStyle><IconStyle><color>%s</color></IconStyle></Style>"
                    % (sid, kml_colour(day["colour"]), kml_colour(day["colour"])))
            body.append("<Folder><name>%s %s</name>" % (esc(day["date"]), esc(day["label"])))
            for line in day["lines"]:
                coords = " ".join("%f,%f,0" % (p[1], p[0]) for p in line["pts"])
                body.append(
                    "<Placemark><name>%s</name><description>%s</description>"
                    "<styleUrl>#%s</styleUrl><LineString><tessellate>1</tessellate>"
                    "<coordinates>%s</coordinates></LineString></Placemark>"
                    % (esc(line["label"]), esc(line["detail"]), sid, coords))
            for m in day["markers"]:
                if m["kind"] == "waypoint":
                    continue
                desc = " | ".join(x for x in (m["time"], m["note"], m["ref"]) if x)
                body.append(
                    "<Placemark><name>%s %s</name><description>%s</description>"
                    "<styleUrl>#%s</styleUrl><Point><coordinates>%f,%f,0</coordinates>"
                    "</Point></Placemark>"
                    % (m["icon"], esc(m["name"]), esc(desc), sid, m["lon"], m["lat"]))
            body.append("</Folder>")
        body.append("</Folder>")
    out.extend(body)
    out.append("</Document></kml>")
    return "\n".join(out)


# ---------------------------------------------------------------- HTML

TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
 :root{--bg:#14161a;--panel:#1c1f26;--line:#2c313b;--text:#e7e9ee;--dim:#9aa2b1;}
 *{box-sizing:border-box}
 html,body{margin:0;height:100%;font:14px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;
   background:var(--bg);color:var(--text)}
 #wrap{display:flex;height:100%}
 #side{width:376px;flex:none;overflow-y:auto;background:var(--panel);
   border-right:1px solid var(--line)}
 #map{flex:1;height:100%}
 header{padding:16px 18px;border-bottom:1px solid var(--line);position:sticky;top:0;
   background:var(--panel);z-index:500}
 h1{margin:0;font-size:17px} .sub{color:var(--dim);font-size:12px;margin-top:3px}
 .controls{display:flex;gap:6px;flex-wrap:wrap;margin-top:12px}
 button{background:#262b34;color:var(--text);border:1px solid var(--line);
   border-radius:6px;padding:5px 10px;font-size:12px;cursor:pointer}
 button:hover{background:#303643} button.on{background:#3c6df0;border-color:#3c6df0}
 .day{border-bottom:1px solid var(--line);padding:11px 16px;cursor:pointer}
 .day:hover{background:#222630} .day.sel{background:#232a38}
 .day.hidden{opacity:.34}
 .dh{display:flex;align-items:center;gap:9px}
 .swatch{width:11px;height:11px;border-radius:50%;flex:none}
 .date{font-variant-numeric:tabular-nums;color:var(--dim);font-size:12px}
 .lbl{font-weight:600}
 .badge{font-size:10px;text-transform:uppercase;letter-spacing:.5px;padding:1px 6px;
   border-radius:99px;border:1px solid var(--line);color:var(--dim)}
 .badge.confirmed{color:#4ade80;border-color:#2c5c3f}
 .badge.option{color:#fbbf24;border-color:#5c4a1e}
 ul{list-style:none;margin:7px 0 0;padding:0 0 0 20px}
 li{padding:2px 0;color:var(--dim);font-size:12.5px}
 li b{color:var(--text);font-weight:500}
 li.unbooked b::after{content:" \00b7 unbooked";color:#fbbf24;font-weight:400;font-size:11px}
 li.alternative{font-style:italic;opacity:.75}
 .notes{margin-top:7px;font-size:12px;color:#c8b98a;border-left:2px solid #5c4a1e;
   padding-left:8px}
 .pin{display:flex;align-items:center;justify-content:center;font-size:15px;
   width:28px;height:28px;border-radius:50%;background:#1c1f26;
   box-shadow:0 1px 5px rgba(0,0,0,.6)}
 .pin.unbooked{border-style:dashed!important}
 .leaflet-popup-content-wrapper,.leaflet-popup-tip{background:#1c1f26;color:var(--text)}
 .leaflet-popup-content{margin:11px 13px;font-size:13px}
 .leaflet-popup-content .m{color:var(--dim);font-size:12px}
 footer{padding:13px 16px;color:var(--dim);font-size:11px;line-height:1.7}
 .key{display:inline-block;width:26px;border-top:3px solid var(--dim);
   vertical-align:middle;margin-right:6px}
 @media(max-width:820px){#wrap{flex-direction:column}#side{width:100%;height:46%}
   #map{height:54%}}
</style></head><body>
<div id="wrap"><div id="side">
 <header><h1>__TITLE__</h1><div class="sub">__SUBTITLE__</div>
  <div class="controls" id="plans"></div>
  <div class="controls"><button id="all" class="on">Show all days</button>
   <button id="opts">Include options</button></div>
 </header>
 <div id="days"></div>
 <footer>
  <div><span class="key" style="border-top-style:dashed"></span>flight</div>
  <div><span class="key"></span>drive</div>
  <div><span class="key" style="border-top-style:dotted"></span>ferry / walk</div>
  <div style="margin-top:7px">Dashed pin outline = not yet booked.</div>
  <div>Click a day to isolate it. Tiles &copy; OpenStreetMap contributors.</div>
 </footer>
</div><div id="map"></div></div>
<script>
const PLANS = __DATA__;
const map = L.map('map', {zoomControl:true}).setView([38,138], 5);
L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png',
  {maxZoom:19, attribution:'&copy; OpenStreetMap &copy; CARTO'}).addTo(map);

let planIdx = 0, selected = null, showOptions = false;
const layers = [];   // per-day L.layerGroup for the active plan
const bounds = [];   // per-day L.latLngBounds

function esc(s){const d=document.createElement('div');d.textContent=s==null?'':s;
  return d.innerHTML;}

function popup(m){
  let h = '<b>'+esc(m.name)+'</b>';
  if(m.time) h += '<div class="m">'+esc(m.time)+'</div>';
  if(m.note) h += '<div class="m">'+esc(m.note)+'</div>';
  if(m.ref)  h += '<div class="m">ref '+esc(m.ref)+'</div>';
  if(!m.booked && (m.kind==='stay'||m.kind==='activity'))
    h += '<div class="m" style="color:#fbbf24">not booked</div>';
  if(m.url) h += '<div class="m"><a style="color:#8ab4f8" target="_blank" href="'
    +esc(m.url)+'">open link</a></div>';
  return h;
}

function drawPlan(){
  layers.forEach(l=>map.removeLayer(l)); layers.length=0; bounds.length=0;
  const plan = PLANS[planIdx];
  plan.days.forEach(day=>{
    const g = L.layerGroup(), bb = L.latLngBounds([]);
    const faded = day.status==='option';
    day.lines.forEach(ln=>{
      L.polyline(ln.pts, {color:ln.colour, weight:ln.weight,
        opacity: faded?0.35:0.85, dashArray: ln.dash||null})
       .bindPopup('<b>'+esc(ln.label)+'</b>'+(ln.detail?
          '<div class="m">'+esc(ln.detail)+'</div>':'')).addTo(g);
      ln.pts.forEach(p=>bb.extend(p));
    });
    day.markers.forEach(m=>{
      if(m.kind==='waypoint') return;
      const dashed = !m.booked && (m.kind==='stay'||m.kind==='activity');
      const icon = L.divIcon({className:'', iconSize:[28,28], iconAnchor:[14,14],
        popupAnchor:[0,-14],
        html:'<div class="pin'+(dashed?' unbooked':'')+'" style="border:2px '
          +(dashed?'dashed':'solid')+' '+m.colour+';opacity:'+(faded?0.5:1)+'">'
          +m.icon+'</div>'});
      L.marker([m.lat,m.lon],{icon}).bindPopup(popup(m))
       .bindTooltip(m.name,{direction:'top',offset:[0,-14]}).addTo(g);
      bb.extend([m.lat,m.lon]);
    });
    layers.push(g); bounds.push(bb.isValid()?bb:null);
  });
  renderSidebar(); apply();
}

function renderSidebar(){
  const box = document.getElementById('days'); box.innerHTML='';
  PLANS[planIdx].days.forEach((day,i)=>{
    const el = document.createElement('div');
    el.className='day'; el.dataset.i=i;
    let h = '<div class="dh"><span class="swatch" style="background:'+day.colour+'"></span>'
      + '<span class="date">'+esc(day.date)+'</span>'
      + '<span class="lbl">'+esc(day.label)+'</span>';
    if(day.status!=='planned')
      h += '<span class="badge '+day.status+'">'+day.status+'</span>';
    h += '</div>';
    if(day.timeline.length){
      h += '<ul>' + day.timeline.map(t=>{
        const cls = [t.kind==='alternative'?'alternative':'',
                     (!t.booked && (t.kind==='stay'||t.kind==='leg'))?'unbooked':'']
                    .filter(Boolean).join(' ');
        return '<li class="'+cls+'">'+(t.time?'<span class="date">'+esc(t.time)+'</span>  ':'')
          + '<b>'+esc(t.text)+'</b>'+(t.detail?' &mdash; '+esc(t.detail):'')+'</li>';
      }).join('') + '</ul>';
    }
    if(day.notes) h += '<div class="notes">'+esc(day.notes)+'</div>';
    el.innerHTML = h;
    el.onclick = ()=>{ selected = (selected===i)?null:i; apply();
      const b = bounds[i];
      if(selected!==null && b) map.fitBounds(b,{padding:[60,60],maxZoom:11});
      else fitAll(); };
    box.appendChild(el);
  });
}

function visible(i){
  const day = PLANS[planIdx].days[i];
  if(day.status==='option' && !showOptions) return false;
  return selected===null || selected===i;
}

function apply(){
  PLANS[planIdx].days.forEach((day,i)=>{
    const on = visible(i);
    if(on && !map.hasLayer(layers[i])) map.addLayer(layers[i]);
    if(!on && map.hasLayer(layers[i])) map.removeLayer(layers[i]);
    const el = document.querySelector('.day[data-i="'+i+'"]');
    if(el){ el.classList.toggle('sel', selected===i);
            el.classList.toggle('hidden', !on); }
  });
  document.getElementById('all').classList.toggle('on', selected===null);
  document.getElementById('opts').classList.toggle('on', showOptions);
}

function fitAll(){
  const bb = L.latLngBounds([]);
  bounds.forEach((b,i)=>{ if(b && visible(i)) bb.extend(b); });
  if(bb.isValid()) map.fitBounds(bb,{padding:[45,45]});
}

document.getElementById('all').onclick = ()=>{ selected=null; apply(); fitAll(); };
document.getElementById('opts').onclick = ()=>{ showOptions=!showOptions; apply(); fitAll(); };

if(PLANS.length>1){
  const box = document.getElementById('plans');
  PLANS.forEach((p,i)=>{
    const b=document.createElement('button');
    b.textContent=p.name; b.className = i===0?'on':'';
    b.onclick=()=>{ planIdx=i; selected=null;
      [...box.children].forEach((c,j)=>c.classList.toggle('on',i===j));
      drawPlan(); fitAll(); };
    box.appendChild(b);
  });
}
drawPlan(); fitAll();
</script></body></html>
"""


def render_html(plans, title, subtitle) -> str:
    return (TEMPLATE
            .replace("__DATA__", json.dumps(plans, ensure_ascii=False))
            .replace("__TITLE__", html.escape(title))
            .replace("__SUBTITLE__", html.escape(subtitle)))


# ---------------------------------------------------------------- main

def main() -> int:
    # Windows consoles default to cp1252 and choke on CJK place names.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("inputs", nargs="+", help="itinerary JSON file(s)")
    ap.add_argument("-o", "--output", help="output HTML path")
    ap.add_argument("--kml", help="also write a Google My Maps KML to this path")
    ap.add_argument("--geocode", action="store_true",
                    help="resolve place names via OpenStreetMap Nominatim")
    ap.add_argument("--routes", action="store_true",
                    help="fetch real road geometry for drive legs via OSRM")
    ap.add_argument("--offline", action="store_true", help="never touch the network")
    ap.add_argument("--title", help="override the map title")
    args = ap.parse_args()

    for path in args.inputs:
        if not os.path.exists(path):
            die("no such file: %s" % path)

    cache = Cache(os.path.join(os.path.dirname(os.path.abspath(args.inputs[0])),
                               ".trip-map-cache.json"), args.offline)
    plans = []
    for i, path in enumerate(args.inputs):
        try:
            with open(path, encoding="utf-8") as fh:
                doc = json.load(fh)
        except ValueError as exc:
            die("%s is not valid JSON: %s" % (path, exc))
        plans.append(build_plan(doc, i, cache, args.geocode, args.routes, path))
    cache.save()

    title = args.title or (plans[0]["name"] if len(plans) == 1 else "Itinerary comparison")
    subtitle = plans[0]["subtitle"] if len(plans) == 1 else \
        " vs ".join(p["name"] for p in plans)

    out = args.output or (os.path.splitext(args.inputs[0])[0] + ".html")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(render_html(plans, title, subtitle))

    for plan in plans:
        placed = sum(len(d["markers"]) for d in plan["days"])
        print("%-28s %2d days, %3d placed points" % (plan["name"], len(plan["days"]), placed))
    print("wrote %s" % out)

    if args.kml:
        with open(args.kml, "w", encoding="utf-8") as fh:
            fh.write(to_kml(plans))
        print("wrote %s  (import at mymaps.google.com -> Create a new map -> Import)"
              % args.kml)

    if warnings:
        print("\n%d warning(s):" % len(warnings), file=sys.stderr)
        for w in warnings:
            print("  - " + w, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
