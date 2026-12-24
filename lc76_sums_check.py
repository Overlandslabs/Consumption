#!/usr/bin/env python3
"""LC76 SUMS CHECK — an auditor's recalculation (added 24 Dec 2026, S235).

WHY. The other checks ask whether a page is well formed and agrees with its
source. None worked a calculator, or cast the service workbook and compared the
total with the pages. Both held errors on 23 Dec 2026.

  --books  casts the service workbook (standard library only) and compares:
           Services total and row count with Service History, Build Register,
           Library Register and Facts; the kit total and the cost of ownership;
           the two ledgers together with the sheet; and lists any row whose date
           and odometer run in different directions, other than the known ones.
  --calc   opens five calculators in a browser, enters fixed pseudo-random,
           zero and extreme values, and compares the answers with arithmetic
           written separately here. The tyre calculator's laden pressures are
           covered by lc76_laden_check.py.

LIMIT. It proves the arithmetic and the agreement, not the model: the terrain,
load and altitude rates, the 12.8 V, the 88% charging margin and the Angola price
line are the pages' own assumptions, repeated here so that a change to one shows.
Exit 1 on any difference. Governance tool — NOT precached, no CACHE bump."""
import datetime, functools, http.server, os, random, re, sys, threading, zipfile
import xml.etree.ElementTree as ET
HERE = os.path.dirname(os.path.abspath(__file__))
read = lambda f: open(os.path.join(HERE, f), encoding='utf-8').read()
bad, done = [], 0


def cmp(what, got, want, tol=0.005):
    global done
    done += 1
    if not (got is not None and abs(got - want) <= tol):
        bad.append(f'{what}: page has {got}, should be {want:.2f}')


