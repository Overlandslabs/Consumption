#!/usr/bin/env python3
"""LC76 TEXT INTEGRITY — a page's words before and after a design move
(Design Guidelines v2.1, S12.6 step 1; owner ruling 3 Dec 2026: 'the
integrity of the library is at stake').

WHY. Moving a page to the phone standard rebuilds its markup. Rebuilt
markup can drop a row, swap two figures or hide a warning, and the page
is still well formed. This script compares what the READER SEES, in
order, not the tags. (Its first version compared word counts in the
source and passed a hidden 'not' and two swapped tyre pressures — found
by the independent review, 3 Dec 2026, and rebuilt.)

WHAT IT DOES. Opens the page as it is on main (the merge-base) and as it
is now, both in a headless browser at 390 px, and takes:
  SEEN    the words a reader sees, in source order and exactly as
          written (case, quotes, inch marks, ×, / and dashes kept): a text
          counts only if it is rendered and readable: not hidden, not
          clipped away, not transparent or nearly so (under 10%), not under
          6 px, not the colour of its background (under 1.5:1), and on the
          page. Left out: the section menu (everything in the first
          .toc-bar, or an old page's nav.toc in its sticky bar when it has
          no .toc-bar (owner ruling 9 Dec 2026, R20), whether links or
          buttons — 9 Dec 2026: a menu's labels
          are navigation, and the menu-to-section pairing is checked by
          hand), the
          masthead's Index button (a link to index.html), the date 'Last
          updated: D Month YYYY' (any other words in the date element still
          count), and card-title bullets (▸).
  ALL     every word in the page source, visible or not, plus the words
          in value, placeholder, alt, title and aria-label attributes —
          so hidden calculator panels and defaults are covered too.
  FACTS   every fact-store copy (data-fact name = value).
SEEN is compared as a sequence. A run of words that left one place and
arrived unchanged in another is MOVED (allowed — sections and cards may be
reordered) only if it is at least 6 words long; anything shorter that
moves, every word that disappears or changes, is LOST. A run that is
newly seen and whose every word was already in the page before (off the
right edge of the phone in a table that now fits) is REVEALED: listed for
the content reviewer, not a failure (owner ruling, 9 Dec 2026). Two swapped
figures are therefore LOST, not MOVED. Every word that appears and was
not there before is NEW. ALL and FACTS are compared as counts.

  PASS   nothing LOST and nothing NEW on any page checked: a design move
         neither drops nor adds a word
  FAIL   any LOST or NEW word, a lost fact-store copy, a page that cannot
         be read, no page to check, or no main to compare with

WHICH PAGES. Named pages, or --changed: every page that is moved to the
standard in this change (its body gains class lc-std against main) — and,
when LC76_Library.css or LC76_Library.js changes, every page already on the
standard as well (9 Dec 2026). That
is how the check runner calls it, on every commit. A page whose words are
meant to change is edited in a separate change, never in a design move.

HONEST LIMITS (content review and post-fix verification, 3 Dec 2026).
A long run (six words or more) moved into the wrong card passes as MOVED
— every MOVED run is listed, and the content reviewer checks each fact's
card. Words added inside the menu's links or the Index button are not
compared. Text moved on screen by a position offset (two values drawn in
each other's place) and case changed by CSS text-transform are not seen.
Hidden-text rules are thresholds (10% opacity, 6 px, 1.5:1): text just
above them counts as seen. Text in a table inside a box that scrolls
sideways counts as seen though it is off to the right (owner ruling,
10 Dec 2026). Text written by
a script more than 400 ms after the page opens is not seen. ::before and
::after text is not compared. A change of value colour (lc-warn, lc-good)
is not a word change and is for the reviewer.

USAGE
  python3 lc76_text_integrity.py F.html ...          against main
  python3 lc76_text_integrity.py --changed           pages moved in this change
  python3 lc76_text_integrity.py --base <commit> ...  against that commit
  python3 lc76_text_integrity.py --new F.html        a page main does not have
Needs: python playwright with chromium. Governance tool — NOT precached.
"""
import asyncio, difflib, glob, os, re, subprocess, sys, unicodedata
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
MOVE_MIN = 6
WIDTH = 390

