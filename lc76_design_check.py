#!/usr/bin/env python3
"""LC76 DESIGN CHECK — the phone standard, checked on every page (Design
Guidelines v2.1, S12; owner ruling 3 Dec 2026: 'all cards follow the same
design principles and layout across the library').

WHY. Every page carried its own styling and nothing compared it with the
standard, so the pages drifted: on 3 Dec 2026, 73 of 74 pages had text under
Apple's 11 pt floor and 73 had tap targets under 44 px. A standard that no
script enforces is a description, not a control (PI §5, G5).

WHAT IT DOES. Opens every page in a headless browser at 390 px (an iPhone)
and counts, per page, the distinct faulty STYLES (an element type, its
classes, size, weight and colour — so a style repeated on a hundred rows
counts once, and a page that grows without a design change does not fail):
    small    visible text smaller than 11 px
    taps     buttons and links a finger must hit that are under 44 px tall
             or wide (links inside running text are exempt, as Apple and the
             accessibility guidelines exempt them)
    fonts    text whose face is not one of the library's three:
             Bebas Neue, Oswald, IBM Plex Mono
    faint    text below the accessibility contrast floor (4.5:1;
             3:1 for large text, 24 px or 18.7 px bold); the text colour is
             faded by every faded parent, and a see-through background is
             laid over what is behind it
    zoom     inputs, selects and text boxes under 16 px, which make Safari
             zoom the page when tapped
(Oswald Light, weight under 400, counts under fonts: PI §7 bars it.)
Each count is compared with lc76_design_baseline.txt:
    PASS   no page has more of anything than its baseline allows
    FAIL   a page not in the baseline has any count above zero, or a
           baselined page has more than its recorded count
THE BASELINE MAY ONLY SHRINK — enforced, not promised. The check reads the
baseline as it stands on main (the merge-base, or --base) and FAILS if:
  - any count is higher than main's line for that page;
  - a line is added that main does not have (a new or existing page must
    meet the standard, not be excused);
  - a page now does better than its line (LOWER — lower the line in the
    same change, so the headroom cannot be used later);
  - a line names a page that no longer exists, or a page twice.
When main has no baseline yet (the day the check is adopted) only the
last two apply. --write-baseline refuses to raise any count above main's.

LABELS (9 Dec 2026). A field's label is exempt from the tap rule when its own
box (label.control) is 44 px or more both ways: the box is the target (DG S12.4).
DARK (9 Dec 2026). A page on the standard (body.lc-std) is measured twice:
as the phone shows it in Light and again in Dark; a fault in either counts.
HONEST LIMITS (independent review, 3 Dec 2026). One width (390 px); a
300 ms wait after loading. Web requests are refused, so web fonts do not
load; since 9 Dec 2026 the library's own fonts (fonts/, linked by the
shared stylesheet) do, so pages that use the shared stylesheet are measured
in their real faces. The face is read from the page's own declaration. NOT SEEN, and reported as counts so they are not mistaken for a
pass: text hidden at load (closed tabs, collapsed sections) — 'hidden
small'; text over a picture or gradient — 'unmeasured'. Not seen at all:
::before/::after text, and text drawn in svg. Contrast follows the parent
chain, not what is painted behind a positioned overlay. A link counts as
running text (exempt from the tap rule) only when its parent holds other
text. Tap targets wired by script are found by their pointer cursor. It
judges size, tapping, faces, contrast and input size — layout, order and
wording are for the reviewers and lc76_text_integrity.py.

USAGE
  python3 lc76_design_check.py              check every *.html in this folder
  python3 lc76_design_check.py --list       also show examples per page
  python3 lc76_design_check.py --write-baseline   write today's counts,
                                            never above main's line
  python3 lc76_design_check.py --base <commit>     compare with that commit's
                                            baseline instead of main's
  python3 lc76_design_check.py F.html ...   check the named pages only
Needs: python playwright with chromium. Governance tool — NOT precached, no
CACHE bump.
"""
import asyncio, glob, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASELINE = os.path.join(HERE, 'lc76_design_baseline.txt')
WIDTH = 390
SKIP = {'LC76_PI_SessionB_Diff.html'}   # frozen snapshot (PI §8)
METRICS = ('small', 'taps', 'fonts', 'faint', 'zoom')
# every face and weight the library uses is fetched before measuring, so a page
# is always measured in the faces it will show (9 Dec 2026: with the library's
# own fonts, a face that arrived after the measurement made counts flicker)
FONTS_READY = """() => !document.fonts ? 1 : Promise.all(['400 12px Oswald', '500 12px Oswald', '600 12px Oswald',
  '700 12px Oswald', '400 12px "Bebas Neue"', '400 12px "IBM Plex Mono"', '500 12px "IBM Plex Mono"',
  '600 12px "IBM Plex Mono"'].map(f => document.fonts.load(f).catch(() => 0))).then(() => document.fonts.ready).then(() => 1)"""