def sheet(name):
    """Rows of one sheet as lists of values (text or float), by column letter."""
    n = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with zipfile.ZipFile(os.path.join(HERE, 'LC_Service_history_FINAL.xlsx')) as z:
        shared = []
        if 'xl/sharedStrings.xml' in z.namelist():
            shared = [''.join(t.text or '' for t in si.iter('{%s}t' % n['m']))
                      for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si', n)]
        rid = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
        want = next(s.get(rid) for s in ET.fromstring(z.read('xl/workbook.xml')).iter('{%s}sheet' % n['m'])
                    if s.get('name') == name)
        target = next(r.get('Target') for r in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
                      if r.get('Id') == want)
        root = ET.fromstring(z.read('xl/' + target.lstrip('/').removeprefix('xl/')))
    rows = []
    for r in root.iter('{%s}row' % n['m']):
        d = {}
        for c in r.findall('m:c', n):
            v, t = c.find('m:v', n), c.get('t')
            if t == 'inlineStr':
                val = ''.join(x.text or '' for x in c.iter('{%s}t' % n['m']))
            elif v is None or v.text is None:
                continue
            elif t == 's':
                val = shared[int(v.text)]
            else:
                val = float(v.text) if t in (None, 'n') else v.text
            d[re.sub(r'\d', '', c.get('r'))] = val
        rows.append(d)
    return rows


def money(page, rx):
    m = re.search(rx, read(page), re.S)
    return float(m[1].replace(',', '')) if m else None


# Rows the workbook records out of step, all seen on 24 Dec 2026 and left as they
# are rounded readings next to exact ones (owner, 24 Dec 2026: the sheet is right): (date, km).
KNOWN = {('2023-04-28', 221000), ('2023-11-14', 245370),
         ('2024-11-12', 263000), ('2024-11-14', 263500), ('2026-03-05', 296000)}


def books():
    sv = [r for r in sheet('Services')[1:] if r.get('A') is not None or r.get('C')]
    total, count = round(sum(r['E'] for r in sv if isinstance(r.get('E'), float)), 2), len(sv)
    kit = sheet('Build_Accessories')[1:]
    kit = [r for r in kit if isinstance(r.get('J'), float)]
    base = sum(r['J'] for r in kit if r['J'] == 394000)
    build = round(sum(r['J'] for r in kit) - base, 2)
    print(f'workbook: Services R{total:,.2f} in {count} rows; kit R{build:,.2f}; vehicle R{base:,.0f}')
    H, B = 'LC76_Service_History.html', 'LC76_Build_Register.html'
    M = r'([\d,]+\.\d\d)'
    cmp('Service History, maintenance', money(H, r'Maintenance &amp; repair \(this.*?R ' + M), total)
    cmp('Service History, kit', money(H, r'Build &amp; accessory kit.*?R ' + M), build)
    cmp('Service History, cost of ownership', money(H, r'Total cost of ownership.*?R ' + M), total + base + build)
    cmp('Service History, chart total', money(H, r'AGG=\{"total":(\d+)'), total, 0.51)
    cmp('Service History, chart records', money(H, r'"records":(\d+)'), count)
    cmp('Service History, heading', money(H, r'dashboard — (\d+) records'), count)
    cmp('Service History, record card', money(H, r'>(\d+)</span><span class="lc-row-label">Service Records'), count)
    y = re.search(r'"yearly":(\[\[.*?\]\])', read(H))
    cmp('Service History, years add up', sum(int(a) + int(b) for a, b in re.findall(r'\[\d{4},(\d+),(\d+)\]', y[1])), total, 12)
    cmp('Build Register, maintenance', money(B, r'R([\d,]{7}\.\d\d) at \d'), total)
    cmp('Build Register, cost of ownership', money(B, r'\(R([\d,]{9}\.\d\d)\)'), total + base + build)
    cmp('Library Register, rows', money('LC76_Library_Register.txt', r'of record, (\d+) rows, R'), count)
    cmp('Library Register, total', money('LC76_Library_Register.txt', r'of record, \d+ rows, R' + M), total)
    cmp('Facts, total', money('LC76_Facts.txt', r'Total maintenance \(R\): ' + M), total)
    cmp('Facts, records', money('LC76_Facts.txt', r'Total service records: (\d+)'), count)
    led = [money(f'LC76_Service_Ledger_{x}.html', r'(\d{3},\d{3}\.\d\d)') for x in ('Archive', 'Current')]
    cmp('Archive and Current ledgers together', sum(led) if all(led) else None, total)
    day = lambda v: (datetime.date(1899, 12, 30) + datetime.timedelta(int(v))).isoformat()
    ev = sorted({(day(r['A']), int(r['B'])) for r in sv if isinstance(r.get('A'), float) and isinstance(r.get('B'), float)})
    top, seen = 0, set()
    for d, km in ev:
        if km < top:
            seen.add((d, km))
        top = max(top, km)
    for e in sorted(seen - KNOWN):
        bad.append(f'workbook: {e[0]} at {e[1]:,} km is lower than an earlier date\'s odometer')
    print(f'date and odometer order: {len(ev)} visits; {len(seen & KNOWN)} known exception(s)')


num = lambda t: float(re.sub(r'[^\d.\-]', '', t.replace('\u2212', '-').split('\u00b7')[0].split('(')[0]) or 'nan')
SET = ("(o)=>{for(const k in o){const e=document.getElementById(k);e.value=o[k];"
       "for(const t of ['input','change'])e.dispatchEvent(new Event(t,{bubbles:true}))}}")
GET = 'ids=>ids.map(i=>document.getElementById(i).textContent)'


def pick(lo, hi, step):
    n = round((hi - lo) / step)
    return round(lo + step * random.choice([0, n, random.randint(0, n)]), 2)


def battery(pg):
    load = sum(a * h for a, h in pg.evaluate('rows.map(r=>[r.amps,r.hrs])'))
    for _ in range(120):
        c, soc, lo, loss, h, dc, w, sun, eff = v = (pick(50, 600, 10), pick(20, 100, 5), pick(10, 40, 5), pick(5, 20, 1),
            pick(0, 12, .5), pick(0, 60, 1), pick(0, 600, 10), pick(.5, 8, .5), pick(40, 100, 1))
        pg.evaluate(SET, dict(zip(('sl-cap', 'sl-soc', 'sl-min', 'sl-loss', 'sl-driveh', 'sl-dcdc', 'sl-solw', 'sl-psh', 'sl-peff'), v)))
        g = pg.evaluate(GET, ['d-usable', 'd-avail', 'r-solar', 'r-alt', 'ab-net', 'ab-eod', 'verdict-txt'])
        keep = 1 - loss / 100
        solar, drive = w * sun * eff / 100 / 12.8, h * dc * .88
        net = solar + drive - load
        for name, got, want, tol in (('usable', g[0], c * (1 - lo / 100) * keep, .51),
                ('available', g[1], max(0, c * (soc - lo) / 100 * keep), .51), ('solar', g[2], solar, .06),
                ('driving', g[3], drive, .06), ('net', g[4], net, .06),
                ('end of day', g[5], min(100, max(0, soc + net / c * 100)), .51)):
            cmp(f'Battery {name} {v}', num(got), want, tol)
        m = re.search(r'(?:solar by ~|add ~)(\d+)W', g[6])
        if net < -.05 and not m:
            bad.append(f'Battery: no solar advice for a deficit {v}')
        elif net < -.05:
            need = -net * 12.8 / (sun * eff / 100)
            cmp(f'Battery solar advice {v}', float(m[1]), need + 2.5, 2.6)


def water(pg):
    for name in ('overland', 'remote', 'basecamp'):
        pg.evaluate(f"loadPreset('{name}')")
        acts = pg.evaluate("[...PRESETS['%s']].map(a=>[a.ppOverride,a.lpp,a.lTotal||0,a.name])" % name)
        drink = next(a[1] for a in acts if a[3] == 'Drinking')
        if not 5 <= drink <= 8:
            bad.append(f'Water {name}: drinking {drink} L is outside the Water Management Guide\'s 5–8 L')
        per, shared = sum(a[1] for a in acts if not a[0]), sum(a[2] for a in acts if a[0])
        for _ in range(40):
            c, f, p, r, n = v = pick(10, 200, 5), pick(5, 100, 5), pick(1, 8, 1), pick(5, 40, 5), pick(1, 21, 1)
            pg.evaluate(SET, dict(zip(('sl-cap', 'sl-fill', 'sl-pax', 'sl-res', 'sl-resupply'), v)))
            g = pg.evaluate(GET, ['r-avail', 'r-daily', 'r-auto', 'r-need', 'r-gap'])
            av, day = max(0, c * (f - r) / 100), per * p + shared
            for k, (got, want) in enumerate(zip(g, (av, day, av / day, day * n, max(0, day * n - av)))):
                cmp(f'Water {name} {k} {v}', 0 if got == 'None' else num(got), want, .06)


def rng(pg):
    pg.evaluate(SET, {'cfg-pay': 900})   # the payload limit must not change the sums
    for i in range(150):
        kg, bar, l, alt, t = v = pick(0, 1000, 10), pick(1.1, 4, .1), pick(10, 185, 5), pick(0, 5000, 100), pick(-10, 55, 1)
        if i == 0:
            t = 0
        pg.evaluate(SET, dict(zip(('sl-load', 'sl-bar', 'sl-fuel', 'sl-alt', 'sl-temp'), (kg, bar, l, alt, t))))
        g = pg.evaluate(GET, ['r-cons', 'r-range', 'v-temp', 'v-load', 'warn-txt'])
        d = bar - 2.6
        lost = max(0, kg - 350) / 683 * .12 + (-.044 * d if d >= 0 else -.116 * d) + alt * .000035 + max(0, t - 25) * .002
        want = 7.05 * max(.1, 1 - lost)
        for name, got, w, tol in (('km/L', g[0], want, .0051), ('range', g[1], want * l, .51), ('temperature shown', g[2], t, 0),
                                  ('load shown', g[3], kg, 0)):
            cmp(f'Range {name} {v}', num(got), w, tol)
        if kg > 900 and 'over the GVM' not in g[4]:
            bad.append(f'Range: {kg} kg gives no over-limit warning')


def trip(pg):
    T = {'hwy': (1, 2.8), 'gravel': (1.12, 2), 'corr': (1.25, 1.6), 'sand': (1.55, 1.2), 'rocky': (1.45, 1.6), 'tech': (1.8, 1.6)}
    for i in range(120):
        can, keep, start, kg, alt = v = pick(0, 120, 5), pick(0, 60, 5), pick(0, 185, 5), pick(0, 1000, 10), pick(0, 3500, 100)
        legs = [(random.randint(1, 60) * 10, random.choice(list(T)), random.choice([0, 0, 40, 100]),
                 random.choice([None] * 6 + [0, 20, 60, 145])) for _ in range(random.randint(1, 5))]
        pg.evaluate(SET, dict(zip(('v-jerry', 'v-reserve', 't-startfuel', 'v-load', 'v-alt'), v)))
        pg.evaluate("L=>{legs=L.map((x,i)=>({id:i+1,from:'A'+i,to:'B'+i,dist:x[0],terr:x[1],added:x[2],actual:x[3]}));legId=9;renderLegs();recalc()}", legs)
        g = pg.evaluate("n=>[...Array(n)].map((_,i)=>['used','left','bar'].map(k=>document.getElementById(k+'-'+(i+1)).textContent))", len(legs))
        text = pg.evaluate("document.getElementById('verdict-text').textContent")
        gauge = [x[3] for x in legs]
        cap = 145 + can
        real = paper = min(start, cap)   # paper: the same trip with the missing litres carried
        extra, short = 0, False
        for k, (km, ter, add, _) in enumerate(legs):
            m, bar = T[ter]
            d = bar - 2.6
            lost = max(0, kg - 350) / 683 * .12 + (-.044 * d if d >= 0 else -.116 * d) + alt * .000035
            used = round(km * m / (7.05 * max(.1, 1 - lost)), 1)
            real, paper = min(real + add, cap) - used, min(paper + add, cap) - used
            if gauge[k] is not None:      # a real reading replaces both
                real = paper = gauge[k]
            short = short or real < keep
            if paper < keep:
                extra += keep - paper
                paper = keep
            cmp(f'Trip used {v} {legs} leg {k+1}', num(g[k][0]), used, .11)
            cmp(f'Trip left {v} {legs} leg {k+1}', 0 if g[k][1] == 'EMPTY' else num(g[k][1]), max(0, real), .6)
            cmp(f'Trip gauge {v} {legs} leg {k+1}', num(g[k][2]), max(0, min(100, real / 145 * 100)), 1)
        m = re.search(r'reserve: ([\d.]+) L', text)
        cmp(f'Trip extra fuel {v} {legs}', float(m[1]) if m else 0, extra, .6)
        if (extra == 0 or extra > .6) and ('viable' in text) == short:
            bad.append(f'Trip verdict {v} {legs}: "{text[:60]}"')
        if 'undefined' in text or 'undefined' in pg.evaluate("document.querySelector('main,body').innerText"):
            bad.append('Trip planner shows the word "undefined"')


def log(pg):
    raw = pg.evaluate("RAW.map(r=>[r.date,r.odo,r.fuel,r.price,r.full])")
    rows = sorted((r for r in raw if r[2] > 0), key=lambda r: r[1])
    priced = [r for r in rows if r[3] > 0]
    far = [r for r in priced if r[3] / r[2] < 14]
    home = [r for r in priced if r[3] / r[2] >= 14]
    t = pg.evaluate("Object.fromEntries([...document.querySelectorAll('#cost>*,#permonth-avg>*,#budget>*,#cadence>*')].map(e=>{const x=e.innerText.split('\\n').filter(Boolean);return [x[0].toLowerCase(),x[1]]}))")
    avg = lambda a: sum(r[3] for r in a) / sum(r[2] for r in a)
    cmp('Fuel log home R/L', num(t['home r/l'].replace('R', '')), avg(home), .006)
    cmp('Fuel log Angola R/L', num(next(v for k, v in t.items() if k.startswith('angola')).replace('R', '')), avg(far), .006)
    ds = [r[0] for r in rows]
    a, b = min(ds), max(ds)
    months = (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7]) + 1
    litres = sum(r[2] for r in rows) / months
    cmp('Fuel log litres a month', num(t['avg litres / month']), litres, .51)
    cmp('Fuel log litres for 24 months', num(t['fuel needed']), litres * 24, .51)
    last = home[-1]
    cmp('Fuel log price used', float(pg.evaluate("document.getElementById('cfg-rpl').value")), last[3] / last[2], .006)
    cmp('Fuel log projected cost', num(t['cost (today\u2019s r)'].replace('R', '')), litres * 24 * round(last[3] / last[2], 2), 1)


def calc():
    from playwright.sync_api import sync_playwright

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=HERE))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    random.seed(7)
    with sync_playwright() as p:
        br = p.chromium.launch()
        cx = br.new_context(viewport={'width': 390, 'height': 844}, service_workers='block')
        for page, fn in (('LiFePO4_Calculator', battery), ('Water_Budget_Calculator', water), ('Fuel_Range_Calculator', rng),
                         ('Trip_Fuel_Planner', trip), ('Fuel_Log_Analyser', log)):
            was = done
            pg = cx.new_page()
            pg.goto(f'http://127.0.0.1:{srv.server_port}/LC76_{page}.html', wait_until='domcontentloaded')
            pg.wait_for_timeout(600)
            fn(pg)
            print(f'{page}: {done - was} answers compared')
            pg.close()
        br.close()
    srv.shutdown()


def main(argv):
    if '--calc' not in argv:
        books()
    if '--books' not in argv:
        calc()
    for b in bad[:40]:
        print('  FAIL', b[:400])
    print(f'SUMS CHECK: {"FAIL" if bad or not done else "PASS"} — {done} comparisons, {len(bad)} difference(s)')
    return 1 if bad or not done else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