SEEN_JS = r"""() => {
  // the words a reader sees, in source order and source case. A text node
  // counts only if it is rendered and readable: not hidden, not clipped
  // away, not (nearly) transparent, not under 6 px, not the colour of its
  // background, and on the page. Left out: the section menu (everything in
  // the first .toc-bar — links, buttons, its label), the masthead's Index button, and
  // the date 'Last updated: D Month YYYY' in .mh-date.
  const DATE = /Last updated:?\s*\d{1,2}\s+[A-Z][a-z]+\s+\d{4}/;
  const W = document.documentElement.scrollWidth, H = document.documentElement.scrollHeight;
  const menu = document.querySelector('.toc-bar') || document.querySelector(':is(.sticky-wrap,#sticky-nav) nav.toc');   // owner, 9 Dec 2026: an old page's menu written as nav.toc (R20) is the same section menu
  const skip = el => (menu && menu.contains(el)) ||
                     (el.closest('a.lib-home-btn[href$="index.html"]'));
  const rgba = s => { const m = s.match(/rgba?\(([^)]+)\)/); if (!m) return null;
      const p = m[1].split(/[ ,/]+/).filter(Boolean).map(parseFloat); return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1]; };
  const lum = c => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
      return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const ok = e => {
    if (!e.checkVisibility({checkOpacity: true, checkVisibilityCSS: true})) return false;
    let op = 1, bg = null;
    for (let a = e; a; a = a.parentElement) { const c = getComputedStyle(a);
      op *= parseFloat(c.opacity);
      if (c.clip && /rect\(\s*0(px)?[ ,]+0(px)?[ ,]+0(px)?[ ,]+0(px)?\s*\)/.test(c.clip)) return false;
      if (c.clipPath && c.clipPath !== 'none' && /inset\(\s*50%|circle\(\s*0/.test(c.clipPath)) return false;
      if (!bg) { const b = rgba(c.backgroundColor); if (b && b[3] > 0.99) bg = b; } }
    const c = getComputedStyle(e), fg = rgba(c.color);
    if (op < 0.1 || !fg || fg[3] < 0.1 || parseFloat(c.fontSize) < 6) return false;
    bg = bg || [255, 255, 255, 1];
    const l1 = lum(fg), l2 = lum(bg);
    if ((Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05) < 1.5) return false;   // text the colour of its background
    return true; };
  const out = [];
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) {
    const t = w.currentNode, p = t.parentElement; if (!p || !t.textContent.trim()) continue;
    if (p.closest('script,style,noscript,template') || skip(p)) continue;
    if (!ok(p)) continue;
    const range = document.createRange(); range.selectNodeContents(t);
    const r = range.getBoundingClientRect(), top = r.top + window.scrollY;
    const swipe = (r.right <= 0 || r.left >= W) && p.closest('table') && (() => {   // owner, 10 Dec 2026: a table you can swipe sideways keeps its words on the page
      for (let a = p.closest('table'); a && a !== document.body; a = a.parentElement) {   // the table itself may be the box that scrolls (Pre-Trip Prep)
        const ox = getComputedStyle(a).overflowX; if ((ox === 'auto' || ox === 'scroll') && a.scrollWidth > a.clientWidth) return true; }
      return false; })();
    if (r.width < 1 || r.height < 1 || ((r.right <= 0 || r.left >= W) && !swipe) || top + r.height <= 0 || top >= H) continue;
    let text = t.textContent;
    if (p.closest('.mh-date')) text = text.replace(DATE, ' ');
    out.push(text);
  }
  return out.join(' ');
}"""
FACTS_JS = r"""() => [...document.querySelectorAll('[data-fact]')].map(e => e.getAttribute('data-fact') + '=' + e.textContent.trim())"""
ALL_JS = r"""() => {
  const out = [];
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) { const t = w.currentNode, p = t.parentElement;
    if (p && p.closest('script,style,noscript,template')) continue;
    out.push(p && p.closest('.mh-date') ? t.textContent.replace(/Last updated:?\s*\d{1,2}\s+[A-Z][a-z]+\s+\d{4}/, ' ') : t.textContent); }
  for (const e of document.body.querySelectorAll('[value],[placeholder],[alt],[title],[aria-label]'))
    for (const a of ['value', 'placeholder', 'alt', 'title', 'aria-label'])
      if (e.hasAttribute(a) && !(e.tagName === 'INPUT' && ['hidden','button','submit'].includes(e.type) && a === 'value'))
        out.push(e.getAttribute(a));
  return out.join(' ');
}"""


