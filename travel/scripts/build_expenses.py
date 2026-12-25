#!/usr/bin/env python3
"""Trip spending ledger -> expenses.html, spending.xlsx, summary.md (all in the ledger's folder).

Usage: python -I build_expenses.py <trip>/expenses        (needs openpyxl for the workbook)

The folder holds:
  expenses.csv   one row per charge, the source of truth. Columns (<home>/<local> are lower-case currency codes):
                 date,payer,item,category,sub,<local>,<home>,basis,refundable_<home>,note
                 Leave <home> empty when no home amount was recorded: it is estimated from <local>.
  expenses.json  {"title": "Japan 2026", "home": "SGD", "symbol": "S$", "local": "JPY", "travellers": 4,
                  "start": "2026-12-08", "end": "2026-12-22",
                  "rate_from": "2026-12-01",          optional: only use rows from this date for the rate
                  "rate": 0.008,                      optional: fixed home-per-local rate instead
                  "sections": {"Heading": "notes.md"} optional: Markdown files to show on the page and summary}
"""
import csv, html, json, re, sys
from collections import defaultdict
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent.parent / 'assets' / 'expenses-template.html'


def load(d):
    cfg = json.loads((d / 'expenses.json').read_text(encoding='utf-8'))
    home, local = cfg['home'].lower(), cfg['local'].lower()
    ref = f'refundable_{home}'
    with open(d / 'expenses.csv', encoding='utf-8-sig', newline='') as f:
        raw = list(csv.DictReader(f))
    rows = []
    for n, r in enumerate(raw, 2):
        if None in r or None in r.values():
            sys.exit(f'expenses.csv line {n}: wrong number of columns (quote text that contains commas)')
        try:
            num = {k: float(r[k]) if r[k].strip() else None for k in (local, home, ref)}
        except (KeyError, ValueError) as e:
            sys.exit(f'expenses.csv line {n}: missing column or bad number: {e}')
        if num[local] is None and num[home] is None:
            sys.exit(f'expenses.csv line {n}: no amount')
        if not re.fullmatch(r'\d{4}-\d\d-\d\d', r['date']):
            sys.exit(f'expenses.csv line {n}: date must be YYYY-MM-DD')
        rows.append(dict(date=r['date'], payer=r['payer'], item=r['item'], cat=r['category'], sub=r['sub'],
                         local=num[local], home=num[home], ref=num[ref] or 0, basis=r['basis'], note=r['note']))
    rate = cfg.get('rate')
    if not rate:
        both = [r for r in rows if r['local'] and r['home'] and r['date'] >= cfg.get('rate_from', '')]
        if both:
            rate = round(sum(r['home'] for r in both) / sum(r['local'] for r in both), 6)
        elif any(r['home'] is None for r in rows):
            sys.exit('no row has both currencies: set "rate" in expenses.json')
    for r in rows:
        r['est'] = r['home'] is None
        r['v'] = round(r['local'] * rate, 2) if r['est'] else r['home']
        if r['ref'] > r['v'] + .005:
            sys.exit(f'refundable is more than the amount: {r["item"]}')
    rows.sort(key=lambda r: r['date'])
    return cfg, rows, rate


def totals(rows):
    cat, sub = defaultdict(lambda: [0, 0]), defaultdict(float)
    for r in rows:
        cat[r['cat']][0] += r['v']; cat[r['cat']][1] += r['ref']; sub[r['cat'], r['sub']] += r['v'] - r['ref']
    order = sorted(cat, key=lambda c: cat[c][1] - cat[c][0])
    return cat, sub, order, sum(v[0] for v in cat.values()), sum(v[1] for v in cat.values())


def md_html(text):
    """Small Markdown subset: headings, bullets, paragraphs, bold, web links."""
    def inline(s):
        s = html.escape(s)
        s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s)
        return re.sub(r'\[([^\]]+)\]\((https?://[^)\s]+)\)', r'<a href="\2">\1</a>', s)
    out, ul = [], False
    for l in text.splitlines():
        if ul and not l.startswith('- '):
            out.append('</ul>'); ul = False
        if l.startswith('- '):
            if not ul: out.append('<ul>'); ul = True
            out.append(f'<li>{inline(l[2:])}</li>')
        elif l.startswith('#'):
            if not l.startswith('# '): out.append(f'<h3>{inline(l.lstrip("# "))}</h3>')   # the page gives the title
        elif l.strip():
            out.append(f'<p>{inline(l)}</p>')
    return '\n'.join(out + (['</ul>'] if ul else []))