JS = r"""() => {
  const FACES = ['bebas neue', 'oswald', 'ibm plex mono'];
  const out = {small: 0, taps: 0, fonts: 0, faint: 0, zoom: 0, hidden_small: 0, unmeasured: 0,
               ex: {small: [], taps: [], fonts: [], faint: [], zoom: []}};
  // a fault is counted once per STYLE (element, class, size, colour), not per
  // element, so a page that grows (a new dashboard card, a new row) does not
  // fail when its design has not changed
  const keys = {small: new Set(), taps: new Set(), fonts: new Set(), faint: new Set(), zoom: new Set()};
  // classes the shared script adds while the page runs (column widths, wide-table scroll, the lit menu
  // item, stacked rows) are not the page's design: left out of a style's name (9 Dec 2026)
  const RUNTIME = /^lc-(col-(long|wide|mid)|cols|scroll|active|row--stack|measure)$/;
  const sig = (e, extra) => { const c = getComputedStyle(e);
      return e.tagName + '.' + (typeof e.className === 'string' ? e.className.trim().split(/\s+/).filter(k => !RUNTIME.test(k)).sort().join('.') : '') +
        '|' + c.fontSize + '|' + c.fontWeight + '|' + c.color + '|' + extra; };
  const hit = (k, e, extra, keyExtra) => { const key = sig(e, keyExtra || ''); if (keys[k].has(key)) return;
      keys[k].add(key); out[k]++; note(k, e, extra); };
  const note = (k, e, extra) => { if (out.ex[k].length < 3)
      out.ex[k].push((e.className && typeof e.className === 'string' ? '.' + e.className.split(' ')[0] : e.tagName) +
        ' "' + (e.textContent || e.value || '').trim().replace(/\s+/g, ' ').slice(0, 30) + '" ' + extra); };
  const shown = e => { const r = e.getBoundingClientRect(); if (r.width < 1 || r.height < 1) return false;
      for (let a = e; a; a = a.parentElement) { const c = getComputedStyle(a);
        if (c.display === 'none' || c.visibility === 'hidden' || parseFloat(c.opacity) === 0) return false; }
      return true; };
  const rgba = s => { const m = s.match(/rgba?\(([^)]+)\)/); if (!m) return null;
      const p = m[1].split(/[ ,/]+/).filter(Boolean).map(parseFloat); return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1]; };
  const lum = c => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
      return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const over = (top, under) => [0, 1, 2].map(i => top[i] * top[3] + under[i] * (1 - top[3])).concat([1]);
  // the background behind e: see-through layers laid over what is under them; null if a picture or gradient
  const bgOf = e => { const layers = [];
      for (let a = e; a; a = a.parentElement) { const c = getComputedStyle(a);
        if (c.backgroundImage && c.backgroundImage !== 'none') return null;
        const b = rgba(c.backgroundColor); if (b && b[3] > 0.01) { layers.push(b); if (b[3] > 0.99) break; } }
      let bg = [255, 255, 255, 1];
      for (let i = layers.length - 1; i >= 0; i--) bg = over(layers[i], bg);
      return bg; };
  const fade = e => { let o = 1; for (let a = e; a; a = a.parentElement) o *= parseFloat(getComputedStyle(a).opacity) || 1; return o; };
  const seen = new Set();
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) {
    const t = w.currentNode; if (!t.textContent.trim()) continue;
    const e = t.parentElement; if (!e || seen.has(e) || e.closest('svg,script,style,noscript,template')) continue;
    seen.add(e);
    const c = getComputedStyle(e), size = parseFloat(c.fontSize), weight = parseInt(c.fontWeight) || 400;
    if (!shown(e)) { if (size < 11) out.hidden_small++; continue; }
    if (size < 11) hit('small', e, size + 'px');
    const face = c.fontFamily.split(',')[0].replace(/["']/g, '').trim().toLowerCase();
    if (!FACES.includes(face)) hit('fonts', e, face);
    else if (face === 'oswald' && weight < 400) hit('fonts', e, 'oswald ' + weight);
    const fg = rgba(c.color), bg = bgOf(e);
    if (!bg) { out.unmeasured++; }
    else if (fg) {
      const mix = over([fg[0], fg[1], fg[2], fg[3] * fade(e)], bg);
      const l1 = lum(mix), l2 = lum(bg), ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
      const large = size >= 24 || (size >= 18.66 && weight >= 700);
      if (ratio < (large ? 3 : 4.5) - 0.005) hit('faint', e, ratio.toFixed(2) + ':1', bg.map(Math.round).join(','));
    }
  }
  // inputs under 16px make Safari zoom
  for (const e of document.querySelectorAll('input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=range]):not([type=button]):not([type=submit]), select, textarea')) {
    if (!shown(e)) continue; const fs = parseFloat(getComputedStyle(e).fontSize);
    if (fs < 16) hit('zoom', e, fs + 'px');
  }
  // tap targets
  const sel = 'a[href], button, [onclick], input:not([type=hidden]), select, textarea, summary, [role=button], label[for]';
  const cands = new Set(document.querySelectorAll(sel));
  for (const e of document.querySelectorAll('body *')) {
    if (getComputedStyle(e).cursor === 'pointer' && !(e.parentElement && getComputedStyle(e.parentElement).cursor === 'pointer')) cands.add(e);
  }
  for (const e of cands) {
    if (e.closest('svg') || !shown(e)) continue;
    const c = getComputedStyle(e);
    if (e.tagName === 'A' && c.display === 'inline' && e.parentElement) {   // a link in running text is exempt
      const own = (e.textContent || '').trim().length, all = (e.parentElement.textContent || '').trim().length;
      if (all - own >= 10) continue;
    }
    if (e.classList.contains('lc-fnref')) continue;   // a footnote number is part of the running text (S12.2; batch 6)
    if (e.parentElement && [...cands].some(p => p !== e && p.contains(e))) continue;   // counted at its outer target
    if (e.tagName === 'LABEL' && e.control) {   // a field's label above its own box (DG S12.4): the box is the target
      const b = e.control.getBoundingClientRect();
      if (b.height >= 43.5 && b.width >= 43.5) continue;
    }
    const r = e.getBoundingClientRect();
    if (r.height < 43.5 || r.width < 43.5) hit('taps', e, Math.round(r.width) + 'x' + Math.round(r.height), Math.round(r.height) < 43.5 ? 'h' : 'w');
  }
  return out;
}"""


