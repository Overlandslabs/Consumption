#!/usr/bin/env python3
"""LC76 PLACES CHECK — the Places list (R44) is well formed and linked
(added 2 Dec 2026, owner ruling on the Places change spec).

WHY. LC76_Places.json is the ONE master of the places we want to visit
(PI §4 mastership map). A schema is only real if something rejects
violations (PI §5), and a fact that drives a decision carries its basis —
so a best-months entry without a source fails here.

FAILS on:
  - JSON that does not parse, or a place missing a required field
  - a duplicate id, or an id not of the form P-nnn
  - a country, kind, trip, priority or status not in the file's own lists
  - best_months filled in without best_months_source
  - a loose coordinate field (lat, lon, lng, gps, coordinates) — a position
    lives ONLY in the 'position' object (owner ruling, 2 Dec 2026, S161)
  - a position that is not {lat, lon, source} with numbers inside southern
    and east Africa and a source; a position on a kind the GPS policy keeps
    private (rock art, cultural — PI §6) or on an entry that is not one spot
    (maps "none")
  - a profile named in "profiles" that does not exist
  - a country profile (or the Kalahari profile) without its Places link line
  - LC76_Places.html, LC76_Places.json or manifest-places.json missing from
    the sw.js precache
REPORTS (never fails) how many places still wait for best months.

USAGE  python3 lc76_places_check.py        Governance tool — NOT precached.
"""
import glob, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
MASTER = 'LC76_Places.json'
REQUIRED = ['id', 'name', 'country', 'region', 'kind', 'trip', 'priority', 'why',
            'source', 'best_months', 'best_months_source', 'status', 'added']
# Only a full www.google.com/maps/ link (a short maps.app.goo.gl link hides
# where it points, so it is refused).
MAPS_URL = re.compile(r'^https://www\.google\.com/maps/')
# Any position in the link: '@', Google's !3d/!4d place data, or two
# decimal numbers joined by a comma, plus or space (encoded or not).
MAPS_COORD = re.compile(r'@|![34]d-?\d|-?\d{1,3}\.\d+\s*(,|%2C|\+|%20|\s)\s*-?\d{1,3}\.\d+', re.I)
PRIVATE_KINDS = ('rock art', 'cultural')
COORD = re.compile(r'^(lat|latitude|lon|lng|long|longitude|gps|coord|coords|coordinates)$', re.I)
PRECACHE = ['./LC76_Places.html', './LC76_Places.json', './manifest-places.json']
LINK = re.compile(r'class="[^"]*(?<![\w-])places-link(?![\w-])[^"]*"')   # the line may carry other classes too (the phone standard, batch 6)


def slug(s):
    return re.sub(r'^-|-$', '', re.sub(r'[^a-z0-9]+', '-', s.lower()))