def git(*args):
    r = subprocess.run(['git'] + list(args), cwd=HERE, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def main_ref():
    for cand in ('origin/main', 'main'):
        if git('rev-parse', '--verify', '-q', cand):
            mb = git('merge-base', 'HEAD', cand)
            if mb:
                return mb.strip()
    return None


DECOR = {'▸', '▶', '►', '•', '›', '»'}   # card-title bullets: decoration, not content


def norm(text):
    """Words exactly as written — case, quotes, inch marks, ×, / and dashes
    kept — with only invisible characters removed and curly quotes made
    straight. Decoration bullets are left out."""
    text = unicodedata.normalize('NFC', text)
    text = re.sub('[­​‌‍⁠﻿]', '', text)
    text = text.translate(str.maketrans({'‘': "'", '’': "'", '“': '"', '”': '"', ' ': ' '}))
    return [w for w in text.split() if w not in DECOR]


async def read(paths):
    from playwright.async_api import async_playwright
    res = {}
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={'width': WIDTH, 'height': 844})
        await ctx.route(re.compile(r'^https?://'), lambda route: route.abort())
        for key, path in paths.items():
            pg = await ctx.new_page()
            await pg.goto('file://' + path)
            await pg.wait_for_timeout(400)
            allw = await pg.evaluate(ALL_JS)
            seen = await pg.evaluate(SEEN_JS)
            facts = await pg.evaluate(FACTS_JS)
            res[key] = (norm(seen), norm(allw), facts)
            await pg.close()
        await b.close()
    return res


def compare(old, new):
    """-> (lost runs, new runs, moved runs) on the SEEN sequences.
    Deleted words are matched against inserted words block by block,
    longest first; a block of MOVE_MIN words or more found unchanged is a
    move; whatever is left over is LOST (deleted) or NEW (inserted)."""
    sm = difflib.SequenceMatcher(None, old, new, autojunk=False)
    dels, ins = [], []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op in ('delete', 'replace'):
            dels.append([(i, old[i]) for i in range(i1, i2)])
        if op in ('insert', 'replace'):
            ins.extend(new[j1:j2] + ['\x00'])          # separator between inserted runs
    pool = list(ins)
    moved, lost = [], []
    for run in dels:
        words = [w for _, w in run]
        keep = [True] * len(words)
        while True:
            m = difflib.SequenceMatcher(None, words, pool, autojunk=False).find_longest_match(0, len(words), 0, len(pool))
            if m.size < MOVE_MIN:
                break
            moved.append(words[m.a:m.a + m.size])
            for k in range(m.a, m.a + m.size):
                keep[k] = False
                words[k] = '\x01'                        # cannot match again
            pool[m.b:m.b + m.size] = ['\x00'] * m.size
        cur = []
        for (i, w), k in zip(run, keep):
            if k:
                cur.append((i, w))
            elif cur:
                lost.append((cur[0][0], [x for _, x in cur])); cur = []
        if cur:
            lost.append((cur[0][0], [x for _, x in cur]))
    newruns, cur = [], []
    for w in pool:
        if w == '\x00':
            if cur:
                newruns.append(cur); cur = []
        else:
            cur.append(w)
    if cur:
        newruns.append(cur)
    return lost, newruns, moved


def show(run, n=14):
    s = ' '.join(run)
    return (s[:n * 8] + ' …') if len(s) > n * 8 else s


