#!/usr/bin/env python3
"""Two trip ledgers overlaid on one page: categories, and spending by day of the trip.

Usage: python -I compare_trips.py <spec.json>      writes <spec>.html next to the spec

spec.json: {"title": "Japan 2026 vs Italy 2025",
            "note": "optional warning shown at the top",
            "trips": [{"expenses": "../asia/japan/2026/expenses",       folder, relative to the spec
                       "partial": ["Food"],                              optional: categories known to be incomplete
                       "dates": {"text in item": ["2026-12-16", ...]}},  optional: the day(s) it was used, not paid
                      {...}]}
Both ledgers need the same home currency. Amounts are net of expected refunds. The daily chart leaves out
flights, stays, insurance and car hire, because ledgers date those by payment or by first night.
"""
import html, importlib.util, json, re, sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
_s = importlib.util.spec_from_file_location('build_expenses', HERE / 'build_expenses.py')
be = importlib.util.module_from_spec(_s); _s.loader.exec_module(be)
FIXED = {'Flights', 'Stays', 'Insurance'}; FIXED_SUB = {('Car', 'Rental'), ('Car', 'Accident claim')}


def trip(base, t):
    cfg, rows, _ = be.load((base / t['expenses']).resolve())
    start, end = date.fromisoformat(cfg['start']), date.fromisoformat(cfg['end'])
    n = (end - start).days + 1
    cats, days, used = {}, [dict(v=0.0, items=[]) for _ in range(n)], set()
    for r in rows:
        v = r['v'] - r['ref']
        cats[r['cat']] = cats.get(r['cat'], 0) + v
        if r['cat'] in FIXED or (r['cat'], r['sub']) in FIXED_SUB or not v: continue
        hit = [k for k in t.get('dates', {}) if k in r['item']]
        used.update(hit)
        on = t['dates'][hit[0]] if hit else [r['date']]
        for d in on:
            i = min(max((date.fromisoformat(d) - start).days, 0), n - 1)
            days[i]['v'] += v / len(on); days[i]['items'].append([r['item'], round(v / len(on), 2)])
    if set(t.get('dates', {})) - used: sys.exit(f'dates that match no item: {set(t["dates"]) - used}')
    for d in days: d['v'] = round(d['v'], 2); d['items'] = sorted(d['items'], key=lambda x: -x[1])[:4]
    return dict(name=cfg['title'], start=cfg['start'], n=n, people=cfg.get('travellers', 1), home=cfg['home'], symbol=cfg['symbol'],
                cats={k: round(v, 2) for k, v in cats.items()}, days=days, partial=t.get('partial', []))


def main():
    p = Path(sys.argv[1]).resolve(); spec = json.loads(p.read_text(encoding='utf-8'))
    T = [trip(p.parent, t) for t in spec['trips']]
    if len(T) != 2 or T[0]['home'] != T[1]['home']: sys.exit('needs two trips with the same home currency')
    js = json.dumps(T, ensure_ascii=False).replace('<', '\\u003c')
    parts = dict(TITLE=html.escape(spec['title']), NOTE=html.escape(spec.get('note', '')), DATA=js)
    page = (HERE.parent / 'assets' / 'compare-template.html').read_text(encoding='utf-8')
    out = p.with_suffix('.html')
    out.write_text(re.sub(r'\{\{(\w+)\}\}', lambda m: parts[m[1]], page), encoding='utf-8')
    for t in T: print(f"{t['name']}: total {sum(t['cats'].values()):,.2f}, {t['n']} days, in daily chart {sum(d['v'] for d in t['days']):,.2f}")
    print('wrote', out)


if __name__ == '__main__':
    main()