def write_xlsx(path, cfg, rows, rate, order):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    home, local, n = cfg['home'], cfg['local'], len(rows) + 1
    wb = Workbook(); s = wb.active; s.title = 'Summary'; w = wb.create_sheet('Ledger')

    def head(ws, row, vals):
        for i, v in enumerate(vals, 1):
            c = ws.cell(row, i, v); c.font = Font(bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='305496')
    head(w, 1, ['Date', 'Paid by', 'Item', 'Category', 'Sub-category', local, home, f'{home} estimated?', f'Refundable {home}', 'Source', 'Note'])
    for i, r in enumerate(rows, 2):
        amount = f'=ROUND(F{i}*Summary!$B$2,2)' if r['est'] else r['home']
        for j, v in enumerate([r['date'], r['payer'], r['item'], r['cat'], r['sub'], r['local'], amount, 'yes' if r['est'] else '', r['ref'] or None, r['basis'], r['note']], 1):
            c = w.cell(i, j, v)
            if isinstance(v, str) and j != 7: c.data_type = 's'   # never let ledger text become a formula
        w.cell(i, 6).number_format = '#,##0.##' if local != 'JPY' else '#,##0'
        for c in (7, 9): w.cell(i, c).number_format = '#,##0.00'
    w.freeze_panes = 'A2'; w.auto_filter.ref = f'A1:K{n}'
    s['A1'] = f'{cfg["title"]} spending ({home})'; s['A1'].font = Font(bold=True, size=14)
    s['A2'] = f'{home} per {local} for estimated rows'; s['B2'] = rate; s['B2'].number_format = '0.000000'
    head(s, 4, ['Category', 'Paid', 'Refundable', 'Net', '% of net']); t = 5 + len(order)
    for i, c in enumerate(order, 5):
        s.cell(i, 1, c)
        s.cell(i, 2, f'=SUMIFS(Ledger!$G$2:$G${n},Ledger!$D$2:$D${n},A{i})')
        s.cell(i, 3, f'=SUMIFS(Ledger!$I$2:$I${n},Ledger!$D$2:$D${n},A{i})')
        s.cell(i, 4, f'=B{i}-C{i}'); s.cell(i, 5, f'=D{i}/D${t}')
    s.cell(t, 1, 'Total')
    for c in 'BCDE': s[f'{c}{t}'] = f'=SUM({c}5:{c}{t-1})'
    for i in range(5, t + 1):
        for c in 'BCD': s[f'{c}{i}'].number_format = '#,##0.00'
        s[f'E{i}'].number_format = '0.0%'
    for c in 'ABCDE': s[f'{c}{t}'].font = Font(bold=True)
    for ws, widths in ((s, [32, 14, 14, 14, 11]), (w, [12, 9, 48, 16, 20, 11, 11, 15, 15, 10, 60])):
        for i, x in enumerate(widths, 1): ws.column_dimensions[get_column_letter(i)].width = x
    wb.save(path)


def main():
    if len(sys.argv) != 2 or sys.argv[1] in ('-h', '--help'): sys.exit(__doc__)
    sys.stdout.reconfigure(encoding='utf-8')
    d = Path(sys.argv[1]); cfg, rows, rate = load(d)
    cat, sub, order, paid, ref = totals(rows); net = paid - ref; S = cfg.get('symbol', cfg['home'] + ' ')
    texts = {k: (d / v).read_text(encoding='utf-8') for k, v in cfg.get('sections', {}).items()}

    o = [f'# {cfg["title"]} spending', '', f'Generated by build_expenses.py from expenses.csv. Rows without a recorded {cfg["home"]} amount use {rate} {cfg["home"]} per {cfg["local"]}.', '',
         f'| Category | Paid {S} | Refundable {S} | Net {S} | % |', '|---|--:|--:|--:|--:|']
    o += [f'| {c} | {cat[c][0]:,.2f} | {cat[c][1]:,.2f} | {cat[c][0]-cat[c][1]:,.2f} | {(cat[c][0]-cat[c][1])/net:.1%} |' for c in order]
    o += [f'| **Total** | **{paid:,.2f}** | **{ref:,.2f}** | **{net:,.2f}** | |', '', '## Sub-categories (net)', '', f'| Category | Sub-category | {S} |', '|---|---|--:|']
    o += [f'| {c} | {k} | {v:,.2f} |' for c in order for (cc, k), v in sorted(sub.items(), key=lambda x: -x[1]) if cc == c]
    for k, t in texts.items(): o += ['', f'## {k}', '', re.sub(r'(?m)^# .*\n+', '', re.sub(r'(?m)^##', '###', t)).strip()]
    (d / 'summary.md').write_text('\n'.join(o) + '\n', encoding='utf-8')

    data = dict(title=cfg['title'], home=cfg['home'], symbol=S, local=cfg['local'], travellers=cfg.get('travellers', 1),
                start=cfg['start'], end=cfg['end'], rate=rate,
                rows=[{k: r[k] for k in ('date', 'payer', 'item', 'cat', 'sub', 'local', 'v', 'est', 'ref', 'note')} for r in rows])
    js = json.dumps(data, ensure_ascii=False).replace('<', '\\u003c')
    sec = '\n'.join(f'<section class="card prose"><h2>{html.escape(k)}</h2>{md_html(t)}</section>' for k, t in texts.items())
    parts = {'TITLE': html.escape(cfg['title']), 'DATA': js, 'SECTIONS': sec}
    page = re.sub(r'\{\{(TITLE|DATA|SECTIONS)\}\}', lambda m: parts[m[1]], TEMPLATE.read_text(encoding='utf-8'))
    (d / 'expenses.html').write_text(page, encoding='utf-8')
    try:
        write_xlsx(d / 'spending.xlsx', cfg, rows, rate, order)
    except ImportError:
        print('openpyxl is not installed: spending.xlsx was not written')
    print('\n'.join(o[4:7 + len(order)]))
    by = defaultdict(float); src = defaultdict(lambda: [0, 0.0, 0.0])
    for r in rows:
        by[r['payer']] += r['v']; x = src[r['payer'], r['basis']]; x[0] += 1; x[1] += r['local'] or 0; x[2] += r['home'] or 0
    print('Paid by:', ', '.join(f'{k} {v:,.2f}' for k, v in by.items()))
    print('Check against each statement (rows, local total, recorded home total):')
    for k, x in src.items(): print(f'  {k[0]} / {k[1]}: {x[0]}, {x[1]:,.0f}, {x[2]:,.2f}')
    print(f'Estimated from {cfg["local"]}: {sum(r["v"] for r in rows if r["est"]):,.2f}')


if __name__ == '__main__':
    main()
