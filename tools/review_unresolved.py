#!/usr/bin/env python3
"""Writes small review CSVs (Unmapped + Both villages, and a per-sub-district summary) for chosen states
from the LGD national 'Villages ... category-wise' .xlsx. Streams the file, low memory.
Usage: python3 tools/review_unresolved.py <folder with the .xlsx> <output folder> [state codes ...]
Default states: 7 8 18 13 11 32 (Delhi, Rajasthan, Assam, Nagaland, Sikkim, Kerala)"""
import sys, os, re, csv, glob, zipfile, collections
from xml.etree import ElementTree as ET
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
def sheet_rows(path):
    z = zipfile.ZipFile(path); ss = []
    if 'xl/sharedStrings.xml' in z.namelist():
        for ev, el in ET.iterparse(z.open('xl/sharedStrings.xml')):
            if el.tag == NS + 'si': ss.append(''.join(t.text or '' for t in el.iter(NS + 't'))); el.clear()
    for ev, row in ET.iterparse(z.open('xl/worksheets/sheet1.xml')):
        if row.tag != NS + 'row': continue
        out = {}
        for c in row.iter(NS + 'c'):
            col = re.match(r'[A-Z]+', c.get('r')).group(0); t = c.get('t')
            if t == 'inlineStr': v = ''.join(x.text or '' for x in c.iter(NS + 't'))
            else:
                ve = c.find(NS + 'v'); v = ve.text if ve is not None else ''
                if t == 's' and v != '': v = ss[int(v)]
            out[col] = v
        row.clear(); yield out
def num(v):
    try: return str(int(float(v)))
    except Exception: return ''
def main(src, out, states):
    files = sorted(glob.glob(os.path.join(src, '*.xlsx')))
    if not files: sys.exit('no .xlsx in ' + src)
    os.makedirs(out, exist_ok=True)
    det = collections.defaultdict(list); summ = collections.defaultdict(lambda: collections.defaultdict(collections.Counter)); nm = {}
    for f in files:
        for r in sheet_rows(f):
            st = num(r.get('B', ''))
            if st not in states or not r.get('A', '').replace('.', '').isdigit(): continue
            cat = (r.get('J') or '').strip().capitalize(); nm[st] = r.get('C', '')
            summ[st][(r.get('E', ''), r.get('G', ''))][cat] += 1
            if cat in ('Unmapped', 'Both'):
                det[st].append([r.get('E', ''), r.get('G', ''), num(r.get('H', '')), r.get('I', ''), cat, r.get('L', '') or ''])
    for st in states:
        if st not in nm: print(st, 'not in file'); continue
        base = re.sub(r'[^A-Za-z]+', '_', nm[st]).strip('_')
        with open(f'{out}/{st}_{base}_unresolved_villages.csv', 'w', newline='', encoding='utf-8-sig') as fh:
            w = csv.writer(fh); w.writerow(['District', 'Sub-district', 'Village code', 'Village', 'LGD category', 'Local body'])
            w.writerows(sorted(det[st]))
        with open(f'{out}/{st}_{base}_by_subdistrict.csv', 'w', newline='', encoding='utf-8-sig') as fh:
            w = csv.writer(fh); w.writerow(['District', 'Sub-district', 'Rural', 'Urban', 'Both', 'Unmapped'])
            for (d, s), c in sorted(summ[st].items()): w.writerow([d, s, c['Rural'], c['Urban'], c['Both'], c['Unmapped']])
        print(st, nm[st], '| unresolved rows:', len(det[st]), flush=True)
if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) < 2: sys.exit(__doc__)
    main(a[0], a[1], a[2:] or ['7', '8', '18', '13', '11', '32'])
