#!/usr/bin/env python3
"""LC76 RAIN BUILD — the Rain Season Card (R46) is built from its master,
LC76_Rain_Seasons.json (added 16 Dec 2026, owner ruling: a weather card for
the expedition countries, 'in the library').

WHY. Rain seasons for some sixty areas, the El Niño/La Niña outlook and the
best months for the main sights would be a second, unmaintained home for
every month if typed into the page (PI §4 mastership map). The data file is
the master; the page is a view. A month's colour is never typed: it is worked
out here from the area's average rainfall by the rule held in the data file.

WHAT IT DOES. Data in, page out. It rewrites ONLY the parts of
LC76_Rain_Season_Card.html between marker comments
(<!-- gen:NAME --> ... <!-- /gen:NAME -->):
  legend    the key: what each colour means (the rule's words)
  outlook   'This year' — the perishable outlook lines, with the date checked
  glance    the seasonal calendar grid: every area by month, five levels, mm in
            each cell, the wettest month framed (owner, 16 Dec 2026)
  printnotes  the area notes, shown on paper only (the detail cards are not printed)
  south     the Southern Africa country cards (months in words, notes)
  east      the East Africa country cards
  enso      one card per El Niño/La Niña zone, naming its areas
  storms    the cyclone season and the snow areas
  sights    the main sights, months from LC76_Places.json where listed there
  sources   the source list
Everything else on the page is the page's own and is edited there. No clock
is read: the same data always gives the same page.

THE RULE (from the data file's "rule"): for each month,
  wet      100 mm or more (the main rains)
  showers  50–99 mm (some rain)
  dry      under 50 mm (little rain)
The colours measure rain, not roads: an area's note on tracks and parks
beats its colour (the reviewer's finding, 16 Dec 2026).

USAGE
  python3 lc76_rain_build.py          rebuild the page
  python3 lc76_rain_build.py --check  exit 1 if the page is not what the data
                                      gives, or the data is malformed
Governance tool — NOT precached, no CACHE bump.
"""
import html, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'LC76_Rain_Seasons.json')
PLACES = os.path.join(HERE, 'LC76_Places.json')
PAGE = os.path.join(HERE, 'LC76_Rain_Season_Card.html')
MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
MONTH_FULL = ['January', 'February', 'March', 'April', 'May', 'June', 'July',
              'August', 'September', 'October', 'November', 'December']
EAST = {'Tanzania', 'Kenya', 'Uganda', 'Rwanda'}
ZONES = ['south', 'east', 'between', 'cape']
KIND = {'wet': ('danger', 'Wet — main rains'),
        'showers': ('caution', 'Some rain'),
        'dry': ('ok', 'Little rain')}
e = lambda s: html.escape(str(s), quote=True)


def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def classify(mm):
    out = []
    for v in mm:
        if v >= 100:
            out.append('wet')
        elif v >= 50:
            out.append('showers')
        else:
            out.append('dry')
    return out


LEVELS = [(150, 'vwet', 'very wet, 150 mm or more'), (100, 'wet', 'wet, 100–149 mm'),
          (50, 'some', 'some rain, 50–99 mm'), (25, 'light', 'light rain, 25–49 mm'), (0, 'dry', 'dry, under 25 mm')]
# light (dry) to dark (very wet), so the steps hold in grey and for a colour-blind reader (owner, 31 Dec 2026).
# The same five sit in the page's own styles and legend, and in LC76_Season_Planner.html (.c0 to .c4).
LEVEL_FILL = {'vwet': '#5a0b18', 'wet': '#a01818', 'some': '#b05a00', 'light': '#979a2a', 'dry': '#86d1a8'}


def level(v):
    for lo, key, words in LEVELS:
        if v >= lo:
            return key, words


