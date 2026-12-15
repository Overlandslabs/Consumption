#!/usr/bin/env python3
"""LC76 ENTRY CHECK — the pages that state a route country's entry rules must agree
(added 15 Dec 2026, owner ruling: 'add the check you indicated').

WHY. The Tanzania profile said SA passports need an e-Visa from 2 May to 15 Dec 2026
while the Border Crossings Guide (R15) said visa-free. Each page was well formed, so
every other check passed; nothing compared them. The Botswana profile likewise said
the Yellow Card was valid there while R39 §2 said it is not. This check compares.

WHAT IT COMPARES, for each route country with a profile:
  A. VISA for SA passports — read from four places and classified 'free' or 'required':
       1. R15 summary table (the 'Visa' cell of the country's row)
       2. R15 country card (the badge in the card title)
       3. the country profile's Entry section (section 01)
       4. the country's card on the index page (only if it mentions entry)
     All that state it must agree. A place that cannot be classified is a FAIL too: a probe
     that reads nothing has found nothing.
  B. COMESA YELLOW CARD — R39 §2 names the route countries where the card is valid
     ('For this route it covers A, B, ... and Z'). Each profile's Vehicle Documents
     section (section 03) that mentions the Yellow Card, read near each mention, and
     the Yellow Card column of R29 §6's route table must say the same: valid for
     those countries, not valid for the others.

HONEST LIMIT. It reads words, not the world: if every page says the same wrong thing,
it passes. It checks agreement, so the sources on the owning pages still matter.
Lesotho and Eswatini (R15 only, no profile) are not compared. The carnet, R15's
insurance rows and fees are not compared; they are worded too freely to read reliably.

USAGE  python3 lc76_entry_check.py      exit 1 on any disagreement
Governance tool — NOT precached, no CACHE bump.
"""
import glob, html, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
R15 = 'LC76_Border_Crossings_Guide.html'
R39 = 'LC76_Expedition_Documentation_Money_Guide.html'
INDEX = 'index.html'


def read(name):
    with open(os.path.join(HERE, name), encoding='utf-8') as f:
        return f.read()


def text(fragment):
    fragment = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', fragment, flags=re.S)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', fragment))).strip()


REQUIRED = [r'\bNOT visa-free\b', r'(?<!no )(?<!No )\be-?visa required\b',
            r'(?<!no )(?<!No )(?<!e-)\bvisa required\b', r'(?<!no )(?<!No )(?<![\w.])e-?visa\b(?!\.\w)', r'\bvisa on arrival\b']
FREE = [r'\bvisa-free\b', r'\bvisa free\b', r'\bno visa\b', r'\bneed no visa\b',
        r'\bdo not need a visa\b', r'\beTA[- ]exempt\b', r'\bexempt\b']


NEGATED = r'\b(?:not|no longer|never)\s+(?:be\s+)?(?:visa[- ]free|visa[- ]exempt|exempt|eTA[- ]exempt)\b'


def classify(s):
    """'free', 'required', or None. A page that says both is reported as 'mixed'.
    'not exempt', 'no longer visa-free' and the like count as required, and are
    taken out before the free wording is looked for."""
    neg = re.search(NEGATED, s, re.I)
    s = re.sub(NEGATED, ' ', s, flags=re.I)
    req = bool(neg) or any(re.search(p, s, re.I if p != r'\bNOT visa-free\b' else 0) for p in REQUIRED)
    free = any(re.search(p, s, re.I) for p in FREE)
    if req and free:
        return 'mixed'
    if req:
        return 'required'
    if free:
        return 'free'
    return None


def profiles():
    out = {}
    for f in sorted(glob.glob(os.path.join(HERE, '*_Overland_Profile_*.html'))):
        name = os.path.basename(f).split('_Overland_Profile_')[0]
        out[name] = os.path.basename(f)
    return out


def section(page, num):
    m = re.search(r'<h2 class="lc-section" id="s0?%d">(.*?)(?=<h2 class="lc-section"|$)' % num, page, re.S)
    return m.group(1) if m else ''


def r15_table_row(page, country):
    m = re.search(r'<tr><td><strong>%s</strong></td><td[^>]*>(.*?)</td>' % re.escape(country), page)
    return text(m.group(1)) if m else ''


def r15_card_badge(page, country):
    m = re.search(r'<span[^>]*>[^<]*%s</span>\s*<span class="lc-badge[^"]*"[^>]*>(.*?)</span>' % re.escape(country), page)
    return text(m.group(1)) if m else ''


def index_card(page, country):
    m = re.search(r'<div class="card-title"[^>]*>[^<]*%s[^<]*</div>.*?<p>(.*?)</p>' % re.escape(country), page, re.S)
    return text(m.group(1)) if m else ''