def main(argv):
    base = None
    if '--base' in argv:
        i = argv.index('--base'); base = argv[i + 1]; del argv[i:i + 2]
    allow_new = '--new' in argv
    changed = '--changed' in argv
    base = base or main_ref()
    if not base:
        print('RESULT: FAIL — no main branch to compare with (fetch it, or give --base)')
        return 1
    top = (git('rev-parse', '--show-toplevel') or HERE).strip()
    files = []
    if changed:
        diff = git('diff', '--name-only', base, '--', '*.html') or ''
        for f in diff.split():
            path = os.path.join(top, f)
            if not os.path.exists(path):
                continue
            now = open(path, encoding='utf-8').read()
            was = git('show', f'{base}:{f}')
            if was is None:
                # A page main does not have is NEW, not moved: it has no earlier
                # words to keep (owner ruling 8 Dec 2026, 'fix the check', R45).
                print(f'{f}: new page, not on main ({base[:7]}) — nothing to compare')
                continue
            if re.search(r'<body[^>]*class="[^"]*\blc-std\b', now) and not re.search(r'<body[^>]*class="[^"]*\blc-std\b', was):
                files.append(f)
        print(f'pages moved to the standard in this change (against {base[:7]}): {len(files)}')
        # when the shared stylesheet or script changes, every page already on the
        # standard is checked too: the change reaches them all (9 Dec 2026, content review)
        shared = (git('diff', '--name-only', base, '--', 'LC76_Library.css', 'LC76_Library.js') or '').split()
        if shared:
            std = []
            for path in sorted(glob.glob(os.path.join(top, '*.html'))):
                f = os.path.relpath(path, top)
                was = git('show', f'{base}:{f}')
                if f in files or was is None:
                    continue
                if re.search(r'<body[^>]*class="[^"]*\blc-std\b', was) and re.search(r'<body[^>]*class="[^"]*\blc-std\b', open(path, encoding='utf-8').read()):
                    std.append(f)
            print(f'shared files changed ({", ".join(shared)}): pages already on the standard also checked: {len(std)}')
            files += std
        if not files:
            print('RESULT: PASS — no page moved in this change')
            return 0
    else:
        for a in argv:
            if a.startswith('--'):
                continue
            files.append(os.path.relpath(os.path.abspath(a), top))
        if not files:
            print('RESULT: FAIL — no page named (a probe that reads nothing has found nothing)')
            return 1
    tmp, paths = [], {}
    for f in files:
        old = git('show', f'{base}:{f}')
        if old is None:
            if not allow_new:
                print(f'{f}: not on main ({base[:7]}) — give --new if it is a new page')
                return 1
            continue
        t = os.path.join(top, os.path.dirname(f), '.lc76_ti_base_' + os.path.basename(f))
        open(t, 'wb').write(old.encode('utf-8'))
        tmp.append(t)
        paths[(f, 'old')] = t
        paths[(f, 'new')] = os.path.join(top, f)
    try:
        res = asyncio.run(read(paths))
    finally:
        for t in tmp:
            os.remove(t)
    bad = 0
    for f in files:
        if (f, 'old') not in res:
            print(f'{f}: new page — nothing to compare'); continue
        (so, ao, fo), (sn, an, fn) = res[(f, 'old')], res[(f, 'new')]
        if not so or not sn:
            print(f'{f}: FAIL — no visible text read'); bad += 1; continue
        lost, newruns, moved = compare(so, sn)
        # REVEALED (owner ruling, 9 Dec 2026: 'lets do 1'): a run a reader now sees
        # whose every word was already in the page before but not seen there — a
        # table wider than the phone, cut off at the right edge, that now fits. It is
        # listed for the content reviewer and does not fail. A run with any word not
        # already in the old page is NEW and still fails.
        spare = Counter(ao) - Counter(so)
        revealed = []
        for run in list(newruns):
            need = Counter(run)
            if all(spare[w] >= c for w, c in need.items()):
                spare -= need; revealed.append(run); newruns.remove(run)
        hidden_lost = Counter(ao) - Counter(an)
        print(f'{f}: seen words before {len(so)}, after {len(sn)}; moved runs {len(moved)}'
              f' ({sum(len(m) for m in moved)} words)')
        for at, run in lost:
            ctx = ' '.join(so[max(0, at - 5):at])
            print(f'  LOST  after "…{ctx}": {show(run)}')
        for run in newruns:
            print(f'  NEW   {show(run)}')
        for run in revealed:
            print(f'  REVEALED (in the page before, not seen on the phone) {show(run)}')
        if hidden_lost:
            print('  LOST in the page source (visible or not): ' +
                  ', '.join(f'{w}×{n}' for w, n in sorted(hidden_lost.items())))
        facts_lost = Counter(fo) - Counter(fn)
        if facts_lost:
            print('  LOST fact-store copies (data-fact): ' + ', '.join(sorted(facts_lost)))
        for run in moved:
            if len(run) < 40:
                print(f'  MOVED {show(run)}')
        if lost or hidden_lost or newruns or facts_lost:
            bad += 1
        elif not newruns and not moved:
            print('  identical')
    print('RESULT:', 'FAIL' if bad else 'PASS')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