def chart(a):
    """Twelve bars of average rainfall, mm above each, month letter under (a rough drawing, DG S12.4)."""
    mm = a['mm']; top = max(max(mm), 1); h = 80; w = 26; x0 = 18
    parts = [f'<svg class="lc-fig" viewBox="0 0 360 132" role="img" aria-label="Average rainfall, mm: '
             + e('; '.join(f'{MONTH_FULL[i]} {v}' for i, v in enumerate(mm))) + '" xmlns="http://www.w3.org/2000/svg">',
             f'<line x1="12" y1="{16 + h}" x2="348" y2="{16 + h}" stroke="#6a7080" stroke-width="1"/>']
    for i, v in enumerate(mm):
        bh = round(h * v / top); x = x0 + i * 27; y = 16 + h - bh
        parts.append(f'<rect x="{x}" y="{y}" width="{w - 4}" height="{bh}" fill="{LEVEL_FILL[level(v)[0]]}" stroke="#4b5160" stroke-width=".75"/>')
        parts.append(f'<text x="{x + (w - 4) / 2}" y="{y - 3}" text-anchor="middle" font-family="Oswald,Arial Narrow,sans-serif" font-size="12" '
                     f'font-weight="{600 if v == top else 400}" fill="#0d0e12">{v}</text>')
        parts.append(f'<text x="{x + (w - 4) / 2}" y="{16 + h + 16}" text-anchor="middle" font-family="IBM Plex Mono,monospace" font-size="12" fill="#4b5160">{MON[i][0]}</text>')
    parts.append('</svg>')
    return ('<figure class="lc-figure">' + ''.join(parts)
            + (f'<p class="lc-note">Average rainfall, mm a month; the wettest month in bold. Source: <a href="{e(a["station_page"])}">{e(a["mm_source"])}</a>. {e(a["mm_source_why"])}.</p></figure>' if a.get('mm_source') else
               f'<p class="lc-note">Average rainfall, mm a month, 1991–2020; the wettest month in bold. Source: CHIRPS v2.0 (Climate Hazards Center, UC Santa Barbara), averaged over about 28 × 28 km around {e(a["position"]["lat"])}, {e(a["position"]["lon"])}, through the <a href="{e(a["station_page"])}">IRI Data Library</a></p></figure>'))


def ranges(months):
    """[1,2,3,11,12] -> 'Nov–Mar' (wrapping the year end)."""
    if not months:
        return ''
    s = sorted(set(months))
    if len(s) == 12:
        return 'all year'
    runs, start, prev = [], s[0], s[0]
    for m in s[1:]:
        if m == prev + 1:
            prev = m
            continue
        runs.append([start, prev]); start = prev = m
    runs.append([start, prev])
    if len(runs) > 1 and runs[0][0] == 1 and runs[-1][1] == 12:
        runs[0][0] = runs[-1][0]; runs.pop()
    txt = []
    for a, b in runs:
        txt.append(MON[a - 1] if a == b else f'{MON[a - 1]}–{MON[b - 1]}')
    return ', '.join(txt)


def area_rows(a, kinds):
    rows = []
    for k in ('wet', 'showers', 'dry'):
        ms = [i + 1 for i, x in enumerate(kinds) if x == k]
        rows.append((KIND[k][1], ranges(ms) or 'none', None))
    top = max(a['mm'])
    peaks = [MONTH_FULL[i] for i, v in enumerate(a['mm']) if v == top]
    rows.append(('Wettest month' if len(peaks) == 1 else 'Wettest months', f"{' and '.join(peaks)}, about {top} mm", None))
    rows.append(('Year', f"about {sum(a['mm'])} mm", None))
    if a.get('cyclone'):
        rows.append(('Cyclone season', ranges(a['cyclone']), 'Météo-France La Réunion — see Cyclones and snow'))
    if a.get('note'):
        rows.append(('Note', a['note'], 'Source: ' + a['note_source']))
    return rows


def row(label, value, sub=None):
    s = f'<span class="lc-sub">{e(sub)}</span>' if sub else ''
    return (f'<div class="lc-row"><span class="lc-row-label">{e(label)}</span>'
            f'<span class="lc-row-value">{e(value)}{s}</span></div>')


