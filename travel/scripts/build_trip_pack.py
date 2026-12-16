#!/usr/bin/env python3
"""Build trip-pack.md, a single offline Markdown file for the trip, from trip-details.html.

Usage (from the trip folder):
  python -I build_trip_pack.py trip-details.html -o documents/trip-pack.md \
      --append "Original flight order=flights.md" --append "Snowboarding plan=snowboarding-5-day-plan.md"

Reads the JSON in <script id="trip-data"> (schema: ../reference/trip-details.md) and writes
flights, insurance, car rentals, driving notes, day by day and to-do as Markdown. Each
--append "Title=path" adds that file verbatim under "# Appendix: other trip files".
Paths in --append are relative to the trip-details file. Python 3 stdlib only.
"""
import argparse, json, re, sys
from pathlib import Path


def load(path):
    s = path.read_text(encoding="utf-8")
    m = re.search(r'<script id="trip-data"[^>]*>(.*?)</script>', s, re.S)
    if not m:
        sys.exit(f"{path}: no <script id=\"trip-data\"> block")
    return json.loads(m.group(1))


def line(*parts):
    return " ".join(p for p in parts if p)


def render(d):
    out = [f"# {d['title']} - trip pack (updated {d.get('lastUpdated', '')})", ""]
    out.append("Travellers: " + ", ".join(d.get("travellers", [])))
    if d.get("plan"):
        out.append(f"Plan: {d['plan']}")
    out.append("")

    if d.get("contacts"):
        out += ["## Emergency and key contacts"]
        for c in d["contacts"]:
            out.append(f"- **{c['label']}:** {c['value']}")
        out.append("")

    f = d.get("flights")
    if f:
        out += ["## Flights", f.get("booking", ""), ""]
        for l in f.get("legs", []):
            out.append("- " + line(l.get("date"), l.get("flight"), l.get("route"), l.get("time") + ".", l.get("note", "")))
        if f.get("tickets"):
            out += ["", "E-tickets: " + "; ".join(f"{t['name']} {t['ticket']}" for t in f["tickets"])]
        out.append("")

    i = d.get("insurance")
    if i:
        out += ["## Travel insurance",
                line(i.get("insurer", ""), f"Policy **{i['policy']}**." if i.get("policy") else "",
                     i.get("period", ""), i.get("premium", "")), ""]
        if i.get("emergency"):
            out.append("- **24-hour emergency assistance:** " + " · ".join(i["emergency"]))
        for x in i.get("limits", []) + i.get("conditions", []):
            out.append(f"- {x}")
        if i.get("claims"):
            out.append(f"- Claims: {i['claims']}")
        out.append("")

    if d.get("cars"):
        out.append("## Car rentals")
        for c in d["cars"]:
            out.append(f"### {c['name']}")
            out.append(f"- Pickup: {c.get('pickup', '')}")
            out.append(f"- Drop-off: {c.get('dropoff', '')}")
            if c.get("recommend"):
                out.append(f"- Cover/payment: {c['recommend']}")
            if c.get("note"):
                out.append(f"- {c['note']}")
        out.append("")
    if d.get("carNotes"):
        out += ["## Driving notes", *[f"- {n}" for n in d["carNotes"]], ""]

    out.append("## Day by day")
    for day in d.get("days", []):
        out.append(f"### {day['date']} - {day.get('area', '')}")
        out += [f"- {p}" for p in day.get("plan", [])]
        st = day.get("stay")
        if st:
            out.append(f"- STAY ({st.get('status', '')}): {st.get('name', 'Not booked')}")
        if day.get("car"):
            out.append(f"- Car: {day['car']}")
    out.append("")

    if d.get("todo"):
        out += ["## To do", *[f"- {t}" for t in d["todo"]], ""]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("details", help="trip-details.html")
    ap.add_argument("-o", "--out", default="trip-pack.md")
    ap.add_argument("--append", action="append", default=[], metavar="TITLE=PATH")
    a = ap.parse_args()
    src = Path(a.details).resolve()
    out = render(load(src))
    if a.append:
        out += ["---", "# Appendix: other trip files", ""]
        for item in a.append:
            title, _, rel = item.partition("=")
            p = (src.parent / rel).resolve()
            if not p.is_file():
                print(f"warning: --append {rel}: not found, skipped", file=sys.stderr)
                continue
            out += [f"## {title} ({p.name})", p.read_text(encoding="utf-8").rstrip(), "", ""]
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text("\n".join(out).rstrip() + "\n", encoding="utf-8")
    print(f"wrote {a.out}: {len(out)} lines")


if __name__ == "__main__":
    main()
