#!/usr/bin/env python3
"""Convert LGD state zips into a folder tree of small JSON files for cascading dropdowns.

Usage:  python3 build_lgd_tree.py <folder_with_state_zips> <output_folder>

Output layout (code = LGD code, n = name):
  data/states.json
  data/<state>/rural/districts.json
  data/<state>/rural/<district>/subdistricts.json
  data/<state>/rural/<district>/<subdistrict>/villages.json
  data/<state>/urban/districts.json
  data/<state>/urban/<district>/ulbs.json
  data/<state>/urban/<district>/<ulb>/wards.json
  data/_qa/<state>.json     (counts + data-quality notes)
"""
import io, json, os, re, sys, zipfile
import xml.etree.ElementTree as ET

NS = '{urn:schemas-microsoft-com:office:spreadsheet}'


def read_rows(blob):
    root = ET.fromstring(blob)
    for r in root.iter(NS + 'Row'):
        out = []
        for c in r.findall(NS + 'Cell'):
            idx = c.get(NS + 'Index')
            if idx:
                while len(out) < int(idx) - 1:
                    out.append('')
            d = c.find(NS + 'Data')
            out.append(' '.join((d.text or '').split()) if d is not None else '')
        yield out


def table(blob):
    """Return (title, header, data_rows). Data rows start after the header and are numbered in col 0."""
    rows = list(read_rows(blob))
    title = rows[1][0] if len(rows) > 1 else ''
    hi = next(i for i, r in enumerate(rows) if r and r[0].lower().replace(' ', '') in ('s.no.', 's.no'))
    header = [h.strip().lower() for h in rows[hi]]
    data = []
    for r in rows[hi + 1:]:
        if r and re.fullmatch(r'\d+(\.0)?', r[0] or ''):
            data.append(r + [''] * (len(header) - len(r)))
    return title, header, data


def col(header, *names, last=False):
    hits = [i for i, h in enumerate(header) if h in names]
    if not hits:
        raise KeyError(names)
    return hits[-1] if last else hits[0]


def kind(fname):
    f = os.path.basename(fname).lower()
    if not f.endswith('.xls'):
        return None
    if 'ward' in f and 'cov' in f:
        return 'wardcov'
    if 'ward' in f:
        return 'ward'
    if 'subdistrict' in f:
        return 'subdistrict'
    if 'district' in f:
        return 'district'
    if 'village' in f:
        return 'village'
    if 'ulb' in f:
        return 'ulb'
    return None


def num_key(code):
    return (0, int(code)) if code.isdigit() else (1, code)


def dump(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, separators=(',', ':'))


def items(d):
    """dict code->name  ->  list sorted by name."""
    return [{'c': c, 'n': n} for c, n in sorted(d.items(), key=lambda kv: (kv[1].lower(), kv[0]))]