def load():
    d = json.load(open(DATA, encoding='utf-8'))
    places = {p['id']: p for p in json.load(open(PLACES, encoding='utf-8'))['places']}
    errs = []
    for key in ('rule', 'rain_source', 'outlook', 'enso_zones', 'cyclone', 'snow', 'countries', 'sights', 'sources'):
        if key not in d:
            errs.append(f'data: missing "{key}"')
    for z in ZONES:
        if z not in d.get('enso_zones', {}):
            errs.append(f'data: enso zone "{z}" missing')
    for c in d.get('countries', []):
        for a in c['areas']:
            where = f"{c['country']} / {a.get('name')}"
            mm = a.get('mm')
            if not (isinstance(mm, list) and len(mm) == 12 and all(isinstance(v, int) and v >= 0 for v in mm)):
                errs.append(f'{where}: mm must be twelve whole numbers')
            if a.get('enso') not in ZONES:
                errs.append(f'{where}: enso zone must be one of {ZONES}')
            if not a.get('station_page', '').startswith('https://'):
                errs.append(f'{where}: no source page for the rainfall')
            pos = a.get('position') or {}
            if not (isinstance(pos.get('lat'), (int, float)) and isinstance(pos.get('lon'), (int, float)) and pos.get('source')):
                errs.append(f'{where}: position needs lat, lon and source')
            if bool(a.get('mm_source')) != bool(a.get('mm_source_why')):
                errs.append(f'{where}: mm_source and mm_source_why go together')
            if a.get('note') and not a.get('note_source'):
                errs.append(f'{where}: a note without its source')
            for f in ('cyclone',):
                if f in a and not all(isinstance(m, int) and 1 <= m <= 12 for m in a[f]):
                    errs.append(f'{where}: {f} months must be 1–12')
    for s in d.get('sights', []):
        if 'place' in s:
            p = places.get(s['place'])
            if not p:
                errs.append(f"sight {s['place']}: not on the Places list")
            elif not p.get('best_months'):
                errs.append(f"sight {s['place']}: no best months on the Places list")
        elif not (s.get('name') and s.get('country') and s.get('best') and s.get('source')):
            errs.append(f'sight {s}: needs name, country, best and source')
    return d, places, errs


