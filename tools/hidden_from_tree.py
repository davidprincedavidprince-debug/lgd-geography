#!/usr/bin/env python3
"""Rewrites data/<state>/hidden_areas.json from the data the page actually loads.
A rural sub-district is hidden only if EVERY village in it is in urban_villages.json;
a rural district is hidden only if every one of its sub-districts is hidden.
Run it after tools/urban_villages.py. Only the generated hidden_areas.json files are written.
Usage: python3 tools/hidden_from_tree.py <repo folder>"""
import json, os, sys

def load(p, default):
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else default

def main(repo):
    data = repo + '/data'
    changed = 0
    for st in sorted((x for x in os.listdir(data) if x.isdigit()), key=int):
        base = f'{data}/{st}'
        dl = load(f'{base}/rural/districts.json', [])
        if not dl: continue
        urb = set(map(str, load(f'{base}/urban_villages.json', [])))
        hd, hs = [], []
        for d in dl:
            subs = load(f'{base}/rural/{d["c"]}/subdistricts.json', [])
            alive = 0
            for m in subs:
                vs = load(f'{base}/rural/{d["c"]}/{m["c"]}/villages.json', [])
                if vs and all(str(v['c']) in urb for v in vs): hs.append(str(m['c']))
                else: alive += 1
            if subs and alive == 0: hd.append(str(d['c']))
        new = {'d': sorted(set(hd), key=int), 's': sorted(set(hs), key=int)}
        old = load(f'{base}/hidden_areas.json', None)
        if old != new:
            with open(f'{base}/hidden_areas.json', 'w') as fh: json.dump(new, fh, separators=(',', ':'))
            changed += 1
            print(st, 'hidden_areas.json updated | districts', len((old or {}).get('d', [])), '->', len(new['d']), '| sub-districts', len((old or {}).get('s', [])), '->', len(new['s']))
    print('done;', changed, 'state file(s) changed')

if __name__ == '__main__':
    if len(sys.argv) != 2: sys.exit(__doc__)
    main(sys.argv[1])
