#!/usr/bin/env python3
"""Named contact for the businesses in csv/invalid/ and csv/unknown/, with a STRICT company check ():
a person is accepted only if
  1. the company on their profile has exactly this business's website domain (not a parent, sister or subdomain match), and
  2. that company's name shares a real word with the business's name (or with its domain), and
  3. their title is a leadership one: owner, founder, CEO, director general, partner, president, or finance head, and
  4. the name is a real full name (no placeholders, no company names, not just two given names).
Anyone failing a check is left out: no name is better than the wrong name.
Free: QuickEnrich people search through treg.  Output: enrich/people_strict.jsonl"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')); import lib.boot  # paths below are from the repo root
import csv, glob, json, os, re, subprocess, unicodedata, urllib.parse
from people.enrich_people_li import rank, TITLES

D = os.environ.get('LEADS_CSV_DIR', 'data/csv')
OUT = 'data/cache/people_strict.jsonl'
deacc = lambda t: ''.join(c for c in unicodedata.normalize('NFKD', t or '') if not unicodedata.combining(c)).lower()
dom = lambda u: urllib.parse.urlparse(u if '://' in u else 'http://' + u).netloc.lower().split(':')[0].removeprefix('www.') if u else ''
STOP = set('de del la las los el y e the and of sa sas cv sc ac srl ltda inc llc s a c v grupo group servicios services centro center clinica clinic '
           'instituto academia escuela school seguros insurance agencia agency corporacion corporation compania company mexico colombia chile peru '
           'argentina panama costa rica puerto ecuador uruguay paraguay bolivia honduras salvador guatemala dominicana'.split())
JUNK = re.compile(r'\bn/?a\b|canada|\b(de|del|la|van|von)$|\s[A-ZÁÉÍÓÚ]\.?$|smith|doe|lorem', re.I)
COMPANYWORD = re.compile(r'\b(organi[sz]ation|organizaci[oó]n|corporaci[oó]n|s\.?a\.?|c\.?v\.?|ltda|sas|grupo|inc|llc|company|compañ|seguros|inmobiliaria|cl[ií]nica)\b', re.I)
GIVEN = set('juan carlos pablo luis alberto jose maria ana esteban diego alexander fernando miguel angel francisco javier manuel eduardo daniel david jorge '
            'ricardo sergio alejandro andres felipe sebastian camilo laura paola carolina natalia valentina lucia elena isabel fernanda gabriela alejandra '
            'patricia monica claudia sandra marcela juliana diana sofia rosa luz mar carmen teresa guadalupe victor manuel'.split())

# every first name LinkedIn returned for our businesses: a 2-word name made only of these is two given names, no surname
FIRST = set(GIVEN)
for _l in open('data/cache/people_li.jsonl', encoding='utf-8'):
    _x = json.loads(_l)
    for _n in [_x.get('name', '')] + [o.split(' — ')[0] for o in _x.get('others', [])]:
        _t = _n.split()
        if len(_t) >= 2: FIRST.add(deacc(_t[0]))

def words(s): return {w for w in re.findall(r'[a-z0-9]{3,}', deacc(s)) if w not in STOP}

def good_name(n):
    toks = re.sub(r'^(Dr|Dra|Lic|Ing|Mtro|Mtra)\.?\s+', '', n.strip()).split()
    if len(toks) < 2 or JUNK.search(n) or COMPANYWORD.search(n): return False
    if deacc(toks[0]) not in FIRST: return False                    # must start with a real given name ("Moreno Seba" fails)
    if len(toks) == 2 and deacc(toks[1]) in FIRST: return False      # "María Florencia", "Alberto Ivan": no surname
    if all(deacc(t) in GIVEN for t in toks): return False
    return True

def company_matches(person, d, biz_name):
    pd = dom(person.get('company_url') or '') or (person.get('email_domain') or '').lower()
    if pd != d: return False                                        # exact domain only
    cn = person.get('company_name') or ''
    return bool(words(cn) & (words(biz_name) | words(d.split('.')[0]))) or deacc(d.split('.')[0]) in deacc(cn).replace(' ', '')

def search(domains):
    body = {'company_url': {'include': domains, 'exclude': []}, 'title': {'include': TITLES, 'exclude': []}, 'per_page': 100}
    rows, cursor = [], None
    for _ in range(8):
        if cursor: body['cursor'] = cursor
        r = subprocess.run(['treg', '--json', 'call', 'quickenrich.people.search', '--data', json.dumps(body)], capture_output=True, text=True, timeout=180)
        try: j = json.loads(r.stdout)
        except Exception: return rows, 'parse'
        if j['_treg'].get('http_status') != 200: return rows, f"http {j['_treg'].get('http_status')}"
        res = j['result']; rows += res.get('data') or []
        meta = res.get('meta') or {}
        if not meta.get('has_more') or not meta.get('next_cursor'): break
        cursor = meta['next_cursor']
    return rows, ''

def main():
    biz = {}
    for sub in ('invalid', 'unknown'):
        for f in glob.glob(f'{D}/{sub}/*.csv'):
            for r in csv.DictReader(open(f, encoding='utf-8-sig')):
                d = dom(r.get('website') or '')
                if d: biz[d] = r.get('name') or r.get('company') or ''
    done = set()
    if os.path.exists(OUT):
        for l in open(OUT, encoding='utf-8'): done.add(json.loads(l)['domain'])
    todo = sorted(d for d in biz if d not in done)
    print(f'{len(biz)} businesses, {len(todo)} to look up', flush=True)
    named = rejected = 0
    with open(OUT, 'a', encoding='utf-8') as out:
        for i in range(0, len(todo), 40):
            b = todo[i:i + 40]
            rows, err = search(b)
            if err: print('batch error', err, flush=True); continue
            for d in b:
                cands = [p for p in rows if company_matches(p, d, biz[d])]
                rejected += sum(1 for p in rows if (dom(p.get('company_url') or '') == d) and p not in cands)
                ok = []
                for p in cands:
                    n = f"{(p.get('first_name') or '').strip()} {(p.get('last_name') or '').strip()}".strip()
                    if rank(p.get('title')) <= 2 and good_name(n):
                        ok.append((rank(p.get('title')), n.title() if n.isupper() else n, p))
                rec = {'domain': d, 'business': biz[d], 'name': '', 'position': '', 'linkedin': '', 'company_on_profile': ''}
                if ok:
                    _, n, p = sorted(ok, key=lambda x: x[0])[0]
                    rec.update(name=n, position=(p.get('title') or '').strip()[:80], linkedin=p.get('employee_linkedin') or '',
                               company_on_profile=p.get('company_name') or '', first=p.get('first_name') or '', last=p.get('last_name') or '')
                    named += 1
                out.write(json.dumps(rec, ensure_ascii=False) + '\n')
            out.flush()
            print(f'{min(i + 40, len(todo))}/{len(todo)}  named {named}  (people dropped for company mismatch: {rejected})', flush=True)

if __name__ == '__main__':
    main()