def build(d, places):
    g = {}
    # legend
    lg = ['<div class="lc-card"><h3 class="lc-card-title">What the colours mean</h3><div class="lc-card-body">']
    for lo, key, words in LEVELS:
        lg.append(f'<div class="lc-row"><span class="lc-row-label"><span class="lc-cal-c lc-cal-c--{key} rs-swatch" aria-hidden="true"></span>{e(words.split(",")[0].capitalize())}</span>'
                  f'<span class="lc-row-value">{e(words.split(", ")[1])}</span></div>')
    lg.append(row('Framed', 'the area\'s wettest month (all of them, where two are equal)'))
    lg.append(row('In each area\'s detail', 'the same months in three groups: wet — main rains (100 mm or more), some rain (50–99), little rain (under 50)', d['rule']['avoid']))
    rs = d['rain_source']
    lg.append(row('Rain figures', rs['name'], f"{rs['what']}. Read {rs['read']}. {rs['confidence']}"))
    lg.append('</div></div>')
    g['legend'] = '\n'.join(lg)
    # outlook
    o = d['outlook']
    ol = [f'<p class="lc-lead">{e(o["state"])}. Last checked {e(o["checked"])}.</p>',
          '<div class="lc-card"><h3 class="lc-card-title">What the forecasters say</h3><div class="lc-card-body">']
    for label, text, src in o['lines']:
        ol.append(row(label, text, 'Source: ' + src))
    ol.append('</div></div>')
    g['outlook'] = '\n'.join(ol)
    # glance — the seasonal calendar grid (owner, 16 Dec 2026: 'Grid as the main view')
    letters = ('<div class="lc-cal-months" aria-hidden="true"><span></span>'
               + ''.join(f'<span>{m[0]}</span>' for m in MON) + '</div>')
    gl = ['<div class="lc-cal">']
    for c in d['countries']:
        cid = slug(c['country'])
        gl.append(f'<div class="lc-card rs-cal-card"><h3 class="lc-card-title">{e(c["country"])}</h3><div class="lc-card-body">')
        gl.append(letters)
        for a in c['areas']:
            top = max(a['mm'])
            words = '; '.join(f'{MONTH_FULL[i]} {v} mm, {level(v)[1].split(",")[0]}' + (' (wettest)' if v == top else '')
                              for i, v in enumerate(a['mm']))
            cells = ''.join(f'<span class="lc-cal-c lc-cal-c--{level(v)[0]}{" lc-cal-c--peak" if v == top else ""}" aria-hidden="true">{v}</span>'
                            for i, v in enumerate(a['mm']))
            gl.append(f'<div class="lc-cal-row" role="img" aria-label="{e(a["name"])}: {e(words)}">'
                      f'<span class="lc-cal-name" aria-hidden="true">{e(a["name"])}</span>{cells}</div>')
        gl.append(f'<a class="lc-goto" href="#c-{cid}" aria-label="{e(c["country"])} details">{e(c["country"])} details</a>')
        gl.append('</div></div>')
    gl.append('</div>')
    g['glance'] = '\n'.join(gl)
    # country cards
    for part in ('south', 'east'):
        out = ['<div class="rs-detail">']
        for c in d['countries']:
            if (c['country'] in EAST) != (part == 'east'):
                continue
            cid = slug(c['country'])
            out.append(f'<h3 id="c-{cid}">{e(c["country"])}</h3>')
            out.append('<div class="lc-cards">')
            for a in c['areas']:
                k = classify(a['mm'])
                st = f"Rain figures for: {a['station']}"
                if a.get('station_note'):
                    st += f" — {a['station_note']}"
                wet = ranges([i + 1 for i, x in enumerate(k) if x == 'wet'])
                some = ranges([i + 1 for i, x in enumerate(k) if x == 'showers'])
                line = f'Main rains: {wet}' if wet else (f'No main rains; some rain {some}' if some else 'Little rain all year')
                out.append(f'<details class="lc-card"><summary class="lc-card-title"><span class="lc-summary-text">{e(a["name"])}'
                           f'<span class="lc-sub">{e(line)}</span></span><span class="lc-summary-end"><span aria-hidden="true">▼</span></span></summary>'
                           f'<div class="lc-card-body"><p class="lc-note">{e(st)}</p>{chart(a)}')
                for lab, val, sub in area_rows(a, k):
                    out.append(row(lab, val, sub))
                z = d['enso_zones'][a['enso']]
                out.append(row('El Niño / La Niña', z['name'], 'See El Niño and La Niña'))
                out.append('</div></details>')
            out.append('</div>')
        out.append('</div>')
        g[part] = '\n'.join(out)
    # area notes for paper (owner, 16 Dec 2026: print 'Grid and notes only')
    pn = ['<div class="lc-print-only rs-print-notes"><div class="lc-card"><h3 class="lc-card-title">Area notes — tracks, parks, cyclones</h3><div class="lc-card-body">']
    for c in d['countries']:
        for a in c['areas']:
            bits = []
            if a.get('note'):
                bits.append(a['note'])
            if a.get('cyclone'):
                bits.append('Cyclone season ' + ranges(a['cyclone']))
            if bits:
                pn.append(row(f"{c['country']} — {a['name']}", '. '.join(bits), ('Source: ' + a['note_source']) if a.get('note') else None))
    pn.append('</div></div></div>')
    g['printnotes'] = '\n'.join(pn)
    # enso zones
    en = ['<div class="lc-cards">']
    for zk in ZONES:
        z = d['enso_zones'][zk]
        names = [f"{a['name']} ({c['country']})" for c in d['countries'] for a in c['areas'] if a['enso'] == zk]
        en.append(f'<div class="lc-card"><h3 class="lc-card-title">{e(z["name"])}</h3><div class="lc-card-body">')
        en.append(row('In an El Niño year', z['el_nino']))
        en.append(row('In a La Niña year', z['la_nina']))
        en.append(row('Areas on this card', '; '.join(names)))
        en.append(row('Source', z['source']))
        en.append('</div></div>')
    en.append('</div>')
    g['enso'] = '\n'.join(en)
    # storms
    cy = d['cyclone']
    cyc_areas = [f"{a['name']} ({c['country']})" for c in d['countries'] for a in c['areas'] if a.get('cyclone')]
    st = ['<div class="lc-cards">',
          '<div class="lc-card lc-card--caution"><h3 class="lc-card-title">Caution — tropical cyclones</h3><div class="lc-card-body">',
          row('Season', cy['months']), row('Where', cy['where']),
          row('Areas on this card', '; '.join(cyc_areas)),
          row('El Niño', cy['note']), row('Source', cy['source']),
          '</div></div>',
          '<div class="lc-card lc-card--caution"><h3 class="lc-card-title">Caution — snow and ice</h3><div class="lc-card-body">']
    for sn in d['snow']:
        st.append(row(sn['where'], sn['months'], 'Source: ' + sn['source']))
    st.append('</div></div></div>')
    g['storms'] = '\n'.join(st)
    # sights
    by = {}
    for s in d['sights']:
        if 'place' in s:
            p = places[s['place']]
            by.setdefault(p['country'], []).append(
                (s.get('label') or p['name'], p['best_months'],
                 'From our Places list — ' + re.sub(r'\s*\((?:as on|see) P-\d+\)', '', p['best_months_source']),
                 f"LC76_Places.html#{slug(p['country'])}"))
        else:
            by.setdefault(s['country'], []).append((s['name'], s['best'], s['source'], None))
    order = [c['country'] for c in d['countries']]
    si = ['<div class="lc-cards">']
    for country in sorted(by, key=lambda x: order.index(x) if x in order else 99):
        si.append(f'<div class="lc-card"><h3 class="lc-card-title">{e(country)}</h3><div class="lc-card-body">')
        for name, best, src, link in by[country]:
            if link:
                lab = f'<a class="lc-goto" href="{e(link)}">{e(name)}</a>'
            else:
                lab = e(name)
            si.append(f'<div class="lc-row"><span class="lc-row-label">{lab}</span>'
                      f'<span class="lc-row-value">{e(best)}<span class="lc-sub">{e(src)}</span></span></div>')
        si.append('</div></div>')
    si.append('</div>')
    g['sights'] = '\n'.join(si)
    # sources
    so = ['<div class="lc-sources"><div class="lc-card"><div class="lc-card-body">']
    for lab, txt in d['sources']:
        so.append(row(lab, txt))
    so.append('</div></div></div>')
    g['sources'] = '\n'.join(so)
    return g