def main():
    errs = []
    path = os.path.join(HERE, MASTER)
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
    except Exception as e:  # noqa: BLE001 — any failure to read is a FAIL
        print(f'FAIL  {MASTER} cannot be read: {e}')
        return 1

    lists = {k: d.get(k) for k in ('countries', 'kinds', 'trips', 'priorities', 'statuses')}
    for k, v in lists.items():
        if not isinstance(v, list) or not v:
            errs.append(f'the "{k}" list is missing or empty')
    places = d.get('places')
    if not isinstance(places, list):
        errs.append('"places" is not a list')
        places = []

    seen = set()
    waiting = 0
    for i, p in enumerate(places):
        if not isinstance(p, dict):
            errs.append(f'entry {i + 1}: not an object')
            continue
        tag = p.get('id') or f'entry {i + 1}'
        for k in REQUIRED:
            if k not in p:
                errs.append(f'{tag}: field "{k}" missing')
        for k in p:
            if COORD.match(k):
                errs.append(f'{tag}: loose coordinate field "{k}" — a position goes only in the "position" object')
        pid = p.get('id', '')
        if not re.fullmatch(r'P-\d{3,}', pid or ''):
            errs.append(f'{tag}: id "{pid}" is not of the form P-001')
        if pid in seen:
            errs.append(f'{tag}: duplicate id')
        seen.add(pid)
        for field, lst in (('country', 'countries'), ('kind', 'kinds'), ('trip', 'trips'),
                           ('priority', 'priorities'), ('status', 'statuses')):
            if lists[lst] and p.get(field) not in lists[lst]:
                errs.append(f'{tag}: {field} "{p.get(field)}" is not in the "{lst}" list')
        def val(k):
            v = p.get(k)
            return v.strip() if isinstance(v, str) else ''
        for k in ('name', 'why', 'country', 'kind', 'trip', 'priority', 'status'):
            if not val(k):
                errs.append(f'{tag}: {k} must be a non-blank text value')
        for k in ('region', 'source', 'best_months', 'best_months_source', 'added', 'note', 'contact'):
            if k in p and not isinstance(p[k], str):
                errs.append(f'{tag}: {k} must be text (use "" for none)')
        if 'maps' in p:
            m = p['maps'] if isinstance(p['maps'], str) else None
            if m is None or not (m == 'none' or MAPS_URL.match(m)):
                errs.append(f'{tag}: maps must be "none" or a Google Maps link')
            elif m != 'none' and MAPS_COORD.search(m):
                errs.append(f'{tag}: maps link carries coordinates — a position goes only in the "position" object')
        if 'position' in p:
            pos = p['position']
            ok = (isinstance(pos, dict) and set(pos) == {'lat', 'lon', 'source'}
                  and all(isinstance(pos[k], (int, float)) and not isinstance(pos[k], bool) for k in ('lat', 'lon'))
                  and isinstance(pos['source'], str) and pos['source'].strip())
            if not ok:
                errs.append(f'{tag}: position must be {{"lat": number, "lon": number, "source": text}}')
            else:
                if not (-35.0 <= pos['lat'] <= 18.0 and 10.0 <= pos['lon'] <= 52.0):
                    errs.append(f'{tag}: position {pos["lat"]}, {pos["lon"]} is outside southern and east Africa')
                if p.get('kind') in PRIVATE_KINDS:
                    errs.append(f'{tag}: no position for kind "{p.get("kind")}" — PI §6 GPS policy')
                if p.get('maps') == 'none':
                    errs.append(f'{tag}: a position on an entry marked maps "none" (not one spot)')
        if val('best_months'):
            if not val('best_months_source'):
                errs.append(f'{tag}: best_months has no best_months_source (a fact that drives a decision carries its basis)')
        else:
            waiting += 1

    profiles = d.get('profiles', {})
    for c, f in profiles.items():
        if c not in (lists['countries'] or []):
            errs.append(f'profiles: "{c}" is not in the countries list')
        if not os.path.exists(os.path.join(HERE, f)):
            errs.append(f'profiles: {f} does not exist')

    # Every country profile and the Kalahari profile carry the link line.
    pages = sorted(set(glob.glob(os.path.join(HERE, '*_Overland_Profile_*.html'))) |
                   set(glob.glob(os.path.join(HERE, 'LC76_Kalahari_Profile_*.html'))))
    if not pages:
        errs.append('no profile pages found — the probe read nothing')
    for pg in pages:
        with open(pg, encoding='utf-8') as f:
            t = f.read()
        n = len(LINK.findall(t))
        if n != 1:
            errs.append(f'{os.path.basename(pg)}: {n} Places link lines (expected 1)')
        elif 'LC76_Places.html#' not in t:
            errs.append(f'{os.path.basename(pg)}: Places link does not point to LC76_Places.html#…')
    for c, f in profiles.items():
        pg = os.path.join(HERE, f)
        if os.path.exists(pg):
            with open(pg, encoding='utf-8') as fh:
                if f'LC76_Places.html#{slug(c)}"' not in fh.read():
                    errs.append(f'{f}: Places link does not point to #{slug(c)}')

    with open(os.path.join(HERE, 'sw.js'), encoding='utf-8') as f:
        sw = re.sub(r'//[^\n]*', '', f.read())  # a commented-out line does not count
    for u in PRECACHE:
        if f"'{u}'" not in sw:
            errs.append(f'sw.js: {u} is not precached')
        if not os.path.exists(os.path.join(HERE, u[2:])):
            errs.append(f'{u[2:]} does not exist')
    i_net = sw.find('LC76_Places\\.(json|html)$/.test(url.pathname)')
    i_gen = sw.find('caches.open(CACHE).then(function (cache) {\n      return cache.match(req)')
    if i_net < 0 or i_gen < 0 or i_net > i_gen:
        errs.append('sw.js: the Places list is not network-first (it must always show the latest list)')

    print(f'{len(places)} place(s) in {MASTER}; {len(pages)} profile page(s) checked for the link line.')
    print(f'REPORT  {waiting} place(s) still waiting for best months.')
    if errs:
        for e in errs:
            print('FAIL  ' + e)
        print(f'PLACES CHECK: FAIL — {len(errs)} problem(s)')
        return 1
    print('PLACES CHECK: PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())