def build_state(zpath, out):
    qa = {'zip': os.path.basename(zpath), 'notes': []}
    tabs = {}
    with zipfile.ZipFile(zpath) as z:
        bad = z.testzip()
        if bad:
            qa['notes'].append('CORRUPT ZIP MEMBER: ' + bad)
        for name in z.namelist():
            k = kind(name)
            if k:
                try:
                    tabs[k] = table(z.read(name))
                except Exception as e:  # noqa
                    qa['notes'].append(f'unreadable {k} file: {e}')
    for need in ('district', 'village'):
        if need not in tabs:
            qa['notes'].append(f'MISSING {need} file')

    # state code / name from any title line, e.g. "All Districts of Sikkim(State Code:11) State"
    st_code = st_name = None
    for t, _, _ in tabs.values():
        m = re.search(r'of\s+(.+?)\s*\(\s*State\s*code\s*:\s*(\d+)', t, re.I)
        if m:
            st_name, st_code = m.group(1).strip(), m.group(2)
            break
    if not st_code:
        qa['notes'].append('could not read state code from titles')
        return None, qa
    qa.update(state_code=st_code, state_name=st_name)
    base = os.path.join(out, 'data', st_code)

    # ---------- RURAL ----------
    if 'village' in tabs:
        _, h, rows = tabs['village']
        ci = dict(d=col(h, 'district code'), dn=col(h, 'district name'), s=col(h, 'sub-district code'),
                  sn=col(h, 'sub-district name'), v=col(h, 'village code'), vn=col(h, 'village name'),
                  st=col(h, 'village status'))
        dist, sub, vil = {}, {}, {}
        seen, dup = set(), 0
        for r in rows:
            if not r[ci['v']]:
                continue
            if r[ci['v']] in seen:
                dup += 1
                continue
            seen.add(r[ci['v']])
            dist[r[ci['d']]] = r[ci['dn']]
            sub.setdefault(r[ci['d']], {})[r[ci['s']]] = r[ci['sn']]
            e = {'c': r[ci['v']], 'n': r[ci['vn']]}
            if r[ci['st']] and r[ci['st']].lower() != 'inhabitant':
                e['s'] = r[ci['st']]
            vil.setdefault((r[ci['d']], r[ci['s']]), {})[r[ci['v']]] = e
        if dup:
            qa['notes'].append(f'{dup} duplicate village codes ignored')
        for (d, s), vd in vil.items():
            dump(f'{base}/rural/{d}/{s}/villages.json', sorted(vd.values(), key=lambda e: (e['n'].lower(), e['c'])))
        for d, sd in sub.items():
            dump(f'{base}/rural/{d}/subdistricts.json', items(sd))
        dump(f'{base}/rural/districts.json', items(dist))
        qa['rural'] = dict(districts=len(dist), subdistricts=sum(len(v) for v in sub.values()),
                           villages=len(seen))
        if 'district' in tabs:
            _, h2, r2 = tabs['district']
            allD = {r[col(h2, 'district code')] for r in r2}
            gone = allD - set(dist)
            if gone:
                qa['notes'].append(f'{len(gone)} districts in district list have no villages (omitted from rural): {sorted(gone)}')

    # ---------- URBAN ----------
    ulb_name, ulb_type = {}, {}
    if 'ulb' in tabs:
        _, h, rows = tabs['ulb']
        c_code, c_name = col(h, 'localbody code'), col(h, 'local body name')
        c_type = col(h, 'localbody type name')
        for r in rows:
            ulb_name[r[c_code]] = r[c_name]
            ulb_type[r[c_code]] = r[c_type]

    wards = {}          # ulb -> {ward code: (no, name)}
    ulb_dist = {}       # ulb -> {district code: name}
    dist_name = {}
    for k in ('ward', 'wardcov'):
        if k not in tabs:
            continue
        _, h, rows = tabs[k]
        cl, cln = col(h, 'local body code'), col(h, 'local body name')
        cw, cwn, cwm = col(h, 'ward code'), col(h, 'ward number'), col(h, 'ward name')
        cd = col(h, 'district code') if 'district code' in h else None
        cdn = col(h, 'district name') if 'district name' in h else None
        for r in rows:
            ulb_name.setdefault(r[cl], r[cln])
            if r[cw]:
                wards.setdefault(r[cl], {}).setdefault(r[cw], (r[cwn], r[cwm]))
            if cd is not None and r[cd]:
                ulb_dist.setdefault(r[cl], {})[r[cd]] = r[cdn]
                dist_name[r[cd]] = r[cdn]
    if 'district' in tabs:
        _, h, rows = tabs['district']
        for r in rows:
            dist_name.setdefault(r[col(h, 'district code')], r[col(h, 'district name', last=False)])
    if 'wardcov' not in tabs and ulb_name:
        qa['notes'].append('no ward-coverage file: ULBs cannot be placed under districts')

    by_dist, unmapped = {}, []
    for u, nm in ulb_name.items():
        if u not in ulb_dist:
            unmapped.append(u)
            continue
        for d in ulb_dist[u]:
            by_dist.setdefault(d, []).append(u)
    for u in unmapped:
        by_dist['U' + u] = [u]
        dist_name['U' + u] = '$' + ulb_name[u]
    for d, us in by_dist.items():
        lst = []
        for u in sorted(us, key=lambda x: ulb_name[x].lower()):
            e = {'c': u, 'n': ulb_name[u]}
            if ulb_type.get(u):
                e['t'] = ulb_type[u]
            lst.append(e)
            ws = wards.get(u, {})
            if ws:
                wl = [{'c': c, 'no': no, 'n': n} for c, (no, n) in ws.items()]
                wl.sort(key=lambda e: (int(e['no']) if e['no'].isdigit() else 10**9, e['n'].lower()))
                dump(f'{base}/urban/{d}/{u}/wards.json', wl)
            else:
                e['w'] = 0
        dump(f'{base}/urban/{d}/ulbs.json', lst)
    if by_dist:
        dump(f'{base}/urban/districts.json', items({d: dist_name.get(d, d) for d in by_dist}))
    if unmapped:
        qa['notes'].append(f'{len(unmapped)} ULBs have no district in coverage file (listed as pseudo-district $<ULB name>, code U<ULB code>): '
                           + ', '.join(f'{u} {ulb_name[u]}' for u in unmapped))
    multi = [u for u, d in ulb_dist.items() if len(d) > 1]
    if multi:
        qa['notes'].append(f'{len(multi)} ULBs span more than one district (listed under each): '
                           + ', '.join(ulb_name[u] for u in multi))
    nowards = [u for u in ulb_name if u in ulb_dist and not wards.get(u)]
    if nowards:
        qa['notes'].append(f'{len(nowards)} ULBs have no wards in LGD: ' + ', '.join(ulb_name[u] for u in nowards))
    qa['urban'] = dict(ulbs=len(ulb_name), ulbs_in_dropdown=sum(len(set(v)) for v in [sum(by_dist.values(), [])]),
                       wards=sum(len(w) for w in wards.values()))
    dump(f'{out}/data/_qa/{st_code}.json', qa)
    return {'c': st_code, 'n': st_name}, qa


def main():
    src, out = sys.argv[1], sys.argv[2]
    states, report = [], []
    for fn in sorted(os.listdir(src)):
        if fn.lower().endswith('.zip'):
            try:
                st, qa = build_state(os.path.join(src, fn), out)
            except Exception as e:  # noqa
                st, qa = None, {'zip': fn, 'notes': [f'FAILED: {e!r}']}
            if st:
                states.append(st)
            report.append(qa)
            print(qa.get('state_name'), qa.get('rural'), qa.get('urban'), *qa['notes'], sep='\n  ')
    states.sort(key=lambda s: s['n'].lower())
    dump(f'{out}/data/states.json', states)
    print(f'\n{len(states)} states written')


if __name__ == '__main__':
    main()