def render(page, g):
    for name, body in g.items():
        pat = re.compile(r'(<!-- gen:%s -->\n).*?(<!-- /gen:%s -->)' % (name, name), re.S)
        if len(pat.findall(page)) != 1:
            raise SystemExit(f'page: marker gen:{name} not found exactly once')
        page = pat.sub(lambda m: m.group(1) + body + '\n' + m.group(2), page)
    return page


def main(argv):
    d, places, errs = load()
    if errs:
        print('RAIN CARD: FAIL'); [print('  ' + x) for x in errs]; return 1
    page = open(PAGE, encoding='utf-8').read()
    new = render(page, build(d, places))
    areas = sum(len(c['areas']) for c in d['countries'])
    if '--check' in argv:
        if new != page:
            print('RAIN CARD: FAIL — the page is not what LC76_Rain_Seasons.json gives; run lc76_rain_build.py')
            return 1
        sw = open(os.path.join(HERE, 'sw.js'), encoding='utf-8').read()
        for f in ('LC76_Rain_Season_Card.html', 'LC76_Rain_Seasons.json'):
            if f"'./{f}'" not in sw:
                print(f'RAIN CARD: FAIL — {f} is not precached in sw.js'); return 1
        print(f'RAIN CARD: PASS — {len(d["countries"])} countries, {areas} areas, {len(d["sights"])} sights; outlook checked {d["outlook"]["checked"]}')
        return 0
    open(PAGE, 'w', encoding='utf-8').write(new)
    print(f'Rain card built: {len(d["countries"])} countries, {areas} areas, {len(d["sights"])} sights')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