def entry_section(page):
    """The claim as the page states it up front: the section's sub-title plus its
    first fact card (the SA passport card on every profile). The longer text below
    it discusses other nationalities, portals and history, so it is not read."""
    sec = section(page, 1)
    sub = re.search(r'<span class="lc-section-sub">(.*?)</span>', sec, re.S)
    first = re.search(r'<div class="lc-fact[ "].*?</div>\s*</div>', sec, re.S)
    return text((sub.group(1) if sub else '') + ' . ' + (first.group(0) if first else ''))


def yellow_card_list(r39):
    m = re.search(r'For this route it covers ([^.]+?) in one document', text(r39))
    if not m:
        return None
    return {c.strip() for c in re.split(r',| and ', m.group(1)) if c.strip()}


NOT_VALID = [r'\bnot valid\b', r'\bnot recognised\b', r'\bnot recognized\b', r'(?<!if )(?<!If )\bnot accepted\b',
             r'\bnot on COMESA', r'\bnot a COMESA Yellow Card territory\b', r'\bno longer (?:valid|accepted)\b']
VALID = [r'\bvalid\b', r'\bcovers\b', r'\brecognises\b', r'\baccepted\b', r'\bWe use the COMESA Yellow Card\b']
WINDOW = 150   # characters either side of each mention of the Yellow Card


def yc_claim(page):
    """Read only the words near each mention of the Yellow Card in §03, so a stray
    'valid' or 'not valid' elsewhere in the section does not decide it. A page whose
    mentions say both is 'mixed' and fails."""
    s = text(section(page, 3))
    spots = [m.start() for m in re.finditer(r'yellow card', s, re.I)]
    if not spots:
        return None
    says_not = says_valid = False
    for i in spots:
        w = s[max(0, i - WINDOW): i + WINDOW]
        nots = [p for p in NOT_VALID if re.search(p, w, re.I)]
        if nots:
            says_not = True
            w = re.sub('|'.join(nots), ' ', w, flags=re.I)   # 'not valid' is not 'valid'
        if any(re.search(p, w, re.I) for p in VALID):
            says_valid = True
    if says_not and says_valid:
        return 'mixed'
    return 'not valid' if says_not else 'valid' if says_valid else 'unclear'


R29 = 'LC76_Insurance_Medevac.html'


def r29_table(page):
    """R29 §6 'Third-Party Requirements on the Route': country -> 'valid'/'not valid'."""
    out = {}
    for m in re.finditer(r'<td><strong>([^<]+)</strong></td>\s*<td[^>]*data-label="Yellow Card"[^>]*>(.*?)</td>', page, re.S):
        v = text(m.group(2)).lower()
        out[m.group(1).strip()] = 'not valid' if v.startswith('not') else 'valid' if v.startswith('valid') else v
    return out


def main():
    r15, idx, r39 = read(R15), read(INDEX), read(R39)
    fails, rows = 0, []
    print('A. VISA FOR SA PASSPORTS — R15 table · R15 card · profile §01 · index card')
    for country, fname in profiles().items():
        if country == 'LC76':
            continue
        page = read(fname)
        found = {
            'R15 table': classify(r15_table_row(r15, country)),
            'R15 card': classify(r15_card_badge(r15, country)),
            'profile': classify(entry_section(page)),
            'index': classify(index_card(idx, country)),
        }
        if found['index'] is None:      # an index card need not mention visas
            found['index'] = 'not stated'
        vals = {v for k, v in found.items() if v != 'not stated'}
        ok = len(vals) == 1 and vals <= {'free', 'required'}
        fails += not ok
        print(f'  {"PASS" if ok else "FAIL"}  {country:<11} ' + '  '.join(f'{k}={v}' for k, v in found.items()))
    print('\nB. COMESA YELLOW CARD — R39 §2 list against each profile §03')
    covered = yellow_card_list(r39)
    if not covered:
        print('  FAIL  R39 §2: the "For this route it covers ..." sentence was not found')
        fails += 1
    else:
        print(f'  R39 §2 says valid in: {", ".join(sorted(covered))}')
        r29 = r29_table(read(R29))
        for country, fname in profiles().items():
            want = 'valid' if country in covered else 'not valid'
            claim = yc_claim(read(fname))
            r29v = r29.get(country)
            bad = []
            if claim is not None and claim != want:
                bad.append(f'profile says {claim}')
            if r29v is not None and r29v not in ('-', '—') and r29v != want:
                bad.append(f'R29 says {r29v}')
            fails += bool(bad)
            print(f'  {"FAIL" if bad else "PASS"}  {country:<11} R39={want}  profile={claim or "no line"}  '
                  f'R29={r29v or "no row"}' + (f'   <- {"; ".join(bad)}' if bad else ''))
    print(f'\nENTRY CHECK: {"FAIL — " + str(fails) + " disagreement(s)" if fails else "PASS"}')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
