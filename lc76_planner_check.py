#!/usr/bin/env python3
"""LC76 PLANNER CHECK — the Route Planner (R47), its data and the Season Planner (R48) still fit the masters.

WHY. The planner names rain stations that live in LC76_Rain_Seasons.json. If a
station is renamed there, the page would quietly use the nearest other one.
FAILS WHEN: a stop's rain station or ground type does not exist; a stop is
malformed; the Season Planner names a rain station that is not there, or its
stay limits differ from the Route Planner's; the distance table is not the size of the stop list; a file is not
precached; or the page or its data carries a real plan (a full date): real plans stay on the crew's phones, never in this public repo.
USAGE  python3 lc76_planner_check.py      Governance tool — NOT precached.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE, DATA, SEASON = 'LC76_Route_Planner.html', 'LC76_Route_Planner_Data.json', 'LC76_Season_Planner.html'


def read(f):
    with open(os.path.join(HERE, f), encoding='utf8') as h:
        return h.read()


def main():
    errs = []
    d = json.loads(read(DATA))
    rain = {a['station'] for c in json.loads(read('LC76_Rain_Seasons.json'))['countries'] for a in c['areas']}
    ids = [s['id'] for s in d['stops']]
    if ids[0] != 'home' or len(set(ids)) != len(ids):
        errs.append('stop ids: the first must be home and none may repeat')
    for s in d['stops']:
        for k in ('rain', 'road_rain'):
            if k in s and s[k] not in rain:
                errs.append(f"{s['id']}: rain station '{s[k]}' is not in LC76_Rain_Seasons.json")
        for k in ('ground', 'road_ground'):
            if k in s and s[k] not in d['ground']:
                errs.append(f"{s['id']}: ground '{s[k]}' unknown")
        if len(s['months']) != 12 or not all(0 <= m <= 10 for m in s['months']):
            errs.append(f"{s['id']}: needs twelve month marks of 0 to 10")
        if not (0 <= s['dirt'] <= 1 and s['nights'] >= 1 and 0 <= s['value'] <= 10):
            errs.append(f"{s['id']}: dirt, nights or value out of range")
    if [len(r) for r in d['km']] != list(range(1, len(ids))) or any(k <= 0 for r in d['km'] for k in r):
        errs.append('the distance table does not fit the stop list')
    page = read(PAGE)
    season = read(SEASON)
    short = re.search(r'const SH=(\{[^}]*\})', season)
    if not short:
        errs.append(f'{SEASON}: the list of short names was not found')
    else:
        errs += [f"{SEASON}: rain station '{k}' is not in LC76_Rain_Seasons.json" for k in json.loads(short.group(1)) if k not in rain]
    lim = re.search(r'limits:(\{Tanzania[^}]*\})', page)
    if not lim or 'L=' + lim.group(1) not in season:
        errs.append(f'{SEASON}: its stay limits are not those of {PAGE}')
    if re.search(r'20\d\d-\d\d-\d\d|\b\d{1,2} [A-Z][a-z]{2,8} 20(2[89]|3\d)', page + season + read(DATA)):
        errs.append('a full date stands in the page or its data: plans and trip dates stay out of this repo')
    sw = read('sw.js')
    for f in (PAGE, DATA, SEASON):
        if f"'./{f}'" not in sw:
            errs.append(f'{f} is not precached in sw.js')
    for e in errs:
        print('  FAIL', e)
    print(f"PLANNER CHECK: {'FAIL' if errs else 'PASS'} — {len(ids) - 1} stops")
    return 1 if errs else 0


if __name__ == '__main__':
    sys.exit(main())