def parse_baseline(text, where):
    """-> (dict page -> counts, list of problems)"""
    base, probs = {}, []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith('#'):
            continue
        parts = line.split('\t')
        if len(parts) < 1 + len(METRICS):
            probs.append(f'{where} line {n}: {len(parts)} columns, needs {1 + len(METRICS)}')
            continue
        if parts[0] in base:
            probs.append(f'{where}: {parts[0]} listed twice')
        base[parts[0]] = dict(zip(METRICS, (int(x) for x in parts[1:1 + len(METRICS)])))
    return base, probs


def load_baseline():
    if not os.path.exists(BASELINE):
        return {}, []
    return parse_baseline(open(BASELINE, encoding='utf-8').read(), 'baseline')


def git(*args):
    r = subprocess.run(['git'] + list(args), cwd=HERE, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def main_baseline(ref):
    """The baseline as it stands on main (merge-base), or None if main has none."""
    if ref is None:
        for cand in ('origin/main', 'main'):
            if git('rev-parse', '--verify', '-q', cand):
                ref = git('merge-base', 'HEAD', cand)
                break
    if not ref:
        return None, 'no main branch found — baseline not compared with main'
    text = git('show', f'{ref}:{os.path.basename(BASELINE)}')
    if text is None:
        return None, f'main ({ref[:7]}) has no baseline yet — adoption'
    base, _ = parse_baseline(text, 'main baseline')
    return base, f'compared with the baseline on main ({ref[:7]})'


async def measure(files):
    from playwright.async_api import async_playwright
    out = {}
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={'width': WIDTH, 'height': 844})
        await ctx.route(re.compile(r'^https?://'), lambda route: route.abort())
        # pages on the standard are measured a second time with the phone set
        # to Dark (9 Dec 2026): a fault seen only in dark counts like any other
        dark = await b.new_context(viewport={'width': WIDTH, 'height': 844}, color_scheme='dark')
        await dark.route(re.compile(r'^https?://'), lambda route: route.abort())
        for f in files:
            pg = await ctx.new_page()
            await pg.goto('file://' + os.path.abspath(f))
            await pg.evaluate(FONTS_READY)   # measured in the faces it will show
            await pg.wait_for_timeout(300)
            r = await pg.evaluate(JS)
            std = await pg.evaluate("() => document.body.classList.contains('lc-std')")
            await pg.close()
            if std:
                pg = await dark.new_page()
                await pg.goto('file://' + os.path.abspath(f))
                await pg.evaluate(FONTS_READY)
                await pg.wait_for_timeout(300)
                d = await pg.evaluate(JS)
                await pg.close()
                for m in METRICS:
                    r[m] += d[m]
                    r['ex'][m] += ['dark: ' + x for x in d['ex'][m]]
                r['hidden_small'] += d['hidden_small']; r['unmeasured'] += d['unmeasured']
            out[os.path.basename(f)] = r
        await b.close()
    return out


