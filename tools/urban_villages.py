#!/usr/bin/env python3
"""Adds data/<state code>/urban_villages.json (village codes LGD maps to an urban body) and
data/<state code>/hidden_areas.json (districts / sub-districts left with no rural villages).
Reads the LGD 'All Villages ... category-wise and Urban villages mapped with urban local bodies'
download (.xlsx, one state or all India). Streams the file, so it needs little memory.
Hand-picked extra villages to hide are read from <repo>/tools/urban_overrides/<state code>.txt
(one village code per line, '#' starts a label) and treated exactly like LGD's Urban villages.
Only writes NEW files and a QA note; existing data files are never touched.
Usage: python3 tools/urban_villages.py <folder with the .xlsx files> <repo folder>"""
import sys, os, re, json, zipfile, glob, collections
from xml.etree import ElementTree as ET
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'

def sheet_rows(path):
    z = zipfile.ZipFile(path)
    ss = []
    if 'xl/sharedStrings.xml' in z.namelist():
        for ev, el in ET.iterparse(z.open('xl/sharedStrings.xml')):
            if el.tag == NS + 'si':
                ss.append(''.join(t.text or '' for t in el.iter(NS + 't'))); el.clear()
    for ev, row in ET.iterparse(z.open('xl/worksheets/sheet1.xml')):
        if row.tag != NS + 'row': continue
        out = {}
        for c in row.iter(NS + 'c'):
            col = re.match(r'[A-Z]+', c.get('r')).group(0)
            t = c.get('t')
            if t == 'inlineStr': v = ''.join(x.text or '' for x in c.iter(NS + 't'))
            else:
                ve = c.find(NS + 'v'); v = ve.text if ve is not None else ''
                if t == 's' and v != '': v = ss[int(v)]
            out[col] = v
        row.clear()
        yield out

def num(v):
    try: return str(int(float(v)))
    except Exception: return ''

def main(src, repo):
    files = sorted(glob.glob(os.path.join(src, '*.xlsx')))
    if not files: sys.exit('no .xlsx files in ' + src)
    urban = collections.defaultdict(set)        # state -> urban village codes
    counts = collections.defaultdict(collections.Counter)
    both = collections.defaultdict(set)         # state -> 'name (code) in local body'
    names = {}
    ov = collections.defaultdict(set)           # state -> hand-picked village codes to hide
    for fp in glob.glob(os.path.join(repo, 'tools', 'urban_overrides', '*.txt')):
        st0 = os.path.basename(fp)[:-4]
        for line in open(fp, encoding='utf-8'):
            c = line.split('#')[0].strip()
            if c.isdigit(): ov[st0].add(str(int(c)))
    dist = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))   # state -> district -> [rows, urban rows]
    sub = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))    # state -> sub-district -> [rows, urban rows]
    for f in files:
        n = 0
        for r in sheet_rows(f):
            st, vc = num(r.get('B', '')), num(r.get('H', ''))
            cat = (r.get('J') or '').strip().capitalize()
            if not st or not vc or not r.get('A', '').replace('.', '').isdigit(): continue
            n += 1
            names[st] = r.get('C', '')
            counts[st][cat] += 1
            hide = cat == 'Urban' or vc in ov[st]
            u = 1 if hide else 0
            for tab, key in ((dist, num(r.get('D', ''))), (sub, num(r.get('F', '')))):
                if key: tab[st][key][0] += 1; tab[st][key][1] += u
            if hide: urban[st].add(vc)
            elif cat == 'Both': both[st].add(f"{r.get('I', '')} ({vc}) in {r.get('L', '')}")
        print('read', n, 'rows from', os.path.basename(f), flush=True)
    for st in sorted(counts, key=int):
        codes = sorted(urban[st], key=int)
        os.makedirs(f'{repo}/data/{st}', exist_ok=True)
        with open(f'{repo}/data/{st}/urban_villages.json', 'w') as fh: json.dump(codes, fh, separators=(',', ':'))
        # districts / sub-districts whose every village is a city village: the page leaves them out of the rural list
        hid = {'d': sorted((k for k, v in dist[st].items() if v[0] == v[1]), key=int),
               's': sorted((k for k, v in sub[st].items() if v[0] == v[1]), key=int)}
        with open(f'{repo}/data/{st}/hidden_areas.json', 'w') as fh: json.dump(hid, fh, separators=(',', ':'))
        os.makedirs(f'{repo}/data/_qa', exist_ok=True)
        with open(f'{repo}/data/_qa/{st}_urban_villages.json', 'w') as fh:
            json.dump({'state': names[st], 'hidden_urban_villages': len(codes), 'hand_picked_overrides': len(ov[st]), 'hidden_districts': len(hid['d']), 'hidden_subdistricts': len(hid['s']), 'category_rows': dict(counts[st]),
                       'both_rural_and_urban_kept_visible': sorted(both[st])}, fh, indent=1, ensure_ascii=False)
        print(st, names[st], '| urban villages hidden:', len(codes), '| districts/sub-districts hidden:', len(hid['d']), len(hid['s']), '| hand-picked:', len(ov[st]), '| both (kept):', len(both[st]),
              '| unmapped (kept):', counts[st].get('Unmapped', 0), flush=True)

if __name__ == '__main__':
    if len(sys.argv) != 3: sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