def write_baseline(res, mainb):
    lines = ['# LC76 DESIGN CHECK BASELINE — read by lc76_design_check.py (Design',
             '# Guidelines v2.1, S12; adopted 3 Dec 2026, owner ruling).',
             '# One line per page that does not yet meet the phone standard:',
             '# file <TAB> small <TAB> taps <TAB> fonts <TAB> faint <TAB> zoom <TAB> note —',
             '# each a count of distinct faulty STYLES on the page, not of elements.',
             '# A page not listed must have zero of all five. The counts may only go',
             '# down, and the check enforces it against the copy on main: lower a line',
             '# when its page improves, delete it when the page is moved to the',
             '# standard. A line can never be raised or added.']
    for f, r in sorted(res.items()):
        if mainb is not None and f not in mainb:
            if any(r[m] for m in METRICS):
                raise SystemExit(f'REFUSED: {f} has no line on main; it must meet the standard')
            continue
        counts = {m: r[m] if mainb is None else min(r[m], mainb[f][m]) for m in METRICS}
        if mainb is not None and any(r[m] > mainb[f][m] for m in METRICS):
            raise SystemExit(f'REFUSED: {f} is worse than its line on main')
        if any(counts.values()):
            lines.append('\t'.join([f] + [str(counts[m]) for m in METRICS] + ['not yet moved to the standard']))
    open(BASELINE, 'wb').write(('\n'.join(lines) + '\n').encode('utf-8'))


def main(argv):
    show = '--list' in argv
    ref = None
    if '--base' in argv:
        i = argv.index('--base'); ref = argv[i + 1]; del argv[i:i + 2]
    names = [a for a in argv if not a.startswith('--')]
    files = names or sorted(f for f in glob.glob(os.path.join(HERE, '*.html'))
                            if os.path.basename(f) not in SKIP)
    if not files:
        print('RESULT: FAIL — no pages found (a probe that reads nothing has found nothing)')
        return 1
    res = asyncio.run(measure(files))
    mainb, how = main_baseline(ref)
    if '--write-baseline' in argv:
        write_baseline(res, mainb)
        print('baseline written:', BASELINE, '—', how)
        return 0
    base, probs = load_baseline()
    zero = dict.fromkeys(METRICS, 0)
    fails, known, clean = [], [], []
    for f, r in sorted(res.items()):
        allowed = base.get(f, zero)
        over = [m for m in METRICS if r[m] > allowed[m]]
        lower = [m for m in METRICS if f in base and r[m] < allowed[m]]
        if over:
            fails.append(f'{f}: {fmt(r)} (allowed {fmt(allowed)})\n' +
                         '\n'.join(f'              {m}: ' + '; '.join(r['ex'][m]) for m in over))
        elif lower:
            fails.append(f'{f}: now {fmt(r)}, its line says {fmt(allowed)} — LOWER the line '
                         '(or delete it if all zero) in this same change')
        elif any(r[m] for m in METRICS):
            known.append((f, r))
        else:
            clean.append(f)
    if not names:   # whole-library run: the baseline itself is checked
        present = {os.path.basename(f) for f in files}
        for f in base:
            if f not in present and f not in SKIP:
                fails.append(f'{f}: in the baseline but no such page — delete its line')
        fails += [p for p in probs]
        if mainb is not None:
            for f, c in base.items():
                if f not in mainb:
                    fails.append(f'{f}: line added that main does not have — a page must meet the standard, not be excused')
                elif any(c[m] > mainb[f][m] for m in METRICS):
                    fails.append(f'{f}: line raised above main ({fmt(mainb[f])} -> {fmt(c)}) — never allowed')
    print('=' * 66)
    print('LC76 DESIGN CHECK — the phone standard (Design Guidelines S12)')
    print('=' * 66)
    print(f'pages: {len(files)} at {WIDTH}px   meet the standard: {len(clean)}   '
          f'held at their baseline: {len(known)}   failing: {len(fails)}')
    print('baseline:', how)
    hid = sum(r['hidden_small'] for r in res.values()); unm = sum(r['unmeasured'] for r in res.values())
    print(f'not seen (see HONEST LIMITS): small text hidden at load {hid}; text over a picture or gradient {unm}')
    for f in clean:
        if f in {os.path.basename(x) for x in files} and (names or show):
            r = res[f]
            print(f'  meets     {f}' + (f'  (hidden small {r["hidden_small"]}, unmeasured {r["unmeasured"]})'
                                       if r['hidden_small'] or r['unmeasured'] else ''))
    if show:
        for f, r in known:
            print(f'  baseline  {f}: {fmt(r)}')
    for x in fails:
        print('  FAIL      ' + x)
    print('RESULT:', 'FAIL' if fails else 'PASS')
    return 1 if fails else 0


def fmt(r):
    return ' '.join(f'{m} {r[m]}' for m in METRICS)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
